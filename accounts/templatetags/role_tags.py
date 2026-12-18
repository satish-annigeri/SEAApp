from django import template

from accounts import roles as R

register = template.Library()


@register.inclusion_tag("accounts/role_switcher.html", takes_context=True)
def role_switcher(context):
    request = context.get("request")
    user = getattr(request, "user", None)
    if request is None or not user or not user.is_authenticated:
        return {"user": None}
    return {
        "user": user,
        "roles": R.roles_for(user),
        "active": R.active_role(request),
    }
