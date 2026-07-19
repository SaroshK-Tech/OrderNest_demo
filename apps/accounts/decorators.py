# apps/accounts/decorators.py
from django.core.exceptions import PermissionDenied

def allowed_roles(roles):
    """Decorator to allow only certain roles to access a view"""
    def decorator(view_func):
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                raise PermissionDenied("You must be logged in")
            if request.user.role not in roles:
                raise PermissionDenied("You do not have permission to access this page")
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
