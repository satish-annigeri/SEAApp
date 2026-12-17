from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOrUsernameBackend(ModelBackend):
    """Log in with either the username or the email address.

    Members' usernames are their email addresses, but admins made with
    createsuperuser have a separate username such as "admin".
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username and "@" in username:
            users = get_user_model()._default_manager.filter(
                email__iexact=username.strip()
            )
            if users.count() == 1:
                username = users.get().get_username()
        return super().authenticate(
            request, username=username, password=password, **kwargs
        )
