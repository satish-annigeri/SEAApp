"""How a Google login becomes a login to this site (django-allauth adapters).

The rules, so that Google never weakens "one person, one account":

* Google must say the email address is verified. Without that we refuse the
  login, so nobody can claim an address they don't own.
* If an account already uses that email (an admin, or a member whose account
  was made when their application was approved), the Google login is linked
  to it and the person is logged in to it. No second account is made, and the
  account's password, groups and membership are left as they are.
* Otherwise a new, plain account is made with the email as its username. It
  has no groups, is not staff and not a superuser, so it has no roles until
  an application is approved (membership) or an admin adds it to a group.
"""

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect


def verified_email(sociallogin):
    """The email address Google vouches for, or "" if it doesn't vouch for one."""
    for address in sociallogin.email_addresses:
        if address.verified and address.email:
            return address.email.strip()
    return ""


def _refuse(request, text):
    messages.error(request, text)
    raise ImmediateHttpResponse(redirect("membership:login"))


class AccountAdapter(DefaultAccountAdapter):
    def is_open_for_signup(self, request):
        # allauth's own signup form is switched off (SOCIALACCOUNT_ONLY); new
        # accounts only come from Google logins (see SocialAccountAdapter).
        return False

    def populate_username(self, request, user):
        # Same convention as accounts made on approval: username = email.
        email = (user.email or "").lower()
        User = get_user_model()
        if email and not User._default_manager.filter(username__iexact=email).exists():
            user.username = email
        else:
            super().populate_username(request, user)


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request, sociallogin):
        return True

    def pre_social_login(self, request, sociallogin):
        if sociallogin.is_existing:
            return  # this Google account is already linked to an account here
        email = verified_email(sociallogin)
        if not email:
            _refuse(
                request,
                "Google did not confirm an email address for that account, so it "
                "can't be used to log in here. Log in with your email and password, "
                "or use a Google account with a verified email.",
            )
        existing = list(
            get_user_model()._default_manager.filter(email__iexact=email)[:2]
        )
        if len(existing) > 1:
            _refuse(
                request,
                "More than one account here uses that email, so we can't tell which "
                "one to log in to. Please ask the site administrator to merge them.",
            )
        if existing:
            user = existing[0]
            if not user.is_active:
                _refuse(request, "This account has been deactivated.")
            # Link the Google account to the existing account; allauth then
            # logs the person in to it.
            sociallogin.connect(request, user)
        # No account yet: allauth makes one (populate_user and save_user below).

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        user.email = verified_email(sociallogin) or user.email
        # A Google login never brings any admin rights with it.
        user.is_staff = False
        user.is_superuser = False
        return user
