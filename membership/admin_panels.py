from django.urls import reverse
from wagtail.admin.ui.components import Component

from .models import Application


class PendingApplicationsPanel(Component):
    """Shows on the admin dashboard what is waiting for this admin."""

    name = "pending_applications"
    order = 50
    template_name = "membership/admin/pending_panel.html"

    def __init__(self, request):
        self.request = request

    def get_context_data(self, parent_context=None):
        user = self.request.user
        S = Application.Status
        rows = []
        if user.has_perm("membership.review_application"):
            waiting = (
                Application.objects.filter(status__in=[S.SUBMITTED, S.UNDER_REVIEW])
                .exclude(votes__voter=user)
                .count()
            )
            rows.append(("Applications waiting for your vote", waiting, "votes"))
        if user.has_perm("membership.decide_application"):
            rows.append(
                (
                    "Applications waiting for your decision",
                    Application.objects.filter(status=S.AWAITING_DECISION).count(),
                    "decision",
                )
            )
        unread = user.notifications.filter(read_at__isnull=True)[:5]
        return {
            "rows": rows,
            "list_url": reverse("membership_admin:applications"),
            "notifications": unread,
        }
