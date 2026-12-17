from django.db import models
from wagtail.admin.panels import FieldPanel
from wagtail.models import Page
from wagtail.search import index
from wagtailmarkdown.fields import MarkdownField


class HomePage(Page):
    """The site's home page. Pages that appear in the main menu sit under it."""

    intro = models.CharField(max_length=255, blank=True)
    body = MarkdownField(blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("body"),
    ]

    search_fields = Page.search_fields + [
        index.SearchField("intro"),
        index.SearchField("body"),
    ]
