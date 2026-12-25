"""Turn Reddit thread pages saved by hand (Cmd+S) into clean data.

Works with pages saved from old.reddit.com (recommended: shows all comments on one page)
and from the new www.reddit.com layout.

Usage (from the part2 folder, venv active):
    python parse_saved.py

Reads:  part2/manual/*.html and ~/Downloads/astrolaabh_reddit/*.html, every page you saved
Writes: part2/data/manual_posts.jsonl, part2/data/manual_comments.jsonl, part2/data/manual_summary.txt
Safe to run as often as you like: it re-reads everything and removes duplicates.
"""
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

HERE = Path(__file__).parent
IN = HERE / "manual"
DOWNLOADS = Path.home() / "Downloads" / "astrolaabh_reddit"   # where SingleFile saves (see SEARCHES.md)
OUT = HERE / "data"
START, END = datetime(2021, 12, 22, tzinfo=timezone.utc), datetime(2026, 12, 23, tzinfo=timezone.utc)   # brief: 22 Dec 2021 to 22 Dec 2026

STONES = {
    "Neelam / blue sapphire": r"neelam|nilam|blue sapphire",
    "Pukhraj / yellow sapphire": r"pukhra+j|yellow sapphire",
    "Ruby / Manik": r"\bruby\b|\brubies\b|manik",
    "Emerald / Panna": r"emerald|\bpanna\b",
}


def ts(value):
    """Reddit timestamps come as ms, s, or ISO text."""
    if not value:
        return None
    try:
        v = float(value)
        return datetime.fromtimestamp(v / 1000 if v > 1e11 else v, timezone.utc)
    except ValueError:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
        except ValueError:
            return None


def text_of(el):
    return re.sub(r"\n{3,}", "\n\n", el.get_text("\n", strip=True)) if el else ""


def num(v):
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return None


def parse_old(soup):
    t = soup.select_one("div.thing.link")
    if not t:
        return None
    post = {
        "id": (t.get("data-fullname") or "").replace("t3_", ""),
        "subreddit": t.get("data-subreddit"),
        "author": t.get("data-author"),
        "created": ts(t.get("data-timestamp")),
        "title": text_of(t.select_one("a.title")),
        "selftext": text_of(t.select_one("div.expando div.md")),
        "score": num(t.get("data-score")),
        "num_comments": num(t.get("data-comments-count")),
        "permalink": t.get("data-permalink"),
    }
    comments = []
    for c in soup.select("div.thing.comment"):
        if "deleted" in (c.get("class") or []):
            continue
        # The comment's own entry is the first one inside it (replies come later).
        # Don't rely on direct children: compressed saves wrap them in a <p>.
        entry = c.find("div", class_="entry")
        body = entry.select_one("div.usertext-body div.md") if entry else None
        timeel = entry.find("time") if entry else None
        score = entry.select_one("span.score.unvoted") if entry else None
        parent = c.find_parent("div", class_="comment")
        comments.append({
            "id": (c.get("data-fullname") or "").replace("t1_", ""),
            "post_id": post["id"],
            "parent_id": (parent.get("data-fullname") if parent else f"t3_{post['id']}"),
            "author": c.get("data-author"),
            "created": ts(timeel.get("datetime") if timeel else None),
            "body": text_of(body),
            "score": num(score.get("title") if score else None),
            "permalink": c.get("data-permalink"),
        })
    return post, comments


def parse_new(soup):
    p = soup.find("shreddit-post")
    if not p:
        return None
    post = {
        "id": (p.get("id") or "").replace("t3_", ""),
        "subreddit": p.get("subreddit-name") or p.get("subreddit-prefixed-name", "").replace("r/", ""),
        "author": p.get("author"),
        "created": ts(p.get("created-timestamp")),
        "title": p.get("post-title") or text_of(p.find(attrs={"slot": "title"})),
        "selftext": text_of(p.find(attrs={"slot": "text-body"})),
        "score": num(p.get("score")),
        "num_comments": num(p.get("comment-count")),
        "permalink": p.get("permalink"),
    }
    comments = []
    for c in soup.find_all("shreddit-comment"):
        cid = c.get("thingid") or ""
        body = c.find(attrs={"slot": "comment"}) or soup.find(id=f"{cid}-comment-rtjson-content")
        when = c.find("faceplate-timeago") or c.find("time")
        comments.append({
            "id": cid.replace("t1_", ""),
            "post_id": post["id"],
            "parent_id": c.get("parentid") or f"t3_{post['id']}",
            "author": c.get("author"),
            "created": ts((when.get("ts") or when.get("datetime")) if when else c.get("created")),
            "body": text_of(body),
            "score": num(c.get("score")),
            "permalink": c.get("permalink"),
        })
    return post, comments


def stones_in(text):
    return [s for s, rx in STONES.items() if re.search(rx, text, re.I)] or ["General / other gemstones"]


def main():
    OUT.mkdir(exist_ok=True)
    files = sorted(f for d in (IN, DOWNLOADS) if d.exists() for f in list(d.glob("*.html")) + list(d.glob("*.htm")))
    if not files:
        print(f"No saved pages yet in {IN}. Save threads there with Cmd+S, then run this again.")
        return
    posts, comments, problems = {}, {}, []
    for f in files:
        soup = BeautifulSoup(f.read_text(errors="ignore"), "html.parser")
        parsed = parse_old(soup) or parse_new(soup)
        if not parsed or not parsed[0]["id"]:
            problems.append(f"{f.name}: not a Reddit thread page (or saved before it finished loading)")
            continue
        post, cs = parsed
        post["file"] = f.name
        if not post["permalink"]:
            canon = soup.find("link", rel="canonical")
            post["permalink"] = canon.get("href") if canon else None
        post["url"] = ("https://www.reddit.com" + post["permalink"]) if (post["permalink"] or "").startswith("/") \
            else post["permalink"]
        post["stones"] = stones_in(f"{post['title']} {post['selftext']}")
        old = posts.get(post["id"])
        if old and len(old.get("_c", [])) >= len(cs):
            continue                                     # same thread saved twice: keep the fuller copy
        post["_c"] = cs
        posts[post["id"]] = post

    in_window = out_window = 0
    for p in posts.values():
        p["in_window"] = bool(p["created"] and START <= p["created"] < END)
        in_window += p["in_window"]
        out_window += not p["in_window"]
        for c in p.pop("_c"):
            if c["body"] and c["body"] not in ("[deleted]", "[removed]") and c["id"]:
                comments[c["id"]] = c

    def dump(rows, path):
        with path.open("w") as f:
            for r in rows:
                f.write(json.dumps({k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in r.items()},
                                   ensure_ascii=False) + "\n")

    dump(posts.values(), OUT / "manual_posts.jsonl")
    dump(comments.values(), OUT / "manual_comments.jsonl")

    keep = [p for p in posts.values() if p["in_window"]]
    keep_ids = {p["id"] for p in keep}
    ncom = sum(1 for c in comments.values() if c["post_id"] in keep_ids)
    by_stone = Counter(s for p in keep for s in p["stones"])
    by_year = Counter(p["created"].year for p in keep)
    by_sub = Counter(p["subreddit"] for p in keep)
    lines = [f"Saved pages read: {len(files)}",
             f"Threads (no duplicates): {len(posts)}   in 22 Dec 2021-22 Dec 2026: {in_window}   outside: {out_window}",
             f"Comments on in-window threads: {ncom}", "",
             "By stone: " + ", ".join(f"{k} {v}" for k, v in by_stone.most_common()),
             "By year: " + ", ".join(f"{k} {v}" for k, v in sorted(by_year.items())),
             "Top subreddits: " + ", ".join(f"r/{k} {v}" for k, v in by_sub.most_common(8))]
    if problems:
        lines += ["", "Could not read:"] + [f"  {x}" for x in problems]
    (OUT / "manual_summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nProgress: {in_window}/200 threads, {ncom}/1,500 comments")


if __name__ == "__main__":
    main()
