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
