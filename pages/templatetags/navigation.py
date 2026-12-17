from django import template
from wagtail.models import Site

register = template.Library()


@register.inclusion_tag("pages/includes/main_menu.html", takes_context=True)
def main_menu(context):
    """Build the main menu from the page tree.

    Top-level items are the live children of the site's home page that have
    "Show in menus" ticked. Each item's sub-menu is made the same way from
    that page's own children.
    """
    request = context.get("request")
    site = Site.find_for_request(request) if request else None
    current = context.get("page")
    items = []
    if site is not None:
        home = site.root_page
        for page in home.get_children().live().in_menu().specific():
            children = list(page.get_children().live().in_menu().specific())
            active = current is not None and (
                current.pk == page.pk or current.path.startswith(page.path)
            )
            items.append({"page": page, "children": children, "active": active})
        home_item = {
            "page": home,
            "active": current is not None and current.pk == home.pk,
        }
    else:
        home_item = None
    return {"home": home_item, "items": items, "request": request}
