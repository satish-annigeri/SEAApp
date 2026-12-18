# SEA-India website and members app

The website of the Structural Engineers' Association – India, built with
[Wagtail](https://wagtail.org/) (a CMS on Django). Admins edit pages and menus
in the Wagtail admin, writing page content in Markdown. The members app
(applications, membership status and notifications) will be added to the
same project.

- Python 3.13, managed with [uv](https://docs.astral.sh/uv/)
- Wagtail 7.4 LTS on Django 5.2 LTS
- SQLite database
- Deployed to a Linux VPS with nginx and gunicorn: see [DEPLOY.md](DEPLOY.md)

## Run it on your computer

1. Install uv: <https://docs.astral.sh/uv/getting-started/installation/>
2. Get the code and install the dependencies:

   ```sh
   git clone https://github.com/satish-annigeri/SEAApp.git
   cd SEAApp
   uv sync
   ```

3. Create your settings file, then set `DJANGO_SECRET_KEY` in it to any long random string:

   ```sh
   cp .env.example .env
   ```

4. Create the database, copy in the pages of the old sea-india.org site,
   create an admin account, then start the site:

   ```sh
   uv run python manage.py migrate
   uv run python manage.py import_current_site
   uv run python manage.py createsuperuser
   uv run python manage.py runserver
   ```

   `import_current_site` runs once, on an empty site. To start again from
   the old site's content, run it with `--force`, which deletes the
   existing pages first.

5. Open <http://localhost:8000/> for the site and <http://localhost:8000/admin/> for the admin.

## Editing pages and menus

- Add pages in the admin under **Pages**. The page types are:
  - *Standard page*: a title, an optional one-line intro and a Markdown body.
  - *Events section* (one only): holds *Event* pages and shows them under
    Upcoming Events and Past Events. An event moves to Past Events by
    itself once its date has gone by.
  - *Document library*: files to download, grouped under headings.
  - *Committee page*: names and positions, such as the Management Committee.
  - *News section* and *News item*, for announcements.
- In Markdown, link to another page with `[text](page:12)`, to a document
  with `[text](doc:3)`, and show an image with
  `![description](image:5,filter=width-400)`. The number is the item's ID,
  shown in the browser's address bar when you edit it in the admin.
- To show a page in the main menu, tick **Show in menus** on its *Promote*
  tab. Pages placed under it, with the same box ticked, form its sub-menu.
- Reorder menu items by reordering the pages in the page explorer.
- The organisation name, tagline and contact details in the footer are under
  **Settings → Site details**.

## Membership

- Applicants apply at `/apply/`. They confirm their email address, then the
  application waits for the committee in the admin under **Membership →
  Applications**.
- Each of the three committee members records a vote. Once all three have
  voted, the President approves or rejects. By default one reject vote
  blocks approval; this and the grace period are under **Settings →
  Membership settings**.
- Approval creates the member record, numbers it, records the payment and
  emails the member a link to set a password. Members log in at
  `/account/login/` (the same page admins use) to see their status,
  payments and notifications.
- Applicants' documents are stored in `private_media/`, outside the public
  media folder, and only admins with a membership role can open them.
- The wording of every email is editable under **Membership → Email
  templates**.
- `uv run python manage.py membership_daily` updates statuses and sends
  reminders; the server runs it every morning.

To try the review flow locally, create admin accounts for the committee
and the President and add them to the groups of those names under
**Settings → Users**. Emails are printed in the terminal running
`runserver`.

## Accounts and roles

Each person has **one account** and logs in on the one login page,
`/account/login/`, with their email (or username) and password. The admin
sends people there too.

What a person can do comes from that account:

| Role | Comes from |
| --- | --- |
| Member | a member record linked to the account |
| Content editor | a group with page permissions (e.g. Wagtail's *Editors*) |
| Application committee | the *Application committee* group |
| President | the *President* group |
| Membership secretary | the *Membership secretary* group |
| Site administrator | the superuser box on the account |

- To give a member an admin role, edit **their existing account** under
  **Settings → Users** and add the group. Don't make a second account: the
  users screen refuses an email another account already uses.
- When the President approves someone whose email already has an account
  (an admin, say), the membership is linked to that account.
- People with more than one role choose one after logging in and can
  switch at any time: from the menu with their name at the top of the
  public site, or from **Switch role** in the admin menu. Switching only
  changes where they land; their permissions stay the same.

If someone already has two accounts with the same email (made before this
change), merge them. On Windows (PowerShell), in the project folder:

```powershell
uv run python manage.py merge_duplicate_accounts          # shows what it would do
uv run python manage.py merge_duplicate_accounts --apply  # does it
```

It keeps the account with admin access (so its password stays) and moves
the membership, groups, notifications, votes and page history onto it. If
both accounts have a member record, it leaves that email alone for you to
sort out in **Membership → Members**.

## Sign in with Google

Besides email and password, people can use **Continue with Google** on the
login page and on the application form. It is only another way of proving
who they are:

- Google must confirm the email address, or the login is refused.
- If an account already uses that email (an admin, or a member), the Google
  login is linked to that account. No second account is made, and its
  password and groups stay as they are.
- Otherwise a new plain account is made, with no groups, no admin access and
  no roles. Roles still come only from the table above.
- Someone who applies while logged in with Google applies with that email
  and skips the "confirm your email" step (Google has already confirmed it).
  Their account shows the application under **My applications**, and the
  membership is linked to it when the President approves it.

The button only appears once `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`
are set in `.env`.

### Getting the Google credentials

Do this once with the association's Google account (not a personal one, so
that it stays with SEA-India).

1. Go to <https://console.cloud.google.com/>, and create a project, for
   example *SEA-India website*.
2. **Google Auth Platform → Branding** (older consoles: **APIs & Services →
   OAuth consent screen**): app name *SEA-India*, a support email, the logo
   if you like, home page `https://sea-india.org`, and under **Authorised
   domains** add `sea-india.org`.
3. **Audience**: choose **External**, then **Publish app** so that anyone
   with a Google account can use it (while it is in *Testing*, only the test
   users you list can log in). The site only asks for name and email
   (`openid`, `profile`, `email`), so Google does not need to review it.
4. **Clients → Create client** (older consoles: **Credentials → Create
   credentials → OAuth client ID**), type **Web application**, name
   *SEA-India website*.
5. Under **Authorised redirect URIs** add exactly these (with the trailing
   slash):

   | Where | Redirect URI |
   | --- | --- |
   | Your computer | `http://localhost:8000/auth/google/login/callback/` |
   | Your computer | `http://127.0.0.1:8000/auth/google/login/callback/` |
   | The live site | `https://sea-india.org/auth/google/login/callback/` |
   | The live site | `https://www.sea-india.org/auth/google/login/callback/` |

   **Authorised JavaScript origins** can stay empty.
6. Create it, then copy the **Client ID** and **Client secret** into `.env`:

   ```ini
   GOOGLE_CLIENT_ID=1234567890-abc.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=GOCSPX-...
   ```

   Restart the site (`uv run python manage.py runserver` on your computer,
   `sudo systemctl restart seaapp` on the server). Keep the secret out of
   git, emails and chats; if it leaks, make a new one in the same screen.

If Google shows *redirect_uri_mismatch*, the address in the error must be
added to step 5 exactly as shown. You can use the same client on your
computer and on the server, or make a second client for testing.

## Secrets

All secrets and per-server settings go in `.env`, which git ignores. Never
commit it. `.env.example` lists every setting with a placeholder.

## Checks

```sh
uv run pytest            # tests
uv run ruff check .      # lint
uv run ruff format .     # format
```

GitHub Actions runs the lint, a missing-migrations check and the tests on
every push and pull request.
