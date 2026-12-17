from django.db import models
from wagtail.admin.panels import FieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.models import Page
from wagtail.search import index
from wagtailmarkdown.fields import MarkdownField


class StandardPage(Page):
    """A general page whose body is written in Markdown.

    Used for About, History, Vision, Membership categories and similar pages.
    Tick "Show in menus" on the Promote tab to list it in the site menu.
    """

    intro = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional one-line summary shown under the title.",
    )
    body = MarkdownField(blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("body"),
    ]

    search_fields = Page.search_fields + [
        index.SearchField("intro"),
        index.SearchField("body"),
    ]

    class Meta:
        verbose_name = "Standard page"


@register_setting(icon="site")
class SiteDetails(BaseSiteSetting):
    """Organisation details shown in the site footer, edited under Settings."""

    organisation_name = models.CharField(
        max_length=255,
        default="The Structural Engineers' Association – India",
    )
    tagline = models.CharField(
        max_length=255,
        blank=True,
        default="Engineering Excellence. Professional Integrity. Public Safety.",
    )
    contact_email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    panels = [
        FieldPanel("organisation_name"),
        FieldPanel("tagline"),
        FieldPanel("contact_email"),
        FieldPanel("address"),
    ]

    class Meta:
        verbose_name = "Site details"
