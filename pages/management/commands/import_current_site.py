"""Fill a new site with the pages, files and menus of the old Quarto site.

    uv run python manage.py import_current_site

Run it once, on an empty site. It refuses to run if pages already exist
under the home page, unless --force is given (which deletes them first).
"""

import re
from datetime import date
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from wagtail.contrib.redirects.models import Redirect
from wagtail.documents import get_document_model
from wagtail.images import get_image_model
from wagtail.models import Site

from pages.initial_content import content
from pages.models import (
    CommitteeMember,
    CommitteePage,
    DocumentLibraryItem,
    DocumentLibraryPage,
    EventIndexPage,
    EventPage,
    LinkPage,
    StandardPage,
)

ASSETS = Path(content.__file__).parent / "assets"
PLACEHOLDER = re.compile(r"\{\{(page|doc|image):([^}]+)\}\}")
MARKDOWN_FIELDS = ("body", "intro", "footer", "upcoming_intro", "past_intro")


class Command(BaseCommand):
    help = "Import the pages, files and menus of the old sea-india.org site."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Delete existing pages under the home page first.",
        )

    @transaction.atomic
    def handle(self, *args, force=False, **options):
        site = Site.objects.get(is_default_site=True)
        home = site.root_page.specific
        if home.get_children().exists():
            if not force:
                raise CommandError(
                    "The home page already has child pages. Use --force to delete them and import again."
                )
            for child in home.get_children():
                child.delete()
            Redirect.objects.filter(site=site).delete()

        docs = self._import_documents()
        images = self._import_images()

        # Home page
        home.title = content.HOME["title"]
        home.seo_title = content.HOME["seo_title"]
        home.intro = content.HOME["intro"]
        home.body = content.HOME["body"]
        home.save_revision().publish()

        pages = {}
        for spec in content.PAGES:
            parent_path, _, slug = spec["path"].rpartition("/")
            parent = pages[parent_path] if parent_path else home
            page = self._build_page(spec, slug, docs)
            parent.add_child(instance=page)
            page.save_revision().publish()
            pages[spec["path"]] = page
            for old in spec.get("old", []):
                self._redirect(site, old, page=page)

        events = pages["events"]
        for spec in content.EVENTS:
            event = EventPage(
                title=spec["title"],
                start_date=date.fromisoformat(spec["start_date"])
                if spec.get("start_date")
                else None,
                date_note=spec.get("date_note", ""),
                held=spec.get("held", False),
                speaker=spec.get("speaker", ""),
                venue=spec.get("venue", ""),
                slides=docs.get(spec.get("slides")),
            )
            events.add_child(instance=event)
            event.save_revision().publish()

        for old in content.OLD_HOME_PATHS:
            self._redirect(site, old, page=home)
        for old, suffix in content.OLD_EVENT_LIST_PATHS.items():
            self._redirect(site, old, link=events.url + suffix)

        # Second pass: turn {{page:...}}, {{doc:...}} and {{image:...}}
        # placeholders into Wagtail Markdown links, now that everything exists.
        def resolve(match):
            kind, key = match.groups()
            target = {"page": pages, "doc": docs, "image": images}[kind].get(key)
            if target is None:
                raise CommandError(f"Unknown {kind} in content: {key}")
            return f"{kind}:{target.pk}"

        for page in [home, *pages.values()]:
            page = page.specific_class.objects.get(pk=page.pk)
            changed = False
            for field in MARKDOWN_FIELDS:
                value = getattr(page, field, None)
                if value and PLACEHOLDER.search(value):
                    setattr(page, field, PLACEHOLDER.sub(resolve, value))
                    changed = True
            if changed:
                page.save_revision().publish()

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {len(pages)} pages, {len(content.EVENTS)} events, "
                f"{len(docs)} documents and {len(images)} images."
            )
        )

    def _build_page(self, spec, slug, docs):
        kind = spec["type"]
        common = {"title": spec["title"], "slug": slug, "show_in_menus": True}
        if kind == "StandardPage":
            return StandardPage(**common, body=spec.get("body", ""))
        if kind == "EventIndexPage":
            return EventIndexPage(
                **common,
                intro=spec.get("intro", ""),
                upcoming_intro=spec.get("upcoming_intro", ""),
                past_intro=spec.get("past_intro", ""),
            )
        if kind == "CommitteePage":
            page = CommitteePage(
                **common, intro=spec.get("intro", ""), term=spec.get("term", "")
            )
            page.members = [
                CommitteeMember(name=name, position=position, sort_order=i)
                for i, (name, position) in enumerate(spec["members"])
            ]
            return page
        if kind == "DocumentLibraryPage":
            page = DocumentLibraryPage(
                **common, intro=spec.get("intro", ""), footer=spec.get("footer", "")
            )
            page.items = [
                DocumentLibraryItem(
                    heading=heading,
                    title=title,
                    document=docs.get(file) if file else None,
                    description=description,
                    sort_order=i,
                )
                for i, (heading, title, file, description) in enumerate(spec["items"])
            ]
            return page
        if kind == "LinkPage":
            return LinkPage(**common, link_url=spec["link_url"])
        raise CommandError(f"Unknown page type {kind}")

    def _import_documents(self):
        Document = get_document_model()
        docs = {}
        for filename, title in content.DOCUMENTS.items():
            doc = Document.objects.filter(title=title).first()
            if doc is None:
                with open(ASSETS / filename, "rb") as fh:
                    doc = Document(title=title, file=File(fh, name=filename))
                    doc.save()
            docs[filename] = doc
        return docs

    def _import_images(self):
        Image = get_image_model()
        images = {}
        for filename, title in content.IMAGES.items():
            image = Image.objects.filter(title=title).first()
            if image is None:
                with open(ASSETS / filename, "rb") as fh:
                    image = Image(title=title, file=File(fh, name=filename))
                    image.save()
            images[filename] = image
        return images

    def _redirect(self, site, old_path, page=None, link=""):
        Redirect.objects.update_or_create(
            old_path=Redirect.normalise_path(old_path),
            site=site,
            defaults={
                "redirect_page": page,
                "redirect_link": link,
                "is_permanent": True,
            },
        )
