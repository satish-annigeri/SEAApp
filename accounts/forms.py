from django import forms
from django.contrib.auth import get_user_model
from wagtail.users import forms as wagtail_forms


class UniqueEmailMixin:
    """One person, one account: every account needs an email nobody else uses.

    People log in with their email, and an approved membership is linked to
    the account with the applicant's email, so two accounts sharing an email
    would split one person's roles across two logins.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "email" in self.fields:
            self.fields["email"].required = True
            self.fields["email"].help_text = (
                "Also used to log in. Each person has one account: give a member "
                "their admin groups on their existing account instead of making a new one."
            )

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        others = get_user_model()._default_manager.filter(email__iexact=email)
        if self.instance.pk:
            others = others.exclude(pk=self.instance.pk)
        if email and others.exists():
            raise forms.ValidationError(
                "Another account already uses this email. Edit that account "
                "(add groups to it) instead of creating a second one."
            )
        return email


class UserCreationForm(UniqueEmailMixin, wagtail_forms.UserCreationForm):
    pass


class UserEditForm(UniqueEmailMixin, wagtail_forms.UserEditForm):
    pass
