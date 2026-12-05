# PRIDE v2 on istage (separate from the prototype)

| | Prototype (unchanged) | v2 |
|---|---|---|
| Link | https://istage.indevconsultancy.com/bbc-ma/prototype/ | https://istage.indevconsultancy.com/bbc-ma/pride/ |
| Web folder | `/var/www/html/istage.indevconsultancy.com/new/bbc-ma/prototype/` | `/var/www/html/istage.indevconsultancy.com/new/bbc-ma/pride/` |
| API | `~/pride-api`, port 8010 | `~/pride-v2-api`, port 8011 |
| Database | SQLite file in `~/pride-api` | MariaDB database `pride_v2` |
| Deploy | `deploy-istage.sh` | `deploy-istage-v2.sh` |
| App | v2.1, "Waste Collection" | v3.0, "Waste Collection v2", for agencies and collectors (installs beside v2.1) |

Nothing in the v2 files points at the prototype's folder, port, API directory or cron lines.

## 1. Create the database (once, on istage)

Sign in to MariaDB on istage as an administrator and run this, with a new password
of letters and numbers (no symbols, so it needs no escaping in the URL):

```sql
CREATE DATABASE pride_v2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'pride_v2'@'localhost' IDENTIFIED BY 'NEW_PASSWORD';
CREATE USER 'pride_v2'@'127.0.0.1' IDENTIFIED BY 'NEW_PASSWORD';
GRANT ALL PRIVILEGES ON pride_v2.* TO 'pride_v2'@'localhost';
GRANT ALL PRIVILEGES ON pride_v2.* TO 'pride_v2'@'127.0.0.1';
```

## 2. Give the v2 API its database (once, on istage)

```bash
mkdir -p ~/pride-v2-api
printf 'DATABASE_URL=mysql+pymysql://pride_v2:NEW_PASSWORD@127.0.0.1:3306/pride_v2?charset=utf8mb4\n' > ~/pride-v2-api/.env
chmod 600 ~/pride-v2-api/.env
```

The deploy never uploads or overwrites this file. The sign-in key (`.jwt_secret`) is made
on first start and kept the same way.

## 3. Deploy (from the Mac, every time)

```bash
bash prototype/deploy/deploy-istage-v2.sh
```

The script first checks the server and stops, changing nothing, if port 8011 is taken
by something else. Without a `DATABASE_URL` in `.env`, v2 runs on its own SQLite file
(`~/pride-v2-api/pride.db`) until the MariaDB database is set up. On the first run it loads the sample data.
`--reset-data` reloads the sample data later.

It ends by checking the v2 page, the v2 API and that the prototype still answers.

## Road routes and the Bengaluru map (routing service)

v2 passes `/bbc-ma/pride/api/routing/*` through to a separate routing service on the same server:
`~/pride-routing`, port 8002, with its own cron lines. It runs the open-source Valhalla engine on
OpenStreetMap road data for Karnataka and serves the Bengaluru map file. See `prototype/routing/README.md`.

```bash
bash prototype/deploy/deploy-istage-routing.sh             # upload the code; build the data if missing
bash prototype/deploy/deploy-istage-routing.sh --rebuild   # also fetch fresh map data (monthly is plenty)
```

The v2 deploy does not touch it. If the routing service is down, v2 still works; route requests answer
"The routing service is not running".

## Links after deploy

- Web MIS: https://istage.indevconsultancy.com/bbc-ma/pride/ (super admin `admin` / `admin123`; power users `meera`, `arjun` / `power123`; sample data)
- Household's WhatsApp (simulator; the OTP shows here): https://istage.indevconsultancy.com/bbc-ma/pride/whatsapp
- Android app 3.0, for agencies and collectors: https://istage.indevconsultancy.com/bbc-ma/pride/downloads/PRIDE-App-v3.0.apk
  (agencies `naresh`, `priya`, `ravi` / `123456`; collectors by first name, such as `shravan`, `lakshmamma` / `123456`).
  The older link `downloads/PRIDE-Partner-App-v2.2.apk` gives the same file.
- API docs: https://istage.indevconsultancy.com/bbc-ma/pride/api/docs

Nothing is sent by SMS since v3 (22 Nov 2026); the SMS simulator is gone.

Backups from before v3 are on istage in `~/backups/` (`pride-v2-before-v3-2026-11-22.sql.gz`, plus the code and web folder).

## Rebuilding the app for istage

```bash
cd mobile-flutter
PRIDE_APP_SUFFIX=.v2 PRIDE_APP_NAME="Waste Collection v2" \
  flutter build apk --release --dart-define=API_URL=https://istage.indevconsultancy.com/bbc-ma/pride
cp build/app/outputs/flutter-apk/app-release.apk ../PRIDE-App-v3.0.apk
```


## Removing v2 (leaves the prototype as it is)

```bash
crontab -l | grep -v pride-v2-api/start.sh | crontab -
pkill -f "uvicorn app.main:app --host 127.0.0.1 --port 8011"
rm -rf ~/pride-v2-api /var/www/html/istage.indevconsultancy.com/new/bbc-ma/pride
```

Then drop the database: `DROP DATABASE pride_v2; DROP USER 'pride_v2'@'localhost'; DROP USER 'pride_v2'@'127.0.0.1';`
