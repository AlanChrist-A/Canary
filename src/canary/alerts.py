"""Open a GitHub issue when the daily run finds a problem; GitHub then emails the repo owner.

Needs GH_TOKEN (a fine-grained token with Issues: read/write on this repo, kept in .env or an Actions secret).
Without it the alert goes to .local/alerts.log. The same open title is never filed twice, so reruns add nothing.
"""  # what this file does

import datetime as dt  # timestamps for the log
import os  # environment variables

import requests  # GitHub REST API

from canary.config import LOCAL_DIR  # local tool folder

REPO = os.environ.get("GITHUB_REPOSITORY", "AlanChrist-A/Canary")  # owner/name (Actions sets it)
LABEL = "canary-alert"  # every alert carries this label
API = "https://api.github.com/repos/"  # GitHub REST base


def open_issue(title: str, body: str) -> str:  # returns what happened: "opened", "exists" or "logged"
    token = os.environ.get("GH_TOKEN")  # set in .env (local) or by the workflow (Actions)
    if not token:  # no permission to open issues yet
        LOCAL_DIR.mkdir(exist_ok=True)  # make sure the folder exists
        with open(LOCAL_DIR / "alerts.log", "a", encoding="utf-8") as f:  # append to the local log
            f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {title}\n{body}\n\n")  # when + what
        return "logged"  # the caller still fails the run
    head = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}  # auth headers
    url = API + REPO + "/issues"  # issues endpoint
    open_now = requests.get(url, headers=head, params={"labels": LABEL, "state": "open", "per_page": 100}, timeout=30)
    open_now.raise_for_status()  # fail loudly on a bad token
    if any(i["title"] == title for i in open_now.json()):  # already filed and still open
        return "exists"  # a rerun adds nothing
    r = requests.post(url, headers=head, json={"title": title, "body": body, "labels": [LABEL]}, timeout=30)  # file it
    r.raise_for_status()  # fail loudly if GitHub refused
    return "opened"  # GitHub emails the owner
