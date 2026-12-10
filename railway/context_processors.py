from django.conf import settings


def demo_mode(request):
    return {"DEMO_MODE": settings.DEMO_MODE}


def nav_template(request):
    """The navbar that matches who is browsing: visitor, passenger or admin."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'nav_template': 'navigation.html'}
    return {'nav_template': 'navigation3.html' if user.is_staff else 'navigation2.html'}
