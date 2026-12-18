from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.google import google_verified_email

from . import workflow
from .forms import (
    ApplicantReplyForm,
    NomineeFormSet,
    ProfileForm,
    application_form_class,
)
from .models import Application, ApplicationDocument, MembershipCategory, Notification

# Applying ---------------------------------------------------------------------


def choose_category(request):
    categories = MembershipCategory.objects.filter(is_open=True)
    return render(
        request, "membership/apply/choose_category.html", {"categories": categories}
    )


def apply(request, slug):
    category = get_object_or_404(MembershipCategory, slug=slug, is_open=True)
    FormClass = application_form_class(category)
    application = Application(category=category)
    # Logged in (with Google or a password): the application is made in the
    # account's name and email, so that it is linked to this account when it
    # is approved. An institution applies with its own official email instead.
    account_email = ""
    initial = {}
    if request.user.is_authenticated and not category.is_institution:
        account_email = request.user.email
        initial = {"email": account_email, "full_name": request.user.get_full_name()}
    form = FormClass(
        request.POST or None,
        request.FILES or None,
        category=category,
        instance=application,
        initial=initial,
    )
    if account_email and "email" in form.fields:
        form.fields["email"].disabled = True
        form.fields["email"].help_text = (
            "The email of the account you are logged in with. "
            "Log out first to apply with another email."
        )
    nominees = (
        NomineeFormSet(request.POST or None, instance=application, prefix="nominee")
        if category.is_institution
        else None
    )
    if (
        request.method == "POST"
        and form.is_valid()
        and (nominees is None or nominees.is_valid())
    ):
        with transaction.atomic():
            application = form.save(commit=False)
            application.declaration = True
            application.save()
            form.save_documents(application)
            if nominees is not None:
                nominees.instance = application
                nominees.save()
            application.log(
                "Application form filled in; waiting for email confirmation"
            )
        if account_email and google_verified_email(request.user) == application.email:
            # Google has already confirmed this address: no confirmation email.
            workflow.confirm_email(application)
            messages.success(
                request,
                "Thank you. Your application has been sent to the committee.",
            )
            return redirect(
                "membership:application_status", reference=application.reference
            )
        workflow.send_confirmation(application)
        return render(
            request, "membership/apply/check_email.html", {"application": application}
        )
    return render(
        request,
        "membership/apply/form.html",
        {"category": category, "form": form, "nominees": nominees},
    )


def confirm_email(request, reference):
    application = get_object_or_404(Application, reference=reference)
    workflow.confirm_email(application)
    return redirect("membership:application_status", reference=reference)


def application_status(request, reference):
    application = get_object_or_404(Application, reference=reference)
    if application.status == Application.Status.UNCONFIRMED:
        raise Http404
    form = None
    if application.status == Application.Status.INFO_REQUESTED:
        form = ApplicantReplyForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and form.is_valid():
            for f in form.cleaned_data["files"]:
                ApplicationDocument.objects.create(
                    application=application,
                    kind=ApplicationDocument.Kind.OTHER,
                    file=f,
                    original_name=f.name[:255],
                )
            workflow.applicant_replied(application, form.cleaned_data["message"])
            messages.success(
                request, "Thank you. Your reply has been sent to the committee."
            )
            return redirect("membership:application_status", reference=reference)
    return render(
        request,
        "membership/apply/status.html",
        {"application": application, "form": form},
    )


# Member account -----------------------------------------------------------------


def _member_or_404(request):
    member = getattr(request.user, "member", None)
    if member is None:
        raise Http404("No membership is linked to this login.")
    return member


@login_required
def dashboard(request):
    member = getattr(request.user, "member", None)
    notifications = request.user.notifications.all()[:20]
    return render(
        request,
        "membership/account/dashboard.html",
        {
            "member": member,
            "applications": Application.objects.filter(email__iexact=request.user.email)
            .exclude(status=Application.Status.UNCONFIRMED)
            .select_related("category")
            .order_by("-created_at")
            if request.user.email
            else [],
            "payments": member.payments.all() if member else [],
            "notifications": notifications,
            "unread": request.user.notifications.filter(read_at__isnull=True).count(),
        },
    )


@login_required
def profile(request):
    member = _member_or_404(request)
    form = ProfileForm(request.POST or None, instance=member)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your details have been saved.")
        return redirect("membership:dashboard")
    return render(
        request, "membership/account/profile.html", {"form": form, "member": member}
    )


@login_required
@require_POST
def mark_notifications_read(request):
    request.user.notifications.filter(read_at__isnull=True).update(
        read_at=timezone.now()
    )
    return redirect(reverse("membership:dashboard") + "#notifications")


@login_required
def open_notification(request, pk):
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return redirect(notification.url or reverse("membership:dashboard"))


# Private files --------------------------------------------------------------------


@login_required
def document(request, pk):
    """Applicant documents are only shown to admins who handle applications."""
    user = request.user
    if not (
        user.has_perm("membership.review_application")
        or user.has_perm("membership.decide_application")
        or user.has_perm("membership.view_member")
    ):
        raise Http404
    doc = get_object_or_404(ApplicationDocument, pk=pk)
    return FileResponse(doc.file.open("rb"), filename=doc.original_name or None)
