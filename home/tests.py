from wagtail.models import Page, Site
from wagtail.test.utils import WagtailPageTestCase

from home.models import HomePage


class HomePageTests(WagtailPageTestCase):
    def setUp(self):
        root = Page.get_first_root_node()
        self.home = root.add_child(
            instance=HomePage(
                title="Welcome",
                slug="welcome",
                intro="Structural engineers working together.",
                body="Our **aims** are:\n\n- Excellence\n- Integrity",
            )
        )
        Site.objects.all().delete()
        Site.objects.create(
            hostname="localhost", root_page=self.home, is_default_site=True
        )

    def test_renders_with_its_template(self):
        response = self.client.get(self.home.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "home/home_page.html")

    def test_markdown_body_becomes_html(self):
        response = self.client.get(self.home.url)
        self.assertContains(response, "<strong>aims</strong>", html=True)
        self.assertContains(response, "<li>Integrity</li>", html=True)

    def test_footer_shows_organisation_name(self):
        response = self.client.get(self.home.url)
        self.assertContains(response, "Structural Engineers")
