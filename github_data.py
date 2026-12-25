"""GitHub API data fetcher (GraphQL with token, or public REST fallback)."""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from collections import defaultdict
from typing import Any


USER_AGENT = "my-profile-readme-builder/1.0"


def _get_token() -> str | None:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return token
    try:
        out = subprocess.check_output(
            ["gh", "auth", "token"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return None


def _http_json(
    url: str,
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
) -> Any:
    req_headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json",
    }
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _clean_one_line_from_readme(md_text: str) -> str:
    """Extract a clean one-line summary from a repo README when description is missing."""
    for raw_line in md_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#") or line.startswith("![") or line.startswith("[![") or line.startswith("<"):
            continue
        if line.startswith("---") or line.startswith("```"):
            continue
        # Strip markdown links/formatting
        clean = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
        clean = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", clean)
        clean = re.sub(r"[`*_~]", "", clean).strip()
        if len(clean) >= 12:
            return (clean[:77] + "...") if len(clean) > 80 else clean
    return "Public repository"


def _fetch_readme_summary(owner: str, repo_name: str, headers: dict[str, str]) -> str:
    url = f"https://api.github.com/repos/{owner}/{repo_name}/readme"
    try:
        data = _http_json(url, headers=headers)
        content = data.get("content", "")
        if content:
            decoded = base64.b64decode(content).decode("utf-8", errors="ignore")
            return _clean_one_line_from_readme(decoded)
    except Exception:
        pass
    return "Public repository"


def _last_30_days_labels() -> list[str]:
    today = dt.datetime.now(dt.timezone.utc).date()
    return [(today - dt.timedelta(days=29 - i)).isoformat() for i in range(30)]


def _fetch_graphql(username: str, token: str) -> dict[str, Any]:
    query = """
    query($login: String!) {
      user(login: $login) {
        login
        name
        bio
        company
        location
        followers { totalCount }
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
        repositories(
          first: 100
          ownerAffiliations: OWNER
          isFork: false
          privacy: PUBLIC
          orderBy: {field: STARGAZERS, direction: DESC}
        ) {
          totalCount
          nodes {
            name
            description
            stargazerCount
            forkCount
            updatedAt
            createdAt
            primaryLanguage { name }
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
      }
    }
    """
    headers = {"Authorization": f"Bearer {token}"}
    res = _http_json(
        "https://api.github.com/graphql",
        headers=headers,
        payload={"query": query, "variables": {"login": username}},
    )
    if "errors" in res or not res.get("data", {}).get("user"):
        raise RuntimeError(f"GraphQL error: {res.get('errors')}")

    u = res["data"]["user"]
    repos_nodes = u["repositories"]["nodes"] or []

    # Sort by stars desc, then updatedAt desc
    repos_sorted = sorted(
        repos_nodes,
        key=lambda r: (r.get("stargazerCount", 0), r.get("updatedAt", "")),
        reverse=True,
    )

    top_repos: list[dict[str, Any]] = []
    for r in repos_sorted[:4]:
        desc = (r.get("description") or "").strip()
        if not desc:
            desc = _fetch_readme_summary(u["login"], r["name"], headers)
        top_repos.append(
            {
                "name": r["name"],
                "description": desc,
                "language": (r.get("primaryLanguage") or {}).get("name") or "Other",
                "stars": int(r.get("stargazerCount", 0)),
                "forks": int(r.get("forkCount", 0)),
                "updated_at": (r.get("updatedAt") or "")[:10],
            }
        )

    total_stars = sum(int(r.get("stargazerCount", 0)) for r in repos_nodes)
    total_forks = sum(int(r.get("forkCount", 0)) for r in repos_nodes)
    followers = int(u["followers"]["totalCount"])
    public_repos = int(u["repositories"]["totalCount"])

    cal = u["contributionsCollection"]["contributionCalendar"]
    contributions_1y = int(cal["totalContributions"])
    day_map: dict[str, int] = {}
    for w in cal["weeks"]:
        for d in w["contributionDays"]:
            day_map[d["date"]] = int(d["contributionCount"])

    days_30 = _last_30_days_labels()
    daily_contribs = [day_map.get(d, 0) for d in days_30]

    # Cumulative forks across 30 days (based on repo creation/update or steady total)
    cum_forks = [total_forks for _ in days_30]

    lang_bytes: dict[str, int] = defaultdict(int)
    for r in repos_nodes:
        for edge in (r.get("languages") or {}).get("edges") or []:
            lang_bytes[edge["node"]["name"]] += int(edge["size"])

    stars_by_repo = [
        {"name": r["name"], "stars": int(r.get("stargazerCount", 0))}
        for r in repos_sorted
        if int(r.get("stargazerCount", 0)) > 0
    ]

    return {
        "source": "graphql",
        "login": u["login"],
        "name": u.get("name") or "",
        "bio": u.get("bio") or "",
        "company": u.get("company") or "",
        "location": u.get("location") or "",
        "followers": followers,
        "public_repos": public_repos,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "contributions_1y": contributions_1y,
        "days_30": days_30,
        "daily_contribs_30": daily_contribs,
        "cum_forks_30": cum_forks,
        "languages_bytes": dict(sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)),
        "stars_by_repo": stars_by_repo,
        "top_repos": top_repos,
    }


def _fetch_rest(username: str, token: str | None) -> dict[str, Any]:
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    user = _http_json(f"https://api.github.com/users/{username}", headers=headers)
    repos_raw = _http_json(
        f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&sort=updated",
        headers=headers,
    )
    repos = [r for r in repos_raw if not r.get("fork") and not r.get("private")]
    repos_sorted = sorted(
        repos,
        key=lambda r: (int(r.get("stargazers_count", 0)), r.get("updated_at", "")),
        reverse=True,
    )

    top_repos: list[dict[str, Any]] = []
    for r in repos_sorted[:4]:
        desc = (r.get("description") or "").strip()
        if not desc:
            desc = _fetch_readme_summary(user["login"], r["name"], headers)
        top_repos.append(
            {
                "name": r["name"],
                "description": desc,
                "language": r.get("language") or "Other",
                "stars": int(r.get("stargazers_count", 0)),
                "forks": int(r.get("forks_count", 0)),
                "updated_at": (r.get("updated_at") or "")[:10],
            }
        )

    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    total_forks = sum(int(r.get("forks_count", 0)) for r in repos)
    followers = int(user.get("followers", 0))
    public_repos = int(user.get("public_repos", len(repos)))

    # Languages by bytes
    lang_bytes: dict[str, int] = defaultdict(int)
    for r in repos_sorted[:20]:
        try:
            langs = _http_json(r["languages_url"], headers=headers)
            for k, v in langs.items():
                lang_bytes[k] += int(v)
        except Exception:
            pass

    # Public events for 30-day daily contributions
    days_30 = _last_30_days_labels()
    day_counts: dict[str, int] = defaultdict(int)
    try:
        events = _http_json(
            f"https://api.github.com/users/{username}/events/public?per_page=100",
            headers=headers,
        )
        for ev in events:
            day = (ev.get("created_at") or "")[:10]
            if not day:
                continue
            etype = ev.get("type", "")
            if etype == "PushEvent":
                commits = len((ev.get("payload") or {}).get("commits") or [])
                day_counts[day] += max(1, commits)
            else:
                day_counts[day] += 1
    except Exception:
        pass

    daily_contribs = [day_counts.get(d, 0) for d in days_30]
    contributions_1y = sum(day_counts.values())
    cum_forks = [total_forks for _ in days_30]

    stars_by_repo = [
        {"name": r["name"], "stars": int(r.get("stargazers_count", 0))}
        for r in repos_sorted
        if int(r.get("stargazers_count", 0)) > 0
    ]

    return {
        "source": "rest",
        "login": user["login"],
        "name": user.get("name") or "",
        "bio": user.get("bio") or "",
        "company": user.get("company") or "",
        "location": user.get("location") or "",
        "followers": followers,
        "public_repos": public_repos,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "contributions_1y": contributions_1y,
        "days_30": days_30,
        "daily_contribs_30": daily_contribs,
        "cum_forks_30": cum_forks,
        "languages_bytes": dict(sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)),
        "stars_by_repo": stars_by_repo,
        "top_repos": top_repos,
    }


def fetch_github_data(username: str) -> dict[str, Any]:
    """Fetch real GitHub data via GraphQL (if token available) or public REST API."""
    token = _get_token()
    if token:
        try:
            return _fetch_graphql(username, token)
        except Exception:
            pass
    return _fetch_rest(username, token)


if __name__ == "__main__":
    data = fetch_github_data("VEERU")
    print(json.dumps(data, indent=2))
