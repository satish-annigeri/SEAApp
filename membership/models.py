import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from django.utils.functional import cached_property
from wagtail.admin.panels import FieldPanel, FieldRowPanel, MultiFieldPanel
from wagtail.contrib.settings.models import BaseGenericSetting, register_setting


def private_storage():
    """Uploaded applicant documents live outside MEDIA_ROOT, so nginx never
    serves them. Admins download them through a view that checks permissions."""
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)


ALLOWED_UPLOADS = ["pdf", "jpg", "jpeg", "png"]

# Verhoeff checksum tables. The last digit of every Aadhaar number is a
# Verhoeff check digit, so this catches most typing mistakes.
_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def verhoeff_valid(number):
    c = 0
    for i, digit in enumerate(reversed(number)):
        c = _D[c][_P[i % 8][int(digit)]]
    return c == 0


def validate_aadhaar(value):
    if not (
        len(value) == 12
        and value.isdigit()
        and value[0] not in "01"
        and verhoeff_valid(value)
    ):
        raise ValidationError("Enter a valid 12-digit Aadhaar number.")


MAX_UPLOAD_BYTES = 5 * 1024 * 1024


@register_setting(icon="group")
class MembershipSettings(BaseGenericSetting):
    unanimous_committee = models.BooleanField(
        default=True,
        verbose_name="All three committee members must recommend approval",
        help_text="When ticked, one reject vote stops the President from approving.",
    )
    committee_size = models.PositiveSmallIntegerField(
        default=3,
        help_text="Number of committee votes needed before the President decides.",
    )
    grace_period_days = models.PositiveSmallIntegerField(
        default=120,
        help_text="Days after expiry during which a lapsed member can still renew.",
    )
    reminder_days = models.PositiveSmallIntegerField(
        default=30, help_text="Days before expiry when members are reminded."
    )

    panels = [
        FieldPanel("committee_size"),
        FieldPanel("unanimous_committee"),
        FieldPanel("grace_period_days"),
        FieldPanel("reminder_days"),
    ]

    class Meta:
        verbose_name = "Membership settings"


class MembershipCategory(models.Model):
    class ApplicantType(models.TextChoices):
        INDIVIDUAL = "individual", "Individual"
        INSTITUTION = "institution", "Institution"

    class Duration(models.TextChoices):
        LIFETIME = "lifetime", "Lifetime, from the approval date"
        ENROLMENT = "enrolment", "Until the end of the applicant's programme"

    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    applicant_type = models.CharField(max_length=20, choices=ApplicantType.choices)
    is_student = models.BooleanField(
        default=False, help_text="Asks for the programme and its expected end date."
    )
    fee = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Fee (INR)")
    duration = models.CharField(max_length=20, choices=Duration.choices)
    eligibility = models.TextField(blank=True)
    is_open = models.BooleanField(
        default=True, help_text="Accepting applications online."
    )
    sort_order = models.PositiveSmallIntegerField(default=0)

    panels = [
        FieldPanel("name"),
        FieldPanel("slug"),
        FieldRowPanel([FieldPanel("applicant_type"), FieldPanel("is_student")]),
        FieldRowPanel([FieldPanel("fee"), FieldPanel("duration")]),
        FieldPanel("eligibility"),
        FieldRowPanel([FieldPanel("is_open"), FieldPanel("sort_order")]),
    ]

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "membership categories"

    def __str__(self):
        return self.name

    @property
    def is_institution(self):
        return self.applicant_type == self.ApplicantType.INSTITUTION


class Application(models.Model):
    class Status(models.TextChoices):
        UNCONFIRMED = "unconfirmed", "Awaiting email confirmation"
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under review"
        INFO_REQUESTED = "info_requested", "More information needed"
        AWAITING_DECISION = "awaiting_decision", "Awaiting the President's decision"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class PaymentMode(models.TextChoices):
        UPI = "upi", "UPI"
        NEFT = "neft", "NEFT"
        RTGS = "rtgs", "RTGS"

    OPEN_STATUSES = [
        Status.SUBMITTED,
        Status.UNDER_REVIEW,
        Status.INFO_REQUESTED,
        Status.AWAITING_DECISION,
    ]

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    category = models.ForeignKey(MembershipCategory, on_delete=models.PROTECT)
    status = models.CharField(
        max_length=30, choices=Status.choices, default=Status.UNCONFIRMED
    )
    email = models.EmailField()
    mobile = models.CharField(max_length=20)

    # Individual applicants (Life and Student)
    full_name = models.CharField(max_length=200, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    aadhaar_number = models.CharField(
        max_length=12,
        blank=True,
        validators=[validate_aadhaar],
        verbose_name="Aadhaar number",
        help_text="Kept only while your application is reviewed. After the decision, "
        "only the last 4 digits are kept and the copy of your card is deleted.",
    )
    aadhaar_last4 = models.CharField(max_length=4, blank=True, editable=False)
    office_address = models.TextField(blank=True)
    office_city = models.CharField(max_length=100, blank=True)
    office_district = models.CharField(max_length=100, blank=True)
    office_state = models.CharField(max_length=100, blank=True)
    residential_address = models.TextField(blank=True)
    residential_city = models.CharField(max_length=100, blank=True)
    residential_district = models.CharField(max_length=100, blank=True)
    residential_state = models.CharField(max_length=100, blank=True)
    qualification_level = models.CharField(
        max_length=100, blank=True, help_text="For example Postgraduate or Doctorate."
    )
    degree = models.CharField(max_length=200, blank=True)
    year_of_award = models.PositiveSmallIntegerField(null=True, blank=True)
    university = models.CharField(
        max_length=200, blank=True, verbose_name="University or institution"
    )
    experience_academic_years = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name="Academics and/or research (years)",
    )
    experience_professional_years = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name="Professional/field experience (years)",
    )
    programme = models.CharField(max_length=200, blank=True, help_text="Students only.")
    programme_end_date = models.DateField(
        null=True, blank=True, verbose_name="Expected end of programme"
    )

    # Institutional applicants
    organisation_name = models.CharField(max_length=200, blank=True)
    organisation_type = models.CharField(max_length=100, blank=True)
    established_on = models.DateField(
        null=True, blank=True, verbose_name="Date of incorporation or establishment"
    )
    registration_number = models.CharField(
        max_length=100, blank=True, verbose_name="Registration number (CIN/LLPIN)"
    )
    registered_address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    pin_code = models.CharField(max_length=10, blank=True)
    website = models.URLField(blank=True)
    signatory_name = models.CharField(
        max_length=200, blank=True, verbose_name="Authorised signatory"
    )
    signatory_designation = models.CharField(max_length=200, blank=True)

    # Payment made before applying
    payment_date = models.DateField()
    payment_mode = models.CharField(max_length=10, choices=PaymentMode.choices)
    payment_reference = models.CharField(max_length=100, verbose_name="Transaction ID")
    payment_amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_confirmed = models.BooleanField(default=False)

    declaration = models.BooleanField(default=False)
    info_request = models.TextField(
        blank=True, help_text="What the committee asked the applicant for."
    )
    decision_reason = models.TextField(blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-submitted_at", "-created_at"]
        permissions = [
            (
                "review_application",
                "Can review applications and vote as a committee member",
            ),
            ("decide_application", "Can give the final decision on applications"),
        ]

    def __str__(self):
        return f"{self.applicant_name} ({self.category})"

    @property
    def applicant_name(self):
        return (
            self.organisation_name if self.category.is_institution else self.full_name
        )

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    @cached_property
    def vote_summary(self):
        votes = list(self.votes.all())
        return {
            "recommend": sum(v.decision == Vote.Decision.RECOMMEND for v in votes),
            "reject": sum(v.decision == Vote.Decision.REJECT for v in votes),
            "total": len(votes),
        }

    def committee_complete(self, size):
        return self.vote_summary["total"] >= size

    def can_be_approved(self, membership_settings):
        summary = self.vote_summary
        if summary["total"] < membership_settings.committee_size:
            return False
        if membership_settings.unanimous_committee and summary["reject"]:
            return False
        return True

    def log(self, action, actor=None, note=""):
        ApplicationLog.objects.create(
            application=self, actor=actor, action=action, note=note
        )

    def purge_aadhaar(self, actor=None):
        """Keep only the last 4 digits of the Aadhaar number and delete the card.

        Called once the application is decided (approved or rejected).
        """
        cards = list(self.documents.filter(kind=ApplicationDocument.Kind.AADHAAR))
        if not self.aadhaar_number and not cards:
            return
        if self.aadhaar_number:
            self.aadhaar_last4 = self.aadhaar_number[-4:]
            self.aadhaar_number = ""
            self.save(update_fields=["aadhaar_number", "aadhaar_last4"])
        for card in cards:
            card.delete_with_file()
        self.log("Aadhaar number and card deleted; last 4 digits kept", actor=actor)

    def delete_with_files(self):
        """Delete the application together with its uploaded files."""
        for document in self.documents.all():
            document.file.delete(save=False)
        self.delete()


class Nominee(models.Model):
    """One of the two representatives an institution nominates."""

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="nominees"
    )
    name = models.CharField(max_length=200)
    designation = models.CharField(max_length=200)
    degree = models.CharField(max_length=200)
    year_of_award = models.PositiveSmallIntegerField(null=True, blank=True)
    university = models.CharField(
        max_length=200, verbose_name="University or institution"
    )
    experience_academic_years = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name="Academics and/or research (years)",
    )
    experience_professional_years = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        verbose_name="Professional/field experience (years)",
    )

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.name


def document_upload_path(instance, filename):
    ext = Path(filename).suffix.lower()
    return f"applications/{instance.application.reference}/{uuid.uuid4().hex}{ext}"


class ApplicationDocument(models.Model):
    class Kind(models.TextChoices):
        PHOTO = "photo", "Photograph"
        DEGREE = "degree", "Postgraduate degree certificate"
        ENROLMENT = "enrolment", "Proof of enrolment"
        AADHAAR = "aadhaar", "Aadhaar card"
        ADDRESS = "address", "Address proof"
        PAYMENT = "payment", "Proof of payment"
        REGISTRATION = (
            "registration",
            "Registration certificate, partnership deed or trust deed",
        )
        PAN = "pan", "PAN card of the organisation"
        GST = "gst", "GST registration certificate"
        PROFILE = "profile", "Organisation profile or brochure"
        NOMINEE_DEGREE = "nominee_degree", "Nominee's postgraduate degree certificate"
        NOMINEE_ADDRESS = "nominee_address", "Nominee's address proof"
        NOMINEE_PHOTO = "nominee_photo", "Nominee's photograph"
        OTHER = "other", "Other"

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="documents"
    )
    kind = models.CharField(max_length=30, choices=Kind.choices)
    file = models.FileField(
        upload_to=document_upload_path,
        storage=private_storage,
        validators=[FileExtensionValidator(ALLOWED_UPLOADS)],
    )
    original_name = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.original_name}"

    def delete_with_file(self):
        self.file.delete(save=False)
        self.delete()


class Vote(models.Model):
    class Decision(models.TextChoices):
        RECOMMEND = "recommend", "Recommend approval"
        REJECT = "reject", "Recommend rejection"

    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="votes"
    )
    voter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    decision = models.CharField(max_length=20, choices=Decision.choices)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "voter"], name="one_vote_per_member"
            )
        ]

    def __str__(self):
        return f"{self.voter}: {self.get_decision_display()}"


class ApplicationLog(models.Model):
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, related_name="log_entries"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    action = models.CharField(max_length=200)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.action


class Member(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        DUE = "due", "Due for renewal"
        LAPSED = "lapsed", "Lapsed"
        SUSPENDED = "suspended", "Suspended"
        REMOVED = "removed", "Removed"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="member",
    )
    membership_number = models.PositiveIntegerField(unique=True)
    category = models.ForeignKey(MembershipCategory, on_delete=models.PROTECT)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    status_reason = models.CharField(max_length=255, blank=True)
    name = models.CharField(
        max_length=200, help_text="Person's or organisation's name."
    )
    email = models.EmailField()
    mobile = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    employer = models.CharField(max_length=200, blank=True)
    aadhaar_last4 = models.CharField(
        max_length=4, blank=True, verbose_name="Aadhaar (last 4 digits)"
    )
    start_date = models.DateField(default=timezone.localdate)
    expiry_date = models.DateField(
        null=True, blank=True, help_text="Empty for lifetime memberships."
    )
    show_in_directory = models.BooleanField(
        default=False,
        help_text="The member agrees to be listed on the public Members page.",
    )
    application = models.OneToOneField(
        Application,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="member",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    panels = [
        FieldRowPanel([FieldPanel("membership_number"), FieldPanel("category")]),
        FieldRowPanel([FieldPanel("status"), FieldPanel("status_reason")]),
        FieldPanel("name"),
        FieldRowPanel([FieldPanel("email"), FieldPanel("mobile")]),
        MultiFieldPanel(
            [
                FieldPanel("address"),
                FieldRowPanel([FieldPanel("city"), FieldPanel("state")]),
            ],
            heading="Address",
        ),
        FieldRowPanel([FieldPanel("employer"), FieldPanel("aadhaar_last4")]),
        FieldRowPanel([FieldPanel("start_date"), FieldPanel("expiry_date")]),
        FieldPanel("show_in_directory"),
        FieldPanel("user"),
    ]

    class Meta:
        ordering = ["membership_number"]

    def __str__(self):
        return f"{self.membership_number}: {self.name}"

    @classmethod
    def next_number(cls):
        last = cls.objects.order_by("-membership_number").first()
        return (last.membership_number + 1) if last else 1


class Payment(models.Model):
    member = models.ForeignKey(
        Member, on_delete=models.CASCADE, related_name="payments"
    )
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="Amount (INR)"
    )
    paid_on = models.DateField()
    mode = models.CharField(max_length=10, choices=Application.PaymentMode.choices)
    reference = models.CharField(max_length=100, verbose_name="Transaction ID")
    covers = models.CharField(
        max_length=200,
        blank=True,
        help_text='What the payment is for, such as "Life membership".',
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    panels = [
        FieldPanel("member"),
        FieldRowPanel([FieldPanel("amount"), FieldPanel("paid_on")]),
        FieldRowPanel([FieldPanel("mode"), FieldPanel("reference")]),
        FieldPanel("covers"),
    ]

    class Meta:
        ordering = ["-paid_on"]

    def __str__(self):
        return f"₹{self.amount} on {self.paid_on} ({self.member.name})"


class Notification(models.Model):
    """An on-site notice, shown in the member portal or admin dashboard."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    url = models.CharField(max_length=500, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class EmailTemplate(models.Model):
    """Wording of an email the site sends. Uses Django template syntax:
    {{ name }}, {{ link }} and the other variables listed in the help text."""

    key = models.SlugField(unique=True, editable=False)
    description = models.CharField(max_length=255, editable=False)
    variables = models.CharField(max_length=255, editable=False, blank=True)
    subject = models.CharField(max_length=200)
    body = models.TextField()

    panels = [FieldPanel("subject"), FieldPanel("body")]

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return self.description
