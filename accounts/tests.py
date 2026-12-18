from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from wagtail.models import GroupPagePermission, Page

from accounts import roles as R
from accounts.forms import UserCreationForm, UserEditForm
from membership.models import Member, MembershipCategory, Notification, Vote

User = get_user_model()
PW = "pw-123456!"


class RoleTestCase(TestCase):
    def make_user(self, username, email=None, groups=(), superuser=False):
        make = User.objects.create_superuser if superuser else User.objects.create_user
        user = make(username, email or f"{username}@example.org", PW)
        for name in groups:
            user.groups.add(Group.objects.get(name=name))
        return user

    def make_member(self, user, number=1):
        return Member.objects.create(
            user=user,
            membership_number=number,
            category=MembershipCategory.objects.get(slug="life"),
            name=user.get_username(),
            email=user.email,
        )

    def log_in(self, login, password=PW, **extra):
        return self.client.post(
            reverse("membership:login"),
            {"username": login, "password": password, **extra},
        )


class RolesForTests(RoleTestCase):
    def test_roles_come_from_membership_groups_and_superuser(self):
        user = self.make_user("asha", groups=["Application committee", "President"])
        self.make_member(user)
        keys = [r.key for r in R.roles_for(user)]
        self.assertEqual(keys, ["member", "committee", "president"])

    def test_superuser_is_not_given_every_role(self):
        user = self.make_user("admin", superuser=True)
        self.assertEqual(R.roles_for(user), [R.SITE_ADMIN])

    def test_page_permissions_make_a_content_editor(self):
        group = Group.objects.create(name="Web team")
        GroupPagePermission.objects.create(
            group=group, page=Page.get_first_root_node(), permission_type="change"
        )
        user = self.make_user("ed")
        user.groups.add(group)
        self.assertEqual(R.roles_for(user), [R.EDITOR])

    def test_anonymous_has_no_roles(self):
        from django.contrib.auth.models import AnonymousUser

        self.assertEqual(R.roles_for(AnonymousUser()), [])


class SingleLoginTests(RoleTestCase):
    def test_member_only_lands_on_membership_page(self):
        self.make_member(self.make_user("m", "m@example.com"))
        response = self.log_in("m@example.com")
        self.assertRedirects(
            response, reverse("accounts:home"), fetch_redirect_response=False
        )
        response = self.client.get(reverse("accounts:home"))
        self.assertRedirects(response, reverse("membership:dashboard"))

    def test_member_who_is_president_chooses_a_role(self):
        user = self.make_user("p", "p@example.com", groups=["President"])
        self.make_member(user)
        self.log_in("p@example.com")
        response = self.client.get(reverse("accounts:home"))
        self.assertRedirects(response, reverse("accounts:choose_role"))
        page = self.client.get(reverse("accounts:choose_role"))
        self.assertContains(page, "Member")
        self.assertContains(page, "President")
        self.assertNotContains(page, "Application committee")

    def test_switching_role_is_remembered(self):
        user = self.make_user("p", "p@example.com", groups=["President"])
        self.make_member(user)
        self.client.force_login(user)
        response = self.client.get(reverse("accounts:switch_role", args=["president"]))
        self.assertRedirects(
            response, reverse("membership_admin:applications") + "?show=decision"
        )
        self.assertEqual(self.client.session[R.SESSION_KEY], "president")
        response = self.client.get(reverse("accounts:home"))
        self.assertRedirects(
            response,
            reverse("membership_admin:applications") + "?show=decision",
            fetch_redirect_response=False,
        )
        response = self.client.get(reverse("accounts:switch_role", args=["member"]))
        self.assertRedirects(response, reverse("membership:dashboard"))

    def test_cannot_switch_to_a_role_you_do_not_have(self):
        user = self.make_user("m")
        self.make_member(user)
        self.client.force_login(user)
        response = self.client.get(reverse("accounts:switch_role", args=["president"]))
        self.assertEqual(response.status_code, 404)

    def test_switch_only_follows_local_next(self):
        user = self.make_user("m")
        self.make_member(user)
        self.client.force_login(user)
        url = reverse("accounts:switch_role", args=["member"])
        response = self.client.get(url + "?next=https://evil.example/")
        self.assertRedirects(response, reverse("membership:dashboard"))
        response = self.client.get(url + "?next=/about/")
        self.assertRedirects(response, "/about/", fetch_redirect_response=False)

    def test_admin_login_uses_the_one_login_page(self):
        response = self.client.get("/admin/")
        self.assertRedirects(
            response,
            reverse("membership:login") + "?next=/admin/",
        )
        response = self.client.get("/admin/login/?next=/admin/pages/")
        self.assertRedirects(
            response, reverse("membership:login") + "?next=/admin/pages/"
        )

    def test_one_password_opens_admin_and_member_pages(self):
        user = self.make_user("c", "c@example.com", groups=["Application committee"])
        self.make_member(user)
        response = self.log_in("c@example.com", next="/admin/")
        self.assertRedirects(response, "/admin/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(
            self.client.get(reverse("membership:dashboard")).status_code, 200
        )

    def test_member_without_admin_access_is_told_on_login_page(self):
        self.make_member(self.make_user("m"))
        self.client.login(username="m", password=PW)
        response = self.client.get("/admin/", follow=True)
        self.assertContains(response, "You do not have permission to access the admin")
        self.assertContains(response, "You are logged in as")


class SwitcherDisplayTests(RoleTestCase):
    def test_header_shows_roles_for_multi_role_user(self):
        user = self.make_user("p", groups=["President"])
        self.make_member(user)
        self.client.force_login(user)
        response = self.client.get(reverse("membership:dashboard"))
        self.assertContains(response, "Switch role")
        self.assertContains(
            response, reverse("accounts:switch_role", args=["president"])
        )

    def test_header_shows_login_link_when_logged_out(self):
        response = self.client.get(reverse("membership:choose_category"))
        self.assertContains(response, ">Log in</a>")

    def test_admin_menu_has_switch_role_only_for_several_roles(self):
        both = self.make_user("p", groups=["President"])
        self.make_member(both)
        self.client.force_login(both)
        response = self.client.get(reverse("wagtailadmin_home"))
        self.assertContains(response, "Switch role")
        self.assertContains(response, reverse("accounts:switch_role", args=["member"]))

        one = self.make_user("c", groups=["Application committee"])
        self.client.force_login(one)
        response = self.client.get(reverse("wagtailadmin_home"))
        self.assertNotContains(response, "Switch role")


class UniqueEmailTests(RoleTestCase):
    def form_data(self, **overrides):
        data = {
            "username": "new",
            "email": "Taken@Example.org",
            "first_name": "N",
            "last_name": "U",
            "password1": "a-Long-pass-123",
            "password2": "a-Long-pass-123",
        }
        data.update(overrides)
        return data

    def test_new_account_cannot_reuse_an_email(self):
        self.make_user("old", "taken@example.org")
        form = UserCreationForm(data=self.form_data())
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_email_is_required(self):
        form = UserCreationForm(data=self.form_data(email=""))
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_editing_keeps_own_email(self):
        user = self.make_user("old", "taken@example.org")
        form = UserEditForm(
            instance=user,
            data={
                "username": "old",
                "email": "taken@example.org",
                "first_name": "O",
                "last_name": "U",
                "is_active": "on",
            },
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_admin_users_screen_uses_these_forms(self):
        admin = self.make_user("admin", superuser=True)
        self.make_user("old", "taken@example.org")
        self.client.force_login(admin)
        response = self.client.post(reverse("wagtailusers_users:add"), self.form_data())
        self.assertContains(response, "Another account already uses this email")
        self.assertFalse(User.objects.filter(username="new").exists())


class MergeDuplicateAccountsTests(RoleTestCase):
    def setUp(self):
        self.admin = self.make_user(
            "satish", "Satish@Example.org", groups=["President"]
        )
        self.member_login = User.objects.create_user(
            "satish@example.org", "satish@example.org"
        )  # made by approving his membership: no password yet
        self.member = self.make_member(self.member_login, number=5)
        Notification.objects.create(user=self.member_login, title="Welcome")

    def run_command(self, *args):
        out = StringIO()
        call_command("merge_duplicate_accounts", *args, stdout=out, stderr=out)
        return out.getvalue()

    def test_dry_run_changes_nothing(self):
        output = self.run_command()
        self.assertIn("keep 'satish'", output)
        self.assertEqual(User.objects.count(), 2)

    def test_apply_merges_into_admin_account(self):
        output = self.run_command("--apply")
        self.assertIn("merged", output)
        self.assertFalse(User.objects.filter(pk=self.member_login.pk).exists())
        self.member.refresh_from_db()
        self.assertEqual(self.member.user, self.admin)
        self.assertEqual(self.admin.notifications.count(), 1)
        keys = [r.key for r in R.roles_for(User.objects.get(pk=self.admin.pk))]
        self.assertEqual(keys, ["member", "president"])
        self.assertTrue(self.client.login(username="satish@example.org", password=PW))

    def test_groups_move_to_the_kept_account(self):
        self.member_login.groups.add(Group.objects.get(name="Application committee"))
        self.run_command("--apply")
        self.assertTrue(self.admin.groups.filter(name="Application committee").exists())

    def test_two_membership_records_are_left_for_a_person(self):
        self.make_member(self.admin, number=6)
        output = self.run_command("--apply")
        self.assertIn("skipped", output)
        self.assertEqual(User.objects.count(), 2)

    def test_nothing_to_do(self):
        self.member_login.delete()
        self.assertIn("Nothing to do", self.run_command())

    def test_votes_move(self):
        from membership.models import Application

        app = Application.objects.create(
            category=MembershipCategory.objects.get(slug="life"),
            email="x@example.com",
            full_name="X",
            payment_date="2026-12-01",
            payment_mode="upi",
            payment_reference="U1",
            payment_amount=10000,
        )
        Vote.objects.create(
            application=app, voter=self.member_login, decision="recommend"
        )
        self.run_command("--apply")
        self.assertEqual(Vote.objects.get().voter, self.admin)

    def test_google_links_and_emails_move(self):
        from allauth.account.models import EmailAddress
        from allauth.socialaccount.models import SocialAccount

        EmailAddress.objects.create(
            user=self.admin, email="satish@example.org", primary=True, verified=False
        )
        EmailAddress.objects.create(
            user=self.member_login,
            email="satish@example.org",
            primary=True,
            verified=True,
        )
        SocialAccount.objects.create(user=self.member_login, provider="google", uid="9")
        output = self.run_command("--apply")
        self.assertIn("merged", output)
        self.assertEqual(SocialAccount.objects.get().user, self.admin)
        address = EmailAddress.objects.get()
        self.assertEqual(address.user, self.admin)
        self.assertTrue(address.verified)
