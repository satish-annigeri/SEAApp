"""The application workflow: every change of an application's status goes
through these functions, so the log and the notifications stay consistent."""

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from . import notify
from .models import Application, Member, MembershipSettings, Payment, Vote

S = Application.Status


def status_link(application):
    return notify.absolute(
        reverse("membership:application_status", args=[application.reference])
    )


def admin_link(application):
    return notify.absolute(
        reverse("membership_admin:application", args=[application.pk])
    )


def send_confirmation(application):
    link = notify.absolute(
        reverse("membership:confirm_email", args=[application.reference])
    )
    notify.send(
        "confirm_email",
        {"name": application.applicant_name, "link": link},
        to_email=application.email,
    )


@transaction.atomic
def confirm_email(application):
    if application.status != S.UNCONFIRMED:
        return False
    application.status = S.SUBMITTED
    application.submitted_at = timezone.now()
    application.save(update_fields=["status", "submitted_at"])
    application.log("Submitted (email confirmed)")
    notify.send(
        "application_submitted",
        {
            "name": application.applicant_name,
            "category": application.category.name,
            "link": status_link(application),
        },
        to_email=application.email,
    )
    notify.send_to_perm(
        "review_application",
        "committee_new_application",
        {
            "applicant": application.applicant_name,
            "category": application.category.name,
            "link": admin_link(application),
        },
        url=admin_link(application),
    )
    return True


def _require(user, codename):
    if not user.has_perm(f"membership.{codename}"):
        raise PermissionDenied


@transaction.atomic
def record_vote(application, user, decision, note=""):
    _require(user, "review_application")
    if application.status not in (S.SUBMITTED, S.UNDER_REVIEW):
        raise ValueError(
            "Votes can only be recorded while the application is under review."
        )
    Vote.objects.update_or_create(
        application=application,
        voter=user,
        defaults={"decision": decision, "note": note},
    )
    application.log(f"Vote: {Vote.Decision(decision).label}", actor=user, note=note)
    if application.status == S.SUBMITTED:
        application.status = S.UNDER_REVIEW
    settings = MembershipSettings.load()
    application.__dict__.pop("vote_summary", None)
    if application.committee_complete(settings.committee_size):
        application.status = S.AWAITING_DECISION
        summary = application.vote_summary
        notify.send_to_perm(
            "decide_application",
            "president_decision_needed",
            {
                "applicant": application.applicant_name,
                "recommend": summary["recommend"],
                "reject": summary["reject"],
                "link": admin_link(application),
            },
            url=admin_link(application),
        )
    application.save(update_fields=["status"])


@transaction.atomic
def request_info(application, user, request_text):
    _require(user, "review_application")
    if not application.is_open:
        raise ValueError("This application is closed.")
    application.status = S.INFO_REQUESTED
    application.info_request = request_text
    application.save(update_fields=["status", "info_request"])
    application.log(
        "Asked the applicant for more information", actor=user, note=request_text
    )
    notify.send(
        "info_requested",
        {
            "name": application.applicant_name,
            "request": request_text,
            "link": status_link(application),
        },
        to_email=application.email,
    )


@transaction.atomic
def applicant_replied(application, message):
    if application.status != S.INFO_REQUESTED:
        raise ValueError("No information was requested.")
    settings = MembershipSettings.load()
    application.status = (
        S.AWAITING_DECISION
        if application.committee_complete(settings.committee_size)
        else S.UNDER_REVIEW
    )
    application.save(update_fields=["status"])
    application.log("Applicant replied", note=message)
    notify.send_to_perm(
        "review_application",
        "committee_info_received",
        {"applicant": application.applicant_name, "link": admin_link(application)},
        url=admin_link(application),
    )


@transaction.atomic
def confirm_payment(application, user):
    if not (
        user.has_perm("membership.add_payment")
        or user.has_perm("membership.review_application")
    ):
        raise PermissionDenied
    application.payment_confirmed = True
    application.save(update_fields=["payment_confirmed"])
    application.log("Payment confirmed against the bank statement", actor=user)


@transaction.atomic
def reject(application, user, reason):
    _require(user, "decide_application")
    if application.status != S.AWAITING_DECISION:
        raise ValueError("The committee has not finished voting.")
    application.status = S.REJECTED
    application.decision_reason = reason
    application.decided_by = user
    application.decided_at = timezone.now()
    application.save()
    application.log("Rejected", actor=user, note=reason)
    application.purge_aadhaar()
    notify.send(
        "application_rejected",
        {"name": application.applicant_name, "reason": reason},
        to_email=application.email,
    )


@transaction.atomic
def approve(application, user, note=""):
    _require(user, "decide_application")
    settings = MembershipSettings.load()
    if application.status != S.AWAITING_DECISION or not application.can_be_approved(
        settings
    ):
        raise ValueError("This application cannot be approved yet.")
    today = timezone.localdate()
    User = get_user_model()
    login = User.objects.filter(email__iexact=application.email).order_by("pk").first()
    if login is None:
        login = User(username=application.email.lower(), email=application.email)
        if not application.category.is_institution:
            first, _, last = application.full_name.partition(" ")
            login.first_name, login.last_name = first[:150], last[:150]
        login.set_unusable_password()
        login.save()

    category = application.category
    is_institution = category.is_institution
    member = Member.objects.create(
        user=login,
        membership_number=Member.next_number(),
        category=category,
        name=application.applicant_name,
        email=application.email,
        mobile=application.mobile,
        address=application.registered_address
        if is_institution
        else application.residential_address,
        city=application.city if is_institution else application.residential_city,
        state=application.state if is_institution else application.residential_state,
        employer=""
        if is_institution
        else application.office_address.split("\n")[0][:200],
        start_date=today,
        expiry_date=application.programme_end_date
        if category.duration == category.Duration.ENROLMENT
        else None,
        application=application,
    )
    Payment.objects.create(
        member=member,
        amount=application.payment_amount,
        paid_on=application.payment_date,
        mode=application.payment_mode,
        reference=application.payment_reference,
        covers=f"{category.name} membership",
        recorded_by=user,
    )
    application.status = S.APPROVED
    application.decision_reason = note
    application.decided_by = user
    application.decided_at = timezone.now()
    application.save()
    application.log(
        f"Approved: membership number {member.membership_number}", actor=user, note=note
    )
    application.purge_aadhaar()
    if application.aadhaar_last4:
        member.aadhaar_last4 = application.aadhaar_last4
        member.save(update_fields=["aadhaar_last4"])

    uid = urlsafe_base64_encode(force_bytes(login.pk))
    token = default_token_generator.make_token(login)
    link = notify.absolute(
        reverse("membership:password_reset_confirm", args=[uid, token])
    )
    notify.send(
        "application_approved",
        {
            "name": application.applicant_name,
            "number": member.membership_number,
            "category": category.name,
            "link": link,
        },
        user=login,
        url=reverse("membership:dashboard"),
    )
    return member


def change_member_status(member, user, status, reason=""):
    member.status = status
    member.status_reason = reason
    member.save(update_fields=["status", "status_reason"])
    notify.send(
        "status_changed",
        {"name": member.name, "status": member.get_status_display(), "reason": reason},
        to_email=member.email,
        user=member.user,
        url=reverse("membership:dashboard"),
    )
