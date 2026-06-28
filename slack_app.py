"""
Slack ↔ Pi agent (Socket Mode) — self-contained, no Redis/bridge/Evolution.

@mention the bot in Slack ("@Pi change the heading to X") → it runs the pi coding
agent against a clone of the target repo, pushes a branch + opens a PR (PR-only),
and replies in-thread with a summary + the GitHub link.

Socket Mode = an outbound websocket to Slack, so this needs NO public URL.
"""
import os
import time
import shlex
import logging
import threading
import subprocess

import httpx
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("slack-pi")

# --- config (all from env) --------------------------------------------------
SLACK_BOT_TOKEN = os.environ["SLACK_BOT_TOKEN"]          # xoxb-...
SLACK_APP_TOKEN = os.environ["SLACK_APP_TOKEN"]          # xapp-... (Socket Mode)
ALLOWED_USERS   = [u.strip() for u in os.environ.get("ALLOWED_SLACK_USERS", "").split(",") if u.strip()]

GH_TOKEN   = os.environ["GITHUB_TOKEN"]
GH_REPO    = os.environ.get("GITHUB_REPO", "NoelNLaka/pi-workspace")
GH_USER    = os.environ.get("GIT_USER", "NoelNLaka")
PROVIDER   = os.environ.get("PI_PROVIDER", "openmodel")
MODEL      = os.environ.get("PI_MODEL", "deepseek-v4-flash")
PI_ARGS    = os.environ.get("PI_EXTRA_ARGS", "")
WORKSPACE  = os.environ.get("WORKSPACE", "/workspace")
AUTO_MERGE = os.environ.get("AUTO_MERGE", "false").lower() == "true"   # PR-only by default
LIVE_URL   = os.environ.get("LIVE_URL", "").strip()
PI_TIMEOUT = int(os.environ.get("PI_TIMEOUT", "300"))

app = App(token=SLACK_BOT_TOKEN)


# --- git + pi (shared logic with the WhatsApp worker) -----------------------
def git(*args, timeout=60):
    return subprocess.run(["git", *args], cwd=WORKSPACE, capture_output=True, text=True, timeout=timeout)


def push_and_deploy(desc: str):
    git("add", "-A")
    if git("diff", "--cached", "--quiet").returncode == 0:
        return None
    ts = str(int(time.time()))
    branch = f"sandbox/pi-{ts}"
    remote = f"https://{GH_USER}:{GH_TOKEN}@github.com/{GH_REPO}.git"
    git("commit", "-m", f"[Pi] {desc[:100]}")
    git("checkout", "-b", branch)
    push = git("push", remote, branch, timeout=120)
    if push.returncode != 0:
        log.error(f"git push failed: {push.stderr[:300]}")
        git("checkout", "main")
        return None
    headers = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}
    try:
        pr = httpx.post(f"https://api.github.com/repos/{GH_REPO}/pulls",
                        json={"title": desc[:60] or "Pi update", "head": branch, "base": "main"},
                        headers=headers, verify=False, timeout=20)
        if pr.status_code == 201:
            num = pr.json()["number"]
            if AUTO_MERGE:
                httpx.put(f"https://api.github.com/repos/{GH_REPO}/pulls/{num}/merge",
                          json={"merge_method": "merge"}, headers=headers, verify=False, timeout=20)
                git("checkout", "main")
                git("pull", remote, "main", timeout=60)
            return f"https://github.com/{GH_REPO}/pull/{num}"
        log.error(f"PR create failed {pr.status_code}: {pr.text[:200]}")
    except Exception as e:
        log.error(f"PR flow error: {e}")
    git("checkout", "main")
    return f"https://github.com/{GH_REPO}/tree/{branch}"


def run_pi(prompt: str) -> str:
    cmd = ["pi", "-p", prompt, "--provider", PROVIDER, "--model", MODEL]
    if PI_ARGS:
        cmd += shlex.split(PI_ARGS)
    try:
        res = subprocess.run(cmd, cwd=WORKSPACE, capture_output=True, text=True,
                             timeout=PI_TIMEOUT, env={**os.environ})
        log.info(f"pi exit={res.returncode} stderr={(res.stderr or '')[:300]!r}")
        return ((res.stdout or "").strip() or (res.stderr or "Done.").strip())
    except subprocess.TimeoutExpired:
        return f"⏱️ Pi timed out after {PI_TIMEOUT}s."
    except Exception as e:
        return f"Error running Pi: {e}"


# --- Slack handler ----------------------------------------------------------
def _clean(text: str) -> str:
    # strip the leading "<@BOTID>" mention Slack includes in app_mention text
    import re
    return re.sub(r"^\s*<@[^>]+>\s*", "", text or "").strip()


@app.event("app_mention")
def on_mention(event, client, say):
    user = event.get("user", "")
    channel = event.get("channel")
    thread_ts = event.get("thread_ts") or event.get("ts")
    text = _clean(event.get("text", ""))

    if ALLOWED_USERS and user not in ALLOWED_USERS:
        client.chat_postMessage(channel=channel, thread_ts=thread_ts,
                                text=f"⛔ <@{user}> isn't on the allow-list.")
        log.warning(f"blocked user {user}")
        return
    if not text:
        client.chat_postMessage(channel=channel, thread_ts=thread_ts,
                                text="Tell me what to build, e.g. *change the heading to Hello*.")
        return

    log.info(f"[slack] {user}: {text[:80]}")
    client.chat_postMessage(channel=channel, thread_ts=thread_ts, text="🤖 Pi is working on it…")

    def work():
        reply = run_pi(text)[:3500]
        url = push_and_deploy(text)
        if url:
            reply += f"\n\n🔗 *GitHub:* {url}"
            if AUTO_MERGE and LIVE_URL:
                reply += f"\n🌐 *Live:* {LIVE_URL} _(Vercel ~30–60s)_"
            elif not AUTO_MERGE:
                reply += "\n📝 *PR opened — review & merge to deploy.*"
                if LIVE_URL:
                    reply += f"\n🌐 *Current live:* {LIVE_URL}"
        else:
            reply += "\n\n_(no file changes)_"
        client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=reply)

    threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    log.info(f"Slack Pi agent | repo={GH_REPO} provider={PROVIDER} model={MODEL} "
             f"allowlist={ALLOWED_USERS or 'OPEN(!)'} auto_merge={AUTO_MERGE}")
    SocketModeHandler(app, SLACK_APP_TOKEN).start()
