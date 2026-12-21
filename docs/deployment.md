# GitHub, Render, and Vercel deployment

This setup gives visitors one website link from Vercel. Vercel hosts React; Render hosts FastAPI and PostgreSQL.

## 1. Put the project on GitHub

Create an empty private repository on GitHub. From Git Bash at the project root:

~~~bash
git add .env.example .gitignore README.md requirements.txt compose.yaml backend docs frontend
git status --short
git commit -m "Prepare CreatorIQ deployment"
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin HEAD
~~~

Confirm `.env` is not listed by `git status`; it contains local settings and must not be pushed.

## 2. Create the Render database and API

1. In Render, create a PostgreSQL database. Keep the database and API in the same region.
2. Create a **Web Service** from the GitHub repository. Set **Root Directory** to `backend`, runtime to **Python**, build command to `pip install -r requirements.txt`, and start command to:

   ~~~bash
   alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ~~~

3. Set its health check path to `/health/ready`.
4. Add environment variables to the API service: `DATABASE_URL` = the database's **Internal URL**, `SECRET_KEY` = a new random value, and `APP_ENV=production`. Add YouTube/Meta/LinkedIn credentials if you want those integrations. The app converts Render's PostgreSQL URL format to the installed psycopg driver.
5. Deploy, then copy the API service URL, for example `https://creatoriq-api.onrender.com`.

## 3. Deploy the React site on Vercel

1. Import the same GitHub repository as a new Vercel project.
2. Set **Root Directory** to `frontend`; Vercel detects Vite. Set `VITE_API_BASE_URL` to `https://YOUR-API.onrender.com/api` in the Vercel project's Production environment.
3. Deploy. Vercel's `vercel.json` sends direct visits to app routes back to the React app.
4. Copy the Vercel site URL. This is the single link you share with visitors.

## 4. Connect the frontend, API, and OAuth providers

In the Render API service, set `FRONTEND_URL` to the Vercel URL and `CORS_ORIGINS` to that same URL, then redeploy.

OAuth callbacks default to the Render API service URL. The Settings page displays the exact callback for each provider. Register that callback in the provider console, then add the provider client ID and secret to the Render API service's **Environment** settings and redeploy. If you set a `*_REDIRECT_URI` variable explicitly, it must match the callback shown in Settings.

Provider credentials are optional. Until they are added, their cards show **SETUP** and connection buttons stay disabled.

To deliver production password-reset emails on Render Free, create a Resend account, verify a sending domain, and add `RESEND_API_KEY` plus `RESEND_FROM_EMAIL` to the Render API service's **Environment** settings. Redeploy the API after saving. `RESEND_FROM_EMAIL` must use the verified sender, for example `CreatorIQ <no-reply@your-domain.com>`. The API sends through Resend over HTTPS. SMTP remains available if your host and plan permit the selected SMTP port.

To let additional Google accounts connect YouTube while the OAuth app is in Testing, add them under Google Auth Platform → Audience → Test users. To allow public accounts, publish the app to In production and complete Google's requested verification for the YouTube scopes. CreatorIQ has no fixed YouTube channel ID; the person connecting authorizes the channel owned by their Google account.

To make a registered Render account an administrator, run `app.cli set-role` locally with the Render database's External URL in `DATABASE_URL`. The Git Bash commands and role check are in the README's **Check or create an administrator** section. Keep the database URL private.

## Notes

- The Render free web service sleeps after 15 minutes without traffic. The free Postgres database expires after 30 days, so use a persistent database plan for a long-running site.
- Production starts with a new database. Local SQLite users, analytics, revenue, and connected social accounts do not transfer; register accounts and reconnect social providers after deployment.
- Keep one API instance while in-process report schedules and revenue alerts are enabled.
