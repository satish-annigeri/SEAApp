from django import forms
from django.core.validators import MaxLengthValidator
from django.db import models
from django.forms import inlineformset_factory

from .models import (
    ALLOWED_UPLOADS,
    MAX_UPLOAD_BYTES,
    Application,
    ApplicationDocument,
    Member,
    Nominee,
    Vote,
)

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
D = ApplicationDocument.Kind

INDIVIDUAL_FIELDS = [
    "full_name",
    "date_of_birth",
    "aadhaar_number",
    "email",
    "mobile",
    "office_address",
    "office_city",
    "office_district",
    "office_state",
    "residential_address",
    "residential_city",
    "residential_district",
    "residential_state",
    "qualification_level",
    "degree",
    "year_of_award",
    "university",
    "experience_academic_years",
    "experience_professional_years",
]
STUDENT_FIELDS = ["programme", "programme_end_date"]
INSTITUTION_FIELDS = [
    "organisation_name",
    "organisation_type",
    "established_on",
    "registration_number",
    "registered_address",
    "city",
    "district",
    "state",
    "pin_code",
    "email",
    "website",
    "mobile",
    "signatory_name",
    "signatory_designation",
]
PAYMENT_FIELDS = ["payment_date", "payment_mode", "payment_reference", "payment_amount"]

REQUIRED = {
    "individual": [
        "full_name",
        "date_of_birth",
        "aadhaar_number",
        "residential_address",
        "residential_city",
        "residential_state",
        "degree",
        "university",
    ],
    "student": ["programme", "programme_end_date"],
    "institution": [
        "organisation_name",
        "organisation_type",
        "registered_address",
        "city",
        "state",
        "pin_code",
        "signatory_name",
        "signatory_designation",
    ],
}

INDIVIDUAL_DOCUMENTS = [
    (D.PHOTO, True),
    (D.DEGREE, True),
    (D.AADHAAR, True),
    (D.PAYMENT, False),
]
STUDENT_DOCUMENTS = [
    (D.PHOTO, True),
    (D.ENROLMENT, True),
    (D.AADHAAR, True),
    (D.PAYMENT, False),
]
INSTITUTION_DOCUMENTS = [
    (D.REGISTRATION, True),
    (D.PAN, True),
    (D.GST, False),
    (D.PROFILE, False),
    (D.NOMINEE_DEGREE, True),
    (D.NOMINEE_ADDRESS, True),
    (D.NOMINEE_PHOTO, True),
    (D.PAYMENT, False),
]


def validate_upload(f):
    if f.size > MAX_UPLOAD_BYTES:
        raise forms.ValidationError("Files must be 5 MB or smaller.")
    if f.name.rsplit(".", 1)[-1].lower() not in ALLOWED_UPLOADS:
        raise forms.ValidationError("Upload a PDF, JPG or PNG file.")


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Takes one or more files; the institutional nominee documents need two."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            "widget", MultipleFileInput(attrs={"accept": ".pdf,.jpg,.jpeg,.png"})
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = data if isinstance(data, list | tuple) else ([data] if data else [])
        if self.required and not files:
            raise forms.ValidationError(
                self.error_messages["required"], code="required"
            )
        for f in files:
            super().clean(f, initial)
            validate_upload(f)
        return files


class ApplicationForm(forms.ModelForm):
    declaration = forms.BooleanField(
        required=True,
        label="I declare that the particulars given above are true and correct to the best "
        "of my knowledge and belief, and that I have not withheld any information that would "
        "affect my eligibility. I agree to abide by the rules and regulations of SEA-India in "
        "force and as amended from time to time. I understand that my membership is liable to "
        "be rejected or cancelled if any information I have given is found to be false or "
        "incorrect.",
    )

    WIDGETS = {
        "date_of_birth": DATE,
        "programme_end_date": DATE,
        "established_on": DATE,
        "payment_date": DATE,
        "office_address": forms.Textarea(attrs={"rows": 3}),
        "residential_address": forms.Textarea(attrs={"rows": 3}),
        "registered_address": forms.Textarea(attrs={"rows": 3}),
    }

    def __init__(self, *args, category, **kwargs):
        self.category = category
        super().__init__(*args, **kwargs)
        if category.is_institution:
            required, documents = REQUIRED["institution"], INSTITUTION_DOCUMENTS
        else:
            required = REQUIRED["individual"] + (
                REQUIRED["student"] if category.is_student else []
            )
            documents = (
                STUDENT_DOCUMENTS if category.is_student else INDIVIDUAL_DOCUMENTS
            )
        for name in required:
            self.fields[name].required = True
        if not self.is_bound:
            self.initial["payment_amount"] = category.fee
        if "aadhaar_number" in self.fields:
            # Accept "1234 5678 9012"; clean_aadhaar_number strips the spaces.
            field = self.fields["aadhaar_number"]
            field.max_length = None
            field.validators = [
                v for v in field.validators if not isinstance(v, MaxLengthValidator)
            ]
            field.widget.attrs.update(
                {"maxlength": "14", "inputmode": "numeric", "autocomplete": "off"}
            )
        if category.is_institution:
            self.fields["email"].label = "Official email"
            self.fields["mobile"].label = "Phone"

        self.document_fields = []
        for kind, is_required in documents:
            name = f"doc_{kind}"
            multiple = kind.startswith("nominee_")
            label = D(kind).label + (" (one file for each nominee)" if multiple else "")
            if kind == D.AADHAAR:
                label += " (also serves as address proof; deleted after the decision)"
            field_class = MultipleFileField if multiple else forms.FileField
            field = field_class(
                label=label,
                required=is_required,
                validators=[] if multiple else [validate_upload],
            )
            if not multiple:
                field.widget.attrs["accept"] = ".pdf,.jpg,.jpeg,.png"
            self.fields[name] = field
            self.document_fields.append(name)
        # Move the declaration to the end.
        self.fields["declaration"] = self.fields.pop("declaration")

    def clean_aadhaar_number(self):
        # Accept the number as printed on the card, with spaces.
        value = "".join(
            ch for ch in self.cleaned_data.get("aadhaar_number", "") if ch.isdigit()
        )
        from .models import validate_aadhaar

        if value:
            validate_aadhaar(value)
        return value

    def field_group(self, names):
        return [self[n] for n in names if n in self.fields]

    def groups(self):
        """Fields in the order and sections of the PDF form, for the template."""
        if self.category.is_institution:
            sections = [
                ("Organisation", INSTITUTION_FIELDS[:4]),
                (
                    "Registered office",
                    ["registered_address", "city", "district", "state", "pin_code"],
                ),
                ("Contact", ["email", "website", "mobile"]),
                ("Authorised signatory", ["signatory_name", "signatory_designation"]),
            ]
        else:
            sections = [
                (
                    "Applicant",
                    ["full_name", "date_of_birth", "aadhaar_number", "email", "mobile"],
                ),
                (
                    "Office address",
                    [
                        "office_address",
                        "office_city",
                        "office_district",
                        "office_state",
                    ],
                ),
                (
                    "Residential address",
                    [
                        "residential_address",
                        "residential_city",
                        "residential_district",
                        "residential_state",
                    ],
                ),
                (
                    "Highest qualification in structural engineering",
                    ["qualification_level", "degree", "year_of_award", "university"],
                ),
                (
                    "Professional experience in structural engineering",
                    ["experience_academic_years", "experience_professional_years"],
                ),
            ]
            if self.category.is_student:
                sections.append(("Current programme", STUDENT_FIELDS))
        sections.append(("Payment of the membership fee", PAYMENT_FIELDS))
        return [(title, self.field_group(names)) for title, names in sections]

    def save_documents(self, application):
        for name in self.document_fields:
            value = self.cleaned_data.get(name)
            files = value if isinstance(value, list) else ([value] if value else [])
            for f in files:
                ApplicationDocument.objects.create(
                    application=application,
                    kind=name[4:],
                    file=f,
                    original_name=f.name[:255],
                )


def fields_for(category):
    if category.is_institution:
        names = INSTITUTION_FIELDS
    else:
        names = INDIVIDUAL_FIELDS + (STUDENT_FIELDS if category.is_student else [])
    return names + PAYMENT_FIELDS


def _formfield(model_field, **kwargs):
    if isinstance(model_field, models.URLField):
        kwargs["assume_scheme"] = "https"
    return model_field.formfield(**kwargs)


def application_form_class(category):
    """A form with exactly the fields of the category's PDF form."""
    return forms.modelform_factory(
        Application,
        form=ApplicationForm,
        fields=fields_for(category),
        widgets=ApplicationForm.WIDGETS,
        formfield_callback=_formfield,
    )


NomineeFormSet = inlineformset_factory(
    Application,
    Nominee,
    fields=[
        "name",
        "designation",
        "degree",
        "year_of_award",
        "university",
        "experience_academic_years",
        "experience_professional_years",
    ],
    extra=2,
    max_num=2,
    min_num=1,
    validate_min=True,
    can_delete=False,
)


class ApplicantReplyForm(forms.Form):
    message = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 4}), label="Your reply"
    )
    files = MultipleFileField(
        required=False, label="Documents (PDF, JPG or PNG, up to 5 MB each)"
    )


class VoteForm(forms.Form):
    decision = forms.ChoiceField(
        choices=Vote.Decision.choices, widget=forms.RadioSelect
    )
    note = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
        label="Note for the committee",
    )


class InfoRequestForm(forms.Form):
    request = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}),
        label="What do you need from the applicant?",
    )


class DecisionForm(forms.Form):
    decision = forms.ChoiceField(
        choices=[("approve", "Approve"), ("reject", "Reject")], widget=forms.RadioSelect
    )
    reason = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
        label="Reason (sent to the applicant if rejected)",
    )

    def clean(self):
        data = super().clean()
        if data.get("decision") == "reject" and not data.get("reason"):
            self.add_error("reason", "Give the reason for rejecting the application.")
        return data


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = ["mobile", "address", "city", "state", "employer", "show_in_directory"]
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}
        labels = {"show_in_directory": "List me on the public Members page"}
