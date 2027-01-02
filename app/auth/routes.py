from datetime import timedelta
import base64
import hashlib
import secrets
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from flask_babel import gettext as _
from sqlalchemy import or_
from urllib.parse import urlparse, urlencode
from werkzeug.security import check_password_hash, generate_password_hash

import requests

from extensions import db, limiter
from models import User
from utils import utcnow, ensure_utc
from app.auth.forms import RegisterForm, LoginForm, ForgotPasswordForm, ResetPasswordForm
from flask_babel import lazy_gettext as _l
from app.auth.email import send_async_email

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

# Dummy hash for timing‑side‑channel defence (same cost as real bcrypt)
_DUMMY_HASH = generate_password_hash("dummy-password-for-timing")


def _safe_next_url(next_url):
    """Return a safe redirect URL or fallback to dashboard."""
    if not next_url:
        return url_for("main.dashboard")
    if urlparse(next_url).netloc != "":
        return url_for("main.dashboard")
    return next_url


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("6 per minute")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        existing = User.query.filter(
            or_(User.username == form.username.data.strip(), User.email == form.email.data.strip().lower())
        ).first()
        if existing:
            flash(_("Username or email already taken."), "danger")
        else:
            token = secrets.token_urlsafe(32)
            # Without SMTP credentials the verification email can never be
            # delivered, which used to leave every new local account locked
            # out. In that case verify immediately and say so.
            mail_configured = bool(
                current_app.config.get("MAIL_USERNAME") and current_app.config.get("MAIL_PASSWORD")
            )
            token_expires = utcnow() + timedelta(hours=24) if mail_configured else None

            user = User(
                username=form.username.data.strip(),
                email=form.email.data.strip().lower(),
                full_name=form.full_name.data.strip() if form.full_name.data else "",
                is_verified=not mail_configured,
                verification_token=token if mail_configured else None,
                verification_token_expires=token_expires
            )
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()

            verify_url = url_for("auth.verify_email", token=token, _external=True)
            # Always log the link: makes local/dev verification possible even
            # when the mail server is unreachable. Auth logs are server-side.
            current_app.logger.info("Email verification link for %s: %s", user.username, verify_url)

            if mail_configured:
                try:
                    send_async_email.delay(
                        to_email=user.email,
                        subject=_("Verify Your SNPro System Account"),
                        template_name="verify_email",
                        context={"username": user.username, "verify_url": verify_url}
                    )
                except Exception as e:
                    current_app.logger.warning("Failed to queue verification email: %s", e)
                flash(_("Account created successfully! Please check your email inbox to verify your account before logging in."), "success")
            else:
                flash(_("Account created and verified locally (email delivery is not configured). You can sign in now."), "success")
            return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/verify-email/<token>")
@limiter.limit("10 per minute")
def verify_email(token):
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    user = User.query.filter_by(verification_token=token).first()
    if not user or not user.verification_token_expires or ensure_utc(user.verification_token_expires) < utcnow():
        flash(_("Invalid or expired verification link."), "danger")
        return redirect(url_for("auth.login"))

    user.is_verified = True
    user.verification_token = None
    user.verification_token_expires = None
    db.session.commit()

    flash(_("Email verified successfully! You can now sign in."), "success")
    return redirect(url_for("auth.login"))


def _supabase_config():
    """Return (supabase_url, anon_key) or (None, None) when unconfigured."""
    supabase_url = current_app.config.get("SUPABASE_URL")
    supabase_key = current_app.config.get("SUPABASE_ANON_KEY")
    if not supabase_url or not supabase_key:
        return None, None
    return supabase_url.rstrip("/"), supabase_key


@auth_bp.route("/google")
def google_login():
    """Redirect to Supabase Auth's Google provider (PKCE flow)."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    supabase_url, supabase_key = _supabase_config()
    if not supabase_url or not supabase_key:
        flash(_("Google sign-in is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY."), "warning")
        return redirect(url_for("auth.login"))
    # PKCE: store the verifier in the session, send its S256 challenge.
    code_verifier = secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode("utf-8")).digest()
    ).rstrip(b"=").decode("ascii")
    session["google_oauth_code_verifier"] = code_verifier
    session["google_oauth_next"] = _safe_next_url(request.args.get("next"))
    redirect_uri = url_for("auth.google_callback", _external=True)
    params = {
        "provider": "google",
        "redirect_to": redirect_uri,
        "response_type": "code",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "scope": "openid email profile",
    }
    query = urlencode(params)
    return redirect(f"{supabase_url}/auth/v1/authorize?{query}")


@auth_bp.route("/google/callback")
def google_callback():
    """Exchange the OAuth code for a Supabase session, then log the user in."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    supabase_url, supabase_key = _supabase_config()
    if not supabase_url or not supabase_key:
        flash("Google sign-in is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY.", "warning")
        return redirect(url_for("auth.login"))
    if request.args.get("error"):
        flash(_("Google sign-in was cancelled."), "warning")
        return redirect(url_for("auth.login"))
    code = request.args.get("code")
    if not code:
        flash("Google sign-in was cancelled.", "warning")
        return redirect(url_for("auth.login"))
    code_verifier = session.pop("google_oauth_code_verifier", None)
    if not code_verifier:
        flash(_("Google sign-in failed (missing code verifier)."), "danger")
        return redirect(url_for("auth.login"))
    try:
        resp = requests.post(
            f"{supabase_url}/auth/v1/token?grant_type=pkce",
            json={
                "auth_code": code,
                "code_verifier": code_verifier,
            },
            headers={"apikey": supabase_key, "Content-Type": "application/json"},
            timeout=15,
        )
    except requests.RequestException:
        flash(_("Google sign-in failed (could not reach Supabase)."), "danger")
        return redirect(url_for("auth.login"))
    if resp.status_code != 200:
        current_app.logger.warning("Google OAuth token exchange failed: %s", resp.status_code)
        flash(_("Google sign-in failed. Please try again."), "danger")
        return redirect(url_for("auth.login"))
    try:
        data = resp.json()
    except ValueError:
        flash("Google sign-in failed. Please try again.", "danger")
        return redirect(url_for("auth.login"))
    user_info = data.get("user") or {}
    email = user_info.get("email")
    if not email:
        flash(_("Google sign-in did not return an email."), "danger")
        return redirect(url_for("auth.login"))
    user = User.query.filter_by(email=email.lower()).first()
    if not user:
        base = (email.split("@")[0] or "user").strip()
        # Keep usernames simple and compatible with existing rules.
        base = "".join(ch for ch in base if ch.isalnum() or ch in "_-") or "user"
        base = base[:48]
        username = base
        suffix = 1
        while User.query.filter_by(username=username).first():
            suffix += 1
            username = f"{base[:40]}-{suffix}"
        full_name = (
            (user_info.get("user_metadata") or {}).get("full_name")
            or (user_info.get("user_metadata") or {}).get("name")
            or ""
        )
        user = User(
            username=username,
            email=email.lower(),
            full_name=full_name[:120],
            is_verified=True,
        )
        # Unusable random password: OAuth users sign in via Google.
        user.set_password(secrets.token_urlsafe(24))
        db.session.add(user)
        db.session.commit()
    else:
        # A Google-verified email proves ownership; mark local account verified.
        if not user.is_verified:
            user.is_verified = True
            db.session.commit()
    login_user(user, remember=False)
    flash(_("Signed in with Google."), "success")
    next_page = session.pop("google_oauth_next", None)
    return redirect(_safe_next_url(next_page))


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("6 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        ident = form.username.data.strip()
        user = User.query.filter(or_(User.username == ident, User.email == ident.lower())).first()

        # Check account lockout
        if user and user.is_locked:
            remaining_mins = int((ensure_utc(user.locked_until) - utcnow()).total_seconds() / 60) + 1
            flash(_("Account is temporarily locked due to multiple failed login attempts. Please try again in %(minutes)s minutes.", minutes=remaining_mins), "danger")
            return render_template("auth/login.html", form=form)

        ok = False
        if user:
            ok = user.check_password(form.password.data)
        else:
            check_password_hash(_DUMMY_HASH, form.password.data)
            ok = False

        if ok and user:
            if not user.is_verified:
                flash(_("Please verify your email address before logging in. Check your inbox for the verification link."), "warning")
                return render_template("auth/login.html", form=form)

            # Reset failed attempts & update last login
            user.failed_login_attempts = 0
            user.locked_until = None
            user.last_login_at = utcnow()
            db.session.commit()

            login_user(user, remember=form.remember.data)
            next_page = request.args.get("next")
            safe_next = _safe_next_url(next_page)
            flash(_("Welcome back, %(name)s!", name=user.username), "success")
            return redirect(safe_next)
        else:
            if user:
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= 5:
                    user.locked_until = utcnow() + timedelta(minutes=15)
                    db.session.commit()
                    flash(_("Too many failed login attempts. Your account has been locked for 15 minutes."), "danger")
                else:
                    db.session.commit()
                    flash(_("Invalid credentials."), "danger")
            else:
                flash("Invalid credentials.", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = ForgotPasswordForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()

        # Anti-enumeration: always display the same success message regardless of whether user exists
        if user:
            token = secrets.token_urlsafe(32)
            user.reset_password_token = token
            user.reset_password_expires = utcnow() + timedelta(hours=1)
            db.session.commit()

            reset_url = url_for("auth.reset_password", token=token, _external=True)
            try:
                send_async_email.delay(
                    to_email=user.email,
                    subject=_("Password Reset Request - SNPro System"),
                    template_name="reset_password",
                    context={"username": user.username, "reset_url": reset_url}
                )
            except Exception:
                pass

        flash(_("If an account with that email exists, a password reset link has been sent."), "info")
        return redirect(url_for("auth.login"))

    return render_template("auth/forgot_password.html", form=form)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    user = User.query.filter_by(reset_password_token=token).first()
    if not user or not user.reset_password_expires or ensure_utc(user.reset_password_expires) < utcnow():
        flash(_("Invalid or expired password reset link."), "danger")
        return redirect(url_for("auth.login"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)
        user.reset_password_token = None
        user.reset_password_expires = None
        user.failed_login_attempts = 0
        user.locked_until = None
        db.session.commit()

        flash(_("Your password has been successfully reset. You can now sign in."), "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash(_("You have been signed out."), "info")
    return redirect(url_for("main.index"))
