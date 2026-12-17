from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = "membership"

urlpatterns = [
    path("apply/", views.choose_category, name="choose_category"),
    path("apply/<slug:slug>/", views.apply, name="apply"),
    path(
        "application/<uuid:reference>/confirm/",
        views.confirm_email,
        name="confirm_email",
    ),
    path(
        "application/<uuid:reference>/",
        views.application_status,
        name="application_status",
    ),
    path("account/", views.dashboard, name="dashboard"),
    path("account/profile/", views.profile, name="profile"),
    path(
        "account/notifications/read/",
        views.mark_notifications_read,
        name="notifications_read",
    ),
    path(
        "account/notifications/<int:pk>/", views.open_notification, name="notification"
    ),
    path(
        "account/login/",
        auth_views.LoginView.as_view(template_name="membership/account/login.html"),
        name="login",
    ),
    path(
        "account/logout/", auth_views.LogoutView.as_view(next_page="/"), name="logout"
    ),
    path(
        "account/password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="membership/account/password_reset.html",
            email_template_name="membership/email/password_reset.txt",
            subject_template_name="membership/email/password_reset_subject.txt",
            success_url=reverse_lazy("membership:password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "account/password-reset/sent/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="membership/account/password_reset_done.html"
        ),
        name="password_reset_done",
    ),
    path(
        "account/set-password/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="membership/account/password_set.html",
            success_url=reverse_lazy("membership:login"),
            post_reset_login=False,
        ),
        name="password_reset_confirm",
    ),
    path("membership-files/<int:pk>/", views.document, name="document"),
]
