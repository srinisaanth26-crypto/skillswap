# SkillSwap NEXUS — administrator console

This optional console is separate from student accounts. It uses the same database, is disabled unless a strong administrator password is configured, and does not display student passwords or private messages.

## Mac / local setup

From the project folder:

```sh
read -rs "SKILLSWAP_ADMIN_PASSWORD?Enter a unique admin password (16+ characters): "
echo
export SKILLSWAP_ADMIN_PASSWORD
python3 app.py
```

These commands are for the default macOS zsh shell. Use a long, unique random password. Open http://127.0.0.1:8000/admin and sign in with it. Do not share the password with student users. The local HTTP server is not suitable for admin use over a public or untrusted network.

## Render setup

Once the changes are reviewed and merged, open the existing SkillSwap web service in Render, then Environment. Add the secret environment variable SKILLSWAP_ADMIN_PASSWORD with a unique, random password at least 16 characters long. Save and deploy the updated branch (normally main). Append /admin to the actual HTTPS service URL. No separate database or paid service is required. Never commit the password or DATABASE_URL to GitHub. Change the admin password in Render to revoke existing admin sessions; each session also expires after one hour.

The initial migration adds three tables for suspended accounts, admin sessions and moderation records without deleting student data. The dashboard displays total counts, the latest 200 students and exchanges, and the latest 100 audit entries. Search filters the loaded student list. The administrator can suspend/restore students and cancel active exchanges; suspension revokes student sessions, prevents future logins and hides students from discovery. Existing exchange records are preserved. Cancelled exchanges cannot be reopened. Private messages and password hashes are not displayed. The console uses an independent HttpOnly SameSite cookie, secure over public HTTPS, with limited login attempts. It is a single-admin hackathon pilot; production use requires individual administrator identities, MFA, scalable abuse protection, privacy review and monitoring.

## Verification

Run:

```sh
python3 -m unittest discover -s tests -v
```

The new integration test checks disabled mode, access controls, login, session revocation, restoration, exchange cancellation, audit and logout. Test execution and actual PostgreSQL/Render deployment must be verified before public use.
