def build_email_subject(prefix: str, title: str) -> str:
    """Formats a consistent email subject line for meeting notifications."""
    return f"{prefix}: {title or 'Meeting'}"
