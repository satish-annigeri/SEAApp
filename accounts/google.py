"""Helpers for accounts that log in with Google."""


def google_verified_email(user):
    """The account's email, if a linked Google account has verified it; else "".

    Used to skip the "confirm your email" step when someone applies while
    logged in with Google: Google has already confirmed they own the address.
    """
    if not user.is_authenticated or not user.email:
        return ""
    from allauth.socialaccount.models import SocialAccount

    for account in SocialAccount.objects.filter(user=user, provider="google"):
        data = account.extra_data or {}
        if data.get("email_verified") and (data.get("email") or "").lower() == (
            user.email.lower()
        ):
            return user.email
    return ""
