"""Sign in with Google: the whole allauth flow, with Google itself faked."""

from unittest import mock
from urllib.parse import parse_qs, urlparse

from allauth.socialaccount.models import SocialAccount
from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.test import override_settings
from django.urls import reverse

from membership.models import Application
from membership.tests import MembershipTestCase

User = get_user_model()

GOOGLE = {
    **settings.SOCIALACCOUNT_PROVIDERS["google"],
    "APPS": [{"client_id": "test-client", "secret": "test-secret", "key": ""}],
}


@override_settings(
    GOOGLE_CLIENT_ID="test-client",
    SOCIALACCOUNT_PROVIDERS={"google": GOOGLE},
)
class GoogleLoginTests(MembershipTestCase):
    def google_login(self, email, verified=True, sub="1001", name="Asha Rao", next=""):
        """Go through /auth/google/login/ and its callback as Google would."""
        data = {"next": next} if next else {}
        start = self.client.post(reverse("google_login"), data)
        self.assertEqual(start.status_code, 302)
        query = parse_qs(urlparse(start["Location"]).query)
        self.assertEqual(query["client_id"], ["test-client"])
        self.assertIn("code_challenge", query)  # PKCE
        given, _, family = name.partition(" ")
        claims = {
            "sub": sub,
            "email": email,
            "email_verified": verified,
            "name": name,
            "given_name": given,
            "family_name": family,
        }
        with (
            mock.patch.object(
                GoogleOAuth2Adapter,
                "get_access_token_data",
                return_value={"access_token": "t", "id_token": "jwt"},
            ),
            mock.patch.object(
                GoogleOAuth2Adapter, "_decode_id_token", return_value=claims
            ),
        ):
            return self.client.get(
                reverse("google_callback"),
                {"code": "c", "state": query["state"][0]},
            )

    def logged_in_user(self):
        return User.objects.get(pk=self.client.session["_auth_user_id"])

    def test_login_page_shows_google_button(self):
        response = self.client.get(reverse("membership:login"))
        self.assertContains(response, "Continue with Google")
        with override_settings(GOOGLE_CLIENT_ID=""):
            response = self.client.get(reverse("membership:login"))
        self.assertNotContains(response, "Continue with Google")

    def test_new_person_gets_a_plain_account(self):
        response = self.google_login("Asha@Example.com")
        self.assertRedirects(
            response, reverse("accounts:home"), fetch_redirect_response=False
        )
        user = self.logged_in_user()
        self.assertEqual(user.username, "asha@example.com")
        self.assertEqual(user.email, "asha@example.com")
        self.assertEqual((user.first_name, user.last_name), ("Asha", "Rao"))
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertFalse(user.groups.exists())
        self.assertFalse(user.has_usable_password())
        # No roles: lands on the membership page, which offers to apply.
        response = self.client.get(reverse("accounts:home"), follow=True)
        self.assertContains(response, "Apply for membership")

    def test_existing_account_is_linked_not_duplicated(self):
        admin = self.president
        response = self.google_login(admin.email.upper(), sub="2002")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.logged_in_user(), admin)
        self.assertEqual(User.objects.filter(email__iexact=admin.email).count(), 1)
        self.assertTrue(SocialAccount.objects.filter(user=admin, uid="2002").exists())
        admin.refresh_from_db()
        # Password and groups untouched.
        self.assertTrue(admin.check_password("pw-123456!"))
        self.assertTrue(admin.groups.filter(name="President").exists())

        # Next time the Google account is recognised directly.
        self.client.logout()
        self.google_login("someone-else@example.com", sub="2002")
        self.assertEqual(self.logged_in_user(), admin)

    def test_unverified_google_email_is_refused(self):
        response = self.google_login(self.president.email, verified=False)
        self.assertRedirects(
            response, reverse("membership:login"), fetch_redirect_response=False
        )
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertFalse(SocialAccount.objects.exists())
        self.google_login("new@example.com", verified=False)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_inactive_account_is_refused(self):
        self.president.is_active = False
        self.president.save()
        self.google_login(self.president.email)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_google_login_gives_no_roles(self):
        user = self.google_login("asha@example.com") and self.logged_in_user()
        self.assertFalse(Group.objects.filter(user=user).exists())
        response = self.client.get(reverse("wagtailadmin_home"))
        self.assertEqual(response.status_code, 302)  # no admin access

    def test_apply_with_google_skips_email_confirmation(self):
        apply_url = reverse("membership:apply", args=["life"])
        response = self.google_login("asha@example.com", next=apply_url)
        self.assertRedirects(response, apply_url, fetch_redirect_response=False)

        page = self.client.get(apply_url)
        self.assertContains(page, 'value="asha@example.com"')
        self.assertContains(page, 'value="Asha Rao"')

        mail.outbox.clear()
        # A different email in the form is ignored: the account's is used.
        response = self.client.post(
            apply_url, self.life_post_data(email="other@example.com")
        )
        app = Application.objects.get()
        self.assertEqual(app.email, "asha@example.com")
        self.assertEqual(app.status, Application.Status.SUBMITTED)
        self.assertRedirects(
            response,
            reverse("membership:application_status", args=[app.reference]),
            fetch_redirect_response=False,
        )
        self.assertNotIn("Confirm", " ".join(m.subject for m in mail.outbox))

        dashboard = self.client.get(reverse("membership:dashboard"))
        self.assertContains(dashboard, "My applications")
        self.assertContains(
            dashboard, reverse("membership:application_status", args=[app.reference])
        )

    def test_approval_links_membership_to_the_google_account(self):
        from membership import workflow

        self.google_login("asha@example.com")
        user = self.logged_in_user()
        self.client.post(
            reverse("membership:apply", args=["life"]), self.life_post_data()
        )
        app = Application.objects.get()
        for member in self.committee:
            workflow.record_vote(app, member, "recommend")
        app.refresh_from_db()
        workflow.approve(app, self.president)
        self.assertEqual(
            User.objects.filter(email__iexact="asha@example.com").count(), 1
        )
        self.assertEqual(user.member.application, app)

    def test_password_login_still_works(self):
        response = self.client.post(
            reverse("membership:login"),
            {"username": self.president.email, "password": "pw-123456!"},
        )
        self.assertEqual(response.status_code, 302)

    def test_allauth_login_page_redirects_to_site_login(self):
        response = self.client.get("/auth/login/?next=/x/")
        self.assertRedirects(
            response,
            reverse("membership:login") + "?next=/x/",
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.get("/auth/signup/").status_code, 404)
