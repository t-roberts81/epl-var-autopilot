from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from typing import Any

import requests

from .fixtures import ESPN_SUMMARY_URL, MatchInfo

GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"
USER_AGENT = "Mozilla/5.0 (compatible; epl-var-autopilot/1.0)"


def _clean_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw or "")
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def _parse_rss_items(xml_text: str, limit: int = 8) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items

    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        source = (item.findtext("source") or "").strip()
        desc = _clean_html(item.findtext("description") or "")
        if not title or not link:
            continue
        items.append(
            {
                "title": title,
                "url": link,
                "published": pub,
                "source": source,
                "snippet": desc[:280],
            }
        )
        if len(items) >= limit:
            break
    return items


def search_google_news_rss(query: str, limit: int = 6) -> list[dict[str, str]]:
    """Free, zero-key live news search via Google News RSS (UK English edition for EPL coverage)."""
    try:
        resp = requests.get(
            GOOGLE_NEWS_RSS,
            params={"q": query, "hl": "en-GB", "gl": "GB", "ceid": "GB:en"},
            headers={"User-Agent": USER_AGENT},
            timeout=15,
        )
        resp.raise_for_status()
        return _parse_rss_items(resp.text, limit=limit)
    except Exception:
        return []


def fetch_espn_match_context(event_id: str) -> str:
    """Pull rich free match context (article recap, VAR/incident commentary lines) from ESPN summary."""
    lines: list[str] = []
    try:
        resp = requests.get(ESPN_SUMMARY_URL, params={"event": str(event_id)}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return ""

    article = data.get("article") or {}
    if article.get("headline"):
        lines.append(f"ESPN Headline: {article['headline']}")
    if article.get("story"):
        lines.append("ESPN Recap Snippet: " + _clean_html(article["story"])[:1400])

    # Extract commentary entries mentioning VAR, handball, penalty, offside, red card, or foul
    var_terms = re.compile(r"\b(var|handball|penalty|offside|red card|yellow card|review|check|foul|referee)\b", re.I)
    comm_hits: list[str] = []
    for c in data.get("commentary") or []:
        text = _clean_html(c.get("text") or "")
        clock = (c.get("time") or {}).get("displayValue", "")
        if text and var_terms.search(text):
            comm_hits.append(f"{clock}: {text[:220]}".strip(": "))
    if comm_hits:
        lines.append("ESPN VAR/Card Commentary Excerpts:\n" + "\n".join(f"- {h}" for h in comm_hits[:14]))

    return "\n\n".join(lines)


def gather_free_match_research(match: MatchInfo) -> tuple[str, list[dict[str, str]]]:
    """Assemble live match reports, VAR/KMI updates, and precedent headlines without paid search APIs."""
    day = match.date_iso[:4] if match.date_iso else "2026"
    queries = [
        f'"{match.home_team}" "{match.away_team}" VAR OR referee {day}',
        f'"{match.home_team}" "{match.away_team}" KMI OR "Match Centre" OR "Mic\'d Up" {day}',
        f'"Premier League" "KMI" VAR handball OR offside OR penalty precedent 2025 OR 2026',
    ]

    all_sources: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    sections: list[str] = []

    espn_ctx = fetch_espn_match_context(match.event_id)
    if espn_ctx:
        sections.append("### ESPN Match Recap & Commentary Context\n" + espn_ctx)

    for idx, q in enumerate(queries):
        items = search_google_news_rss(q, limit=6 if idx < 2 else 5)
        if not items:
            continue
        label = (
            "Match VAR & Referee Coverage"
            if idx == 0
            else ("Official KMI / Match Centre / Mic'd Up Coverage" if idx == 1 else "Recent EPL VAR / KMI Precedent Headlines")
        )
        block_lines = []
        for it in items:
            block_lines.append(
                f"- [{it['published'][:16]}] {it['title']} — {it['snippet']}"
            )
            if it["url"] not in seen_urls and len(all_sources) < 12:
                seen_urls.add(it["url"])
                all_sources.append({"title": it["title"], "url": it["url"]})
        sections.append(f"### {label}\n" + "\n".join(block_lines))

    return "\n\n".join(sections), all_sources
