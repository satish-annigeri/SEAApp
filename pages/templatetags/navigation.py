from django import template
from wagtail.models import Site

register = template.Library()


def _menu_children(page):
    """A page's sub-menu: its own menu_children() if it has one, else its
    live child pages that have "Show in menus" ticked."""
    if hasattr(page, "menu_children"):
        return page.menu_children()
    return [
        {"title": child.title, "url": _url(child)}
        for child in page.get_children().live().in_menu().specific()
    ]


def _url(page):
    """A menu link page goes straight to its target."""
    return getattr(page, "menu_url", None) or page.url


@register.inclusion_tag("pages/includes/main_menu.html", takes_context=True)
def main_menu(context):
    """Build the main menu from the page tree.

    Top-level items are the live children of the site's home page that have
    "Show in menus" ticked. Each item's sub-menu is made from that page's own
    children the same way.
    """
    request = context.get("request")
    site = Site.find_for_request(request) if request else None
    current = context.get("page")
    path = request.path if request else ""
    items = []
    home = None
    if site is not None:
        root = site.root_page
        home = {
            "url": root.url,
            "active": current is not None and current.pk == root.pk,
        }
        for page in root.get_children().live().in_menu().specific():
            items.append(
                {
                    "title": page.title,
                    "url": _url(page),
                    "children": _menu_children(page),
                    "active": path.startswith(page.url),
                }
            )
    return {"home": home, "items": items, "path": path}


@register.inclusion_tag("pages/includes/breadcrumbs.html", takes_context=True)
def breadcrumbs(context):
    page = context.get("page")
    if page is None or page.depth <= 2:
        return {"ancestors": []}
    # Leave out the tree root and the home page itself.
    return {"ancestors": page.get_ancestors().filter(depth__gt=2).live(), "page": page}
