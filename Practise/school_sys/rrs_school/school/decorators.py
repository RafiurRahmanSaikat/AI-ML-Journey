from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def admin_required(view):
    """Super admin / headmaster only."""
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_admin_role:
            messages.error(request, "Only the administrator or headmaster can open that page.")
            return redirect("dashboard")
        return view(request, *args, **kwargs)
    return wrapper
