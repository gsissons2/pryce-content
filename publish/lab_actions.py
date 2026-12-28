"""Content Lab actions: applies ONE change asked for in the Lab app (docs/LAB.md "Actions", Graham 28 Dec 2026).

Run by .github/workflows/lab-action.yml, which commits what changed as "lab: <action> by <by>".

    python -m publish.lab_actions --action add_idea --payload '{"title": "...", ...}' --by Graham

Nothing here deletes a file or changes a post's words or schedule. Files it may change: data/ideas.json,
config/swipe.json, and one field in a queue spec (published.tiktok.handPosted). hold_batch / approve_batch
add or remove the "on-hold" label on a batch PR (the same as Hold / Approve in Telegram); add_find starts
the Link reader (link.yml). Those need GITHUB_TOKEN.

Prints one line. Exit 0 = done, 2 = the request was refused (bad input), 1 = GitHub could not be reached.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
import ideas as idea_bank  # noqa: E402

GITHUB = "https://api.github.com"
HOLD_LABEL = "on-hold"           # publish/telegram.py
LINK_WORKFLOW = "link.yml"       # publish/linkintake.py WORKFLOW
LEVELS = ("top", "middle", "bottom")
HANDLE = re.compile(r"[a-z0-9._]{1,30}")
BY = re.compile(r"[A-Za-z0-9 ._@-]{1,40}")
IDEA_ID = re.compile(r"idea-\d{1,6}")
SPEC_ID = re.compile(r"[A-Za-z0-9._-]{1,120}")
LINK_HOSTS = ("instagram.com", "tiktok.com", "youtube.com", "youtu.be")
NICHES = {"web": "accounts", "broad": "broadAccounts"}   # config/swipe.json seed lists


class Refused(Exception):
    """Bad input: the action was not applied."""


class RemoteError(Exception):
    """GitHub refused or could not be reached."""


# ---------------------------------------------------------------- files

class Repo:
    def __init__(self, root: Path = ROOT):
        self.root = Path(root)

    @property
    def ideas_path(self) -> Path:
        return self.root / "data" / "ideas.json"

    @property
    def swipe_path(self) -> Path:
        return self.root / "config" / "swipe.json"

    def bank(self) -> dict:
        return idea_bank.load(self.ideas_path)

    def save_bank(self, bank: dict) -> None:
        idea_bank.save(bank, self.ideas_path)

    def swipe(self) -> dict:
        return json.loads(self.swipe_path.read_text(encoding="utf-8"))

    def save_swipe(self, cfg: dict) -> None:
        _write(self.swipe_path, json.dumps(cfg, indent=2, ensure_ascii=False) + "\n")

    def spec_path(self, spec_id: str) -> Path:
        q = self.root / "queue"
        for p in [q / f"{spec_id}.json", *sorted(q.glob(f"lanes/*/{spec_id}.json"))]:
            if p.is_file():
                return p
        raise Refused(f"no post with id {spec_id} in queue/")


def _write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- GitHub

class GitHub:
    def __init__(self, token: str, repo: str, request=None):
        self.token, self.repo = token, repo
        self._request = request

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, object]:
        url = f"{GITHUB}/repos/{self.repo}/{path}"
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"}
        if self._request:
            return self._request(method, url, headers, body)
        import requests
        try:
            r = requests.request(method, url, headers=headers, json=body, timeout=30)
        except requests.RequestException as e:
            raise RemoteError(f"GitHub could not be reached ({type(e).__name__})")
        try:
            data = r.json() if r.content else None
        except ValueError:
            data = None
        return r.status_code, data


def github_from_env() -> GitHub:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        raise RemoteError("GITHUB_TOKEN is not set, so GitHub can't be changed from here")
    return GitHub(token, os.environ.get("GITHUB_REPOSITORY") or "gsissons2/pryce-content")


# ---------------------------------------------------------------- validation

def _str(payload: dict, key: str, required: bool = True, limit: int = 500) -> str | None:
    v = payload.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise Refused(f'"{key}" is required')
        return None
    if not isinstance(v, str):
        raise Refused(f'"{key}" must be text')
    v = v.strip()
    if len(v) > limit:
        raise Refused(f'"{key}" is longer than {limit} characters')
    return v


def _funnel(v, default=None) -> str | None:
    if v is None or v == "":
        return default
    if v not in LEVELS:
        raise Refused(f'funnel must be top, middle or bottom, not {v!r}')
    return v


def _pillar(bank: dict, v, required: bool) -> str | None:
    if v is None or v == "":
        if required:
            raise Refused(f'"pillar" is required ({", ".join(bank.get("pillars", {}))})')
        return None
    if v not in bank.get("pillars", {}):
        raise Refused(f'pillar must be one of {", ".join(bank.get("pillars", {}))}, not {v!r}')
    return v


def _idea(bank: dict, payload: dict) -> dict:
    iid = _str(payload, "id", limit=20)
    if not IDEA_ID.fullmatch(iid):
        raise Refused(f"{iid!r} is not an idea id (idea-NNN)")
    for i in bank.get("ideas", []):
        if i.get("id") == iid:
            return i
    raise Refused(f"no idea {iid} in data/ideas.json")


def _handle(payload: dict) -> str:
    h = _str(payload, "handle", limit=40).lstrip("@").lower()
    if not HANDLE.fullmatch(h):
        raise Refused(f"{h!r} is not an Instagram handle (a-z, 0-9, . and _, up to 30)")
    return h


def check_link(url: str) -> str:
    """An https link to Instagram, TikTok or YouTube, nothing else."""
    if not isinstance(url, str) or len(url) > 500 or any(c.isspace() for c in url.strip()):
        raise Refused("url must be one https link")
    url = url.strip()
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or u.username or u.password or u.port:
        raise Refused("url must be a plain https link")
    if not any(host == h or host.endswith("." + h) for h in LINK_HOSTS):
        raise Refused("url must be an Instagram, TikTok or YouTube link")
    if not u.path.strip("/"):
        raise Refused("url must point at one post, not the site")
    return url


def _next_id(bank: dict) -> str:
    n = max([int(i["id"].split("-")[-1]) for i in bank.get("ideas", []) if IDEA_ID.fullmatch(str(i.get("id", "")))] or [0])
    return f"idea-{n + 1:03d}"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- actions

def add_idea(repo: Repo, p: dict, by: str, gh=None) -> str:
    bank = repo.bank()
    title = _str(p, "title", limit=200)
    funnel = _funnel(p.get("funnel"))
    if not funnel:
        raise Refused('"funnel" is required (top, middle or bottom)')
    pillar = _pillar(bank, p.get("pillar"), required=True)
    question = _str(p, "bigQuestion", required=False, limit=400) or ""
    hooks = p.get("hooks") or []
    if not isinstance(hooks, list) or not all(isinstance(h, str) for h in hooks) or len(hooks) > 10:
        raise Refused('"hooks" must be a list of up to 10 lines of text')
    hooks = [h.strip()[:200] for h in hooks if h.strip()]
    if any(i.get("title", "").strip().lower() == title.lower() and i.get("status") != "dropped" for i in bank["ideas"]):
        raise Refused(f"an idea called {title!r} is already in the bank")
    idea = {"id": _next_id(bank), "title": title, "funnel": funnel, "pillar": pillar, "format": None,
            "bigQuestion": question, "hooks": hooks, "why": "",
            "source": {"kind": "graham", "by": by}, "status": "new", "specs": [], "added": date.today().isoformat()}
    bank["ideas"].append(idea)
    repo.save_bank(bank)
    return f"Added {idea['id']} ({funnel}, {pillar}): {title}"


def scratch_idea(repo: Repo, p: dict, by: str, gh=None) -> str:
    bank = repo.bank()
    idea = _idea(bank, p)
    reason = _str(p, "reason", required=False, limit=300)
    if idea.get("status") == "dropped":
        raise Refused(f"{idea['id']} is already scratched")
    if idea.get("status") in ("scheduled", "posted"):
        raise Refused(f"{idea['id']} is {idea['status']}: a post already uses it, so it can't be scratched here")
    idea["status"] = "dropped"
    idea["dropped"] = {"by": by, "at": _now(), **({"reason": reason} if reason else {})}
    repo.save_bank(bank)
    return f"Scratched {idea['id']}: {idea.get('title', '')[:80]}"


def promote_breakout(repo: Repo, p: dict, by: str, gh=None) -> str:
    bank = repo.bank()
    idea = _idea(bank, p)
    if idea.get("status") != "breakout":
        raise Refused(f"{idea['id']} is not a breakout (it is {idea.get('status')})")
    title = _str(p, "title", required=False, limit=200)
    idea["funnel"] = _funnel(p.get("funnel"), default="top")
    pillar = _pillar(bank, p.get("pillar"), required=False)
    if pillar:
        idea["pillar"] = pillar
    if title:
        idea["title"] = title
    # The daily angling run (and the app's form) can send the angle itself, not just a title.
    question = _str(p, "bigQuestion", required=False, limit=400)
    if question:
        idea["bigQuestion"] = question
    hooks = p.get("hooks")
    if hooks is not None:
        if not isinstance(hooks, list) or not all(isinstance(h, str) for h in hooks) or len(hooks) > 10:
            raise Refused('"hooks" must be a list of up to 10 lines of text')
        idea["hooks"] = [h.strip()[:200] for h in hooks if h.strip()]
    why = _str(p, "why", required=False, limit=400)
    if why:
        idea["why"] = why
    fmt = _str(p, "format", required=False, limit=40)
    if fmt:
        idea["format"] = fmt
    idea["status"] = "new"
    idea["promoted"] = {"by": by, "at": _now()}
    repo.save_bank(bank)
    return f"Promoted {idea['id']} to the idea bank ({idea['funnel']}{', ' + idea['pillar'] if idea.get('pillar') else ''})"


def dismiss_breakout(repo: Repo, p: dict, by: str, gh=None) -> str:
    bank = repo.bank()
    idea = _idea(bank, p)
    if idea.get("status") != "breakout":
        raise Refused(f"{idea['id']} is not a breakout (it is {idea.get('status')})")
    idea["status"] = "dropped"
    idea["dropped"] = {"by": by, "at": _now(), "reason": "dismissed breakout"}
    repo.save_bank(bank)
    return f"Dismissed breakout {idea['id']}"


def pin_idea(repo: Repo, p: dict, by: str, gh=None) -> str:
    bank = repo.bank()
    idea = _idea(bank, p)
    on = p.get("pinned", True)
    if not isinstance(on, bool):
        raise Refused('"pinned" must be true or false')
    if on and idea.get("status") in ("dropped", "breakout", "posted"):
        raise Refused(f"{idea['id']} is {idea.get('status')}: only an idea ready to use can be pinned")
    if on:
        idea["pinned"] = True
        idea["pinnedBy"] = by
    else:
        idea.pop("pinned", None)
        idea.pop("pinnedBy", None)
    repo.save_bank(bank)
    return f"{'Pinned' if on else 'Unpinned'} {idea['id']}: the next writer run {'must use' if on else 'may skip'} it"


def add_find(repo: Repo, p: dict, by: str, gh=None) -> str:
    url = check_link(p.get("url"))
    note = _str(p, "note", required=False, limit=500) or ""
    bank = repo.bank()
    for i in bank["ideas"]:
        if (i.get("source") or {}).get("url") == url:
            raise Refused(f"that link is already in the bank as {i['id']}")
    gh = gh or github_from_env()
    ref = os.environ.get("LINK_REF") or "main"
    status, body = gh.call("POST", f"actions/workflows/{LINK_WORKFLOW}/dispatches",
                           {"ref": ref, "inputs": {"url": url, "note": note, "source": f"lab-{_slug(by)}"}})
    if status >= 300:
        raise RemoteError(f"GitHub didn't start the Link reader: HTTP {status}")
    idea = {"id": _next_id(bank), "title": note[:200] or f"Find: {url}", "funnel": None, "pillar": None, "format": None,
            "bigQuestion": "", "hooks": [], "why": note,
            "source": {"kind": "find", "url": url, "note": note, "by": by},
            "status": "breakout", "specs": [], "added": date.today().isoformat()}
    bank["ideas"].append(idea)
    repo.save_bank(bank)
    return f"Added find {idea['id']} and started the Link reader for {url}"


def _slug(by: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", by.lower()).strip("-") or "lab"


def block_creator(repo: Repo, p: dict, by: str, gh=None) -> str:
    h = _handle(p)
    cfg = repo.swipe()
    block = cfg.setdefault("block", [])
    if h in block:
        raise Refused(f"@{h} is already blocked")
    block.append(h)
    repo.save_swipe(cfg)
    return f"Blocked @{h}: the next scan drops it"


def add_creator(repo: Repo, p: dict, by: str, gh=None) -> str:
    h = _handle(p)
    niche = _str(p, "niche", required=False, limit=20) or "web"
    if niche not in NICHES:
        raise Refused(f"niche must be web or broad, not {niche!r}")
    cfg = repo.swipe()
    for key in NICHES.values():
        if h in cfg.get(key, []):
            raise Refused(f"@{h} is already a seed ({key})")
    if h in cfg.get("block", []):
        cfg["block"].remove(h)
    cfg.setdefault(NICHES[niche], []).append(h)
    repo.save_swipe(cfg)
    return f"Added @{h} ({niche}): the next scan tries it"


def mark_tiktok_posted(repo: Repo, p: dict, by: str, gh=None) -> str:
    sid = _str(p, "id", limit=120)
    if not SPEC_ID.fullmatch(sid):
        raise Refused(f"{sid!r} is not a post id")
    path = repo.spec_path(sid)
    spec = json.loads(path.read_text(encoding="utf-8"))
    entry = (spec.get("published") or {}).get("tiktok")
    if not isinstance(entry, dict):
        raise Refused(f"{sid} has no TikTok draft (nothing was sent to the TikTok inbox)")
    if entry.get("handPosted"):
        raise Refused(f"{sid} is already marked posted on TikTok ({entry['handPosted']})")
    entry["handPosted"] = _now()
    entry["handPostedBy"] = by
    _write(path, json.dumps(spec, indent=1, ensure_ascii=False) + "\n")
    return f"Marked {sid} posted on TikTok"


def _batch(gh: GitHub, p: dict) -> int:
    n = p.get("pr")
    if isinstance(n, str) and n.isdigit():
        n = int(n)
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0:
        raise Refused('"pr" must be a pull request number')
    status, pr = gh.call("GET", f"pulls/{n}")
    if status == 404:
        raise Refused(f"there is no PR #{n}")
    if status != 200 or not isinstance(pr, dict):
        raise RemoteError(f"GitHub didn't return PR #{n}: HTTP {status}")
    if not str((pr.get("head") or {}).get("ref", "")).startswith("week/"):
        raise Refused(f"PR #{n} isn't a batch of posts")
    if pr.get("state") != "open":
        raise Refused(f"PR #{n} is closed")
    return n


def hold_batch(repo: Repo, p: dict, by: str, gh=None) -> str:
    gh = gh or github_from_env()
    n = _batch(gh, p)
    status, _ = gh.call("POST", f"issues/{n}/labels", {"labels": [HOLD_LABEL]})
    if status >= 300:
        raise RemoteError(f"GitHub didn't add the {HOLD_LABEL} label: HTTP {status}")
    gh.call("POST", f"issues/{n}/comments", {"body": f"On hold from the Content Lab ({by})."})
    return f"Batch #{n} is on hold: it won't go out until it's approved"


def approve_batch(repo: Repo, p: dict, by: str, gh=None) -> str:
    gh = gh or github_from_env()
    n = _batch(gh, p)
    status, _ = gh.call("DELETE", f"issues/{n}/labels/{HOLD_LABEL}")
    if status == 404:
        return f"Batch #{n} wasn't on hold: it goes out with the usual auto-approve"
    if status >= 300:
        raise RemoteError(f"GitHub didn't remove the {HOLD_LABEL} label: HTTP {status}")
    gh.call("POST", f"issues/{n}/comments", {"body": f"Hold taken off from the Content Lab ({by})."})
    return f"Batch #{n} is off hold: it goes out with the usual auto-approve"


ACTIONS = {f.__name__: f for f in (add_idea, scratch_idea, promote_breakout, dismiss_breakout, pin_idea, add_find,
                                    block_creator, add_creator, mark_tiktok_posted, hold_batch, approve_batch)}


def apply(action: str, payload: dict | str, by: str, repo: Repo | None = None, gh=None) -> str:
    if action not in ACTIONS:
        raise Refused(f"unknown action {action!r} (one of {', '.join(ACTIONS)})")
    if isinstance(payload, str):
        try:
            payload = json.loads(payload or "{}")
        except ValueError:
            raise Refused("payload is not valid JSON")
    if not isinstance(payload, dict):
        raise Refused("payload must be a JSON object")
    by = (by or "").strip()
    if not BY.fullmatch(by):
        raise Refused('"by" must be a name (letters, numbers, spaces, up to 40)')
    return ACTIONS[action](repo or Repo(), payload, by, gh)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m publish.lab_actions", description=__doc__.splitlines()[0])
    ap.add_argument("--action", required=True)
    ap.add_argument("--payload", default="{}")
    ap.add_argument("--by", required=True)
    args = ap.parse_args(argv)
    try:
        print(apply(args.action, args.payload, args.by))
        return 0
    except Refused as e:
        print(f"Refused: {e}")
        return 2
    except RemoteError as e:
        print(f"Failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
