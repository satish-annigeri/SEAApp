from django.conf import settings
from django.contrib.auth import views as auth_views


class AdminLogoutView(auth_views.LogoutView):
    """Log out of the Wagtail admin and go to the public home page.

    Wagtail's own logout view sends people back to the admin login form.
    Like Wagtail, this deletes the session cookie so that public pages
    stay cacheable for visitors who are not logged in.
    """

    next_page = "/"

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        response.delete_cookie(
            settings.SESSION_COOKIE_NAME,
            domain=settings.SESSION_COOKIE_DOMAIN,
            path=settings.SESSION_COOKIE_PATH,
        )
        self.request.session.modified = False
        return response
