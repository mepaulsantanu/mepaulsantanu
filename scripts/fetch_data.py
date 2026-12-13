#!/usr/bin/env python3
"""Refresh data/ for the README cards. Runs in the daily GitHub Action.

- data/contributions.json : last year of the public contribution calendar
- data/repos.json         : public repos (count, description, language)
- data/portrait.json      : only when REFRESH_PORTRAIT=1, rebuilt from the avatar
"""
import io
import json
import os
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

USER = os.environ.get("GH_USER", "mepaulsantanu")
DATA = Path(__file__).resolve().parent.parent / "data"
TOKEN = os.environ.get("GITHUB_TOKEN", "")


def get(url, api=False):
    h = {"User-Agent": "profile-readme-cards"}
    if api:
        h["Accept"] = "application/vnd.github+json"
        if TOKEN:
            h["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r:
        return r.read()


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates, self.tips, self._tip = {}, {}, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and "data-date" in a and a.get("id"):
            self.dates[a["id"]] = a["data-date"]
        if tag == "tool-tip" and a.get("for"):
            self._tip = a["for"]
            self.tips[self._tip] = ""

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self._tip = None

    def handle_data(self, data):
        if self._tip:
            self.tips[self._tip] += data


def contributions():
    p = Calendar()
    p.feed(get(f"https://github.com/users/{USER}/contributions").decode())
    days = []
    for cid, date in p.dates.items():
        m = re.match(r"\s*(\d+|No) contribution", p.tips.get(cid, ""))
        days.append({"date": date, "count": 0 if not m or m.group(1) == "No" else int(m.group(1))})
    days.sort(key=lambda d: d["date"])
    if len(days) < 300:
        raise SystemExit(f"calendar looks wrong ({len(days)} days), keeping old data")
    (DATA / "contributions.json").write_text(json.dumps({"user": USER, "fetched": days[-1]["date"], "days": days}, indent=0))
    print(f"contributions: {sum(d['count'] for d in days)} over {len(days)} days")


def repos():
    items = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner", api=True))
    public = [r for r in items if not r.get("private")]
    out = {"public_count": len(public),
           "repos": [{"name": r["name"], "description": r.get("description") or "", "language": r.get("language") or ""} for r in public]}
    (DATA / "repos.json").write_text(json.dumps(out, indent=1))
    print(f"repos: {len(public)} public")


def portrait():
    from PIL import Image
    info = json.loads(get(f"https://api.github.com/users/{USER}", api=True))
    im = Image.open(io.BytesIO(get(info["avatar_url"] + "&s=460"))).convert("L").resize((72, 40), Image.BOX)
    px = list(im.getdata())
    rows = [[min(9, px[y * 72 + x] * 10 // 256) for x in range(72)] for y in range(40)]
    (DATA / "portrait.json").write_text(json.dumps({"cols": 72, "rows": rows}))
    print("portrait refreshed")


if __name__ == "__main__":
    contributions()
    repos()
    if os.environ.get("REFRESH_PORTRAIT") == "1":
        portrait()
