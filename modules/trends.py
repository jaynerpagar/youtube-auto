"""
Discover trending topics for a given niche.
Sources: Google Trends → Reddit → static fallback
"""
from __future__ import annotations
import os, json, random, time
import requests

FALLBACK_TOPICS = {
    "personal finance": [
        "5 money habits that changed my life",
        "How I saved $10,000 in one year",
        "Budgeting tips nobody tells you",
        "Passive income ideas for beginners",
        "Why most people stay broke",
    ],
    "fitness": [
        "Morning routine for fat loss",
        "5 exercises you should do every day",
        "How to build muscle at home with no equipment",
        "The truth about intermittent fasting",
        "Beginner workout plan that actually works",
    ],
    "motivation": [
        "Habits of highly successful people",
        "How to stop procrastinating forever",
        "Morning routines of billionaires",
        "Why discipline beats motivation",
        "Daily habits that will change your life",
    ],
    "technology": [
        "AI tools that will replace your job",
        "5 apps that make you more productive",
        "How to make money with AI in 2025",
        "Tech gadgets worth buying this year",
        "The future of artificial intelligence",
    ],
    "default": [
        "Life-changing habits you need to start today",
        "Things successful people do differently",
        "Secrets nobody wants you to know",
        "How to transform your life in 30 days",
        "The mindset shift that changes everything",
    ],
}


def get_google_trends(niche: str) -> list[str]:
    try:
        from pytrends.request import TrendReq
        print("  [trends] Querying Google Trends...")
        pt = TrendReq(hl="en-US", tz=360, timeout=(10, 25))
        kw = niche if niche else "how to"
        pt.build_payload([kw], cat=0, timeframe="now 7-d", geo="US")
        related = pt.related_queries()
        topics = []
        if kw in related:
            df_top = related[kw].get("top")
            df_rising = related[kw].get("rising")
            for df in [df_rising, df_top]:
                if df is not None and not df.empty:
                    topics.extend(df["query"].head(5).tolist())
        if topics:
            print(f"  [trends] Found {len(topics)} Google trends")
            return topics[:10]
    except Exception as e:
        print(f"  [trends] Google Trends failed: {e}")
    return []


def get_reddit_trends(niche: str) -> list[str]:
    try:
        print("  [trends] Querying Reddit...")
        subreddits = _niche_to_subreddits(niche)
        topics = []
        for sub in subreddits[:2]:
            url = f"https://www.reddit.com/r/{sub}/hot.json?limit=10"
            headers = {"User-Agent": "youtube-auto-bot/1.0"}
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                posts = data.get("data", {}).get("children", [])
                for p in posts:
                    title = p["data"].get("title", "")
                    if title and len(title) > 10:
                        topics.append(title)
            time.sleep(0.5)
        if topics:
            print(f"  [trends] Found {len(topics)} Reddit topics")
            return topics[:10]
    except Exception as e:
        print(f"  [trends] Reddit failed: {e}")
    return []


def _niche_to_subreddits(niche: str) -> list[str]:
    mapping = {
        "personal finance": ["personalfinance", "financialindependence"],
        "fitness": ["fitness", "bodyweightfitness"],
        "motivation": ["getmotivated", "selfimprovement"],
        "technology": ["technology", "artificial"],
        "cooking": ["recipes", "cooking"],
        "travel": ["travel", "solotravel"],
    }
    niche_lower = niche.lower()
    for key, subs in mapping.items():
        if key in niche_lower:
            return subs
    return ["popular", "all"]


def discover_topic(niche: str = "") -> str:
    """Return one trending topic string for the given niche."""
    print(f"[trends] Discovering topic for niche: '{niche or 'general'}'")
    all_topics: list[str] = []

    all_topics.extend(get_google_trends(niche))
    if not all_topics:
        all_topics.extend(get_reddit_trends(niche))

    if all_topics:
        chosen = random.choice(all_topics[:5])
        print(f"[trends] Chosen topic: {chosen}")
        return chosen

    # static fallback
    print("  [trends] Using static fallback topics")
    key = "default"
    for k in FALLBACK_TOPICS:
        if k in niche.lower():
            key = k
            break
    chosen = random.choice(FALLBACK_TOPICS[key])
    print(f"[trends] Fallback topic: {chosen}")
    return chosen


if __name__ == "__main__":
    import sys
    niche = sys.argv[1] if len(sys.argv) > 1 else "personal finance"
    print(discover_topic(niche))
