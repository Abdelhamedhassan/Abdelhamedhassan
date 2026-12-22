"""Render metrics/trophies.svg from the GitHub GraphQL API.

Counts public and private activity when the token can see it
(a classic token with the repo scope). Uses only the standard library.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape

API = "https://api.github.com/graphql"
LOGIN = os.environ.get("GH_LOGIN", "Abdelhamedhassan")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = os.environ.get("OUT_FILE", "metrics/trophies.svg")

RANKS = ["SSS", "SS", "S", "AAA", "AA", "A", "B", "C"]
THRESHOLDS = {
    "Commits": [4000, 2000, 1000, 500, 200, 100, 50, 1],
    "Pull Requests": [1000, 500, 200, 100, 50, 20, 10, 1],
    "Reviews": [500, 200, 100, 50, 30, 20, 10, 1],
    "Issues": [500, 200, 100, 50, 30, 20, 10, 1],
    "Repositories": [100, 80, 50, 30, 20, 10, 5, 1],
    "Stars": [2000, 700, 200, 100, 50, 30, 10, 1],
    "Followers": [1000, 400, 200, 100, 50, 20, 10, 1],
    "Experience": [15, 12, 10, 8, 5, 3, 2, 1],
}
TITLES = {
    "Commits": ["God Committer", "Deep Committer", "Super Committer", "Ultra Committer",
                "Hyper Committer", "High Committer", "Middle Committer", "First Commit"],
    "Pull Requests": ["God Puller", "Deep Puller", "Super Puller", "Ultra Puller",
                      "Hyper Puller", "High Puller", "Middle Puller", "First Pull"],
    "Reviews": ["God Reviewer", "Deep Reviewer", "Super Reviewer", "Ultra Reviewer",
                "Hyper Reviewer", "High Reviewer", "Middle Reviewer", "First Review"],
    "Issues": ["God Issuer", "Deep Issuer", "Super Issuer", "Ultra Issuer",
               "Hyper Issuer", "High Issuer", "Middle Issuer", "First Issue"],
    "Repositories": ["God Repo Creator", "Deep Repo Creator", "Super Repo Creator", "Ultra Repo Creator",
                     "Hyper Repo Creator", "High Repo Creator", "Middle Repo Creator", "First Repository"],
    "Stars": ["Super Stargazer", "High Stargazer", "Middle Stargazer", "Stargazer",
              "Rising Star", "Shining Star", "Twinkle Star", "First Star"],
    "Followers": ["Super Celebrity", "Ultra Celebrity", "Hyper Celebrity", "Famous User",
                  "Active User", "Dynamic User", "Many Friends", "First Friend"],
    "Experience": ["Seasoned Veteran", "Grandmaster", "Master Dev", "Expert Dev",
                   "Experienced Dev", "Intermediate Dev", "Junior Dev", "Newbie"],
}
COLORS = {"S": ("#FFD700", "#B8860B"), "A": ("#9CC9FF", "#3B82F6"),
          "B": ("#E3A869", "#A0522D"), "C": ("#C9D1D9", "#6E7681"), "?": ("#484F58", "#30363D")}


def graphql(query, variables):
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json",
                 "User-Agent": "profile-trophies"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.load(resp)
    if body.get("errors"):
        raise RuntimeError(json.dumps(body["errors"])[:1000])
    return body["data"]


PROFILE_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER], isFork: false) { totalCount }
  }
}
"""

YEAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestReviewContributions
    }
  }
}
"""

STARS_QUERY = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(first: 100, after: $cursor, ownerAffiliations: [OWNER], isFork: false) {
      pageInfo { hasNextPage endCursor }
      nodes { stargazerCount }
    }
  }
}
"""


def collect():
    user = graphql(PROFILE_QUERY, {"login": LOGIN})["user"]
    created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)

    commits = reviews = 0
    start = created
    while start < now:
        end = min(start + dt.timedelta(days=365), now)
        c = graphql(YEAR_QUERY, {"login": LOGIN, "from": start.isoformat(), "to": end.isoformat()})
        cc = c["user"]["contributionsCollection"]
        # restrictedContributionsCount covers private contributions of every kind;
        # it is counted with commits, which make up most of it.
        commits += cc["totalCommitContributions"] + cc["restrictedContributionsCount"]
        reviews += cc["totalPullRequestReviewContributions"]
        start = end

    stars, cursor = 0, None
    while True:
        r = graphql(STARS_QUERY, {"login": LOGIN, "cursor": cursor})["user"]["repositories"]
        stars += sum(n["stargazerCount"] for n in r["nodes"])
        if not r["pageInfo"]["hasNextPage"]:
            break
        cursor = r["pageInfo"]["endCursor"]

    return {
        "Commits": commits,
        "Pull Requests": user["pullRequests"]["totalCount"],
        "Reviews": reviews,
        "Issues": user["issues"]["totalCount"],
        "Repositories": user["repositories"]["totalCount"],
        "Stars": stars,
        "Followers": user["followers"]["totalCount"],
        "Experience": max(0, int((now - created).days // 365)),
    }


def rank_of(name, value):
    for rank, limit in zip(RANKS, THRESHOLDS[name]):
        if value >= limit:
            return rank, TITLES[name][RANKS.index(rank)]
    return "?", "Unknown"


def fmt(name, value):
    if name == "Experience":
        return f"{value} yr" if value == 1 else f"{value} yrs"
    return f"{value / 1000:.1f}k" if value >= 1000 else str(value)


def tile(x, y, name, value):
    rank, title = rank_of(name, value)
    light, dark = COLORS[rank[0]]
    return f'''
  <g transform="translate({x},{y})">
    <rect width="150" height="150" rx="12" fill="#161b22" stroke="#30363d"/>
    <g transform="translate(48,18)">
      <path d="M8 4h38v14c0 12-8 21-19 21S8 30 8 18z" fill="url(#g{rank[0]})" stroke="{dark}" stroke-width="1.5"/>
      <path d="M8 8H1c0 9 4 14 10 15M46 8h7c0 9-4 14-10 15" fill="none" stroke="{dark}" stroke-width="2.5"/>
      <rect x="23" y="39" width="8" height="7" fill="{dark}"/>
      <rect x="15" y="46" width="24" height="5" rx="1.5" fill="{light}" stroke="{dark}"/>
      <text x="27" y="23" text-anchor="middle" class="rank" fill="#0d1117"{' style="font-size:10px"' if len(rank) > 2 else ''}>{escape(rank)}</text>
    </g>
    <text x="75" y="92" text-anchor="middle" class="title" fill="{light}">{escape(title)}</text>
    <text x="75" y="113" text-anchor="middle" class="value">{escape(fmt(name, value))}</text>
    <text x="75" y="132" text-anchor="middle" class="label">{escape(name)}</text>
  </g>'''


def render(stats):
    cols, size, gap = 4, 150, 14
    names = list(THRESHOLDS)
    rows = (len(names) + cols - 1) // cols
    width = cols * size + (cols - 1) * gap
    height = rows * size + (rows - 1) * gap
    grads = "".join(
        f'<linearGradient id="g{k}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{l}"/>'
        f'<stop offset="1" stop-color="{d}"/></linearGradient>'
        for k, (l, d) in COLORS.items())
    tiles = "".join(
        tile((i % cols) * (size + gap), (i // cols) * (size + gap), n, stats[n]) for i, n in enumerate(names))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="GitHub trophies for {escape(LOGIN)}">
  <defs>{grads}</defs>
  <style>
    text {{ font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }}
    .rank {{ font-size: 13px; font-weight: 800; }}
    .title {{ font-size: 12px; font-weight: 700; }}
    .value {{ font-size: 16px; font-weight: 700; fill: #e6edf3; }}
    .label {{ font-size: 11px; fill: #8b949e; }}
  </style>{tiles}
</svg>
'''


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--sample":
        stats = {n: v for n, v in zip(THRESHOLDS, [1234, 45, 12, 7, 27, 3, 4, 8])}
    else:
        if not TOKEN:
            sys.exit("GH_TOKEN is not set")
        stats = collect()
    print(json.dumps(stats))
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(render(stats))


if __name__ == "__main__":
    main()
