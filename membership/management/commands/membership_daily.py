"""Daily membership upkeep. Run once a day by seaapp-daily.timer.

- Reminds members whose membership ends within the reminder period
  (Student memberships end with the programme) and marks them Due.
- Marks members Lapsed the day after their membership ends.
- Marks lapsed members Removed once the grace period is over.
- Deletes applications whose email was never confirmed after 30 days,
  with their documents (including any Aadhaar card).
- On Mondays, emails admins a summary of what is waiting.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.urls import reverse
from django.utils import timezone

from membership import notify
from membership.models import Application, Member, MembershipSettings

M = Member.Status
S = Application.Status
UNCONFIRMED_DAYS = 30


class Command(BaseCommand):
    help = "Update membership statuses and send reminders."

    def add_arguments(self, parser):
        parser.add_argument(
            "--summary", action="store_true", help="Send the weekly summary today."
        )

    def handle(self, *args, summary=False, **options):
        settings = MembershipSettings.load()
        today = timezone.localdate()
        apply_link = notify.absolute(reverse("membership:choose_category"))
        account_link = notify.absolute(reverse("membership:dashboard"))
        due = lapsed = removed = 0

        for member in Member.objects.filter(
            status=M.ACTIVE,
            expiry_date__isnull=False,
            expiry_date__gte=today,
            expiry_date__lte=today + timedelta(days=settings.reminder_days),
        ):
            member.status = M.DUE
            member.save(update_fields=["status"])
            notify.send(
                "membership_due",
                {
                    "name": member.name,
                    "expiry": member.expiry_date.strftime("%-d %B %Y"),
                    "link": apply_link,
                },
                to_email=member.email,
                user=member.user,
                url=reverse("membership:dashboard"),
            )
            due += 1

        for member in Member.objects.filter(
            status__in=[M.ACTIVE, M.DUE],
            expiry_date__isnull=False,
            expiry_date__lt=today,
        ):
            member.status = M.LAPSED
            member.status_reason = f"Membership ended on {member.expiry_date:%d %b %Y}"
            member.save(update_fields=["status", "status_reason"])
            grace_end = member.expiry_date + timedelta(days=settings.grace_period_days)
            notify.send(
                "membership_lapsed",
                {
                    "name": member.name,
                    "grace_end": grace_end.strftime("%-d %B %Y"),
                    "link": account_link,
                },
                to_email=member.email,
                user=member.user,
                url=reverse("membership:dashboard"),
            )
            lapsed += 1

        cutoff = today - timedelta(days=settings.grace_period_days)
        for member in Member.objects.filter(status=M.LAPSED, expiry_date__lt=cutoff):
            member.status = M.REMOVED
            member.status_reason = "Grace period ended without renewal"
            member.save(update_fields=["status", "status_reason"])
            removed += 1

        stale = Application.objects.filter(
            status=S.UNCONFIRMED,
            created_at__lt=timezone.now() - timedelta(days=UNCONFIRMED_DAYS),
        )
        deleted = 0
        for application in stale:
            application.delete_with_files()
            deleted += 1

        if summary or today.weekday() == 0:
            self.send_summary(today)

        self.stdout.write(
            f"{due} due, {lapsed} lapsed, {removed} removed, "
            f"{deleted} unconfirmed applications deleted."
        )

    def send_summary(self, today):
        context = {
            "awaiting_votes": Application.objects.filter(
                status__in=[S.SUBMITTED, S.UNDER_REVIEW]
            ).count(),
            "awaiting_decision": Application.objects.filter(
                status=S.AWAITING_DECISION
            ).count(),
            "info_requested": Application.objects.filter(
                status=S.INFO_REQUESTED
            ).count(),
            "lapsed": Member.objects.filter(
                status=M.LAPSED, expiry_date__gte=today - timedelta(days=7)
            ).count(),
            "link": notify.absolute(reverse("membership_admin:applications")),
        }
        recipients = (
            notify.users_with_perm("review_application")
            | notify.users_with_perm("decide_application")
            | notify.users_with_perm("add_payment")
        ).distinct()
        for user in recipients:
            notify.send("weekly_summary", context, user=user)
