import os
import gzip
from flask import Flask, g, request, url_for, session
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config, BASE_DIR
from extensions import db, login_manager, csrf, migrate, limiter, make_celery, babel
from datetime import datetime, timezone
import click


def create_app(config_class=Config):
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(config_class)
    config_class.check_production_secrets()

    # Postgres pool options (pool_size/max_overflow) are invalid for SQLite's
    # StaticPool. If the active URI is SQLite (e.g. a test override of a
    # Postgres-backed .env), drop them so the engine builds cleanly.
    if str(app.config.get("SQLALCHEMY_DATABASE_URI", "")).startswith("sqlite"):
        app.config.pop("SQLALCHEMY_ENGINE_OPTIONS", None)

    # Trust reverse proxy headers
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    # Create required directories
    os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)
    os.makedirs(app.config["STORAGE_ROOT"], exist_ok=True)

    # Init extensions
    pytest_active = os.environ.get("SNPRO_PYTEST_ACTIVE") == "1"
    isolated = bool(app.config.get("ISOLATED_TEST_DB"))
    if pytest_active and not isolated:
        raise RuntimeError("Unsafe test app creation: isolated test configuration is required during pytest")
    if isolated:
        uri = str(app.config.get("SQLALCHEMY_DATABASE_URI", ""))
        root = str(app.config.get("ISOLATED_TEST_DB_ROOT", ""))
        if not uri.startswith("sqlite:///"):
            raise RuntimeError("Isolated test mode requires a local sqlite database URI")
        if not root:
            raise RuntimeError("Isolated test mode requires ISOLATED_TEST_DB_ROOT")
        db_file = uri[len("sqlite:///"):]
        if not db_file or db_file == ":memory:":
            raise RuntimeError("Isolated test mode requires a file-backed SQLite database")
        root_path = os.path.abspath(root)
        db_path = os.path.abspath(db_file)
        # block path traversal / symlink escape
        root_real = os.path.realpath(root_path)
        db_real = os.path.realpath(db_path)
        if os.path.commonpath([db_real, root_real]) != root_real:
            raise RuntimeError("Isolated test database must be inside the approved temp root")
        if os.path.commonpath([db_path, root_path]) != root_path:
            raise RuntimeError("Isolated test database must be inside the approved temp root")
        default_db = os.path.abspath(os.path.join(BASE_DIR, "instance", "snpro.db"))
        if db_path == default_db or db_real == os.path.realpath(default_db):
            raise RuntimeError("Isolated test database cannot use the default application database")
        # reject symlink DB file if it exists
        if os.path.lexists(db_path) and os.path.islink(db_path):
            raise RuntimeError("Isolated test database path must not be a symlink")
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    def select_locale():
        supported = app.config.get("BABEL_SUPPORTED_LOCALES", ["en"])
        default = app.config.get("BABEL_DEFAULT_LOCALE", "en")
        try:
            from flask_login import current_user as _cu
            if _cu.is_authenticated:
                lang = getattr(_cu, "preferred_language", None)
                if lang in supported:
                    return lang
        except Exception:
            pass
        lang = session.get("lang")
        if lang in supported:
            return lang
        lang = request.cookies.get("lang")
        if lang in supported:
            return lang
        return default

    babel.init_app(app, locale_selector=select_locale)
    make_celery(app)  # Celery must be configured before importing tasks (blueprints)

    # Import all models so SQLAlchemy knows about them
    from models import User, Job  # noqa: F401

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    import secrets

    @app.before_request
    def before_request():
        g.csp_nonce = secrets.token_hex(16)

    @app.after_request
    def compress_text_response(response):
        """Gzip HTML/CSS/JS/JSON. The app ships ~400 KB of CSS; compressing it
        cuts first paint under mobile throttling without a build step."""
        if request.method == "HEAD" or response.status_code >= 300:
            return response
        if response.headers.get("Content-Encoding"):
            return response
        if "gzip" not in request.headers.get("Accept-Encoding", "").lower():
            return response
        mimetype = (response.mimetype or "").lower()
        compressible = (
            mimetype.startswith("text/")
            or mimetype in ("application/javascript", "application/json",
                            "application/xml", "image/svg+xml")
        )
        if not compressible:
            return response
        if mimetype == "text/event-stream":
            return response
        try:
            if getattr(response, "direct_passthrough", False):
                response.direct_passthrough = False
            data = response.get_data()
        except Exception:
            return response
        if len(data) < 800:
            return response
        body = gzip.compress(data, 6)
        response.set_data(body)
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Content-Length"] = str(len(body))
        response.headers["Vary"] = "Accept-Encoding"
        return response

    @app.after_request
    def add_security_headers(response):
        nonce = getattr(g, "csp_nonce", "")
        csp = (
            "default-src 'self'; "
            f"script-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
            f"style-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com https://fonts.googleapis.com; "
            f"font-src 'self' data: https://cdn.jsdelivr.net https://cdnjs.cloudflare.com https://fonts.gstatic.com; "
            f"img-src 'self' data: blob:; "
            f"connect-src 'self' https://cdn.jsdelivr.net; "
            f"media-src 'self' blob: data:; "
            f"base-uri 'self'; "
            f"form-action 'self'; "
            f"frame-ancestors 'none'; "
            f"object-src 'none';"
        )
        response.headers["Content-Security-Policy"] = csp
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if app.config.get("FORCE_HTTPS") or app.config.get("SESSION_COOKIE_SECURE"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        # Cache-Control handling for dev vs production static files
        path = request.path
        if app.config.get("DEBUG"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        elif path.startswith('/static/'):
            if 'v=' in request.query_string.decode('utf-8'):
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                response.headers["Cache-Control"] = "public, max-age=3600"

        return response

    @app.context_processor
    def utility_processor():
        def static_url(filename):
            file_path = os.path.join(app.static_folder, filename)
            v = ""
            if os.path.exists(file_path):
                v = str(int(os.path.getmtime(file_path)))
            return url_for('static', filename=filename) + (f"?v={v}" if v else "")
        try:
            from flask_babel import get_locale as _get_locale
            current_locale = str(_get_locale() or app.config.get("BABEL_DEFAULT_LOCALE", "en"))
        except Exception:
            current_locale = app.config.get("BABEL_DEFAULT_LOCALE", "en")
        from utils import job_status_label as _job_status_label
        return {
            "csp_nonce": getattr(g, "csp_nonce", ""),
            "static_url": static_url,
            "current_locale": current_locale,
            "available_languages": app.config.get("LANGUAGES", {"en": "English", "km": "?????"}),
            "job_status_label": _job_status_label,
        }

    # Register blueprints (imported after Celery init)
    from app.auth.routes import auth_bp
    from app.main.routes import main_bp
    from app.tools.routes import tools_bp
    from app.admin.routes import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(tools_bp)
    app.register_blueprint(admin_bp)

    # =============== DATABASE INITIALIZATION ===============
    # Multiple Gunicorn workers may start at the same time. When they all
    # call create_all() concurrently, one wins and the others raise
    # "table already exists". Catch that and continue.
    with app.app_context():
        from sqlalchemy import inspect
        from sqlalchemy.exc import OperationalError

        try:
            inspector = inspect(db.engine)
            if not inspector.has_table("users"):
                db.create_all()
                app.logger.info("Database tables created successfully.")
            else:
                app.logger.info("Database tables already exist.")
        except OperationalError as e:
            if "already exists" in str(e).lower():
                app.logger.info("Tables already created by another worker; continuing.")
            else:
                raise

    # =============== ADMIN BOOTSTRAP ===============
    # Promotes the user whose username matches ADMIN_USERNAME (if set).
    # Runs on every startup; safe because it only sets is_admin=True.
    admin_username = os.environ.get("ADMIN_USERNAME", "").strip()
    if admin_username:
        with app.app_context():
            try:
                user = User.query.filter_by(username=admin_username).first()
                if user and not user.is_admin:
                    user.is_admin = True
                    db.session.commit()
                    app.logger.info(f"Promoted {admin_username} to admin.")
                elif user:
                    app.logger.info(f"{admin_username} is already admin.")
                else:
                    app.logger.info(f"ADMIN_USERNAME='{admin_username}' not found yet.")
            except Exception as e:
                # Table may not exist yet during a race; safe to skip this pass.
                app.logger.warning(f"Admin bootstrap skipped: {e}")

    # =============== CONTEXT PROCESSORS ===============
    @app.context_processor
    def inject_globals():
        from flask_login import current_user
        from app.main.routes import TOOLS
        # `current_tool` = real registry entry for /tools/<slug> pages (single source of truth).
        current_tool = None
        try:
            path = request.path
        except Exception:
            path = ""
        if path.startswith("/tools/"):
            _parts = path.strip("/").split("/")
            if len(_parts) >= 2:
                _slug = _parts[1]
                current_tool = next((t for t in TOOLS if t.get("slug") == _slug), None)
        # Recent runs of the current tool for this user: keeps the "run it again"
        # loop on the tool page instead of forcing a trip through History.
        recent_tool_jobs = []
        if current_tool and current_user.is_authenticated:
            try:
                from models import Job
                recent_tool_jobs = (
                    Job.query
                    .filter_by(user_id=current_user.id, tool=current_tool.get("job_tool"))
                    .order_by(Job.created_at.desc())
                    .limit(3)
                    .all()
                )
            except Exception:
                recent_tool_jobs = []
        return {
            "current_user": current_user,
            # Single source of truth for tool counts in templates; never hardcode.
            "tools_count": len(TOOLS),
            "ai_tools_count": sum(1 for t in TOOLS if t.get("ai")),
            "current_tool": current_tool,
            "recent_tool_jobs": recent_tool_jobs,
        }

    @app.context_processor
    def inject_now():
        return {"now": datetime.now(timezone.utc)}

    # Friendly 413 for oversized requests (global `MAX_CONTENT_LENGTH`); no stack trace.
    @app.errorhandler(413)
    def request_entity_too_large(e):
        from flask import jsonify
        max_mb = int(os.environ.get("MAX_CONTENT_LENGTH_MB", "500"))
        if request.path.startswith("/tools/") and (request.accept_mimetypes.accept_json or request.path.endswith(".json")):
            return jsonify({"error": "file_too_large", "message": f"Request too large. Global request limit is {max_mb} MB (per-tool limits may be lower)."}), 413
        from flask import render_template
        try:
            return render_template("main/page.html", title="File too large", content=f"That upload exceeds the size limit (global request limit {max_mb} MB; a per-tool limit may be lower). Please reduce the file size.", kind="error"), 413
        except Exception:
            return "Request too large.", 413

    def _error_payload(code, name, description):
        from flask import jsonify, render_template
        wants_json = (
            request.path.startswith('/api/')
            or request.path.endswith('.json')
            or request.accept_mimetypes.accept_json and not request.accept_mimetypes.accept_html
        )
        if wants_json:
            return jsonify({'error': name.lower().replace(' ', '_'), 'message': description}), code
        try:
            return render_template('errors/error.html', code=code, name=name, description=description), code
        except Exception:
            return f'{code} {name}', code

    @app.errorhandler(400)
    def bad_request(e):
        try:
            from flask_babel import gettext as _
            return _error_payload(400, _('Bad request'), _('The request could not be understood. Please check your input and try again.'))
        except Exception:
            return _error_payload(400, 'Bad request', 'The request could not be understood. Please check your input and try again.')

    @app.errorhandler(403)
    def forbidden(e):
        try:
            from flask_babel import gettext as _
            return _error_payload(403, _('Access denied'), _('You do not have permission to access this page.'))
        except Exception:
            return _error_payload(403, 'Access denied', 'You do not have permission to access this page.')

    @app.errorhandler(404)
    def not_found(e):
        try:
            from flask_babel import gettext as _
            return _error_payload(404, _('Page not found'), _('The page you requested could not be found. It may have moved or the link may be incorrect.'))
        except Exception:
            return _error_payload(404, 'Page not found', 'The page you requested could not be found. It may have moved or the link may be incorrect.')

    @app.errorhandler(500)
    def server_error(e):
        try:
            from flask_babel import gettext as _
            return _error_payload(500, _('Something went wrong'), _('An unexpected error occurred. Please try again, or return to the workspace.'))
        except Exception:
            return _error_payload(500, 'Something went wrong', 'An unexpected error occurred. Please try again, or return to the workspace.')

    # =============== CLI COMMANDS ===============
    @app.cli.command("make-admin")
    @click.argument("username")
    def make_admin_command(username):
        """Promote a user to admin."""
        user = User.query.filter_by(username=username).first()
        if not user:
            click.echo(f"No user named '{username}' found.")
            return
        user.is_admin = True
        db.session.commit()
        click.echo(f"{username} is now an admin.")

    @app.cli.command("verify-user")
    @click.argument("username")
    def verify_user_command(username):
        """Mark a user's email as verified (useful when mail delivery is not set up)."""
        user = User.query.filter_by(username=username).first()
        if not user:
            click.echo(f"No user named '{username}' found.")
            return
        user.is_verified = True
        user.verification_token = None
        user.verification_token_expires = None
        db.session.commit()
        click.echo(f"{username} is now verified and can sign in.")

    # =============== LOGGING (basic, for production) ===============
    if not app.debug:
        import logging
        from logging.handlers import RotatingFileHandler
        log_dir = os.path.join(BASE_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        handler = RotatingFileHandler(
            os.path.join(log_dir, "snpro.log"),
            maxBytes=10 * 1024 * 1024,
            backupCount=5,
        )
        handler.setLevel(logging.INFO)
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        app.logger.addHandler(handler)
        app.logger.setLevel(logging.INFO)

    return app