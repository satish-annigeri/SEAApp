from wagtail.models import Page, Site
from wagtail.test.utils import WagtailPageTestCase

from home.models import HomePage
from pages.models import StandardPage


class MenuAndStandardPageTests(WagtailPageTestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(title="Home", slug="home-test"))
        Site.objects.all().delete()
        Site.objects.create(
            hostname="localhost", root_page=self.home, is_default_site=True
        )

        self.about = self.home.add_child(
            instance=StandardPage(title="About", slug="about", show_in_menus=True)
        )
        self.history = self.about.add_child(
            instance=StandardPage(
                title="History",
                slug="history",
                show_in_menus=True,
                body="Founded under the *Karnataka Societies Registration Act*.",
            )
        )
        self.hidden = self.home.add_child(
            instance=StandardPage(
                title="Hidden page", slug="hidden", show_in_menus=False
            )
        )
        self.draft = self.home.add_child(
            instance=StandardPage(
                title="Draft page", slug="draft", show_in_menus=True, live=False
            )
        )

    def test_standard_page_renders_markdown(self):
        response = self.client.get(self.history.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "<em>Karnataka Societies Registration Act</em>", html=True
        )

    def test_menu_lists_pages_marked_show_in_menus(self):
        response = self.client.get(self.home.url)
        self.assertContains(
            response, f'<a href="{self.about.url}">About</a>', html=True
        )

    def test_child_pages_form_the_submenu(self):
        response = self.client.get(self.home.url)
        self.assertContains(response, 'class="submenu"')
        self.assertContains(
            response, f'<a href="{self.history.url}">History</a>', html=True
        )

    def test_menu_leaves_out_hidden_and_draft_pages(self):
        response = self.client.get(self.home.url)
        self.assertNotContains(response, "Hidden page")
        self.assertNotContains(response, "Draft page")

    def test_editor_can_create_standard_page_under_home(self):
        self.assertCanCreateAt(HomePage, StandardPage)


class EventTests(WagtailPageTestCase):
    def setUp(self):
        from datetime import date, timedelta

        from pages.models import EventIndexPage, EventPage

        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(title="Home", slug="home-test"))
        Site.objects.all().delete()
        Site.objects.create(
            hostname="localhost", root_page=self.home, is_default_site=True
        )
        self.events = self.home.add_child(
            instance=EventIndexPage(title="Events", slug="events", show_in_menus=True)
        )
        today = date.today()
        specs = [
            ("Next month talk", today + timedelta(days=30), False),
            ("Last month talk", today - timedelta(days=30), False),
            ("Undated old talk", None, True),
            ("Date to be fixed", None, False),
        ]
        for title, when, held in specs:
            self.events.add_child(
                instance=EventPage(title=title, start_date=when, held=held)
            )

    def titles(self, events):
        return [e.title for e in events]

    def test_events_are_split_into_upcoming_and_past(self):
        self.assertEqual(
            self.titles(self.events.upcoming_events()),
            ["Next month talk", "Date to be fixed"],
        )
        self.assertEqual(
            self.titles(self.events.past_events()),
            ["Last month talk", "Undated old talk"],
        )

    def test_upcoming_and_past_lists_render(self):
        upcoming = self.client.get(self.events.url + "upcoming/")
        self.assertContains(upcoming, "Next month talk")
        self.assertNotContains(upcoming, "Last month talk")
        past = self.client.get(self.events.url + "past/")
        self.assertContains(past, "Last month talk")
        self.assertNotContains(past, "Next month talk")

    def test_events_submenu_has_upcoming_and_past(self):
        response = self.client.get(self.home.url)
        self.assertContains(response, f'href="{self.events.url}upcoming/"')
        self.assertContains(response, f'href="{self.events.url}past/"')


class ImportCurrentSiteTests(WagtailPageTestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(title="Home", slug="home-test"))
        Site.objects.all().delete()
        Site.objects.create(
            hostname="localhost", root_page=self.home, is_default_site=True
        )

    def test_import_builds_pages_menus_and_redirects(self):
        import shutil
        import tempfile

        from django.core.management import call_command
        from django.test import override_settings

        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media)
        with override_settings(MEDIA_ROOT=media):
            call_command("import_current_site", stdout=open("/dev/null", "w"))

            home = self.client.get("/")
            for title in [
                "About",
                "Membership",
                "Events",
                "Resources",
                "Management Committee",
            ]:
                self.assertContains(home, title)

            history = self.client.get("/about/history/")
            self.assertContains(history, "15 November 2025")
            self.assertContains(history, "/documents/")  # registration certificate link

            apply = self.client.get("/membership/apply/")
            self.assertContains(apply, 'href="/membership/categories/"')
            self.assertContains(apply, "<img")  # UPI QR code

            # The Membership menu links straight to the online application form.
            self.assertContains(home, 'href="/apply/">Apply online</a>')
            self.assertRedirects(
                self.client.get("/membership/apply-online/"),
                "/apply/",
                fetch_redirect_response=False,
            )

            self.assertRedirects(
                self.client.get("/about/mc.html"),
                "/about/management-committee/",
                status_code=301,
            )
            self.assertRedirects(
                self.client.get("/events/past.html"), "/events/past/", status_code=301
            )

            past = self.client.get("/events/past/")
            self.assertContains(past, "Python for Structural Engineers")

            from django.core.management.base import CommandError

            with self.assertRaises(CommandError):
                call_command("import_current_site", stdout=open("/dev/null", "w"))


class AdminLogoutTests(WagtailPageTestCase):
    def test_admin_logout_goes_to_public_home_page(self):
        from django.contrib.auth import get_user_model
        from django.urls import reverse

        user = get_user_model().objects.create_superuser(
            "admin", "admin@example.org", "pw-123456!"
        )
        self.client.force_login(user)
        self.assertEqual(reverse("wagtailadmin_logout"), "/admin/logout/")
        response = self.client.post(reverse("wagtailadmin_logout"))
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        response = self.client.get(reverse("wagtailadmin_home"))
        self.assertEqual(response.status_code, 302)  # logged out
