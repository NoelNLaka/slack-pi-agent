# Slack Pi Agent

Self-contained Slack coding agent (Socket Mode). **No Redis / bridge / Evolution.**

```
@mention in Slack ──(Socket Mode websocket)──▶ this service
   ─ allow-list check (Slack user IDs)
   ─ run pi coding agent in /workspace (clone of target repo)
   ─ commit → push branch → open PR  (PR-only by default)
   ─ reply in the Slack thread: summary + GitHub PR link (+ live link)
```

Socket Mode means this needs **no public URL** — it dials out to Slack.

## Slack app setup (one time)
1. Create an app at https://api.slack.com/apps → **From scratch**.
2. **Socket Mode** → enable → generate an **App-Level Token** with scope
   `connections:write` → this is `SLACK_APP_TOKEN` (`xapp-...`).
3. **OAuth & Permissions** → Bot Token Scopes: `app_mentions:read`, `chat:write`.
4. **Event Subscriptions** → enable → subscribe to bot event `app_mention`.
5. **Install to workspace** → copy the **Bot User OAuth Token** → `SLACK_BOT_TOKEN`
   (`xoxb-...`).
6. Invite the bot to a channel (`/invite @YourBot`) and `@mention` it.
7. Your Slack **user ID** (Profile → ⋮ → Copy member ID, `U...`) → `ALLOWED_SLACK_USERS`.

## Required environment variables
| Var | Example | Purpose |
|-----|---------|---------|
| `SLACK_BOT_TOKEN` | `xoxb-…` | Post replies |
| `SLACK_APP_TOKEN` | `xapp-…` | Socket Mode connection |
| `ALLOWED_SLACK_USERS` | `U01ABC…` | Owner allow-list (comma-separated user IDs) |
| `OPENMODEL_API_KEY` | `om-…` | pi model auth |
| `GITHUB_TOKEN` / `GITHUB_REPO` / `GIT_USER` | … | Push access + target repo |
| `LIVE_URL` | `https://…vercel.app` | Appended to replies |
| `AUTO_MERGE` | `false` | PR-only (recommended) vs auto-merge |
| `PI_PROVIDER` / `PI_MODEL` | `openmodel` / `deepseek-v4-flash` | Agent model |
| `WORKSPACE` | `/workspace` | Clone target |
