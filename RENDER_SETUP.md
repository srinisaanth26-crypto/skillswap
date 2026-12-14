# Deploy SkillSwap NEXUS on Render

1. Unzip the project. Create a GitHub repository named `skillswap-nexus` (private is fine). Upload the **contents** of this folder, including `render.yaml`, `requirements.txt`, `app.py`, `pg_adapter.py`, `cloud_wsgi.py` and the entire `static` folder, at the repository root. Never upload your local `data` directory, `.env` or credentials.
2. Sign in at https://dashboard.render.com/ and connect GitHub. Select New > Blueprint and choose the repository. The Blueprint creates a free Python web service and a free PostgreSQL database in Singapore and supplies DATABASE_URL automatically. Review the plans and confirm only free resources. Render allows one free Postgres instance per workspace; if one already exists, use a compatible existing database or choose another plan deliberately.
3. After deployment, use the exact onrender.com URL shown in the web service dashboard. Check `/api/health`: it should return status `ok` and database `PostgreSQL`. If the service fails, inspect its Logs tab.
4. Create two test accounts on separate devices. Add reciprocal teach/learn skills, send/accept a request, exchange messages and complete the swap. Verify that the accounts remain after a service restart. Public demo credentials are intentionally disabled.

Free web services sleep after 15 idle minutes and can take about a minute to wake. Free Render PostgreSQL expires after 30 days; export data or arrange a replacement before expiration. Use fictional test data and do not use this pilot for sensitive information. Existing local SQLite users are not automatically migrated. The PostgreSQL adapter and deployment configuration have been prepared but not live-tested; four local SQLite integration tests passed. Local use remains `python3 app.py` (no dependencies needed when DATABASE_URL is unset).

Manual Web Service settings if not using Blueprint:
- Runtime Python; plan Free; region Singapore (same as database).
- Build: `pip install -r requirements.txt`
- Start: `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 60 cloud_wsgi:application`
- Health check: `/api/health`
- Environment: `DATABASE_URL` = internal connection URL of your Render PostgreSQL database. Do not expose this URL publicly. `SKILLSWAP_PUBLIC=1`.

Official references: https://render.com/docs/free and https://render.com/docs/infrastructure-as-code
