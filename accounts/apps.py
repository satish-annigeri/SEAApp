from django.apps import AppConfig
from wagtail.users.apps import WagtailUsersAppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Accounts and roles"


class UsersConfig(WagtailUsersAppConfig):
    """Wagtail's Users app, with forms that keep one account per email."""

    user_viewset = "accounts.viewsets.UserViewSet"
