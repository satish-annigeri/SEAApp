from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from . import roles as R


@login_required
def home(request):
    """Where people land after logging in.

    One role: straight to it. Several: the role they last worked in, or the
    page to choose one. No role yet (for example an admin account with no
    groups): the membership page, which says no membership is linked.
    """
    roles = R.roles_for(request.user)
    if not roles:
        return redirect("membership:dashboard")
    role = R.active_role(request)
    if role is not None:
        return redirect(role.url)
    return redirect("accounts:choose_role")


@login_required
def choose_role(request):
    roles = R.roles_for(request.user)
    return render(
        request,
        "accounts/choose_role.html",
        {"roles": roles, "active": R.active_role(request)},
    )


@login_required
def switch_role(request, key):
    role = R.BY_KEY.get(key)
    if role is None or role not in R.roles_for(request.user):
        raise Http404("You don't have that role.")
    R.set_active_role(request, role)
    next_url = request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect(role.url)
