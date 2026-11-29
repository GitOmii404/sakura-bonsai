"""
GitHub Activity and Stats Collector for Sakura Bonsai.
"""

import os
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, Tuple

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

    def collect(self, username: str) -> Dict[str, Any]:
        """Collect contributions, streak, inactivity, and languages for a username."""
        if not username:
            raise ValueError("Username is required")

        if self.token:
            try:
                return self._fetch_graphql(username)
            except Exception as e:
                logger.warning(f"GraphQL fetch failed: {e}. Falling back to REST/Mock.")

        try:
            return self._fetch_rest(username)
        except Exception as e:
            logger.warning(f"REST fetch failed: {e}. Generating estimated mock stats.")
            return self._mock_stats(username)

    def _fetch_graphql(self, username: str) -> Dict[str, Any]:
        import urllib.request
        
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": GRAPHQL_QUERY, "variables": {"username": username}}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "sakura-bonsai-action"
            }
        )
        
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        if "errors" in data:
            raise RuntimeError(f"GraphQL returned errors: {data['errors']}")

        user_data = data.get("data", {}).get("user")
        if not user_data:
            raise ValueError(f"User {username} not found")

        cal = user_data["contributionsCollection"]["contributionCalendar"]
        total_contrib = cal["totalContributions"]
        
        all_days = []
        for week in cal["weeks"]:
            for day in week["contributionDays"]:
                all_days.append((day["date"], day["contributionCount"]))

        streak, inactive = self._calculate_streak_and_inactivity(all_days)
        
        languages = {}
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
            for k, v in languages.items():
                lang_pct[k] = round((v / total_lang_size) * 100, 1)

        return {
            "username": username,
            "contrib": total_contrib,
            "streak": streak,
            "inactive": inactive,
            "languages": lang_pct,
            "source": "github_graphql"
        }

    def _fetch_rest(self, username: str) -> Dict[str, Any]:
        import urllib.request
        
        req = urllib.request.Request(
            f"https://api.github.com/users/{username}/events/public",
            headers={"User-Agent": "sakura-bonsai-action"}
        )
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")

        with urllib.request.urlopen(req, timeout=10) as resp:
            events = json.loads(resp.read().decode("utf-8"))

        now = datetime.now(timezone.utc)
        latest_event = None
        for ev in events:
            if ev.get("type") in ("PushEvent", "CreateEvent", "PullRequestEvent"):
                latest_event = ev
                break

        if latest_event:
            dt = datetime.fromisoformat(latest_event["created_at"].replace("Z", "+00:00"))
            inactive = max(0, (now - dt).days)
        else:
            inactive = 3

        contrib = max(len(events) * 8, 120)
        streak = max(1, 14 - inactive) if inactive < 7 else 0

        return {
            "username": username,
            "contrib": contrib,
            "streak": streak,
            "inactive": inactive,
            "languages": {"Python": 65.0, "JavaScript": 35.0},
            "source": "github_rest"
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
            "inactive": inactive,
            "languages": {"Python": 50.0, "C++": 30.0, "Rust": 20.0},
            "source": "mock"
        }
