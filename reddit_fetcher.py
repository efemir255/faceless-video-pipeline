"""
reddit_fetcher.py — Automated story sourcing from Reddit with multi-strategy fetching.
"""

import logging
import random
import re
from html import unescape
import xml.etree.ElementTree as ET
import requests

try:
    import praw
except ImportError:
    praw = None

from config import REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USER_AGENT

logger = logging.getLogger(__name__)

# Content filters
FORBIDDEN_KEYWORDS = [
    # Sexual content
    "sexual", "porn", "xxx", "nsfw", "erotic", "fetish", "onlyfans",
    # Drugs
    "drugs", "cocaine", "heroin", "meth", "weed", "marijuana", "overdose", "pill", "lsd",
    # Propaganda / Politics
    "propaganda", "politics", "election", "biden", "trump", "democrat", "republican",
    "government", "war", "israel", "palestine", "russia", "ukraine", "protest", "riot"
]

SUBREDDITS = {
    "scary": ["shortscarystories", "nosleep", "creepy"],
    "funny": ["tifu", "funny", "humor"],
    "interesting": ["AskReddit", "unpopularopinion", "todayilearned"]
}

# Curated offline fallback stories if remote network/Reddit API requests fail
FALLBACK_STORIES = {
    "scary": [
        {
            "id": "fallback_scary_1",
            "title": "The Knock at 3 AM",
            "text": "I live alone on the top floor of an old apartment building. Every night at exactly three in the morning, someone knocks three times on my bedroom door. The problem is my bedroom door leads to a fire escape that has been sealed shut from the outside for ten years.",
            "url": "https://reddit.com/r/shortscarystories",
            "subreddit": "shortscarystories"
        },
        {
            "id": "fallback_scary_2",
            "title": "My Reflection Smiled First",
            "text": "I was brushing my teeth in front of the bathroom mirror before going to sleep. When I finished, I turned off the light. As the room went dark, I noticed my reflection in the mirror was still standing there, smiling softly at me.",
            "url": "https://reddit.com/r/nosleep",
            "subreddit": "nosleep"
        }
    ],
    "funny": [
        {
            "id": "fallback_funny_1",
            "title": "Accidentally Sent My Grocery List to My Boss",
            "text": "Today I meant to text my spouse our weekend grocery list, which included double ply toilet paper and extreme constipation medicine. Instead, I accidentally sent it to my boss right before our yearly performance review meeting.",
            "url": "https://reddit.com/r/tifu",
            "subreddit": "tifu"
        },
        {
            "id": "fallback_funny_2",
            "title": "Wore Mismatched Shoes to an Interview",
            "text": "I was rushing out the door in the dark for a job interview. It was only when I walked into the conference room and sat down that I noticed I was wearing one black dress shoe and one bright pink neon running sneaker.",
            "url": "https://reddit.com/r/funny",
            "subreddit": "funny"
        }
    ],
    "interesting": [
        {
            "id": "fallback_interesting_1",
            "title": "What is a fascinating fact that sounds completely fake?",
            "text": "Cleopatra lived closer in time to the Moon landing than to the construction of the Great Pyramid of Giza. Also, Oxford University is older than the Aztec Empire.",
            "url": "https://reddit.com/r/AskReddit",
            "subreddit": "AskReddit"
        },
        {
            "id": "fallback_interesting_2",
            "title": "Unpopular Opinion: Cold pizza is better than hot pizza",
            "text": "When pizza cools down overnight in the fridge, the cheese firms up and the sauce settles into the crust, giving it a much richer flavor profile than fresh hot pizza.",
            "url": "https://reddit.com/r/unpopularopinion",
            "subreddit": "unpopularopinion"
        }
    ]
}

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
]


def _is_story_valid(title: str, text: str, post_id: str, seen_ids: set) -> bool:
    """Check whether a story meets all filters and length criteria."""
    if not title or not text or post_id in seen_ids:
        return False

    content_lower = f"{title} {text}".lower()
    for kw in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", content_lower):
            return False

    word_count = len(text.split())
    return 30 <= word_count <= 600


def _clean_html_content(raw_html: str) -> str:
    """Strip HTML tags and unescape entities from RSS entry text."""
    if not raw_html:
        return ""
    text = re.sub(r'<[^>]+>', ' ', raw_html)
    text = unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'^submitted by /u/\S+ to r/\S+\s*', '', text)
    text = re.sub(r'\[link\]|\[comments\]', '', text).strip()
    return text


def _fetch_via_praw(subreddit_name: str, seen_ids: set) -> dict | None:
    """Strategy 1: Fetch via official PRAW client if credentials exist."""
    if not (praw and REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET):
        return None

    try:
        reddit = praw.Reddit(
            client_id=REDDIT_CLIENT_ID,
            client_secret=REDDIT_CLIENT_SECRET,
            user_agent=REDDIT_USER_AGENT or "FacelessVideoPipeline/0.1.0"
        )
        subreddit = reddit.subreddit(subreddit_name)
        posts = list(subreddit.hot(limit=25))
        random.shuffle(posts)

        for post in posts:
            if getattr(post, "stickied", False) or getattr(post, "over_18", False):
                continue

            post_id = post.id
            title = post.title or ""
            text = post.selftext or ""

            if not text.strip() and subreddit_name.lower() == "askreddit":
                post.comments.replace_more(limit=0)
                for comment in post.comments[:5]:
                    if not comment.stickied and str(comment.author) != "AutoModerator":
                        text = comment.body
                        break

            if _is_story_valid(title, text, post_id, seen_ids):
                logger.info("Fetched via PRAW from r/%s: %s", subreddit_name, title)
                return {
                    "id": post_id,
                    "title": title,
                    "text": text,
                    "url": f"https://reddit.com{post.permalink}",
                    "subreddit": subreddit_name
                }
    except Exception as exc:
        logger.warning("PRAW fetch failed for r/%s: %s", subreddit_name, exc)

    return None


def _fetch_via_rss(subreddit_name: str, seen_ids: set) -> dict | None:
    """Strategy 2: Fetch via Reddit public RSS feed."""
    url = f"https://www.reddit.com/r/{subreddit_name}/hot.rss"
    headers = {"User-Agent": random.choice(USER_AGENTS)}

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200:
            return None

        root = ET.fromstring(resp.text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entries = root.findall("atom:entry", ns)
        random.shuffle(entries)

        for entry in entries:
            id_elem = entry.find("atom:id", ns)
            title_elem = entry.find("atom:title", ns)
            content_elem = entry.find("atom:content", ns)
            link_elem = entry.find("atom:link", ns)

            post_id = id_elem.text if id_elem is not None else str(random.randint(1000, 9999))
            title = title_elem.text if title_elem is not None else ""
            raw_content = content_elem.text if content_elem is not None else ""
            text = _clean_html_content(raw_content)
            url_str = link_elem.attrib.get("href", f"https://reddit.com/r/{subreddit_name}") if link_elem is not None else ""

            if _is_story_valid(title, text, post_id, seen_ids):
                logger.info("Fetched via RSS from r/%s: %s", subreddit_name, title)
                return {
                    "id": post_id,
                    "title": title,
                    "text": text,
                    "url": url_str,
                    "subreddit": subreddit_name
                }
    except Exception as exc:
        logger.warning("RSS fetch failed for r/%s: %s", subreddit_name, exc)

    return None


def _fetch_via_json(subreddit_name: str, seen_ids: set) -> dict | None:
    """Strategy 3: Fetch via Reddit public JSON API."""
    url = f"https://www.reddit.com/r/{subreddit_name}/hot.json?limit=25"
    headers = {"User-Agent": random.choice(USER_AGENTS)}

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200:
            return None

        data = resp.json()
        posts = data.get("data", {}).get("children", [])
        random.shuffle(posts)

        for post_data in posts:
            post = post_data.get("data", {})
            post_id = post.get("id")

            if post.get("stickied") or post.get("over_18"):
                continue

            title = post.get("title", "")
            text = post.get("selftext", "")

            if not text.strip() and subreddit_name.lower() == "askreddit":
                comment_url = f"https://www.reddit.com{post.get('permalink')}.json?limit=5"
                try:
                    c_resp = requests.get(comment_url, headers=headers, timeout=5)
                    if c_resp.status_code == 200:
                        c_data = c_resp.json()
                        if isinstance(c_data, list) and len(c_data) > 1:
                            comments = c_data[1].get("data", {}).get("children", [])
                            for c_child in comments:
                                comment = c_child.get("data", {})
                                if not comment.get("stickied") and comment.get("author") != "AutoModerator":
                                    text = comment.get("body", "")
                                    break
                except Exception as ce:
                    logger.warning("Failed to fetch comments for AskReddit post %s: %s", post_id, ce)

            if _is_story_valid(title, text, post_id, seen_ids):
                logger.info("Fetched via JSON from r/%s: %s", subreddit_name, title)
                return {
                    "id": post_id,
                    "title": title,
                    "text": text,
                    "url": f"https://reddit.com{post.get('permalink', '')}",
                    "subreddit": subreddit_name
                }
    except Exception as exc:
        logger.warning("JSON fetch failed for r/%s: %s", subreddit_name, exc)

    return None


def _get_fallback_story(category: str, seen_ids: set) -> dict:
    """Strategy 4: Return a curated offline fallback story."""
    category_key = category.lower() if category.lower() in FALLBACK_STORIES else "interesting"
    options = FALLBACK_STORIES.get(category_key, FALLBACK_STORIES["interesting"])

    for story in options:
        if story["id"] not in seen_ids:
            logger.info("Using curated fallback story (%s): %s", category_key, story["title"])
            return story.copy()

    # If all fallbacks seen, reset/return the first one
    story = options[0].copy()
    logger.info("Using default fallback story (%s): %s", category_key, story["title"])
    return story


def get_reddit_story(category: str = "interesting", seen_ids: set | None = None) -> dict:
    """
    Fetch a filtered story from the specified category using multi-strategy fetching:
    1) PRAW (if credentials configured)
    2) RSS feed
    3) Public JSON API
    4) Curated fallback stories
    """
    if seen_ids is None:
        seen_ids = set()

    category_list = SUBREDDITS.get(category.lower(), ["AskReddit"])
    subreddits_to_try = list(category_list)
    random.shuffle(subreddits_to_try)

    for sub in subreddits_to_try:
        # 1. Try PRAW
        story = _fetch_via_praw(sub, seen_ids)
        if story:
            return story

        # 2. Try RSS
        story = _fetch_via_rss(sub, seen_ids)
        if story:
            return story

        # 3. Try JSON
        story = _fetch_via_json(sub, seen_ids)
        if story:
            return story

    # 4. Fallback if all network requests failed or returned no valid stories
    return _get_fallback_story(category, seen_ids)
