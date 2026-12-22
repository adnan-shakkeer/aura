"""Temporary diagnostic logging helpers for the Google OAuth callback."""

import logging
import re

from django.conf import settings


GOOGLE_OAUTH_CALLBACK_PATH = "/accounts/google/login/callback/"

REDACTED = "[REDACTED]"
REDACTED_EMAIL = "[REDACTED_EMAIL]"

_SENSITIVE_KEY_VALUE_RE = re.compile(
    r"""
    (?P<prefix>
        (?<![A-Za-z0-9_])
        ['"]?
        (?:
            code
            | state
            | access_token
            | refresh_token
            | id_token
            | client_secret
            | secret
            | password
            | token
            | authorization
            | pkce_code_verifier
            | code_verifier
            | sessionid
            | session_key
            | csrftoken
            | csrfmiddlewaretoken
            | g_csrf_token
        )
        ['"]?\s*[:=]\s*['"]?
    )
    (?P<value>[^'"&\s,}\]()\[\{]+)
    """,
    re.IGNORECASE | re.VERBOSE,
)
_BEARER_TOKEN_RE = re.compile(
    r"(?i)\b(Bearer)\s+[A-Za-z0-9._~+/=-]+"
)
_GOOGLE_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    r"ya29\.[A-Za-z0-9._-]{8,}"
    r"|1//[A-Za-z0-9._-]{8,}"
    r"|4/[A-Za-z0-9._-]{8,}"
    r")"
)
_GOOGLE_CLIENT_SECRET_RE = re.compile(r"(?i)GOCSPX-[A-Za-z0-9_-]{8,}")
_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)


def _configured_secret_values():
    database_password = (
        getattr(settings, "DATABASES", {})
        .get("default", {})
        .get("PASSWORD")
    )
    values = {
        getattr(settings, "SECRET_KEY", None),
        getattr(settings, "GOOGLE_CLIENT_SECRET", None),
        getattr(settings, "EMAIL_HOST_PASSWORD", None),
        getattr(settings, "RAZORPAY_KEY_SECRET", None),
        database_password,
    }
    return sorted(
        (
            value
            for value in values
            if isinstance(value, str) and value
        ),
        key=len,
        reverse=True,
    )


def redact_sensitive_text(text):
    """Return text with credentials, OAuth values, and emails redacted."""
    if not text:
        return text

    text = str(text)

    for secret in _configured_secret_values():
        text = text.replace(secret, REDACTED)

    text = _BEARER_TOKEN_RE.sub(r"\1 [REDACTED]", text)
    text = _SENSITIVE_KEY_VALUE_RE.sub(
        lambda match: f"{match.group('prefix')}{REDACTED}",
        text,
    )
    text = _GOOGLE_TOKEN_RE.sub(REDACTED, text)
    text = _GOOGLE_CLIENT_SECRET_RE.sub(REDACTED, text)
    text = _EMAIL_RE.sub(REDACTED_EMAIL, text)

    return text


class GoogleOAuthCallbackErrorFilter(logging.Filter):
    """Allow only errors from the exact Google OAuth callback path."""

    def filter(self, record):
        request = getattr(record, "request", None)
        if request is None:
            return False
        return getattr(request, "path", None) == GOOGLE_OAUTH_CALLBACK_PATH


class RedactingFormatter(logging.Formatter):
    """Format log records after removing sensitive values."""

    def formatException(self, ei):
        return redact_sensitive_text(super().formatException(ei))

    def format(self, record):
        return redact_sensitive_text(super().format(record))
