from datetime import datetime, timezone

def job_status_label(status):
    # Lazy import to avoid hard dependency during some CLI contexts
    try:
        from flask_babel import gettext as _
    except Exception:
        def _(s, **k):
            return s % k if k else s
    labels = {
        'pending': _('Queued'),
        'running': _('Processing'),
        'cancelling': _('Cancelling'),
        'success': _('Completed'),
        'failure': _('Failed'),
        'cancelled': _('Cancelled'),
    }
    return labels.get(status, status.replace('_', ' ').title() if status else '')


def utcnow():
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)

def ensure_utc(dt):
    """Ensure a datetime object from DB is timezone-aware in UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt
