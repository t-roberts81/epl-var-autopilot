from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Any

import requests

ESPN_SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"
ESPN_SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/summary"


@dataclass
class MatchInfo:
    event_id: str
    date_iso: str
    home_team: str
    away_team: str
    home_abbr: str
    away_abbr: str
    home_score: int
    away_score: int
    status: str
    venue: str = ""
    referee: str = ""
    season: str = ""
    key_events: list[str] = field(default_factory=list)

    @property
    def slug(self) -> str:
        day = self.date_iso[:10]
        raw = f"{day}-{self.home_abbr}-{self.away_abbr}-{self.event_id}"
        return re.sub(r"[^a-z0-9-]+", "-", raw.lower()).strip("-")

    @property
    def title(self) -> str:
        return f"{self.home_team} {self.home_score}–{self.away_score} {self.away_team}"


def _season_label(date_iso: str) -> str:
    year = int(date_iso[:4])
    month = int(date_iso[5:7])
    start = year if month >= 7 else year - 1
    return f"{start}/{str(start + 1)[-2:]}"


def _parse_scoreboard_event(event: dict[str, Any]) -> MatchInfo | None:
    competitions = event.get("competitions") or []
    if not competitions:
        return None
    comp = competitions[0]
    status_name = comp.get("status", {}).get("type", {}).get("name", "")
    competitors = comp.get("competitors") or []
    home = next((c for c in competitors if c.get("homeAway") == "home"), None)
    away = next((c for c in competitors if c.get("homeAway") == "away"), None)
    if not home or not away:
        return None

    venue_name = (comp.get("venue") or {}).get("fullName", "")
    date_iso = event.get("date", "")
    return MatchInfo(
        event_id=str(event["id"]),
        date_iso=date_iso,
        home_team=home["team"]["displayName"],
        away_team=away["team"]["displayName"],
        home_abbr=home["team"].get("abbreviation") or home["team"]["displayName"][:3].upper(),
        away_abbr=away["team"].get("abbreviation") or away["team"]["displayName"][:3].upper(),
        home_score=int(home.get("score") or 0),
        away_score=int(away.get("score") or 0),
        status=status_name,
        venue=venue_name,
        season=_season_label(date_iso) if len(date_iso) >= 7 else "2026/27",
    )


def fetch_completed_matches(
    dates: list[str] | None = None,
    lookback_hours: int = 36,
    now_utc: dt.datetime | None = None,
) -> list[MatchInfo]:
    """Fetch completed Premier League matches from ESPN's public scoreboard API."""
    now = now_utc or dt.datetime.now(dt.timezone.utc)
    if dates is None:
        # Query yesterday, today, and tomorrow (UTC) to cover late/early kickoffs cleanly.
        dates = [
            (now - dt.timedelta(days=1)).strftime("%Y%m%d"),
            now.strftime("%Y%m%d"),
            (now + dt.timedelta(days=1)).strftime("%Y%m%d"),
        ]

    seen: set[str] = set()
    matches: list[MatchInfo] = []
    cutoff = now - dt.timedelta(hours=lookback_hours)

    for d_str in dates:
        resp = requests.get(ESPN_SCOREBOARD_URL, params={"dates": d_str}, timeout=20)
        resp.raise_for_status()
        payload = resp.json()
        for event in payload.get("events", []):
            info = _parse_scoreboard_event(event)
            if not info or info.event_id in seen:
                continue
            if info.status != "STATUS_FULL_TIME":
                continue
            # Filter by lookback window only when running in auto mode (dates not explicitly specified)
            if lookback_hours > 0 and info.date_iso:
                kickoff = dt.datetime.fromisoformat(info.date_iso.replace("Z", "+00:00"))
                if kickoff < cutoff:
                    continue
            seen.add(info.event_id)
            matches.append(info)

    matches.sort(key=lambda m: m.date_iso)
    return matches


def enrich_match_details(match: MatchInfo) -> MatchInfo:
    """Populate referee and key match events (goals, cards, penalties, VAR notes) from ESPN summary."""
    try:
        resp = requests.get(ESPN_SUMMARY_URL, params={"event": match.event_id}, timeout=20)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return match

    game_info = data.get("gameInfo") or {}
    officials = game_info.get("officials") or []
    if officials:
        match.referee = officials[0].get("displayName", "")
    venue = (game_info.get("venue") or {}).get("fullName", "")
    if venue:
        match.venue = venue

    events_out: list[str] = []
    for ev in data.get("keyEvents") or []:
        ev_type = (ev.get("type") or {}).get("text", "")
        clock = (ev.get("clock") or {}).get("displayValue", "")
        text = ev.get("text") or ev.get("shortText") or ""
        if ev_type or text:
            line = f"{clock} [{ev_type}] {text}".strip()
            events_out.append(line)
    match.key_events = events_out[:30]
    return match


def fetch_match_by_id(event_id: str) -> MatchInfo:
    """Fetch a single Premier League match by ESPN event ID."""
    resp = requests.get(ESPN_SUMMARY_URL, params={"event": str(event_id)}, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    header = (data.get("header") or {}).get("competitions") or []
    if not header:
        raise ValueError(f"Match {event_id} not found in ESPN summary response")
    comp = header[0]
    competitors = comp.get("competitors") or []
    home = next(c for c in competitors if c.get("homeAway") == "home")
    away = next(c for c in competitors if c.get("homeAway") == "away")
    date_iso = comp.get("date", "")
    match = MatchInfo(
        event_id=str(event_id),
        date_iso=date_iso,
        home_team=home["team"]["displayName"],
        away_team=away["team"]["displayName"],
        home_abbr=home["team"].get("abbreviation") or home["team"]["displayName"][:3].upper(),
        away_abbr=away["team"].get("abbreviation") or away["team"]["displayName"][:3].upper(),
        home_score=int(home.get("score") or 0),
        away_score=int(away.get("score") or 0),
        status=comp.get("status", {}).get("type", {}).get("name", ""),
        season=_season_label(date_iso) if len(date_iso) >= 7 else "2026/27",
    )
    return enrich_match_details(match)
