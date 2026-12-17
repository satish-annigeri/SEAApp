"""Sending emails and on-site notifications.

Each message has a key. Its wording comes from the EmailTemplate with that
key, which admins can edit under Membership > Email templates. DEFAULTS
holds the starting wording, used to create those templates and as a
fallback if one is missing.
"""

import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.mail import send_mail
from django.db.models import Q
from django.template import Context, Template

from .models import EmailTemplate, Notification

logger = logging.getLogger(__name__)

DEFAULTS = {
    "confirm_email": {
        "description": "Applicant: confirm your email address",
        "variables": "name, link",
        "subject": "Confirm your SEA-India membership application",
        "body": "Dear {{ name }},\n\nThank you for applying for membership of SEA-India. "
        "Please confirm your email address to submit your application:\n\n{{ link }}\n\n"
        "If you did not apply, you can ignore this email.\n\nSEA-India",
    },
    "application_submitted": {
        "description": "Applicant: application received",
        "variables": "name, category, link",
        "subject": "We have received your SEA-India membership application",
        "body": "Dear {{ name }},\n\nYour application for {{ category }} membership has been "
        "submitted. The membership committee will review it, and we will email you when "
        "there is news. You can check its progress at any time:\n\n{{ link }}\n\nSEA-India",
    },
    "committee_new_application": {
        "description": "Committee: a new application is waiting",
        "variables": "applicant, category, link",
        "subject": "New membership application: {{ applicant }}",
        "body": "A new {{ category }} membership application from {{ applicant }} is waiting "
        "for review:\n\n{{ link }}",
    },
    "info_requested": {
        "description": "Applicant: the committee needs more information",
        "variables": "name, request, link",
        "subject": "More information needed for your SEA-India application",
        "body": "Dear {{ name }},\n\nThe membership committee needs the following before it "
        "can continue with your application:\n\n{{ request }}\n\nPlease reply and upload any "
        "documents here:\n\n{{ link }}\n\nSEA-India",
    },
    "committee_info_received": {
        "description": "Committee: the applicant has replied",
        "variables": "applicant, link",
        "subject": "{{ applicant }} has sent more information",
        "body": "{{ applicant }} has replied to the committee's request. The application is "
        "back under review:\n\n{{ link }}",
    },
    "president_decision_needed": {
        "description": "President: all committee votes are in",
        "variables": "applicant, recommend, reject, link",
        "subject": "Decision needed: {{ applicant }}",
        "body": "All committee members have voted on the application from {{ applicant }}: "
        "{{ recommend }} recommend approval and {{ reject }} recommend rejection.\n\n"
        "Please give your decision:\n\n{{ link }}",
    },
    "application_approved": {
        "description": "Applicant: approved, set your password",
        "variables": "name, number, category, link",
        "subject": "Welcome to SEA-India, membership number {{ number }}",
        "body": "Dear {{ name }},\n\nYour application has been approved. You are now a "
        "{{ category }} member of SEA-India, with membership number {{ number }}.\n\n"
        "Set a password to log in to your member account:\n\n{{ link }}\n\nSEA-India",
    },
    "application_rejected": {
        "description": "Applicant: application not approved",
        "variables": "name, reason",
        "subject": "Your SEA-India membership application",
        "body": "Dear {{ name }},\n\nWe regret that your membership application has not been "
        "approved, for the following reason:\n\n{{ reason }}\n\nSEA-India",
    },
    "membership_due": {
        "description": "Member: membership ends soon",
        "variables": "name, expiry, link",
        "subject": "Your SEA-India membership ends on {{ expiry }}",
        "body": "Dear {{ name }},\n\nYour membership ends on {{ expiry }}. If you have "
        "completed your programme and qualify for Life membership, you can apply for it "
        "here:\n\n{{ link }}\n\nSEA-India",
    },
    "membership_lapsed": {
        "description": "Member: membership has lapsed",
        "variables": "name, grace_end, link",
        "subject": "Your SEA-India membership has lapsed",
        "body": "Dear {{ name }},\n\nYour membership has lapsed. You can renew it until "
        "{{ grace_end }}; after that you will need to apply again.\n\n{{ link }}\n\nSEA-India",
    },
    "status_changed": {
        "description": "Member: status changed by an admin",
        "variables": "name, status, reason",
        "subject": "Your SEA-India membership status: {{ status }}",
        "body": "Dear {{ name }},\n\nYour membership status is now: {{ status }}.\n"
        "{% if reason %}\nReason: {{ reason }}\n{% endif %}\nSEA-India",
    },
    "payment_recorded": {
        "description": "Member: payment recorded",
        "variables": "name, amount, date, covers",
        "subject": "Payment received: ₹{{ amount }}",
        "body": "Dear {{ name }},\n\nWe have recorded your payment of ₹{{ amount }} made on "
        "{{ date }}{% if covers %} for {{ covers }}{% endif %}. Thank you.\n\nSEA-India",
    },
    "weekly_summary": {
        "description": "Admins: weekly summary",
        "variables": "awaiting_votes, awaiting_decision, info_requested, lapsed, link",
        "subject": "SEA-India membership: weekly summary",
        "body": "Applications waiting for committee votes: {{ awaiting_votes }}\n"
        "Applications waiting for the President: {{ awaiting_decision }}\n"
        "Applications waiting for the applicant: {{ info_requested }}\n"
        "Members who lapsed in the last 7 days: {{ lapsed }}\n\n{{ link }}",
    },
}


def render(key, context):
    template = EmailTemplate.objects.filter(key=key).first()
    if template is None:
        template = EmailTemplate(**DEFAULTS[key])
    ctx = Context(context, autoescape=False)
    subject = Template(template.subject).render(ctx).strip().replace("\n", " ")
    body = Template(template.body).render(ctx)
    return subject, body


def send(key, context, to_email=None, user=None, url=""):
    """Email `to_email` (or the user's address) and, when a user is given,
    add an on-site notification for them."""
    subject, body = render(key, context)
    address = to_email or (user.email if user else None)
    if address:
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [address])
        except Exception:  # an email failure must not undo the action
            logger.exception("Could not send %s email to %s", key, address)
    if user is not None:
        Notification.objects.create(user=user, title=subject, message=body, url=url)


def users_with_perm(codename):
    """Active users who hold a membership permission, directly or through a group."""
    perm = Permission.objects.get(
        codename=codename, content_type__app_label="membership"
    )
    return (
        get_user_model()
        .objects.filter(is_active=True)
        .filter(Q(groups__permissions=perm) | Q(user_permissions=perm))
        .distinct()
    )


def send_to_perm(codename, key, context, url=""):
    for user in users_with_perm(codename):
        send(key, context, user=user, url=url)


def absolute(path):
    return settings.WAGTAILADMIN_BASE_URL.rstrip("/") + path
