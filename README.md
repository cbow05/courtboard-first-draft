# Courtboard: Colin Bowers

A separate, deliberately simple pickleball league prototype. The full Courtboard app is unchanged.

## Hosted organizer account

The `admin-login` branch adds a Django server with a password-protected administrator workspace and shared PostgreSQL storage. Credentials are configured through Render environment variables; passwords are verified using Django password hashing. No password or database credential belongs in this repository.

Deploy the `render.yaml` Blueprint as a **Web Service**, named `courtboard-colin-bowers`, on Render's free plan. The existing static service cannot run this backend, and changing its display name does not change its original public subdomain.

Set `DATABASE_URL` to the existing Supabase PostgreSQL pooler URL. Strip any `supa`, `workaround`, or `pgbouncer` query parameters before supplying it to psycopg. Enter a newly chosen submission password as the private Render environment variable `ADMIN_PASSWORD`; the server hashes it in memory before verifying logins. An existing Django `ADMIN_PASSWORD_HASH` is also supported and takes precedence if both variables are present. `ADMIN_USERNAME` defaults to `colin`; Render generates a separate `SECRET_KEY` automatically. Keep it stable to preserve sessions. Password changes require a service restart or redeploy.

The start command creates only `courtboard_draft_workspace` and `courtboard_draft_login_limit`. Both tables have row-level security enabled without public API policies. It inserts a synthetic sample league only when the workspace does not already exist. It does not run migrations for the full application or alter its tables.

The intended URL is https://courtboard-colin-bowers.onrender.com/login/ once the Web Service is created and its deployment succeeds. A free Render Web Service may take time to wake after inactivity.

## Verification

Run `python test_server.py` after installing `requirements.txt`. These checks use mocked database connections and do not alter production data. Run `node --check app.js` for JavaScript syntax validation. After deployment, verify login, league creation, scores, standings, persistence after refresh, and sign-out against the live service.

## Features and limits

- Create leagues and fixed doubles teams.
- Generate one round robin, one match per pair, on a single court.
- Save and correct scores; standings update automatically.
- One shared administrator account, with CSRF-protected writes and a database-backed login throttle.
- Concurrent edits use revision checks to prevent silent overwrites.
- No assigned match dates/times, player accounts, or playoffs in this version.

Opening `index.html` directly remains an offline, account-free mode using local storage. Offline data does not automatically move to the hosted database.
