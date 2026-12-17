"""Wagtail admin screens for reviewing membership applications."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import TemplateView
from wagtail.admin.views.generic.base import WagtailAdminTemplateMixin

from . import workflow
from .forms import DecisionForm, InfoRequestForm, VoteForm
from .models import Application, MembershipSettings


def can_see_applications(user):
    return any(
        user.has_perm(f"membership.{p}")
        for p in ("review_application", "decide_application", "view_member")
    )


class ApplicationListView(WagtailAdminTemplateMixin, TemplateView):
    template_name = "membership/admin/application_list.html"
    page_title = "Membership applications"
    header_icon = "form"

    FILTERS = {
        "open": ("Open", Application.OPEN_STATUSES),
        "votes": (
            "Waiting for committee votes",
            [Application.Status.SUBMITTED, Application.Status.UNDER_REVIEW],
        ),
        "decision": (
            "Waiting for the President",
            [Application.Status.AWAITING_DECISION],
        ),
        "applicant": ("Waiting for the applicant", [Application.Status.INFO_REQUESTED]),
        "closed": (
            "Approved or rejected",
            [Application.Status.APPROVED, Application.Status.REJECTED],
        ),
    }

    def dispatch(self, request, *args, **kwargs):
        if not can_see_applications(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_breadcrumbs_items(self):
        return []

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        key = self.request.GET.get("show", "open")
        if key not in self.FILTERS:
            key = "open"
        statuses = self.FILTERS[key][1]
        applications = (
            Application.objects.filter(status__in=statuses)
            .select_related("category")
            .prefetch_related("votes")
        )
        my_votes = set()
        if self.request.user.has_perm("membership.review_application"):
            my_votes = set(
                Application.objects.filter(votes__voter=self.request.user).values_list(
                    "pk", flat=True
                )
            )
        context.update(
            applications=applications,
            filters=[(k, label) for k, (label, _) in self.FILTERS.items()],
            current=key,
            my_votes=my_votes,
            committee_size=MembershipSettings.load().committee_size,
        )
        return context


class ApplicationDetailView(WagtailAdminTemplateMixin, TemplateView):
    template_name = "membership/admin/application_detail.html"
    header_icon = "form"

    def dispatch(self, request, pk, *args, **kwargs):
        if not can_see_applications(request.user):
            raise PermissionDenied
        self.application = get_object_or_404(
            Application.objects.select_related("category"), pk=pk
        )
        return super().dispatch(request, *args, **kwargs)

    def get_page_title(self):
        return self.application.applicant_name

    def get_page_subtitle(self):
        return self.application.get_status_display()

    def get_breadcrumbs_items(self):
        return []

    def post(self, request, *args, **kwargs):
        app = self.application
        action = request.POST.get("action")
        user = request.user
        try:
            if action == "vote":
                form = VoteForm(request.POST)
                if form.is_valid():
                    workflow.record_vote(
                        app,
                        user,
                        form.cleaned_data["decision"],
                        form.cleaned_data["note"],
                    )
                    messages.success(request, "Your vote has been recorded.")
            elif action == "request_info":
                form = InfoRequestForm(request.POST)
                if form.is_valid():
                    workflow.request_info(app, user, form.cleaned_data["request"])
                    messages.success(
                        request, "The applicant has been asked for more information."
                    )
            elif action == "confirm_payment":
                workflow.confirm_payment(app, user)
                messages.success(request, "Payment marked as confirmed.")
            elif action == "decide":
                form = DecisionForm(request.POST)
                if form.is_valid():
                    if form.cleaned_data["decision"] == "approve":
                        member = workflow.approve(
                            app, user, form.cleaned_data["reason"]
                        )
                        messages.success(
                            request,
                            f"Approved. Membership number {member.membership_number}.",
                        )
                    else:
                        workflow.reject(app, user, form.cleaned_data["reason"])
                        messages.success(
                            request, "Rejected. The applicant has been told."
                        )
                else:
                    for errors in form.errors.values():
                        for error in errors:
                            messages.error(request, error)
        except ValueError as exc:
            messages.error(request, str(exc))
        return redirect(reverse("membership_admin:application", args=[app.pk]))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        app = self.application
        user = self.request.user
        settings = MembershipSettings.load()
        my_vote = app.votes.filter(voter=user).first()
        context.update(
            app=app,
            settings=settings,
            nominees=app.nominees.all(),
            documents=app.documents.all(),
            votes=app.votes.select_related("voter"),
            log=app.log_entries.select_related("actor"),
            my_vote=my_vote,
            can_vote=user.has_perm("membership.review_application")
            and app.status
            in (Application.Status.SUBMITTED, Application.Status.UNDER_REVIEW),
            can_request_info=user.has_perm("membership.review_application")
            and app.is_open,
            can_decide=user.has_perm("membership.decide_application")
            and app.status == Application.Status.AWAITING_DECISION,
            can_approve=app.can_be_approved(settings),
            can_confirm_payment=(
                user.has_perm("membership.add_payment")
                or user.has_perm("membership.review_application")
            )
            and not app.payment_confirmed
            and app.is_open,
            vote_form=VoteForm(
                initial={"decision": my_vote.decision, "note": my_vote.note}
                if my_vote
                else None
            ),
            info_form=InfoRequestForm(),
            decision_form=DecisionForm(),
        )
        return context
