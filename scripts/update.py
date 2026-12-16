#!/usr/bin/env python3
"""Fetch latest YouTube videos and note articles into data.json.

Run by GitHub Actions on a schedule; the static page reads data.json,
so the site stays current without manual edits.
"""
import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

YOUTUBE_RSS = "https://www.youtube.com/feeds/videos.xml?channel_id=UCXVgj0M2_GnebmirsoKm21g"
NOTE_RSS = "https://note.com/krockworks/rss"
OUT = Path(__file__).resolve().parent.parent / "data.json"
UA = {"User-Agent": "krockworks-official-site updater"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read()


def youtube_videos(limit=9):
    # Fetch extra entries so filtering old 24/7 live broadcasts
    # (only the newest one is kept) still leaves a full list.
    root = ET.fromstring(fetch(YOUTUBE_RSS))
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    videos = []
    for entry in root.findall("atom:entry", ns)[: limit + 6]:
        vid = entry.findtext("yt:videoId", namespaces=ns)
        thumb = entry.find("media:group/media:thumbnail", ns)
        videos.append({
            "id": vid,
            "title": entry.findtext("atom:title", namespaces=ns),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "published": entry.findtext("atom:published", namespaces=ns),
            "thumbnail": thumb.get("url") if thumb is not None else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
        })
    # Keep only the newest 24/7 live broadcast; drop older ones.
    seen_live = False
    kept = []
    for v in videos:
        is_live = "24/7" in v["title"] or "Non-stop Radio" in v["title"]
        if is_live and seen_live:
            continue
        seen_live = seen_live or is_live
        kept.append(v)
    return kept[:limit]


def note_articles(limit=6):
    root = ET.fromstring(fetch(NOTE_RSS))
    articles = []
    for item in root.findall("./channel/item")[:limit]:
        articles.append({
            "title": item.findtext("title"),
            "url": item.findtext("link"),
            "published": item.findtext("pubDate"),
        })
    return articles


def main():
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            old = {}
    data = {
        "videos": youtube_videos() or old.get("videos", []),
        "articles": note_articles() or old.get("articles", []),
    }
    # Only stamp a new time when content actually changed, so the
    # scheduled workflow does not create empty commits.
    if data.get("videos") == old.get("videos") and data.get("articles") == old.get("articles"):
        print("No changes.")
        return
    data["updated_at"] = datetime.now(timezone.utc).isoformat()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated: {len(data['videos'])} videos, {len(data['articles'])} articles.")


if __name__ == "__main__":
    main()
