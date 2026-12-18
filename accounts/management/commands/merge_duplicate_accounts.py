"""Merge accounts that share an email address into one account per person.

Before single sign-on, an admin made with createsuperuser could also get a
second account when their membership was approved. This finds every email
used by more than one account and, with --apply, folds the extra accounts
into one: groups, permissions, the membership record, notifications, votes,
page revisions and everything else that points at a user move to the account
that is kept; the extra accounts are then deleted.

Without --apply it only reports what it would do.
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.db.models.functions import Lower


class MergeError(Exception):
    pass


def _admin_rank(user):
    return (
        user.is_superuser,
        user.has_perm("wagtailadmin.access_admin"),
        user.has_usable_password(),
        user.last_login is not None,
        user.last_login.timestamp() if user.last_login else 0,
        -user.pk,
    )


def choose_keeper(users):
    """Keep the account with admin access (its password is the one the person
    already uses for the admin), then the one used most recently, then the oldest."""
    return max(users, key=_admin_rank)


def _merge_email_addresses(keeper, duplicate):
    """Sign in with Google (allauth) keeps a list of each account's emails, one
    row per account and address: fold the duplicate's into the keeper's."""
    from allauth.account.models import EmailAddress

    keeper_has_primary = EmailAddress.objects.filter(user=keeper, primary=True).exists()
    for address in EmailAddress.objects.filter(user=duplicate):
        mine = EmailAddress.objects.filter(
            user=keeper, email__iexact=address.email
        ).first()
        if mine is not None:
            verified = address.verified
            address.delete()
            if verified and not mine.verified:
                mine.verified = True
                mine.save(update_fields=["verified"])
        else:
            address.user = keeper
            address.primary = address.primary and not keeper_has_primary
            keeper_has_primary |= address.primary
            address.save(update_fields=["user", "primary"])


def merge_into(keeper, duplicate):
    """Move everything from duplicate to keeper, then delete duplicate."""
    User = type(keeper)
    keeper.is_superuser |= duplicate.is_superuser
    keeper.is_staff |= duplicate.is_staff
    keeper.first_name = keeper.first_name or duplicate.first_name
    keeper.last_name = keeper.last_name or duplicate.last_name
    keeper.save()
    keeper.groups.add(*duplicate.groups.all())
    keeper.user_permissions.add(*duplicate.user_permissions.all())
    _merge_email_addresses(keeper, duplicate)

    # include_hidden: also relations with related_name="+", such as Vote.voter.
    relations = [
        f
        for f in User._meta.get_fields(include_hidden=True)
        if f.auto_created and not f.concrete
    ]
    for rel in relations:
        if rel.many_to_many or rel.related_model._meta.auto_created:
            continue  # groups and permissions (and their link tables) done above
        model = rel.related_model
        field = rel.field.name
        manager = model._base_manager
        theirs = manager.filter(**{field: duplicate})
        if rel.one_to_one:
            if not theirs.exists():
                continue
            if manager.filter(**{field: keeper}).exists():
                if model._meta.label == "membership.Member":
                    raise MergeError(
                        "both accounts have a membership record; merge those by hand first"
                    )
                continue  # e.g. Wagtail user profile: keep the keeper's
        try:
            with transaction.atomic():
                theirs.update(**{field: keeper})
        except IntegrityError as exc:
            raise MergeError(
                f"could not move {model._meta.verbose_name_plural}: {exc}"
            ) from exc
    duplicate.delete()


class Command(BaseCommand):
    help = "Merge accounts that share an email address (dry run unless --apply)."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Make the changes.")

    def handle(self, *args, apply=False, **options):
        User = get_user_model()
        emails = (
            User.objects.exclude(email="")
            .annotate(e=Lower("email"))
            .values("e")
            .annotate(n=Count("pk"))
            .filter(n__gt=1)
            .values_list("e", flat=True)
        )
        emails = sorted(emails)
        if not emails:
            self.stdout.write("No accounts share an email. Nothing to do.")
            return
        failed = 0
        for email in emails:
            users = list(User.objects.filter(email__iexact=email))
            keeper = choose_keeper(users)
            others = [u for u in users if u.pk != keeper.pk]
            names = ", ".join(u.get_username() for u in others)
            self.stdout.write(
                f"{email}: keep '{keeper.get_username()}', merge {names} into it"
            )
            if not apply:
                continue
            try:
                with transaction.atomic():
                    for other in others:
                        merge_into(keeper, other)
            except MergeError as exc:
                failed += 1
                self.stderr.write(f"  skipped: {exc}")
            else:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  merged. Log in as '{keeper.get_username()}' or {email} "
                        "with that account's password."
                    )
                )
        if not apply:
            self.stdout.write("Dry run: nothing changed. Run again with --apply.")
        elif failed:
            self.stderr.write(f"{failed} email(s) could not be merged; see above.")
