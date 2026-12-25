"""Collect Reddit posts and comments about buying and wearing astrological gemstones
(Neelam, Pukhraj, Ruby/Manik, Emerald/Panna), Dec 2021 - Dec 2026.

Source: Arctic Shift (https://arctic-shift.photon-reddit.com), a public research archive of Reddit.
Reads only public data. No login, no Reddit API key.

Usage (from the part2 folder, with the project's venv active):
    python collect_reddit.py --test      # 1 quick query: checks the archive is up (10 seconds)
    python collect_reddit.py             # full run (about 5-20 minutes); safe to stop and re-run

Writes, in part2/data/:
    posts.jsonl            every post found (raw fields + which searches found it)
    comments.jsonl         comments for the relevant posts
    collection_log.csv     every search: subreddit, words, posts found, errors
    run_summary.json       totals, dates, time taken
"""
import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

API = "https://arctic-shift.photon-reddit.com/api"
AFTER, BEFORE = "2021-12-01", "2027-01-01"          # Dec 2021 to the end of Dec 2026
OUT = Path(__file__).parent / "data"
HEADERS = {"User-Agent": "astrolaabh-research/1.0 (student assignment; contact sonitanay23@gmail.com)"}

# Where people talk about buying gemstones: gem communities, astrology, Indian city/general subs, jewellery
SUBREDDITS = [
    "gemstones", "Gemstones", "gems", "sapphires", "Rubies", "emeralds", "gemology",
    "astrology", "vedicastrology", "IndianAstrology", "Jyotish", "AstrologyChartShare",
    "india", "AskIndia", "indiasocial", "IndiaSpeaks", "IndianFashionAddicts",
    "mumbai", "delhi", "bangalore", "hyderabad", "Chennai", "pune", "kolkata", "jaipur",
    "jewelry", "Jewelry", "jewellery", "IndianJewellery",
]

# Each stone by its Indian and English names, plus general words
SEARCH_WORDS = [
    "neelam", "blue sapphire", "pukhraj", "pukhraaj", "yellow sapphire",
    "manik", "ruby", "panna", "emerald",
    "gemstone", "gem stone", "ratna", "navratna",
    # experience and outcome posts (how people felt, what happened after wearing)
    "gemstone effects", "after wearing", "gemstone experience", "gemstone results", "gemstone suit",
]

STONE = re.compile(r"neelam|nilam|pukhra+j|pukhraj|manik|manikya|panna|sapphire|ruby|rubies|emerald|"
                   r"gemstone|gem stone|\bgems?\b|ratna|navratna|jyotish|astrolog", re.I)
CONTEXT = re.compile(r"\bbuy|bought|purchas|price|cost|seller|jewell?er|shop|store|online|certif|\blab\b|"
                     r"\bgia\b|\bigi\b|iigj|gii|fake|real|genuine|scam|heat|treat|wear|wore|wearing|"
                     r"effect|result|suit|astrolog|pandit|recommend|ring|pendant|carat|ratti", re.I)
NOISE = re.compile(r"\bruby on rails\b|\bruby (gem|code|script|dev|version)\b|\brails\b|\brubygems\b|"
                   r"\bpokemon\b|\bemerald (city|isle|coast)\b", re.I)

MAX_PAGES_PER_SEARCH = 10     # 100 posts a page
MAX_COMMENTS_PER_POST = 300


def get(path, params, tries=5):
    """GET with retries for a busy archive (429/5xx)."""
    for i in range(tries):
        try:
            r = requests.get(f"{API}/{path}", params=params, headers=HEADERS, timeout=60)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict) and data.get("error"):
                    return None, str(data["error"])
                return (data.get("data") if isinstance(data, dict) else data) or [], None
            err = f"HTTP {r.status_code}"
            if r.status_code not in (429, 500, 502, 503, 504):
                return None, err + ": " + r.text[:200]
        except requests.RequestException as e:
            err = str(e)[:200]
        wait = 5 * (i + 1)
        print(f"      archive busy ({err}), retrying in {wait}s")
        time.sleep(wait)
    return None, err


def relevant(post):
    text = f"{post.get('title', '')} {post.get('selftext', '')}"
    return bool(STONE.search(text)) and bool(CONTEXT.search(text)) and not NOISE.search(text)


def search_posts(sub, words):
    found, after, err = [], AFTER, None
    for _ in range(MAX_PAGES_PER_SEARCH):
        rows, err = get("posts/search", {"subreddit": sub, "query": words, "after": after, "before": BEFORE,
                                         "limit": 100, "sort": "asc"})
        if rows is None or not rows:
            break
        found += rows
        if len(rows) < 100:
            break
        after = int(rows[-1]["created_utc"]) + 1
        time.sleep(0.5)
    return found, err


def comments_for(post_id):
    out, after = [], AFTER
    for link in (post_id, f"t3_{post_id}"):           # the archive accepts one of these forms
        while len(out) < MAX_COMMENTS_PER_POST:
            rows, err = get("comments/search", {"link_id": link, "after": after, "limit": 100, "sort": "asc"})
            if not rows:
                break
            out += rows
            if len(rows) < 100:
                break
            after = int(rows[-1]["created_utc"]) + 1
            time.sleep(0.4)
        if out:
            break
    return out[:MAX_COMMENTS_PER_POST]


def keep_post(p):
    return {k: p.get(k) for k in ("id", "subreddit", "title", "selftext", "author", "created_utc", "score",
                                  "num_comments", "permalink", "link_flair_text", "removed_by_category")}


def keep_comment(c):
    return {k: c.get(k) for k in ("id", "link_id", "parent_id", "subreddit", "body", "author",
                                  "created_utc", "score", "permalink")}


def test():
    print("Testing the archive with one search (r/gemstones, 'sapphire')...")
    rows, err = get("posts/search", {"subreddit": "gemstones", "query": "sapphire", "after": AFTER,
                                     "before": BEFORE, "limit": 5, "sort": "asc"})
    if rows is None:
        print(f"FAILED: {err}\nThe archive may be down. Try again in an hour.")
        sys.exit(1)
    print(f"OK: {len(rows)} posts returned. First one:")
    if rows:
        p = rows[0]
        print(f"  {datetime.fromtimestamp(int(p['created_utc']), timezone.utc):%d %b %Y}  r/{p['subreddit']}  {p['title'][:90]}")
        c = comments_for(p["id"])
        print(f"  comments fetched for it: {len(c)}")
    print("\nThe archive works. Run the full collection with:  python collect_reddit.py")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="one quick search to check the archive is up")
    a = ap.parse_args()
    if a.test:
        return test()

    OUT.mkdir(exist_ok=True)
    start = time.time()
    posts = {}
    if (OUT / "posts.jsonl").exists():                 # resume a stopped run
        for line in (OUT / "posts.jsonl").read_text().splitlines():
            p = json.loads(line)
            posts[p["id"]] = p
    done = set()
    log_path = OUT / "collection_log.csv"
    if log_path.exists():
        with log_path.open() as f:
            done = {(r["subreddit"], r["words"]) for r in csv.DictReader(f) if not r["error"]}
    new_log = not log_path.exists()

    total = len(SUBREDDITS) * len(SEARCH_WORDS)
    with log_path.open("a", newline="") as f:
        log = csv.writer(f)
        if new_log:
            log.writerow(["subreddit", "words", "posts_found", "relevant", "error", "time_utc"])
        n = 0
        for sub in SUBREDDITS:
            for words in SEARCH_WORDS:
                n += 1
                if (sub, words) in done:
                    continue
                rows, err = search_posts(sub, words)
                rel = 0
                for p in rows:
                    if not relevant(p):
                        continue
                    rel += 1
                    rec = posts.setdefault(p["id"], {**keep_post(p), "found_by": []})
                    rec["found_by"].append(f"r/{sub}: {words}")
                log.writerow([sub, words, len(rows), rel, err or "", datetime.now(timezone.utc).isoformat()])
                f.flush()
                print(f"[{n}/{total}] r/{sub:<22} {words:<20} {len(rows):>4} found, {rel:>3} relevant"
                      + (f"  ERROR {err}" if err else ""))
                time.sleep(0.5)
                (OUT / "posts.jsonl").write_text("\n".join(json.dumps(p, ensure_ascii=False) for p in posts.values()))

    print(f"\n{len(posts)} relevant posts. Fetching comments...")
    have = set()
    cpath = OUT / "comments.jsonl"
    if cpath.exists():
        have = {json.loads(l)["link_id"].replace("t3_", "") for l in cpath.read_text().splitlines() if l}
    with cpath.open("a") as cf:
        todo = [p for p in posts.values() if (p.get("num_comments") or 0) > 0 and p["id"] not in have]
        for i, p in enumerate(todo, 1):
            cs = comments_for(p["id"])
            for c in cs:
                cf.write(json.dumps(keep_comment(c), ensure_ascii=False) + "\n")
            cf.flush()
            if i % 10 == 0 or i == len(todo):
                print(f"  comments: {i}/{len(todo)} posts done")

    ncom = sum(1 for _ in cpath.open()) if cpath.exists() else 0
    dates = sorted(int(p["created_utc"]) for p in posts.values())
    summary = {
        "source": "Arctic Shift Reddit archive (arctic-shift.photon-reddit.com)",
        "window": f"{AFTER} to {BEFORE} (exclusive)",
        "subreddits_searched": len(SUBREDDITS), "search_words": len(SEARCH_WORDS),
        "relevant_posts": len(posts), "comments": ncom,
        "first_post": datetime.fromtimestamp(dates[0], timezone.utc).date().isoformat() if dates else None,
        "last_post": datetime.fromtimestamp(dates[-1], timezone.utc).date().isoformat() if dates else None,
        "minutes": round((time.time() - start) / 60, 1),
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))
    print("\nDone.", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
