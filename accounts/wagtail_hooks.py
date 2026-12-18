from django.urls import reverse
from wagtail import hooks
from wagtail.admin.menu import Menu, MenuItem, SubmenuMenuItem
from wagtail.admin.ui.sidebar import LinkMenuItem as LinkMenuItemComponent

from . import roles as R


class RoleMenuItem(MenuItem):
    def __init__(self, role, order):
        self.role = role
        super().__init__(
            role.label,
            reverse("accounts:switch_role", args=[role.key]),
            name=f"role-{role.key}",
            icon_name="user",
            order=order,
        )

    def is_shown(self, request):
        return self.role in R.roles_for(request.user)

    def render_component(self, request):
        # Menu items are shared between requests: work out the label each time.
        active = R.active_role(request) == self.role
        return LinkMenuItemComponent(
            self.name,
            f"{self.label} (current)" if active else self.label,
            self.url,
            icon_name="check" if active else self.icon_name,
            attrs=self.attrs,
        )


class SwitchRoleMenuItem(SubmenuMenuItem):
    def is_shown(self, request):
        return len(R.roles_for(request.user)) > 1


@hooks.register("register_admin_menu_item")
def register_switch_role_menu():
    items = [RoleMenuItem(role, i) for i, role in enumerate(R.ALL_ROLES)]
    return SwitchRoleMenuItem(
        "Switch role",
        Menu(items=items),
        name="switch-role",
        icon_name="group",
        order=10000,
    )
