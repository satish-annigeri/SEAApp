"""Roles: what a person can do on the site, worked out from their one account.

Everyone has a single login (Django's user). Their roles come from it:

* Member: a membership record is linked to the account.
* Content editor: one of their groups may edit pages.
* Application committee, President, Membership secretary: the permissions
  given to them through groups (see membership/migrations/0002_initial_data.py).
* Site administrator: a superuser.

A person with several roles picks which one they are working in; the choice
is kept in their session and only decides where they land and what the role
switcher highlights. It never adds or removes permissions.
"""

from dataclasses import dataclass

from django.contrib.auth.models import Permission
from django.db.models import Q
from django.urls import reverse

SESSION_KEY = "active_role"


@dataclass(frozen=True)
class Role:
    key: str
    label: str
    description: str
    url_name: str
    query: str = ""

    @property
    def url(self):
        url = reverse(self.url_name)
        return f"{url}?{self.query}" if self.query else url


MEMBER = Role(
    "member",
    "Member",
    "Your membership status, payments and notifications.",
    "membership:dashboard",
)
EDITOR = Role(
    "editor",
    "Content editor",
    "Edit the pages, menus, documents and images of the public site.",
    "wagtailadmin_explore_root",
)
COMMITTEE = Role(
    "committee",
    "Application committee",
    "Review membership applications and vote on them.",
    "membership_admin:applications",
    "show=votes",
)
PRESIDENT = Role(
    "president",
    "President",
    "Give the final decision on recommended applications.",
    "membership_admin:applications",
    "show=decision",
)
SECRETARY = Role(
    "secretary",
    "Membership secretary",
    "Keep the members list and record payments.",
    "wagtailsnippets_membership_member:list",
)
SITE_ADMIN = Role(
    "site_admin",
    "Site administrator",
    "Everything, including users, groups and settings.",
    "wagtailadmin_home",
)

ALL_ROLES = [MEMBER, EDITOR, COMMITTEE, PRESIDENT, SECRETARY, SITE_ADMIN]
BY_KEY = {role.key: role for role in ALL_ROLES}


def _explicit_perms(user):
    """Permissions given through the user's groups or to the user directly.

    Unlike user.has_perm(), a superuser does not automatically have them all,
    so a superuser is only shown the roles they were actually given.
    """
    rows = (
        Permission.objects.filter(Q(group__user=user) | Q(user=user))
        .values_list("content_type__app_label", "codename")
        .distinct()
    )
    return {f"{app}.{codename}" for app, codename in rows}


def _can_edit_pages(user):
    from wagtail.models import GroupPagePermission

    return GroupPagePermission.objects.filter(group__user=user).exists()


def roles_for(user):
    """The roles this user holds, in a fixed order."""
    if not user.is_authenticated or not user.is_active:
        return []
    cached = getattr(user, "_roles_cache", None)
    if cached is not None:
        return cached
    from membership.models import Member

    perms = _explicit_perms(user)
    roles = []
    if Member.objects.filter(user=user).exists():
        roles.append(MEMBER)
    if _can_edit_pages(user):
        roles.append(EDITOR)
    if "membership.review_application" in perms:
        roles.append(COMMITTEE)
    if "membership.decide_application" in perms:
        roles.append(PRESIDENT)
    if "membership.change_member" in perms:
        roles.append(SECRETARY)
    if user.is_superuser:
        roles.append(SITE_ADMIN)
    user._roles_cache = roles
    return roles


def active_role(request):
    """The role the user is working in now, or None if they have no roles."""
    roles = roles_for(request.user)
    if not roles:
        return None
    key = request.session.get(SESSION_KEY)
    for role in roles:
        if role.key == key:
            return role
    return roles[0] if len(roles) == 1 else None


def set_active_role(request, role):
    request.session[SESSION_KEY] = role.key
