from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def manager_required(view):
    """Admin / headmaster only."""
    @wraps(view)
    @login_required
    def wrapper(request, *a, **kw):
        if not request.user.is_manager:
            messages.error(request, "You need admin or headmaster access for that page.")
            return redirect("dashboard")
        return view(request, *a, **kw)
    return wrapper


def marks_required(view):
    """Admin, headmaster or teacher."""
    @wraps(view)
    @login_required
    def wrapper(request, *a, **kw):
        if not request.user.can_enter_marks:
            messages.error(request, "Only teachers and admins can enter marks.")
            return redirect("dashboard")
        return view(request, *a, **kw)
    return wrapper
