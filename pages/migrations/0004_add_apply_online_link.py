"""Add an "Apply online" item (linking to /apply/) under the Membership page
of sites whose content was imported before the item existed."""

from django.db import migrations
from django.utils import timezone

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"  # treebeard's path alphabet
STEPLEN = 4


def _next_step(step):
    number = 0
    for char in step:
        number = number * len(ALPHABET) + ALPHABET.index(char)
    number += 1
    out = ""
    for _ in range(STEPLEN):
        number, digit = divmod(number, len(ALPHABET))
        out = ALPHABET[digit] + out
    return out


def add_link(apps, schema_editor):
    Page = apps.get_model("wagtailcore", "Page")
    LinkPage = apps.get_model("pages", "LinkPage")
    ContentType = apps.get_model("contenttypes", "ContentType")

    for membership in Page.objects.filter(depth=3, slug="membership"):
        children = Page.objects.filter(
            path__startswith=membership.path, depth=membership.depth + 1
        ).order_by("path")
        if children.filter(slug="apply-online").exists():
            continue
        count = children.count()
        last = children.last()
        step = _next_step(last.path[-STEPLEN:]) if last else "0001"
        content_type, _ = ContentType.objects.get_or_create(
            app_label="pages", model="linkpage"
        )
        now = timezone.now()
        LinkPage.objects.create(
            title="Apply online",
            draft_title="Apply online",
            slug="apply-online",
            content_type=content_type,
            path=membership.path + step,
            depth=membership.depth + 1,
            numchild=0,
            url_path=membership.url_path + "apply-online/",
            live=True,
            show_in_menus=True,
            locale_id=membership.locale_id,
            first_published_at=now,
            last_published_at=now,
            link_url="/apply/",
        )
        membership.numchild = count + 1
        membership.save(update_fields=["numchild"])


class Migration(migrations.Migration):
    dependencies = [
        ("pages", "0003_linkpage"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(add_link, migrations.RunPython.noop)]
