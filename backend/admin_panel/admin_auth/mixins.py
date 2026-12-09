from django.utils.decorators import method_decorator

from .decorators import admin_required


class AdminRequiredMixin:
    """Apply the existing admin_required gate to every HTTP method."""

    @method_decorator(admin_required)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
