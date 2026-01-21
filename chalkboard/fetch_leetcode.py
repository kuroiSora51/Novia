import requests

LEETCODE_GRAPHQL = "https://leetcode.com/graphql"

QUERY_DAILY = """
query questionOfToday {
  activeDailyCodingChallengeQuestion {
    date
    link
    question {
      title
      titleSlug
      difficulty
      topicTags { name slug }
    }
  }
}
"""

def fetch_leetcode_daily(timeout_s: float = 10.0) -> dict:
    """
    Returns:
      {
        "date": "YYYY-MM-DD",
        "title": "...",
        "slug": "...",
        "difficulty": "Easy|Medium|Hard",
        "url": "https://leetcode.com/problems/<slug>/",
        "tags": ["Array", ...]
      }
    """
    resp = requests.post(
        LEETCODE_GRAPHQL,
        json={"query": QUERY_DAILY, "variables": {}},
        headers={
            "Content-Type": "application/json",
            # Helps avoid some anti-bot weirdness:
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://leetcode.com/",
        },
        timeout=timeout_s,
    )
    resp.raise_for_status()
    data = resp.json()["data"]["activeDailyCodingChallengeQuestion"]

    q = data["question"]
    slug = q["titleSlug"]
    return {
        "date": data["date"],
        "title": q["title"],
        "slug": slug,
        "difficulty": q["difficulty"],
        "url": f"https://leetcode.com/problems/{slug}/",
        "tags": [t["name"] for t in (q.get("topicTags") or [])],
    }
