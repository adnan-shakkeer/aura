import logging

from django import template
from django.core.files.storage import default_storage

register = template.Library()
logger = logging.getLogger(__name__)


@register.filter
def storage_url(value):
    if not value:
        return ""
    value = str(value)
    if value.startswith(("http://", "https://", "//")):
        return value
    try:
        return default_storage.url(value)
    except Exception:
        logger.exception("Unable to build storage URL for %r", value)
        raise
