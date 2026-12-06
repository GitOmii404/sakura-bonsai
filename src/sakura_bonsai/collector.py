"""
GitHub Activity and Stats Collector for Sakura Bonsai.
"""

import os
import json
import logging
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List

logger = logging.getLogger("sakura_bonsai.collector")

GRAPHQL_QUERY = """
query($username: String!) {
  user(login: $username) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
    repositories(first: 20, orderBy: {field: PUSHED_AT, direction: DESC}, isFork: false) {
      nodes {
        languages(first: 5, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""

class GitHubCollector:
    """Collects real-time GitHub stats for a user."""
    
    def __init__(self, token: Optional[str] = None):
        self.token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    def collect(self, username: str, allow_mock: bool = True) -> Dict[str, Any]:
        """Collect contributions, streaks, consistency, inactivity, and languages for a username."""
        if not username:
            raise ValueError("Username is required")

        graphql_error = None
        if self.token:
            try:
                return self._fetch_graphql(username)
            except Exception as e:
                graphql_error = str(e)
                logger.warning(f"⚠️ GraphQL fetch failed ({e}). Trying REST API fallback.")
        else:
            logger.warning("⚠️ No GitHub token provided; GraphQL unavailable. Trying public REST API fallback.")

        try:
            return self._fetch_rest(username)
        except Exception as e:
            if not allow_mock:
                raise RuntimeError(
                    f"Unable to fetch real GitHub stats for @{username} "
                    f"(GraphQL: {graphql_error or 'no token'}; REST: {e})"
                ) from e
            logger.warning(
                f"⚠️ REST fallback failed ({e}). Using synthetic MOCK stats for @{username} — "
                f"pass --token / GITHUB_TOKEN for authentic data or --strict to disallow mock data."
            )
            return self._mock_stats(username)

    def _github_get_json(self, url: str) -> Any:
        req = urllib.request.Request(url, headers={"User-Agent": "sakura-bonsai-action"})
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            rem = e.headers.get("X-RateLimit-Remaining") if e.headers else None
            reset = e.headers.get("X-RateLimit-Reset") if e.headers else None
            if e.code in (403, 429) and rem == "0":
                raise RuntimeError(f"GitHub REST rate limit exceeded (HTTP {e.code}, reset={reset})") from e
            raise RuntimeError(f"GitHub REST HTTP {e.code}: {e.reason}") from e

    def _fetch_graphql(self, username: str) -> Dict[str, Any]:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": GRAPHQL_QUERY, "variables": {"username": username}}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "sakura-bonsai-action"
            }
        )

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            rem = e.headers.get("X-RateLimit-Remaining") if e.headers else None
            if e.code == 401:
                raise RuntimeError("GitHub GraphQL authentication failed (HTTP 401: invalid token)") from e
            if e.code in (403, 429) and rem == "0":
                raise RuntimeError(f"GitHub GraphQL rate limit exceeded (HTTP {e.code})") from e
            raise RuntimeError(f"GitHub GraphQL HTTP {e.code}: {e.reason}") from e

        if "errors" in data:
            raise RuntimeError(f"GraphQL returned errors: {data['errors']}")

        user_data = data.get("data", {}).get("user")
        if not user_data:
            raise ValueError(f"User {username} not found")

        cal = user_data["contributionsCollection"]["contributionCalendar"]
        total_contrib = cal["totalContributions"]

        all_days: List[Tuple[str, int]] = []
        for week in cal["weeks"]:
            for day in week["contributionDays"]:
                all_days.append((day["date"], day["contributionCount"]))

        metrics = self._calculate_activity_metrics(all_days)

        languages: Dict[str, int] = {}
        total_lang_size = 0
        repos = user_data.get("repositories", {}).get("nodes", [])
        for r in repos:
            edges = r.get("languages", {}).get("edges", [])
            for e in edges:
                name = e["node"]["name"]
                size = e["size"]
                languages[name] = languages.get(name, 0) + size
                total_lang_size += size

        lang_pct = {}
        if total_lang_size > 0:
            for k, v in sorted(languages.items(), key=lambda kv: (-kv[1], kv[0])):
                lang_pct[k] = round((v / total_lang_size) * 100, 1)

        return {
            "username": username,
            "contrib": total_contrib,
            "streak": metrics["streak"],
            "longest_streak": metrics["longest_streak"],
            "consistency_pct": metrics["consistency_pct"],
            "inactive": metrics["inactive"],
            "languages": lang_pct,
            "source": "github_graphql",
            "is_fallback": False,
        }

    def _fetch_rest(self, username: str) -> Dict[str, Any]:
        events = self._github_get_json(f"https://api.github.com/users/{username}/events/public")

        # Fetch real public repositories for genuine language breakdown
        lang_weights: Dict[str, int] = {}
        try:
            repos = self._github_get_json(
                f"https://api.github.com/users/{username}/repos?sort=pushed&per_page=20&type=owner"
            )
            for repo in repos:
                if repo.get("fork"):
                    continue
                lang = repo.get("language")
                if lang:
                    weight = max(1, int(repo.get("size") or 1))
                    lang_weights[lang] = lang_weights.get(lang, 0) + weight
        except Exception as e:
            logger.warning(f"REST repo language fetch failed: {e}")

        total_weight = sum(lang_weights.values())
        lang_pct = {}
        if total_weight > 0:
            for k, v in sorted(lang_weights.items(), key=lambda kv: (-kv[1], kv[0])):
                lang_pct[k] = round((v / total_weight) * 100, 1)

        now = datetime.now(timezone.utc)
        active_dates = set()
        latest_dt = None
        for ev in events:
            if ev.get("type") in ("PushEvent", "CreateEvent", "PullRequestEvent", "IssuesEvent"):
                created = ev.get("created_at")
                if created:
                    dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                    active_dates.add(dt.date().isoformat())
                    if latest_dt is None or dt > latest_dt:
                        latest_dt = dt

        if latest_dt is not None:
            inactive = max(0, (now - latest_dt).days)
        else:
            inactive = 7

        # Estimate recent activity conservatively from observed public events without fabricating large totals
        contrib = len(events)
        streak = 1 if (active_dates and inactive <= 2) else 0
        consistency_pct = round((len(active_dates) / 30.0) * 100, 1) if events else 0.0

        return {
            "username": username,
            "contrib": contrib,
            "streak": streak,
            "longest_streak": streak,
            "consistency_pct": min(100.0, consistency_pct),
            "inactive": inactive,
            "languages": lang_pct,
            "source": "github_rest",
            "is_fallback": True,
            "warning": "Estimated from public REST events (provide GITHUB_TOKEN for full 365-day GraphQL calendar).",
        }

    def _calculate_activity_metrics(
        self, days: list, reference_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Compute current streak, longest streak, inactivity, and rolling consistency percentage."""
        streak, inactive = self._calculate_streak_and_inactivity(days, reference_date=reference_date)
        if not days:
            return {
                "streak": 0,
                "longest_streak": 0,
                "inactive": 0,
                "consistency_pct": 0.0,
                "active_days": 0,
                "total_days": 0,
            }

        days_sorted = sorted(days, key=lambda d: d[0])
        longest_streak = 0
        cur_run = 0
        active_days = 0
        for _, count in days_sorted:
            if count > 0:
                active_days += 1
                cur_run += 1
                if cur_run > longest_streak:
                    longest_streak = cur_run
            else:
                cur_run = 0

        total_days = len(days_sorted)
        consistency_pct = round((active_days / float(total_days)) * 100.0, 1) if total_days > 0 else 0.0
        return {
            "streak": streak,
            "longest_streak": longest_streak,
            "inactive": inactive,
            "consistency_pct": consistency_pct,
            "active_days": active_days,
            "total_days": total_days,
        }

    def _calculate_streak_and_inactivity(self, days: list, reference_date: Optional[datetime] = None) -> Tuple[int, int]:
        if not days:
            return 0, 0

        days_sorted = sorted(days, key=lambda d: d[0])
        last_active_idx = None
        for idx in range(len(days_sorted) - 1, -1, -1):
            if days_sorted[idx][1] > 0:
                last_active_idx = idx
                break

        if last_active_idx is None:
            return 0, len(days_sorted)

        last_date = datetime.strptime(days_sorted[last_active_idx][0], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        curr_date = reference_date or datetime.now(timezone.utc)
        inactive = max(0, (curr_date - last_date).days)

        streak = 0
        for idx in range(last_active_idx, -1, -1):
            if days_sorted[idx][1] > 0:
                streak += 1
            else:
                break

        if inactive > 2:
            streak = 0

        return streak, inactive

    def _mock_stats(self, username: str) -> Dict[str, Any]:
        import hashlib
        h = int(hashlib.md5(username.encode("utf-8")).hexdigest(), 16)
        contrib = 200 + (h % 1200)
        streak = 15 + ((h >> 4) % 65)
        inactive = (h >> 8) % 4
        return {
            "username": username,
            "contrib": contrib,
            "streak": streak,
            "longest_streak": streak,
            "consistency_pct": 0.0,
            "inactive": inactive,
            "languages": {"Python": 50.0, "C++": 30.0, "Rust": 20.0},
            "source": "mock",
            "is_fallback": True,
            "warning": "Synthetic mock data generated from username hash (GitHub API unreachable).",
        }
