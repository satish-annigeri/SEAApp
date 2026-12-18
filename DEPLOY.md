# Deploying to the VPS

These steps set up the site on a Debian or Ubuntu VPS. Commands starting with
`sudo` run as an administrator; the rest run as the `seaapp` user.

Server layout:

| Path | Holds |
| --- | --- |
| `/srv/seaapp/app` | The code (a git checkout) and `.env` |
| `/srv/seaapp/data/db.sqlite3` | The database |
| `/srv/seaapp/media` | Uploaded images and documents |
| `/srv/seaapp/private_media` | Applicants' documents (never served by nginx) |
| `/srv/seaapp/static` | CSS and JavaScript collected for nginx |
| `/srv/seaapp/backups` | Nightly backups |

## 1. Prepare the server

```sh
sudo apt update && sudo apt install -y nginx git python3 certbot python3-certbot-nginx
sudo adduser --disabled-password --gecos "" seaapp
sudo mkdir -p /srv/seaapp/{data,media,private_media,static,backups}
sudo chown -R seaapp:www-data /srv/seaapp
sudo chmod 750 /srv/seaapp/data /srv/seaapp/private_media /srv/seaapp/backups
```

## 2. Install uv and the code (as seaapp)

```sh
sudo -iu seaapp
curl -LsSf https://astral.sh/uv/install.sh | sh
git clone https://github.com/satish-annigeri/SEAApp.git /srv/seaapp/app
cd /srv/seaapp/app
uv sync --frozen --no-dev
```

## 3. Create the .env file

```sh
cp .env.example .env
chmod 600 .env
nano .env
```

Set at least these values:

```ini
DJANGO_SETTINGS_MODULE=seaapp.settings.production
DJANGO_SECRET_KEY=<a long random string>
DJANGO_ALLOWED_HOSTS=sea-india.org,www.sea-india.org
DJANGO_CSRF_TRUSTED_ORIGINS=https://sea-india.org,https://www.sea-india.org
DATABASE_URL=sqlite:////srv/seaapp/data/db.sqlite3
DJANGO_STATIC_ROOT=/srv/seaapp/static
DJANGO_MEDIA_ROOT=/srv/seaapp/media
DJANGO_PRIVATE_MEDIA_ROOT=/srv/seaapp/private_media
WAGTAILADMIN_BASE_URL=https://sea-india.org
EMAIL_URL=smtp+tls://USER:PASSWORD@smtp.example.com:587
DEFAULT_FROM_EMAIL=SEA-India <noreply@sea-india.org>
DJANGO_ADMIN_EMAILS=you@example.com
# Optional: "Continue with Google" (see README.md, "Sign in with Google")
GOOGLE_CLIENT_ID=<client id>
GOOGLE_CLIENT_SECRET=<client secret>
```

Generate the secret key with:

```sh
uv run python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```

## 4. Set up the database

```sh
uv run --no-dev python manage.py migrate
uv run --no-dev python manage.py collectstatic --noinput
uv run --no-dev python manage.py import_current_site
uv run --no-dev python manage.py createsuperuser
exit
```

## 5. Start the site with systemd and nginx

```sh
cd /srv/seaapp/app/deploy
sudo cp seaapp.service seaapp.socket seaapp-backup.service seaapp-backup.timer seaapp-daily.service seaapp-daily.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now seaapp.socket seaapp.service seaapp-backup.timer seaapp-daily.timer

sudo cp nginx-seaapp.conf /etc/nginx/sites-available/seaapp
sudo ln -s /etc/nginx/sites-available/seaapp /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Edit `server_name` in `/etc/nginx/sites-available/seaapp` first if the host
name is not sea-india.org (for example, a staging address).

## 6. Turn on HTTPS

```sh
sudo certbot --nginx -d sea-india.org -d www.sea-india.org
```

Once HTTPS works, set `DJANGO_SECURE_HSTS_SECONDS=31536000` in `.env` and
run `sudo systemctl restart seaapp`.

## Updating the site

Let the seaapp user reload the service without a password:

```sh
echo "seaapp ALL=(root) NOPASSWD: /usr/bin/systemctl reload seaapp" | sudo tee /etc/sudoers.d/seaapp
```

Then, after changes are merged on GitHub:

```sh
sudo -iu seaapp /srv/seaapp/app/deploy/update.sh
```

## Membership roles

The site creates three groups. In the admin, open **Settings → Users**, edit
each admin and tick their group:

| Group | Who | Can |
| --- | --- | --- |
| Application committee | The three committee members | Review applications, ask applicants for more information, vote |
| President | The President | Approve or reject once all committee votes are in; change membership settings |
| Membership secretary | Whoever keeps the records | Add and edit members and payments, edit categories and email wording |

Email must work (`EMAIL_URL` in step 3 above) before applications go live, because
applicants confirm their address by email.

## Daily membership upkeep

`seaapp-daily.timer` runs `manage.py membership_daily` at 07:00. It reminds
Student members whose membership ends within 30 days, marks memberships
Lapsed the day after they end, marks them Removed once the 120-day grace
period is over, and on Mondays emails admins a summary. Both periods can
be changed under **Settings → Membership settings**.

## Backups

`seaapp-backup.timer` runs `deploy/backup.py` at 02:30 every night. It makes
a consistent copy of the database and a compressed copy of the media and private_media folders
in `/srv/seaapp/backups`, and keeps 14 days.

Copy the backups off the server too, for example with a nightly `rsync` or
`rclone` to another machine or cloud storage. A backup kept only on the VPS
is lost along with the VPS.

To restore: stop the site (`sudo systemctl stop seaapp`), copy a
`db_*.sqlite3` file to `/srv/seaapp/data/db.sqlite3`, unpack the matching
`media_*.tar.gz` into `/srv/seaapp`, then start the site again.

## Logs

```sh
sudo journalctl -u seaapp -f          # the site
sudo journalctl -u seaapp-backup      # backups
sudo tail -f /var/log/nginx/error.log # nginx
```
