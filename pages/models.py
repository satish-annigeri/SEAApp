from datetime import date

from django.db import models
from django.shortcuts import redirect
from django.utils.functional import cached_property
from modelcluster.fields import ParentalKey
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel
from wagtail.contrib.routable_page.models import RoutablePageMixin, path
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.models import Orderable, Page
from wagtail.search import index
from wagtailmarkdown.fields import MarkdownField

MARKDOWN_HELP = (
    "Written in Markdown. Link to a page with [text](page:ID), a document with "
    "[text](doc:ID), and show an image with ![description](image:ID,filter=width-400). "
    "The ID is shown in the address bar when you edit the item in the admin."
)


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
    body = MarkdownField(blank=True, help_text=MARKDOWN_HELP)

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


class LinkPage(Page):
    """A menu item that links somewhere else, such as the online application
    form (/apply/) or another website.

    Add it where it should appear in the menu and tick "Show in menus" on the
    Promote tab. Visiting its own address redirects to the link.
    """

    link_url = models.CharField(
        "Link",
        max_length=500,
        help_text="Where the menu item goes: an address on this site such as "
        "/apply/, or a full web address starting with https://.",
    )

    content_panels = Page.content_panels + [FieldPanel("link_url")]
    subpage_types = []

    class Meta:
        verbose_name = "Menu link"

    @property
    def menu_url(self):
        return self.link_url

    def serve(self, request, *args, **kwargs):
        return redirect(self.link_url)


# Events ----------------------------------------------------------------------


class EventIndexPage(RoutablePageMixin, Page):
    """The Events section. Events are added as child pages of this page.

    It has two lists, at upcoming/ and past/, which also form its sub-menu.
    An event moves from upcoming to past by itself once its date has gone by.
    """

    intro = MarkdownField(blank=True, help_text=MARKDOWN_HELP)
    upcoming_intro = MarkdownField(
        blank=True, help_text="Shown at the top of the upcoming events list."
    )
    past_intro = MarkdownField(
        blank=True, help_text="Shown at the top of the past events list."
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("upcoming_intro"),
        FieldPanel("past_intro"),
    ]

    subpage_types = ["pages.EventPage"]
    max_count = 1

    class Meta:
        verbose_name = "Events section"

    def _events(self):
        return EventPage.objects.child_of(self).live().specific()

    def upcoming_events(self):
        events = [e for e in self._events() if not e.is_past]
        # Dated events soonest first, then those still to be dated.
        return sorted(
            events, key=lambda e: (e.start_date is None, e.start_date or date.max)
        )

    def past_events(self):
        events = [e for e in self._events() if e.is_past]
        # Newest first; events with no recorded date go last.
        return sorted(
            events,
            key=lambda e: (
                e.start_date is None,
                -(e.start_date or date.min).toordinal(),
            ),
        )

    def menu_children(self):
        return [
            {"title": "Upcoming Events", "url": self.url + "upcoming/"},
            {"title": "Past Events", "url": self.url + "past/"},
        ]

    @path("")
    def overview(self, request):
        return self.render(
            request,
            context_overrides={
                "upcoming": self.upcoming_events(),
                "past": self.past_events()[:5],
            },
        )

    @path("upcoming/")
    def upcoming(self, request):
        return self.render(
            request,
            template="pages/event_list_page.html",
            context_overrides={
                "list_title": "Upcoming Events",
                "list_intro": self.upcoming_intro,
                "events": self.upcoming_events(),
                "empty_text": "No upcoming events have been announced yet.",
            },
        )

    @path("past/")
    def past(self, request):
        return self.render(
            request,
            template="pages/event_list_page.html",
            context_overrides={
                "list_title": "Past Events",
                "list_intro": self.past_intro,
                "events": self.past_events(),
                "empty_text": "No past events yet.",
            },
        )


class EventPage(Page):
    start_date = models.DateField(
        null=True,
        blank=True,
        help_text="Leave empty if the date is not fixed yet.",
    )
    end_date = models.DateField(
        null=True, blank=True, help_text="For events that run over several days."
    )
    date_note = models.CharField(
        max_length=255,
        blank=True,
        help_text='Shown instead of the date, for example "August 2026, date to be announced".',
    )
    held = models.BooleanField(
        default=False,
        verbose_name="Already held",
        help_text="Tick for a past event whose date is not recorded. "
        "Events with a date move to Past Events by themselves.",
    )
    speaker = models.CharField(max_length=255, blank=True)
    venue = models.CharField(max_length=255, blank=True)
    summary = models.CharField(
        max_length=255, blank=True, help_text="One line shown in event lists."
    )
    body = MarkdownField(blank=True, help_text=MARKDOWN_HELP)
    registration_url = models.URLField(blank=True, verbose_name="Registration link")
    slides = models.ForeignKey(
        "wagtaildocs.Document",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Presentation slides or another file from the event.",
    )

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldRowPanel([FieldPanel("start_date"), FieldPanel("end_date")]),
                FieldPanel("date_note"),
                FieldPanel("held"),
            ],
            heading="When",
        ),
        FieldPanel("speaker"),
        FieldPanel("venue"),
        FieldPanel("summary"),
        FieldPanel("body"),
        FieldPanel("registration_url"),
        FieldPanel("slides"),
    ]

    search_fields = Page.search_fields + [
        index.SearchField("speaker"),
        index.SearchField("venue"),
        index.SearchField("summary"),
        index.SearchField("body"),
    ]

    parent_page_types = ["pages.EventIndexPage"]
    subpage_types = []

    class Meta:
        verbose_name = "Event"

    @property
    def is_past(self):
        if self.start_date:
            return (self.end_date or self.start_date) < date.today()
        return self.held

    @property
    def when(self):
        if self.date_note:
            return self.date_note
        if not self.start_date:
            return "" if self.is_past else "Date to be announced"
        fmt = "%-d %B %Y"
        if self.end_date and self.end_date != self.start_date:
            return f"{self.start_date.strftime(fmt)} to {self.end_date.strftime(fmt)}"
        return self.start_date.strftime(fmt)


# News ------------------------------------------------------------------------


class NewsIndexPage(Page):
    intro = MarkdownField(blank=True, help_text=MARKDOWN_HELP)

    content_panels = Page.content_panels + [FieldPanel("intro")]
    subpage_types = ["pages.NewsPage"]

    class Meta:
        verbose_name = "News section"

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["items"] = (
            NewsPage.objects.child_of(self).live().specific().order_by("-date")
        )
        return context


class NewsPage(Page):
    date = models.DateField(default=date.today)
    summary = models.CharField(max_length=255, blank=True)
    body = MarkdownField(blank=True, help_text=MARKDOWN_HELP)

    content_panels = Page.content_panels + [
        FieldPanel("date"),
        FieldPanel("summary"),
        FieldPanel("body"),
    ]
    search_fields = Page.search_fields + [
        index.SearchField("summary"),
        index.SearchField("body"),
    ]
    parent_page_types = ["pages.NewsIndexPage"]
    subpage_types = []

    class Meta:
        verbose_name = "News item"


# Documents -------------------------------------------------------------------


class DocumentLibraryPage(Page):
    """A page listing files to download, grouped under headings."""

    intro = MarkdownField(blank=True, help_text=MARKDOWN_HELP)
    footer = MarkdownField(
        blank=True, help_text="Optional text shown after the list. " + MARKDOWN_HELP
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        InlinePanel("items", heading="Files", label="File"),
        FieldPanel("footer"),
    ]

    search_fields = Page.search_fields + [
        index.SearchField("intro"),
        index.SearchField("footer"),
    ]

    class Meta:
        verbose_name = "Document library"

    @cached_property
    def sections(self):
        """Items grouped by their heading, keeping the order editors set."""
        groups = []
        for item in self.items.select_related("document").all():
            if not groups or groups[-1]["heading"] != item.heading:
                groups.append({"heading": item.heading, "items": []})
            groups[-1]["items"].append(item)
        return groups


class DocumentLibraryItem(Orderable):
    page = ParentalKey(
        DocumentLibraryPage, on_delete=models.CASCADE, related_name="items"
    )
    heading = models.CharField(
        max_length=255,
        help_text="Items with the same heading are listed together, in order.",
    )
    title = models.CharField(max_length=255)
    document = models.ForeignKey(
        "wagtaildocs.Document",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Leave empty to list the item without a download.",
    )
    description = models.CharField(max_length=255, blank=True)

    panels = [
        FieldPanel("heading"),
        FieldPanel("title"),
        FieldPanel("document"),
        FieldPanel("description"),
    ]


# People ----------------------------------------------------------------------


class CommitteePage(Page):
    """A list of office bearers, such as the Management Committee."""

    intro = MarkdownField(blank=True, help_text=MARKDOWN_HELP)
    term = models.CharField(
        max_length=255,
        blank=True,
        help_text='For example "Management Committee 2025-27".',
    )

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
        FieldPanel("term"),
        InlinePanel("members", heading="Members", label="Member"),
    ]

    search_fields = Page.search_fields + [index.SearchField("intro")]

    class Meta:
        verbose_name = "Committee page"


class CommitteeMember(Orderable):
    page = ParentalKey(CommitteePage, on_delete=models.CASCADE, related_name="members")
    name = models.CharField(max_length=255)
    position = models.CharField(max_length=255)
    photo = models.ForeignKey(
        "wagtailimages.Image",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    bio = models.TextField(blank=True)

    panels = [
        FieldPanel("name"),
        FieldPanel("position"),
        FieldPanel("photo"),
        FieldPanel("bio"),
    ]


# Settings --------------------------------------------------------------------


@register_setting(icon="site")
class SiteDetails(BaseSiteSetting):
    """Organisation details shown in the site header and footer, edited under Settings."""

    organisation_name = models.CharField(
        max_length=255,
        default="The Structural Engineers' Association – India",
    )
    short_name = models.CharField(max_length=50, default="SEA-India")
    tagline = models.CharField(
        max_length=255,
        blank=True,
        default="Engineering Excellence. Professional Integrity. Public Safety.",
    )
    contact_email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    panels = [
        FieldPanel("organisation_name"),
        FieldPanel("short_name"),
        FieldPanel("tagline"),
        FieldPanel("contact_email"),
        FieldPanel("address"),
    ]

    class Meta:
        verbose_name = "Site details"
