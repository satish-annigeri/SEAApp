import shutil
import tempfile
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from membership import workflow
from membership.models import (
    Application,
    Member,
    MembershipCategory,
    MembershipSettings,
    Notification,
    Payment,
    Vote,
)

S = Application.Status
User = get_user_model()
PDF = b"%PDF-1.4 test"


def upload(name="file.pdf"):
    return SimpleUploadedFile(name, PDF, content_type="application/pdf")


class MembershipTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._media = tempfile.mkdtemp()
        cls._override = override_settings(
            PRIVATE_MEDIA_ROOT=cls._media, MEDIA_ROOT=cls._media
        )
        cls._override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._override.disable()
        shutil.rmtree(cls._media, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.life = MembershipCategory.objects.get(slug="life")
        self.student = MembershipCategory.objects.get(slug="student")
        self.institutional = MembershipCategory.objects.get(slug="institutional")
        self.committee = [
            self.admin_user(f"committee{i}", "Application committee") for i in range(3)
        ]
        self.president = self.admin_user("president", "President")
        self.secretary = self.admin_user("secretary", "Membership secretary")

    def admin_user(self, username, group):
        user = User.objects.create_user(
            username, f"{username}@example.org", "pw-123456!"
        )
        user.groups.add(Group.objects.get(name=group))
        return user

    def life_post_data(self, **overrides):
        data = {
            "full_name": "Asha Rao",
            "date_of_birth": "1985-04-01",
            "aadhaar_number": "2345 6789 0124",
            "email": "asha@example.com",
            "mobile": "9876543210",
            "office_address": "Rao Consultants",
            "office_city": "Hubballi",
            "office_district": "Dharwad",
            "office_state": "Karnataka",
            "residential_address": "12 Main Road",
            "residential_city": "Hubballi",
            "residential_district": "Dharwad",
            "residential_state": "Karnataka",
            "qualification_level": "Postgraduate",
            "degree": "M.Tech Structural Engineering",
            "year_of_award": "2010",
            "university": "VTU",
            "experience_academic_years": "2",
            "experience_professional_years": "12",
            "payment_date": "2026-12-01",
            "payment_mode": "upi",
            "payment_reference": "UPI123",
            "payment_amount": "10000",
            "declaration": "on",
            "doc_photo": upload("photo.jpg"),
            "doc_degree": upload(),
            "doc_aadhaar": upload("aadhaar.pdf"),
        }
        data.update(overrides)
        return data

    def submitted_application(self):
        self.client.post(
            reverse("membership:apply", args=["life"]), self.life_post_data()
        )
        app = Application.objects.get(email="asha@example.com")
        workflow.confirm_email(app)
        app.refresh_from_db()
        return app


class ApplyTests(MembershipTestCase):
    def test_categories_are_listed(self):
        response = self.client.get(reverse("membership:choose_category"))
        for name in ["Life", "Student", "Institutional"]:
            self.assertContains(response, f"{name} membership")

    def test_life_application_waits_for_email_confirmation(self):
        response = self.client.post(
            reverse("membership:apply", args=["life"]), self.life_post_data()
        )
        self.assertContains(response, "Check your email")
        app = Application.objects.get()
        self.assertEqual(app.status, S.UNCONFIRMED)
        self.assertEqual(app.documents.count(), 3)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(str(app.reference), mail.outbox[0].body)

        mail.outbox.clear()
        response = self.client.get(
            reverse("membership:confirm_email", args=[app.reference])
        )
        app.refresh_from_db()
        self.assertEqual(app.status, S.SUBMITTED)
        # Applicant gets a receipt; each committee member gets an email and a notification.
        recipients = sorted(m.to[0] for m in mail.outbox)
        self.assertIn("asha@example.com", recipients)
        for member in self.committee:
            self.assertIn(member.email, recipients)
            self.assertTrue(Notification.objects.filter(user=member).exists())
        self.assertNotIn(self.president.email, recipients)

    def test_missing_documents_and_declaration_are_refused(self):
        data = self.life_post_data()
        del data["doc_degree"]
        del data["declaration"]
        response = self.client.post(reverse("membership:apply", args=["life"]), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Application.objects.exists())

    def test_wrong_file_type_is_refused(self):
        data = self.life_post_data(doc_degree=SimpleUploadedFile("x.exe", b"MZ"))
        self.client.post(reverse("membership:apply", args=["life"]), data)
        self.assertFalse(Application.objects.exists())

    def test_student_form_asks_for_programme_end(self):
        response = self.client.get(reverse("membership:apply", args=["student"]))
        self.assertContains(response, "Expected end of programme")
        response = self.client.get(reverse("membership:apply", args=["life"]))
        self.assertNotContains(response, "Expected end of programme")

    def test_institutional_application_with_nominees(self):
        data = {
            "organisation_name": "Gogte Institute of Technology",
            "organisation_type": "Educational institution",
            "registered_address": "Udyambag",
            "city": "Belagavi",
            "district": "Belagavi",
            "state": "Karnataka",
            "pin_code": "590008",
            "email": "office@git.example.edu",
            "mobile": "0831000000",
            "signatory_name": "Principal",
            "signatory_designation": "Principal",
            "payment_date": "2026-12-01",
            "payment_mode": "neft",
            "payment_reference": "NEFT9",
            "payment_amount": "25000",
            "declaration": "on",
            "nominee-TOTAL_FORMS": "2",
            "nominee-INITIAL_FORMS": "0",
            "nominee-MIN_NUM_FORMS": "1",
            "nominee-MAX_NUM_FORMS": "2",
            "nominee-0-name": "Dr. A",
            "nominee-0-designation": "Professor",
            "nominee-0-degree": "M.Tech",
            "nominee-0-university": "VTU",
            "doc_registration": upload(),
            "doc_pan": upload(),
            "doc_nominee_degree": [upload("a.pdf"), upload("b.pdf")],
            "doc_nominee_address": upload(),
            "doc_nominee_photo": upload("p.png"),
        }
        response = self.client.post(
            reverse("membership:apply", args=["institutional"]), data
        )
        self.assertContains(response, "Check your email")
        app = Application.objects.get()
        self.assertEqual(app.applicant_name, "Gogte Institute of Technology")
        self.assertEqual(app.nominees.count(), 1)
        self.assertEqual(app.documents.filter(kind="nominee_degree").count(), 2)


class ReviewTests(MembershipTestCase):
    def vote_all(self, app, decisions):
        for member, decision in zip(self.committee, decisions, strict=True):
            workflow.record_vote(app, member, decision)
        app.refresh_from_db()

    def test_president_decides_after_three_votes_and_member_is_created(self):
        app = self.submitted_application()
        workflow.record_vote(app, self.committee[0], Vote.Decision.RECOMMEND)
        app.refresh_from_db()
        self.assertEqual(app.status, S.UNDER_REVIEW)

        mail.outbox.clear()
        workflow.record_vote(app, self.committee[1], Vote.Decision.RECOMMEND)
        workflow.record_vote(app, self.committee[2], Vote.Decision.RECOMMEND)
        app.refresh_from_db()
        self.assertEqual(app.status, S.AWAITING_DECISION)
        self.assertEqual([m.to[0] for m in mail.outbox], [self.president.email])

        mail.outbox.clear()
        member = workflow.approve(app, self.president)
        self.assertEqual(member.membership_number, 1)
        self.assertEqual(member.category, self.life)
        self.assertIsNone(member.expiry_date)
        self.assertEqual(member.status, Member.Status.ACTIVE)
        self.assertEqual(Payment.objects.get().amount, 10000)
        self.assertEqual(member.user.email, "asha@example.com")
        self.assertFalse(member.user.has_usable_password())
        self.assertIn("set-password", mail.outbox[0].body)
        app.refresh_from_db()
        self.assertEqual(app.status, S.APPROVED)

    def test_a_reject_vote_blocks_approval_but_allows_rejection(self):
        app = self.submitted_application()
        self.vote_all(app, ["recommend", "recommend", "reject"])
        with self.assertRaises(ValueError):
            workflow.approve(app, self.president)
        workflow.reject(app, self.president, "Degree is not in an allied programme.")
        app.refresh_from_db()
        self.assertEqual(app.status, S.REJECTED)
        self.assertIn("allied programme", mail.outbox[-1].body)

    def test_president_can_override_when_setting_allows(self):
        settings = MembershipSettings.load()
        settings.unanimous_committee = False
        settings.save()
        app = self.submitted_application()
        self.vote_all(app, ["recommend", "reject", "reject"])
        workflow.approve(app, self.president)
        self.assertTrue(Member.objects.exists())

    def test_only_the_right_roles_can_act(self):
        app = self.submitted_application()
        from django.core.exceptions import PermissionDenied

        with self.assertRaises(PermissionDenied):
            workflow.record_vote(app, self.president, "recommend")
        self.vote_all(app, ["recommend"] * 3)
        with self.assertRaises(PermissionDenied):
            workflow.approve(app, self.committee[0])

    def test_info_request_round_trip(self):
        app = self.submitted_application()
        workflow.request_info(
            app, self.committee[0], "Please send your degree certificate."
        )
        app.refresh_from_db()
        self.assertEqual(app.status, S.INFO_REQUESTED)
        self.assertIn("degree certificate", mail.outbox[-1].body)

        status_url = reverse("membership:application_status", args=[app.reference])
        response = self.client.post(
            status_url, {"message": "Attached.", "files": [upload()]}
        )
        self.assertRedirects(response, status_url)
        app.refresh_from_db()
        self.assertEqual(app.status, S.UNDER_REVIEW)
        self.assertEqual(app.documents.filter(kind="other").count(), 1)

    def test_admin_pages_work_for_committee_and_hide_from_members(self):
        app = self.submitted_application()
        self.client.force_login(self.committee[0])
        listing = self.client.get(reverse("membership_admin:applications"))
        self.assertContains(listing, "Asha Rao")
        detail_url = reverse("membership_admin:application", args=[app.pk])
        self.assertContains(self.client.get(detail_url), "Record vote")
        self.client.post(
            detail_url, {"action": "vote", "decision": "recommend", "note": "Fine"}
        )
        self.assertEqual(app.votes.count(), 1)
        doc = app.documents.first()
        self.assertEqual(
            self.client.get(reverse("membership:document", args=[doc.pk])).status_code,
            200,
        )

        outsider = User.objects.create_user("x", "x@example.com", "pw-123456!")
        self.client.force_login(outsider)
        self.assertEqual(
            self.client.get(reverse("membership:document", args=[doc.pk])).status_code,
            404,
        )

    def test_admin_dashboard_shows_pending_panel(self):
        self.submitted_application()
        self.client.force_login(self.committee[0])
        response = self.client.get(reverse("wagtailadmin_home"))
        self.assertContains(response, "Applications waiting for your vote")


class MemberPortalTests(MembershipTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            "m@example.com", "m@example.com", "pw-123456!"
        )
        self.member = Member.objects.create(
            user=self.user,
            membership_number=7,
            category=self.life,
            name="M Member",
            email="m@example.com",
        )
        Payment.objects.create(
            member=self.member,
            amount=10000,
            paid_on=date(2026, 1, 1),
            mode="upi",
            reference="T1",
        )

    def test_dashboard_needs_login(self):
        response = self.client.get(reverse("membership:dashboard"))
        self.assertRedirects(
            response,
            reverse("membership:login") + "?next=" + reverse("membership:dashboard"),
        )

    def test_login_with_email_shows_status_and_payments(self):
        self.client.post(
            reverse("membership:login"),
            {"username": "m@example.com", "password": "pw-123456!"},
        )
        response = self.client.get(reverse("membership:dashboard"))
        self.assertContains(response, "Lifetime")
        self.assertContains(response, "T1")
        self.assertContains(response, "Active")

    def test_admin_can_log_in_with_email_or_username(self):
        User.objects.create_superuser("admin", "Admin@Example.org", "pw-123456!")
        for login in ("admin", "admin@example.org"):
            self.client.logout()
            response = self.client.post(
                reverse("membership:login"),
                {"username": login, "password": "pw-123456!"},
            )
            self.assertRedirects(response, reverse("membership:dashboard"))
        response = self.client.post(
            reverse("wagtailadmin_login"),
            {"username": "admin@example.org", "password": "pw-123456!"},
        )
        self.assertEqual(response.status_code, 302)

    def test_wrong_password_is_refused(self):
        response = self.client.post(
            reverse("membership:login"),
            {"username": "m@example.com", "password": "wrong"},
        )
        self.assertContains(response, "and password didn")

    def test_profile_edit(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse("membership:profile"),
            {"mobile": "123", "city": "Dharwad", "show_in_directory": "on"},
        )
        self.member.refresh_from_db()
        self.assertTrue(self.member.show_in_directory)
        self.assertEqual(self.member.city, "Dharwad")

    def test_notifications_mark_as_read(self):
        Notification.objects.create(user=self.user, title="Hello")
        self.client.force_login(self.user)
        self.assertContains(
            self.client.get(reverse("membership:dashboard")), "1 unread"
        )
        self.client.post(reverse("membership:notifications_read"))
        self.assertFalse(Notification.objects.filter(read_at__isnull=True).exists())


class DailyJobTests(MembershipTestCase):
    def make_student(self, number, expiry, status=Member.Status.ACTIVE):
        return Member.objects.create(
            membership_number=number,
            category=self.student,
            name=f"S{number}",
            email=f"s{number}@example.com",
            expiry_date=expiry,
            status=status,
        )

    def test_students_move_through_due_lapsed_and_removed(self):
        today = date.today()
        soon = self.make_student(1, today + timedelta(days=10))
        ended = self.make_student(2, today - timedelta(days=1))
        long_gone = self.make_student(
            3, today - timedelta(days=121), Member.Status.LAPSED
        )
        within_grace = self.make_student(
            4, today - timedelta(days=100), Member.Status.LAPSED
        )
        life = Member.objects.create(
            membership_number=5, category=self.life, name="L", email="l@example.com"
        )

        call_command("membership_daily", stdout=open("/dev/null", "w"))
        for m in (soon, ended, long_gone, within_grace, life):
            m.refresh_from_db()
        self.assertEqual(soon.status, Member.Status.DUE)
        self.assertEqual(ended.status, Member.Status.LAPSED)
        self.assertEqual(long_gone.status, Member.Status.REMOVED)
        self.assertEqual(within_grace.status, Member.Status.LAPSED)
        self.assertEqual(life.status, Member.Status.ACTIVE)
        subjects = [m.subject for m in mail.outbox]
        self.assertTrue(any("ends on" in s for s in subjects))
        self.assertTrue(any("lapsed" in s for s in subjects))

    def test_weekly_summary(self):
        self.submitted_application()
        mail.outbox.clear()
        call_command("membership_daily", "--summary", stdout=open("/dev/null", "w"))
        to = {m.to[0] for m in mail.outbox}
        self.assertIn(self.president.email, to)
        self.assertIn(self.secretary.email, to)
        self.assertIn("waiting for committee votes: 1", mail.outbox[0].body)


class EmailTemplateTests(MembershipTestCase):
    def test_admins_can_change_wording(self):
        from membership.models import EmailTemplate

        t = EmailTemplate.objects.get(key="confirm_email")
        t.subject = "Please confirm, {{ name }}"
        t.save()
        self.client.post(
            reverse("membership:apply", args=["life"]), self.life_post_data()
        )
        self.assertEqual(mail.outbox[0].subject, "Please confirm, Asha Rao")


class AadhaarTests(MembershipTestCase):
    def test_verhoeff_check(self):
        from membership.models import verhoeff_valid

        self.assertTrue(verhoeff_valid("2363"))
        self.assertTrue(verhoeff_valid("234567890124"))
        self.assertFalse(verhoeff_valid("234567890125"))

    def test_invalid_aadhaar_is_refused(self):
        data = self.life_post_data(aadhaar_number="2345 6789 0125")
        response = self.client.post(reverse("membership:apply", args=["life"]), data)
        self.assertContains(response, "valid 12-digit Aadhaar number")
        self.assertFalse(Application.objects.exists())

    def test_number_is_stored_without_spaces_until_decision(self):
        app = self.submitted_application()
        self.assertEqual(app.aadhaar_number, "234567890124")
        self.assertEqual(app.documents.filter(kind="aadhaar").count(), 1)

    def decide(self, approve):
        app = self.submitted_application()
        path = app.documents.get(kind="aadhaar").file.path
        for member in self.committee:
            workflow.record_vote(app, member, "recommend" if approve else "reject")
        app.refresh_from_db()
        if approve:
            workflow.approve(app, self.president)
        else:
            workflow.reject(app, self.president, "Not eligible.")
        app.refresh_from_db()
        return app, path

    def test_approval_keeps_only_last_four_digits(self):
        import os

        app, path = self.decide(approve=True)
        self.assertEqual(app.aadhaar_number, "")
        self.assertEqual(app.aadhaar_last4, "0124")
        self.assertEqual(Member.objects.get().aadhaar_last4, "0124")
        self.assertFalse(app.documents.filter(kind="aadhaar").exists())
        self.assertFalse(os.path.exists(path))
        self.assertTrue(app.documents.filter(kind="degree").exists())

    def test_rejection_also_deletes_aadhaar(self):
        import os

        app, path = self.decide(approve=False)
        self.assertEqual(app.aadhaar_number, "")
        self.assertEqual(app.aadhaar_last4, "0124")
        self.assertFalse(os.path.exists(path))

    def test_unconfirmed_applications_are_deleted_after_30_days(self):
        from django.utils import timezone

        self.client.post(
            reverse("membership:apply", args=["life"]), self.life_post_data()
        )
        app = Application.objects.get()
        path = app.documents.get(kind="aadhaar").file.path
        Application.objects.filter(pk=app.pk).update(
            created_at=timezone.now() - timedelta(days=31)
        )
        call_command("membership_daily", stdout=open("/dev/null", "w"))
        self.assertFalse(Application.objects.exists())
        import os

        self.assertFalse(os.path.exists(path))
