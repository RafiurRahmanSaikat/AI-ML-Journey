from .models import AcademicSession, SchoolConfig
from .services.sessions import get_active_session
from django.conf import settings


def school_context(request):
    if not request.user.is_authenticated:
        return {"school": SchoolConfig.get()}
    return {
        "school": SchoolConfig.get(),
        "active_session": get_active_session(request),
        "all_sessions": AcademicSession.objects.all(),
        "current_session": AcademicSession.current(),
        "RRS_DEV_MODE": settings.RRS_DEV_MODE,
    }
