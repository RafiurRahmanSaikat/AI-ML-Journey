from ..models import AcademicSession


def get_active_session(request):
    """Selected session (stored in the browser session) or the current academic session by default."""
    sid = request.session.get("session_id")
    sess = AcademicSession.objects.filter(pk=sid).first() if sid else None
    return sess or AcademicSession.current()
