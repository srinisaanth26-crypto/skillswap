# Render Cloud Edition

See [RENDER_SETUP.md](RENDER_SETUP.md) for public deployment. Render uses PostgreSQL; local runs use SQLite.

# SkillSwap Nexus

**Trade skills. Grow together.** A campus peer-to-peer learning platform built for a college hackathon. Students exchange knowledge without paying for tuition: one student can teach Python while another teaches UI/UX design.

## Quick start (Mac, Windows, Linux)

Requires Python 3.9 or newer and a modern browser. No pip installs, npm, external API keys, or internet connection are required.

1. Extract the ZIP. Open the `SkillSwap_Nexus` folder in VS Code (File → Open Folder).
2. Open Terminal → New Terminal in VS Code.
3. Run `python3 app.py` (on Windows, use `py app.py` if python3 is unavailable).
4. Open `http://127.0.0.1:8000` in your browser. Do not open index.html directly.
5. Click **Explore demo account**, or create your own account.
6. Press Ctrl+C in the terminal to stop the server.

If port 8000 is already in use, run `python3 app.py --port 8080` and open `http://127.0.0.1:8080`.

### Demo accounts (fictional, for local judging only)

| Student | Email | Password |
|---|---|---|
| Alex Morgan | demo@skillswap.local | DemoSwap2026! |
| Ananya Rao | ananya@skillswap.local | DemoSwap2026! |

Other fictional profiles are seeded for discovery, but their accounts do not have shared passwords. Create your own accounts to exchange with real teammates. The data directory and SQLite database are generated automatically. To reset the demonstration, stop the server and delete the `data` directory **only if you are willing to lose all saved accounts and exchanges**. The next run recreates the sample data.

## Working features

- Registration, sign-in, sign-out, password hashing and expiring sessions.
- User profiles and editable teaching/learning skill lists.
- Student discovery, keyword search, category and match filters.
- Explainable reciprocal skill matching (rule-based, not a trained AI model).
- Skill exchange requests: send, accept, decline, cancel.
- Private exchange messages (refresh manually; not a WebSocket chat).
- Dual confirmation: an exchange is completed only after both participants confirm.
- Dashboard counters backed by SQLite, not hardcoded totals.
- Responsive dark navy/mint UI with a rotating six-face CSS 3D knowledge cube, orbit graphics, floating skill cards and reduced-motion support.

## Project structure

```text
SkillSwap_Nexus/
├── app.py                   # Python HTTP server, validation, SQL and match logic
├── static/
│   ├── index.html           # Accessible HTML shell
│   ├── style.css            # Responsive design and CSS 3D animation
│   ├── app.js               # Page rendering, UI actions and API calls
│   └── favicon.svg          # Original swap icon
├── tests/
│   └── test_app.py          # HTTP integration tests with temporary database
├── README.md                # Setup and features
├── HACKATHON_GUIDE.md        # Architecture, walkthrough and viva preparation
└── data/                    # Auto-generated at runtime, not included in ZIP
```

## Testing

Run `python3 -m unittest discover -s tests -v`. The tests start their own server and database, so they do not alter your demonstration database. Four integration tests cover authentication, invalid requests, profile and skill management, ranking, ownership checks, duplicate requests, participant-only messaging, cancellation, decline and dual confirmation. JavaScript syntax was checked with Node.js; Node.js is not required for running the project.

The frontend workflow was exercised in Chromium using a test-only bridge to the real local HTTP backend because the sandbox browser blocked direct localhost navigation. The workflow passed with zero uncaught JavaScript errors and the 390px mobile layout had no horizontal overflow. The bridge is not included or needed when running the normal website. Direct browser networking on your Mac and Safari device testing have not been verified in this environment.

## Optional team demo on a trusted local Wi-Fi

For a private network only, run `python3 app.py --host 0.0.0.0 --port 8000`. On Mac, use `ipconfig getifaddr en0` to find the Wi-Fi address (if blank, check System Settings → Wi-Fi → Details). Teammates on the same Wi-Fi can visit `http://YOUR_MAC_IP:8000` if the firewall and network permit it. Use disposable accounts and passwords; HTTP traffic is not encrypted. Keep the default localhost mode for individual judging.

## Scope and limitations

This is a working local hackathon prototype, not a production service. The standard-library server is intentionally dependency-free for judging; it is not intended for direct internet exposure. Before a real campus rollout, replace the demo sign-in, remove sample accounts, add HTTPS, production hosting, email verification, rate limiting, moderation/reporting, privacy controls and backups. Skill matching uses exact case-insensitive skill names, not semantic AI. The 3D scene uses CSS transforms, not a 3D game engine. There are no paid features, real-time push messages or external integrations.

## Cross-device edition — one server, many devices

On the host Mac, use `python3 app.py --lan` instead of `python3 app.py`. The terminal prints a local URL and a detected network URL. You can also run `bash TEAM_DEMO.command` in this folder. The detected address follows the default IPv4 route, so on VPNs or computers with multiple network adapters, confirm the Wi-Fi address in System Settings. Use `ipconfig getifaddr en0` if that is the Wi-Fi interface.

1. Keep the server terminal open and the host Mac awake.
2. Connect all devices to the same trusted Wi-Fi (or a hotspot that permits device-to-device connections).
3. Open the printed network URL in Safari, Chrome, Edge or Firefox on the other devices. Do not use `127.0.0.1` on a different device.
4. Register a separate disposable account per student; the same database is shared by every connected device.
5. If access fails, check the Mac firewall and Wi-Fi client isolation; some college and guest networks block peer access. If port 8000 is occupied, use `python3 app.py --lan --port 8080` and the new printed URL.

Modern iOS/iPadOS Safari, Android Chrome, and desktop browsers are intended targets. Smaller-screen layout rules, touch-friendly controls, reduced-motion support and a dialog fallback are included. Older browsers and physical devices are not guaranteed compatible. No phone installation or Python installation on client devices is needed. A URL that works outside the local network requires separately configured secure hosting; this demo server is not a public production deployment.

Cross-device edition verification: all four HTTP integration tests passed again. Chromium viewport checks at 320, 390, 768 and 1440 CSS pixels passed for Overview, Discover, My exchanges, My skills and opening/closing a request dialog, with no horizontal document overflow or uncaught JavaScript errors. The 320px check simulated a missing native dialog API. Browser checks used a test bridge to the actual backend; they do not certify physical devices or native Safari.
