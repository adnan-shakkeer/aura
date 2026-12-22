import logging
import sys
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase

from config.diagnostics import (
    GOOGLE_OAUTH_CALLBACK_PATH,
    REDACTED,
    REDACTED_EMAIL,
    GoogleOAuthCallbackErrorFilter,
    RedactingFormatter,
    redact_sensitive_text,
)


def raise_callback_failure():
    raise RuntimeError(
        "OAuth failure token=ya29.fakeAccessToken123456 "
        "code=4/0AfakeAuthorizationCode123456 customer@example.com"
    )


class RedactionTests(SimpleTestCase):
    def test_redacts_oauth_query_string_and_form_values(self):
        text = (
            f"{GOOGLE_OAUTH_CALLBACK_PATH}?code=4/0AfakeAuthCode12345"
            "&state=fake-state-value"
            "&access_token=ya29.fakeAccessToken12345"
            "&refresh_token=1//fakeRefreshToken12345"
            "&id_token=fake-id-token-value"
            "&client_secret=GOCSPX-fakeClientSecret12345"
            "&password=fake-password-value"
            "&code_verifier=fake-code-verifier"
            "&sessionid=fake-session-id"
            "&csrftoken=fake-csrf-token"
            "&csrfmiddlewaretoken=fake-csrf-middleware"
            "&g_csrf_token=fake-g-csrf"
        )

        redacted = redact_sensitive_text(text)

        for value in (
            "4/0AfakeAuthCode12345",
            "fake-state-value",
            "ya29.fakeAccessToken12345",
            "1//fakeRefreshToken12345",
            "fake-id-token-value",
            "GOCSPX-fakeClientSecret12345",
            "fake-password-value",
            "fake-code-verifier",
            "fake-session-id",
            "fake-csrf-token",
            "fake-csrf-middleware",
            "fake-g-csrf",
        ):
            self.assertNotIn(value, redacted)
        self.assertIn(GOOGLE_OAUTH_CALLBACK_PATH, redacted)
        self.assertIn("code=[REDACTED]", redacted)

    def test_redacts_python_dictionary_representations(self):
        values = {
            "code": "4/0AfakeAuthCode12345",
            "state": "fake-state-value",
            "access_token": "ya29.fakeAccessToken12345",
            "refresh_token": "1//fakeRefreshToken12345",
            "id_token": "fake-id-token-value",
            "client_secret": "GOCSPX-fakeClientSecret12345",
            "password": "fake-password-value",
            "pkce_code_verifier": "fake-pkce-code-verifier",
            "code_verifier": "fake-code-verifier",
            "session_key": "fake-session-key",
            "csrftoken": "fake-csrf-token",
            "csrfmiddlewaretoken": "fake-csrf-middleware",
            "g_csrf_token": "fake-g-csrf",
        }

        redacted = redact_sensitive_text(repr(values))

        for value in values.values():
            self.assertNotIn(value, redacted)
        self.assertIn("'access_token': '[REDACTED]'", redacted)

    def test_redacts_bearer_tokens_and_configured_secret_values(self):
        configured_values = (
            "test-secret-key-value-123",
            "test-google-client-secret-123",
            "test-email-password-123",
            "test-razorpay-secret-123",
            "test-database-password-123",
        )
        fake_settings = SimpleNamespace(
            SECRET_KEY=configured_values[0],
            GOOGLE_CLIENT_SECRET=configured_values[1],
            EMAIL_HOST_PASSWORD=configured_values[2],
            RAZORPAY_KEY_SECRET=configured_values[3],
            DATABASES={
                "default": {
                    "PASSWORD": configured_values[4],
                }
            },
        )
        text = (
            "Bearer ya29.fakeBearerToken123456 "
            + " ".join(configured_values)
        )

        with patch("config.diagnostics.settings", fake_settings):
            redacted = redact_sensitive_text(text)

        self.assertNotIn("ya29.fakeBearerToken123456", redacted)
        self.assertIn("Bearer [REDACTED]", redacted)
        for value in configured_values:
            self.assertNotIn(value, redacted)

    def test_redacts_email_addresses(self):
        text = "Login failed for customer@example.com and admin+tag@example.co.uk"

        redacted = redact_sensitive_text(text)

        self.assertNotIn("customer@example.com", redacted)
        self.assertNotIn("admin+tag@example.co.uk", redacted)
        self.assertEqual(redacted.count(REDACTED_EMAIL), 2)


class RedactingFormatterTests(SimpleTestCase):
    def test_preserves_traceback_and_redacts_sensitive_values(self):
        try:
            raise_callback_failure()
        except RuntimeError:
            exc_info = sys.exc_info()

        record = logging.LogRecord(
            "django.request",
            logging.ERROR,
            __file__,
            1,
            "Internal Server Error: %s",
            (GOOGLE_OAUTH_CALLBACK_PATH,),
            exc_info,
        )

        formatted = RedactingFormatter(
            "%(levelname)s %(name)s %(message)s"
        ).format(record)

        self.assertIn("Traceback (most recent call last):", formatted)
        self.assertIn("raise_callback_failure", formatted)
        self.assertIn("RuntimeError", formatted)
        self.assertIn(
            f"Internal Server Error: {GOOGLE_OAUTH_CALLBACK_PATH}",
            formatted,
        )
        self.assertNotIn("ya29.fakeAccessToken123456", formatted)
        self.assertNotIn("4/0AfakeAuthorizationCode123456", formatted)
        self.assertNotIn("customer@example.com", formatted)
        self.assertIn(REDACTED, formatted)
        self.assertIn(REDACTED_EMAIL, formatted)


class GoogleOAuthCallbackErrorFilterTests(SimpleTestCase):
    def setUp(self):
        self.filter = GoogleOAuthCallbackErrorFilter()

    def _record(self, path=None):
        record = logging.LogRecord(
            "django.request",
            logging.ERROR,
            __file__,
            1,
            "Internal Server Error",
            None,
            None,
        )
        if path is not None:
            record.request = SimpleNamespace(path=path)
        return record

    def test_accepts_exact_callback_path(self):
        self.assertTrue(
            self.filter.filter(self._record(GOOGLE_OAUTH_CALLBACK_PATH))
        )

    def test_rejects_other_paths(self):
        self.assertFalse(
            self.filter.filter(self._record("/accounts/google/login/"))
        )
        self.assertFalse(
            self.filter.filter(self._record("/shop/"))
        )

    def test_rejects_records_without_a_request(self):
        self.assertFalse(self.filter.filter(self._record()))


class LoggingConfigurationTests(SimpleTestCase):
    def test_diagnostic_handler_is_wired_to_django_request(self):
        config = settings.LOGGING

        self.assertFalse(config["disable_existing_loggers"])

        handler = config["handlers"]["oauth_callback_diagnostic"]
        self.assertEqual(handler["class"], "logging.StreamHandler")
        self.assertEqual(handler["level"], "ERROR")
        self.assertEqual(handler["stream"], "ext://sys.stderr")
        self.assertEqual(
            handler["filters"],
            ["google_oauth_callback_only"],
        )
        self.assertEqual(
            handler["formatter"],
            "oauth_callback_diagnostic",
        )

        logger = config["loggers"]["django.request"]
        self.assertEqual(
            logger["handlers"],
            ["oauth_callback_diagnostic"],
        )
        self.assertEqual(logger["level"], "ERROR")
        self.assertTrue(logger["propagate"])
