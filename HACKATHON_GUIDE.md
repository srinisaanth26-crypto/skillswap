# SkillSwap Nexus — Hackathon presentation guide

## Problem and solution

Students often have complementary skills, but do not know who can teach them. Paid courses can be expensive and individual learning may lack practical peer support. SkillSwap lets students list what they know, discover compatible partners, exchange requests and coordinate sessions. The platform supports collaborative learning without fees.

## Architecture

```text
Browser (HTML + CSS + JavaScript)
         |   JSON HTTP API / session cookie
         v
Python ThreadingHTTPServer (app.py)
         |   parameterized SQL + transactions
         v
SQLite: users, skills, sessions, swaps, messages
```

### Database relationships

- `users`: one row per student, with a salted password hash.
- `skills`: many skills per user; each skill has a teach/learn flag and category.
- `sessions`: server-side sessions; only a hash of each session token is stored.
- `swaps`: sender, receiver, offered skill, requested skill, status and completion flags.
- `messages`: many messages per swap, each tied to a sender.

Foreign keys connect related rows. SQL placeholders protect user-supplied values from SQL injection. The two completion flags are updated inside a transaction.

### Matching algorithm (explain this to judges)

For each other student, calculate two intersections:

1. Skills I want to learn ∩ skills the other student teaches.
2. Skills I teach ∩ skills the other student wants to learn.

Each nonempty intersection adds 50 points. Therefore a mutual match scores 100, a one-direction match scores 50, and no exact overlap scores 0. Sort descending. This is an explainable recommendation algorithm, not machine learning and not a probability of success.

Example: Alex teaches Python and wants UI/UX Design; Ananya teaches UI/UX Design and wants Python. Both intersections are nonempty, so the score is 100%.

### Exchange lifecycle

```text
Request sent (pending)
   |-- receiver declines -> declined
   |-- sender cancels    -> cancelled
   `-- receiver accepts  -> accepted
           |-- both participants exchange messages
           `-- both confirm completion -> completed
```

## 5-minute live demo

1. **0:00–0:45 — Introduce the problem.** Show the animated sign-in screen and click Explore demo account.
2. **0:45–1:30 — Discovery.** Explain the six-face CSS 3D core, dashboard and 100% reciprocal matches. Search for Ananya.
3. **1:30–2:15 — Request.** Offer Python in return for UI/UX Design. Send the request and show the pending status.
4. **2:15–3:15 — Acceptance.** Sign out. Sign in as Ananya (`ananya@skillswap.local`, `DemoSwap2026!`). Open My exchanges, accept and send a message. Confirm completion.
5. **3:15–4:00 — Completion.** Sign out and enter Alex's demo account again. Open My exchanges, view the message, and confirm completion. Show the dashboard completed count.
6. **4:00–5:00 — Source code.** Open `app.py`, find `match_score`, then show the database schema and the JavaScript API helper. Open `style.css` and find `@keyframes core-spin`. Run the integration tests if time allows.

If requests already exist from practice, reset the demo database as described in README before judging. This deletes local practice data.

## API overview

| Method and path | Purpose |
|---|---|
| GET /api/health | Server and database status |
| POST /api/register, /api/login, /api/demo | Create or sign in to an account |
| POST /api/logout | End session |
| GET /api/me | Current profile |
| POST /api/profile | Update profile |
| GET /api/discover | Retrieve ranked students |
| POST /api/skills | Add skill |
| DELETE /api/skills/:id | Remove own skill |
| GET /api/swaps | List own exchanges |
| POST /api/swaps | Send request |
| POST /api/swaps/:id/action | Accept, decline, cancel, complete |
| GET or POST /api/swaps/:id/messages | Read or send participant messages |

## Viva questions and simple answers

**What is SkillSwap?** A student skill exchange platform where people teach and learn from each other without fees.

**What technologies did you use?** HTML, CSS, JavaScript, Python and SQLite. The backend uses Python's standard library HTTP server.

**How does your website look 3D?** CSS perspective, preserve-3d and rotate transforms create six cube faces in 3D space. CSS keyframes animate the cube and skill cards.

**How do you find a match?** Compare teach and learn skill sets in both directions. Each matching direction contributes 50 points.

**Is your matching algorithm AI?** No. It is an explainable rule-based recommendation algorithm. Semantic matching using ML is a future enhancement.

**Where is the data stored?** In a SQLite database on the server. The data persists after restarting the app.

**Why SQLite?** It is lightweight, file-based and easy to run on a laptop without a separate database server.

**How are passwords stored?** With PBKDF2-HMAC-SHA256, a random salt and 240,000 iterations. Plain-text passwords are not stored.

**Can any student read private messages?** No. The server checks whether the logged-in student is a participant in the exchange before reading or sending messages.

**What if one student confirms completion?** The exchange remains accepted. Both participants must confirm to change the status to completed.

**What is the innovation?** The project combines reciprocal matching, free peer learning, a complete exchange lifecycle and a topic-focused 3D interface. These are project features, not a claim of worldwide novelty.

**What would you improve?** Verified college email, semantic matching, availability scheduling, moderation, real-time messaging and secure deployment.

## Team preparation

Make sure every member runs the project, understands the code, practices the demo and can explain their own contributions. Follow your hackathon's rules about AI-assisted code and disclose assistance where required. Do not present generated code as independently authored if that is not true.
