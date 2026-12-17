from django.db import migrations

CATEGORIES = [
    {
        "name": "Life",
        "slug": "life",
        "applicant_type": "individual",
        "is_student": False,
        "fee": 10000,
        "duration": "lifetime",
        "eligibility": "Postgraduate degree in structural engineering (or allied programs) "
        "from a recognized University/Institute.",
        "sort_order": 1,
    },
    {
        "name": "Student",
        "slug": "student",
        "applicant_type": "individual",
        "is_student": True,
        "fee": 500,
        "duration": "enrolment",
        "eligibility": "Students enrolled in a postgraduate structural engineering (or allied) "
        "program in a recognized University/Institute.",
        "sort_order": 2,
    },
    {
        "name": "Institutional",
        "slug": "institutional",
        "applicant_type": "institution",
        "is_student": False,
        "fee": 25000,
        "duration": "lifetime",
        "eligibility": "Organisation/Institution employing postgraduate structural engineers.",
        "sort_order": 3,
    },
]

GROUPS = {
    "Application committee": [
        ("wagtailadmin", "access_admin"),
        ("membership", "review_application"),
        ("membership", "view_member"),
        ("membership", "view_payment"),
    ],
    "President": [
        ("wagtailadmin", "access_admin"),
        ("membership", "decide_application"),
        ("membership", "view_member"),
        ("membership", "view_payment"),
        ("membership", "change_membershipsettings"),
    ],
    "Membership secretary": [
        ("wagtailadmin", "access_admin"),
        ("membership", "view_member"),
        ("membership", "add_member"),
        ("membership", "change_member"),
        ("membership", "view_payment"),
        ("membership", "add_payment"),
        ("membership", "change_payment"),
        ("membership", "view_membershipcategory"),
        ("membership", "change_membershipcategory"),
        ("membership", "view_emailtemplate"),
        ("membership", "change_emailtemplate"),
    ],
}


def forwards(apps, schema_editor):
    from django.contrib.auth.management import create_permissions

    # Permissions are normally created after all migrations; make them now so
    # the groups below can use them.
    for app_config in apps.get_app_configs():
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0)
        app_config.models_module = None

    MembershipCategory = apps.get_model("membership", "MembershipCategory")
    for spec in CATEGORIES:
        MembershipCategory.objects.get_or_create(slug=spec["slug"], defaults=spec)

    from membership.notify import DEFAULTS

    EmailTemplate = apps.get_model("membership", "EmailTemplate")
    for key, spec in DEFAULTS.items():
        EmailTemplate.objects.get_or_create(key=key, defaults=spec)

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    for name, perms in GROUPS.items():
        group, _ = Group.objects.get_or_create(name=name)
        for app_label, codename in perms:
            group.permissions.add(
                Permission.objects.get(content_type__app_label=app_label, codename=codename)
            )


class Migration(migrations.Migration):
    dependencies = [
        ("membership", "0001_initial"),
        ("wagtailadmin", "0001_create_admin_access_permissions"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
