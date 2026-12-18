from django.conf import settings


def google_login(request):
    """Show "Continue with Google" only once Google credentials are set in .env."""
    return {"google_login_enabled": bool(settings.GOOGLE_CLIENT_ID)}
