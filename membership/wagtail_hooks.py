from django.urls import include, path, reverse_lazy
from wagtail import hooks
from wagtail.admin.menu import MenuItem
from wagtail.admin.ui.tables import Column
from wagtail.admin.viewsets.base import ViewSetGroup
from wagtail.snippets.views.snippets import SnippetViewSet

from .admin_views import (
    ApplicationDetailView,
    ApplicationListView,
    can_see_applications,
)
from .models import EmailTemplate, Member, MembershipCategory, Payment

app_name = "membership_admin"
admin_urlpatterns = [
    path("", ApplicationListView.as_view(), name="applications"),
    path("<int:pk>/", ApplicationDetailView.as_view(), name="application"),
]


@hooks.register("register_admin_urls")
def register_admin_urls():
    return [path("membership/applications/", include((admin_urlpatterns, app_name)))]


class ApplicationsMenuItem(MenuItem):
    def is_shown(self, request):
        return can_see_applications(request.user)


class MemberViewSet(SnippetViewSet):
    model = Member
    icon = "user"
    menu_label = "Members"
    list_display = [
        "membership_number",
        "name",
        "category",
        "status",
        "start_date",
        "expiry_date",
    ]
    list_filter = ["category", "status"]
    search_fields = ["name", "email"]
    ordering = ["membership_number"]
    copy_view_enabled = False


class PaymentViewSet(SnippetViewSet):
    model = Payment
    icon = "tag"
    menu_label = "Payments"
    list_display = [
        "member",
        "amount",
        "paid_on",
        "mode",
        "reference",
        Column("covers"),
    ]
    list_filter = ["mode"]
    search_fields = ["reference", "member__name"]
    copy_view_enabled = False


class CategoryViewSet(SnippetViewSet):
    model = MembershipCategory
    icon = "list-ul"
    menu_label = "Categories"
    list_display = ["name", "fee", "duration", "is_open"]
    copy_view_enabled = False


class EmailTemplateViewSet(SnippetViewSet):
    model = EmailTemplate
    icon = "mail"
    menu_label = "Email templates"
    list_display = ["description", "subject", "variables"]
    copy_view_enabled = False


class MembershipGroup(ViewSetGroup):
    menu_label = "Membership"
    menu_icon = "group"
    menu_order = 150
    items = (MemberViewSet, PaymentViewSet, CategoryViewSet, EmailTemplateViewSet)

    def get_submenu_items(self):
        items = super().get_submenu_items()
        return [
            ApplicationsMenuItem(
                "Applications",
                reverse_lazy("membership_admin:applications"),
                icon_name="form",
                order=0,
            ),
            *items,
        ]


hooks.register("register_admin_viewset", MembershipGroup)


@hooks.register("register_permissions")
def register_permissions():
    from django.contrib.auth.models import Permission

    return Permission.objects.filter(
        content_type__app_label="membership",
        codename__in=["review_application", "decide_application"],
    )


@hooks.register("construct_homepage_panels")
def add_pending_panel(request, panels):
    from .admin_panels import PendingApplicationsPanel

    if can_see_applications(request.user):
        panels.insert(0, PendingApplicationsPanel(request))
