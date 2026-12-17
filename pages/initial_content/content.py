"""Content of the previous Quarto site (sea-india.org), copied on 17 December 2026.

Used once by `manage.py import_current_site` to fill a new site. After that,
edit the content in the Wagtail admin, not here.

Links inside Markdown use placeholders that the import replaces with Wagtail
links: {{page:about/history}} for a page (by its path below the home page),
{{doc:file.pdf}} for a document and {{image:file.png}} for an image, all
from the assets folder.
"""

HOME = {
    "title": "Welcome to Structural Engineers’ Association – India (SEA-India)",
    "seo_title": "SEA India",
    "intro": "Engineering Excellence. Professional Integrity. Public Safety.",
    "body": """\
The Structural Engineers’ Association – India (SEA-India) is a registered, non-profit professional organisation dedicated to advancing the science, practice, and profession of structural engineering in India. Established under the Karnataka Societies Registration Act, 1960, SEA-India serves as a common platform for structural engineers, academicians, researchers, consultants, industry professionals, government engineers, and students committed to excellence in engineering and public safety.

The Association promotes technical competence, ethical professional practice, continuous learning, knowledge sharing, research, innovation, and collaboration among all stakeholders involved in the planning, design, construction, maintenance, and rehabilitation of structures.

Through technical programmes, seminars, workshops, conferences, publications, standard operating procedures, and strategic collaborations, SEA-India strives to strengthen the structural engineering profession while contributing to a safer, more resilient, and sustainable built environment.
""",
}

DOCUMENTS = {
    # file name: title
    "SEA_Registration_certificate.pdf": "Registration Certificate",
    "SEA_official_Byelaws_Signed.pdf": "Bye Laws",
    "python_for_structural_engineers.pdf": "Python for Structural Engineers (slides)",
    "Form_LifeMembership_Fillable.pdf": "Life Membership Application Form",
    "Form_InstitutionalEnrolment_Fillable.pdf": "Institutional Membership Application Form",
}

IMAGES = {
    "sea_upi_qr.png": "SEA UPI QR Code",
}

# Each page: path below home, type, title and fields. Listed parents first,
# in menu order. "old" lists the old site's addresses for redirects.
PAGES = [
    # About ---------------------------------------------------------------
    {
        "path": "about",
        "type": "StandardPage",
        "title": "About",
        "old": ["/about.html"],
        "body": """\
Structural Engineers’ Association – India (SEA-India) is a professional body established to unite structural engineers across the country under a common platform for technical excellence, ethical practice, professional development, and service to society.

The Association recognises that structural engineers have a critical responsibility in safeguarding human life through safe, economical, durable, and sustainable structural systems. SEA-India therefore works towards enhancing professional competence through continuing education, technical interaction, research, publication, and collaboration with industry, academia, and government agencies.

The Association functions in accordance with its registered Bye-laws and is committed to transparency, accountability, inclusiveness, and good governance.
""",
    },
    {
        "path": "about/history",
        "type": "StandardPage",
        "title": "History",
        "old": ["/about/history.html"],
        "body": """\
SEA-India was established by a group of practicing structural engineers who recognised the need for a dedicated professional organisation representing structural engineers across India.

The Association was formally registered on 15 November 2025 under the *Karnataka Societies Registration Act, 1960*, with its registered office in Hubballi, Karnataka.

Since its inception, SEA-India has focused on building a credible professional institution that encourages knowledge sharing, technical excellence, ethical practice, continuing professional development, and constructive engagement with government, academia, and industry.

* [Registration Certificate]({{doc:SEA_Registration_certificate.pdf}})
* [Bye Laws]({{doc:SEA_official_Byelaws_Signed.pdf}})
""",
    },
    {
        "path": "about/vision",
        "type": "StandardPage",
        "title": "Vision",
        "old": ["/about/vision.html"],
        "body": """\
SEA-India aspires to build a vibrant, credible, and nationally respected community of structural engineering professionals committed to technical excellence, ethical practice, and meaningful contribution to society.

The Association believes that strong professional institutions are built through individual competence, collective responsibility, professional integrity, and sustained contribution by their members.
""",
    },
    {
        "path": "about/management-committee",
        "type": "CommitteePage",
        "title": "Management Committee",
        "old": ["/about/mc", "/about/mc.html"],
        "intro": """\
The Management Committee is responsible for providing strategic direction and ensuring effective administration of the Association in accordance with the registered Bye-laws.

The Committee oversees technical programmes, membership development, finance, publications, collaborations, and long-term institutional growth while maintaining transparency, accountability, and ethical governance.
""",
        "term": "Management Committee 2025-27",
        "members": [
            ("Dr. Satish Annigeri", "President"),
            ("Er. Aravind M. Galagali", "Vice President"),
            ("Dr. Anand M. Hunashyal", "Vice President"),
            ("Er. Asif Iqbal Danwad", "Secretary"),
            ("Er. Adarsh Gupta", "Joint Secretary"),
            ("Er. B. Mahesh", "Treasurer"),
            ("Er. N.S. Nadgir", "Member"),
            ("Dr. V.B. Patil", "Member"),
            ("Er. Naveen Bendigeri", "Member"),
            ("Er. Vinay Behere", "Member"),
            ("Er. Mahesh V. Patil", "Member"),
            ("Er. Sushama Hiremath", "Member"),
            ("Er. Vishal Laturkar", "Member"),
            ("Dr. Manu Hegde", "Member"),
            ("Er. Prashant M. Horakeri", "Member"),
        ],
    },
    {
        "path": "about/members",
        "type": "StandardPage",
        "title": "Members",
        "old": ["/about/members.html"],
        "body": """\
SEA-India comprises consulting structural engineers, government engineers, academicians, researchers, construction professionals, project management consultants, bridge engineers, industrial structural engineers, graduate engineers, and students working together to advance structural engineering and public safety.

### Institutional Members

1. S.G. Balekundri Institute of Technology, Belagavi
2. Gogte Institute of Technology, Belagavi
3. S.D.M. College of Engineering & Technology, Dharwad

### Life Members

| Membership Number | Name |
| --- | --- |
| 1 | Dr. Satish Annigeri |
""",
    },
    # Membership ----------------------------------------------------------
    {
        "path": "membership",
        "type": "StandardPage",
        "title": "Membership",
        "old": ["/membership.html"],
        "body": """\
## Membership Benefits

Membership provides access to a nationwide professional network dedicated to technical excellence, continuing professional development, knowledge sharing, publications, networking opportunities, leadership roles, and collaborative initiatives.

## Membership Categories

1. Life Membership
2. Student Membership
3. Institutional Membership

See details of the [membership categories]({{page:membership/categories}}).

## Applying for Membership

1. Choose your desired [membership category]({{page:membership/categories}}) and download the appropriate application form.
2. There are two ways to fill the form
    1. Fill the form electronically, insert your photograph and signature and save it in PDF format using your favourite PDF editing application (suggestion: [BentoPDF](https://www.bentopdf.com/edit-pdf)), **or**
    2. Print the blank application form, fill it by hand, affix your photograph and put your signature. Scan the filled application form and save it in PDF format.
3. Pay the required fees in any one of the following ways:
    1. **UPI:** Scan the QR code using any UPI app and complete the payment. Please note down the UPI transaction ID for future reference.
    2. **Bank Transfer:** Transfer the required amount to the following bank account and note down the transaction ID for future reference.
4. Scan the following documents and save them in a single PDF file:
    1. Your masters degree certificate
    2. Your Aadhar card
    3. Proof of payment of membership fee
5. Email the following PDF files prepared as above to SEA-India and send the application form in PDF format along with the PDF file

## Membership Fee Payment

### UPI QR Code

Scan the following QR code on your UPI app to make payment

![SEA QR Code]({{image:sea_upi_qr.png}},filter=width-300)

### Bank transfer using RTGS/NEFT

Use the following bank details to make payments:

* Bank: **State Bank of India**
* Branch: **Personal Banking Branch, Club Road, Hubballi**
* Type of Account: **Current Account**
* A/c Number: **44745115010**
* IFSC: **SBIN0004211**
""",
    },
    {
        "path": "membership/categories",
        "type": "StandardPage",
        "title": "Membership Categories",
        "old": ["/membership/categories.html"],
        "body": """\
SEA India offers the following categories of membership:

1. Life Membership
2. Student Membership
3. Institutional Membership

| Membership Category | Eligibility Requirements | Membership Fee | Duration |
| --- | --- | --- | --- |
| Life Membership | Postgraduate degree in structural engineering (or allied programs) from a recognized University/Institute | ₹10,000 | Lifetime |
| Student Membership | Students enrolled in a postgraduate structural engineering (or allied) program in a recognized University/Institute | ₹500 | Duration of enrolment in the postgraduate structural engineering (or allied) academic program |
| Institutional Membership | Organisation/Institution employing postgraduate structural engineers | ₹25,000 | Lifetime |

#### Note

1. A recognized University/Institute is an Indian University/Institute that is recognized by [UGC](https://www.ugc.gov.in/), or an Institution of National Importance (such as IIT, NIT, IIIT, etc.) or a foreign University recognized by the [Association of Indian Universities](https://aiu.ac.in/).
2. Student membership is restricted to the duration the student is enrolled in a postgraduate program in structural engineering.
3. A postgraduate program allied to structural engineering includes programs such as Industrial Structures, Computer Aided Design of Structures, Earthquake Engineering etc. whose curriculum includes predominantly structural engineering courses.
""",
    },
    {
        "path": "membership/apply",
        "type": "StandardPage",
        "title": "Applying for Membership",
        "old": ["/membership/apply.html"],
        "body": """\
1. Check the [types of memberships]({{page:membership/categories}}) and their respective requirements, fees and duration.
2. [Download]({{page:resources/downloads}}) the corresponding application form in fillable PDF format
3. Fill the application form in one of the following ways:
    1. Fill the PDF file using software such as Adobe Acrobat, BentoPDF or your favourite PDF form filling software
    2. Print the application form and affix your signature and a recent photograph
4. Scan an image of your postgraduate degree certificate
5. Scan an image of your Aadhar card
6. Email the application form along with scanned images/PDF files of your degree certificate, Aadhar card and payment proof to **sea.india.2025@outlook.com**

## Checklist for filling the form

* Photograph (if filling the print version of the form) or scanned image of your photograph (if filling the form electronically)
* Scanned copy of the filled and signed printed application form with photograph and signature or electronically filled application form
* Scanned copy of your postgraduate degree certificate
* Scanned image or PDF copy of your Aadhar card
* Scanned copy of your proof of payment

## Membership Fee Payments

### Bank payment by NEFT/RTGS

Following are the bank details to make payments:

* Bank: **State Bank of India**
* Branch: **Personal Banking Branch, Club Road, Hubballi**
* Type of Account: **Current Account**
* A/c Number: **44745115010**
* IFSC: **SBIN0004211**

### UPI QR Code payment

You can pay by UPI, Scan the QR code below and send the payment details generated by the UPI app

![UPI QR Code]({{image:sea_upi_qr.png}},filter=width-300)
""",
    },
    {
        "path": "membership/apply-online",
        "type": "LinkPage",
        "title": "Apply online",
        "link_url": "/apply/",
    },
    # Events --------------------------------------------------------------
    {
        "path": "events",
        "type": "EventIndexPage",
        "title": "Events",
        "old": ["/events.html"],
        "intro": """\
SEA-India organises technical seminars, workshops, conferences, webinars, panel discussions, site visits, student activities, research presentations, and Continuing Professional Development (CPD) programmes.

The Association aims to organise at least one technical programme every month, with every fourth programme as a full-day event and one major conference annually.
""",
        "upcoming_intro": "Stay informed about upcoming seminars, workshops, conferences, webinars, certification programmes, and networking events. Members are encouraged to participate actively and contribute technical papers and presentations.",
        "past_intro": "Browse our archive of previous events that showcase the Association’s commitment to technical excellence, professional development, collaboration, and lifelong learning.",
    },
    # Resources -----------------------------------------------------------
    {
        "path": "resources",
        "type": "StandardPage",
        "title": "Resources",
        "old": ["/resources.html"],
        "body": """\
* [Learning resources]({{page:resources/learning}})
* [Downloads]({{page:resources/downloads}})
""",
    },
    {
        "path": "resources/learning",
        "type": "StandardPage",
        "title": "Learning Resources",
        "old": ["/resources/learning.html"],
        "body": """\
Resources include technical articles, design guides, engineering papers, research publications, Standard Operating Procedures (SoPs), recorded webinars, presentations, design examples, codes, standards, and best-practice documents.

1. [Python Learning Support Group](https://plsg.netlify.app)
""",
    },
    {
        "path": "resources/downloads",
        "type": "DocumentLibraryPage",
        "title": "Downloads",
        "old": ["/resources/downloads.html"],
        "intro": "Download membership forms, Bye-laws, registration certificate, technical publications, newsletters, event brochures, circulars, annual reports, minutes of meetings, presentations, and other official documents.",
        "items": [
            # (heading, title, document file or None, description)
            (
                "Application forms in fillable PDF format",
                "Life Membership Application Form",
                "Form_LifeMembership_Fillable.pdf",
                "",
            ),
            (
                "Application forms in fillable PDF format",
                "Student Membership Application Form",
                None,
                "",
            ),
            (
                "Application forms in fillable PDF format",
                "Institutional Membership Application Form",
                "Form_InstitutionalEnrolment_Fillable.pdf",
                "",
            ),
            # The old site linked this item to the Python slides by mistake,
            # so it is listed without a file until the right one is uploaded.
            (
                "Presentation slides from technical events",
                "Seismic Analysis and Earthquake Resistant Design - Key Updates in IS1893:2025",
                None,
                "by Dr. Chethan K., UVCE, Bengaluru",
            ),
            (
                "Presentation slides from technical events",
                "Python for Structural Engineers",
                "python_for_structural_engineers.pdf",
                "by Dr. Satish Annigeri",
            ),
        ],
        "footer": """\
### Bureau of Indian Standards Codes

You can [register](https://standardsbis.bsbedge.com/BIS_Register), [login](https://standardsbis.bsbedge.com/BIS_Login) and download soft copies of IS codes on [BSB Edge](https://standardsbis.bsbedge.com/)
""",
    },
]

# Events, created under the Events page. The old site's event list had no
# page per event, so each event gets one now.
EVENTS = [
    {
        "title": "Inaugural Function",
        "start_date": "2025-12-20",
        "venue": "The President Hotel, Hubballi",
    },
    {
        "title": "Seismic Analysis and Earthquake Resistant Design – Key updates in IS1893:2025",
        "start_date": "2026-01-17",
        "speaker": "Dr. Chethan, UVCE, Bengaluru",
        "venue": "KLE Technological University, Hubballi",
    },
    {
        "title": "Python for Structural Engineers",
        "start_date": "2026-02-20",
        "speaker": "Dr. Satish Annigeri",
        "venue": "KLE Technological University, Hubballi",
        "slides": "python_for_structural_engineers.pdf",
    },
    {
        # The old site gives no date for this event.
        "title": "Unbonded Post-tensioned Slabs",
        "held": True,
        "speaker": "Er. D.L. Kulkarni",
        "venue": "S.G. Balekundri Institute of Technology, Belagavi",
    },
    {
        "title": "Soil-Pile-Structure Interaction Analysis",
        "start_date": "2026-04-11",
        "speaker": "Prof. G.R. Dodagoudar, IIT Madras",
        "venue": "KLE Technological University, Hubballi",
    },
    {
        "title": "SEA CON TECH-01",
        "start_date": "2026-05-22",
        "venue": "SDM College of Engineering & Technology, Dharwad",
    },
    {
        "title": "SEA India Member Engagement Forum",
        "start_date": "2026-07-04",
        "venue": "Oaks, Bailappanavar Nagar, Hubballi",
    },
    {
        # Held in August 2026; the exact date is still to be added.
        "title": "SEA India Discussion Forum on Professional Fees",
        "date_note": "August 2026",
        "held": True,
    },
]

OLD_HOME_PATHS = ["/index.html"]
OLD_EVENT_LIST_PATHS = {
    "/events/upcoming.html": "upcoming/",
    "/events/past.html": "past/",
}
