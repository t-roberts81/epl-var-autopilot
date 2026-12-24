from __future__ import annotations

import json
import re
from typing import Any

from .config import Settings
from .fixtures import MatchInfo
from .rules_context import load_commentator_guide, load_rules_bundle


def _extract_grounding_urls(response: Any) -> list[dict[str, str]]:
    """Extract verifiable web source links from google-genai grounding metadata."""
    urls: list[dict[str, str]] = []
    seen: set[str] = set()
    for cand in getattr(response, "candidates", None) or []:
        meta = getattr(cand, "grounding_metadata", None)
        if not meta:
            continue
        for chunk in getattr(meta, "grounding_chunks", None) or []:
            web = getattr(chunk, "web", None)
            if not web:
                continue
            uri = (getattr(web, "uri", "") or "").strip()
            title = (getattr(web, "title", "") or uri).strip()
            if uri and uri not in seen:
                seen.add(uri)
                urls.append({"title": title, "url": uri})
    return urls[:12]


def _strip_code_fences(raw: str) -> str:
    s = raw.strip()
    s = re.sub(r"^```(?:json)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    return s.strip()


def _clamp_tweet(text: str, limit: int = 275) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def analyze_match(match: MatchInfo, settings: Settings) -> dict[str, Any]:
    """Run 2-step Gemini pipeline: (1) Search-grounded KMI audit, (2) Structured JSON + Tommy crosstalk."""
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Set it in .env / GitHub Secrets or run with --dry-run.")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    rules_text = load_rules_bundle()
    voice_guide = load_commentator_guide()

    events_block = "\n".join(f"- {e}" for e in match.key_events) or "- (No key events parsed from scoreboard)"
    match_brief = (
        f"Match: {match.title}\n"
        f"Date (UTC): {match.date_iso}\n"
        f"Season: {match.season}\n"
        f"Venue: {match.venue or 'Unknown'}\n"
        f"Referee (from feed): {match.referee or 'Verify via search'}\n"
        f"ESPN Key Events:\n{events_block}"
    )

    # Step 1: Grounded rules & precedent research
    # On free-tier Gemini keys (GEMINI_USE_SEARCH_GROUNDING=false), gather live match reports,
    # Match Centre / KMI notes, and recent precedents via free Google News RSS + ESPN summary.
    from .research import gather_free_match_research

    audit_markdown = ""
    sources: list[dict[str, str]] = []
    if settings.gemini_use_search_grounding:
        audit_prompt = f"""You are an elite EPL Rules & VAR Consistency Expert (KMI-panel standard).
Use Google Search thoroughly to audit EVERY major VAR decision, goal check, penalty appeal, red card, or second-yellow incident from this completed Premier League match. If the match had zero controversial VAR interventions, verify the key goals/penalties/cards and note clearly that it was a clean/routine match — NEVER invent controversies.

{match_brief}

Authoritative rules reference (2026/27 baseline — note Pro Ref was renamed from PGMOL on 30 June 2026):
{rules_text}

Requirements:
1. Search live for match reports, @PLMatchCentre / Match Centre notes, referee/VAR names, and any Pro Ref or KMI Panel comments.
2. For each key incident (up to 4 most significant), separate:
   - Stage 1: On-Field Referee's Call (Correct / Incorrect / Subjective — Defensible)
   - Stage 2: VAR Action (Correct / Incorrect — Missed Intervention / Incorrect — Over-Intervention / N/A)
3. Cite exact IFAB Law #, Review Class (Factual / Subjective / Out of Scope), and EPL vs UEFA delta where relevant.
4. Search for 2–4 genuinely comparable historical EPL/UEFA precedents (2019/20–present) and flag Law-Then vs Law-Now differences so there are zero anachronisms.
5. Assign a consistency label: Consistent | Inconsistent — Same Law Era | Divergent — Law Changed Since Precedent | Divergent — Competition Variant (EPL vs UEFA) | Grey Area / High-Bar Variance | No Major VAR Flashpoints.
6. Never invent a precedent, minute, referee name, quote, or vote split. Mark unverified details explicitly.
"""
        try:
            grounded_resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=audit_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    tools=[types.Tool(google_search=types.GoogleSearch())],
                ),
            )
            audit_markdown = (grounded_resp.text or "").strip()
            sources = _extract_grounding_urls(grounded_resp)
        except Exception as exc:
            if "429" not in str(exc) and "RESOURCE_EXHAUSTED" not in str(exc):
                raise
            print("[WARN] Search grounding hit quota; falling back to free RSS + ESPN research.")

    if not audit_markdown:
        research_context, sources = gather_free_match_research(match)
        free_prompt = f"""You are an elite EPL Rules & VAR Consistency Expert (KMI-panel standard).
Using the LIVE match data, ESPN recap/commentary, and Google News RSS headlines provided below — plus the authoritative IFAB/EPL/UEFA reference rules — audit EVERY major VAR decision, goal check, penalty appeal, red card, or second-yellow incident from this completed Premier League match.
If no VAR controversy appears in the provided sources, note clearly that it was a clean/routine match — NEVER invent incidents, quotes, referee names, or vote splits. Mark anything not explicitly verified in the sources as [unverified].

{match_brief}

LIVE RESEARCH CONTEXT (ESPN + Google News RSS):
{research_context or "(No additional RSS snippets returned — stick strictly to ESPN key events above.)"}

Authoritative rules reference (2026/27 baseline — note Pro Ref was renamed from PGMOL on 30 June 2026):
{rules_text}

Requirements:
1. Identify up to 4 most significant incidents from the match.
2. For each incident separate:
   - Stage 1: On-Field Referee's Call (Correct / Incorrect / Subjective — Defensible)
   - Stage 2: VAR Action (Correct / Incorrect — Missed Intervention / Incorrect — Over-Intervention / N/A)
3. Cite exact IFAB Law #, Review Class (Factual / Subjective / Out of Scope), and EPL vs UEFA delta where relevant.
4. Compare against any relevant precedents present in the research context or well-established landmark EPL/UEFA precedents (2019/20–present), clearly stating Law-Then vs Law-Now differences. Mark any uncertain details [unverified].
5. Assign a consistency label: Consistent | Inconsistent — Same Law Era | Divergent — Law Changed Since Precedent | Divergent — Competition Variant (EPL vs UEFA) | Grey Area / High-Bar Variance | No Major VAR Flashpoints.
"""
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents=free_prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        audit_markdown = (resp.text or "").strip()

    # Step 2: Structured JSON extraction + Tommy Smyth-inspired two-voice crosstalk script
    json_prompt = f"""Using ONLY the verified KMI audit report below (do NOT invent any new facts, stats, quotes, votes, or precedents), output a single valid JSON object with this exact schema:

{{
  "match_title": "{match.title}",
  "referee": "verified referee name or Unknown",
  "var_official": "verified VAR official name or Unknown",
  "headline": "concise 6-10 word headline capturing the match VAR story",
  "overall_consistency": "Consistent | Inconsistent — Same Law Era | Divergent — Law Changed Since Precedent | Divergent — Competition Variant (EPL vs UEFA) | Grey Area / High-Bar Variance | No Major VAR Flashpoints",
  "audit_confidence": "High | Medium | Low",
  "summary": "2-3 crisp sentences summarizing the officiating & VAR outcome",
  "epl_vs_uefa_note": "1-2 sentences on whether UEFA would judge the main incident differently",
  "incidents": [
    {{
      "minute": "e.g. 90+6'",
      "type": "Handball | Offside | Penalty | Red Card | 2nd Yellow | Goal Check | Routine",
      "description": "short factual summary",
      "on_field_verdict": "Correct | Incorrect | Subjective — Defensible",
      "var_verdict": "Correct | Incorrect — Missed Intervention | Incorrect — Over-Intervention | N/A",
      "law_ref": "e.g. Law 12 — Handling the Ball",
      "consistency": "one of the taxonomy labels"
    }}
  ],
  "precedents": [
    {{
      "match": "Team A v Team B (Season, Min)",
      "era": "e.g. 2025/26 (Same Era)",
      "similarity": "short mechanism comparison",
      "outcome": "short outcome"
    }}
  ],
  "tweet_text": "punchy X post <= 260 chars, NO URLs, NO hashtags spam (max 2 hashtags), factual verdict + score + callout to watch/listen to the clip",
  "commentary_turns": [
    {{
      "speaker": "HOST",
      "text": "spoken line written naturally for TTS (spell numbers/minutes cleanly, NO markdown, NO URLs, NO bracketed notes)"
    }},
    {{
      "speaker": "COMMENTATOR",
      "text": "Tommy Smyth-inspired Irish-New Yorker booth veteran line (~15-35 words)"
    }}
  ]
}}

Rules for commentary_turns:
- 8 to 10 alternating turns (HOST -> COMMENTATOR), total spoken length ~160-230 words (~60-85 seconds spoken, comfortably under X's 140s video cap!).
- Follow this broadcast style guide strictly (no phonetic brogue spelling, max ONE "auld onion bag" reference ONLY if a goal or blocked goalbound effort occurred, zero factual drift):
{voice_guide}

VERIFIED AUDIT REPORT:
{audit_markdown}
"""

    structured_resp = client.models.generate_content(
        model=settings.gemini_model,
        contents=json_prompt,
        config=types.GenerateContentConfig(
            temperature=0.5,
            response_mime_type="application/json",
        ),
    )

    parsed = json.loads(_strip_code_fences(structured_resp.text or "{}"))
    return normalize_analysis(parsed, match, audit_markdown, sources)


def normalize_analysis(
    parsed: dict[str, Any],
    match: MatchInfo,
    audit_markdown: str,
    sources: list[dict[str, str]],
) -> dict[str, Any]:
    """Validate and fill defaults so downstream media, X, and HTML builders never crash."""
    turns = parsed.get("commentary_turns") or []
    clean_turns: list[dict[str, str]] = []
    for t in turns:
        spk = str(t.get("speaker", "COMMENTATOR")).upper().strip()
        if spk not in {"HOST", "COMMENTATOR"}:
            spk = "COMMENTATOR"
        txt = re.sub(r"\s+", " ", str(t.get("text", ""))).strip()
        if txt:
            clean_turns.append({"speaker": spk, "text": txt})

    if not clean_turns:
        clean_turns = [
            {
                "speaker": "HOST",
                "text": f"Full time at {match.venue or 'the ground'}, {match.title}. How did the officials handle this one?",
            },
            {
                "speaker": "COMMENTATOR",
                "text": str(parsed.get("summary") or "A straightforward afternoon in the middle — no major howlers to keep the booth busy."),
            },
        ]

    return {
        "event_id": match.event_id,
        "slug": match.slug,
        "date_iso": match.date_iso,
        "season": match.season,
        "venue": match.venue,
        "home_team": match.home_team,
        "away_team": match.away_team,
        "home_abbr": match.home_abbr,
        "away_abbr": match.away_abbr,
        "home_score": match.home_score,
        "away_score": match.away_score,
        "match_title": parsed.get("match_title") or match.title,
        "referee": parsed.get("referee") or match.referee or "Unknown",
        "var_official": parsed.get("var_official") or "Unknown",
        "headline": parsed.get("headline") or f"{match.title} — Post-Match VAR Audit",
        "overall_consistency": parsed.get("overall_consistency") or "No Major VAR Flashpoints",
        "audit_confidence": parsed.get("audit_confidence") or "Medium",
        "summary": parsed.get("summary") or "",
        "epl_vs_uefa_note": parsed.get("epl_vs_uefa_note") or "",
        "incidents": (parsed.get("incidents") or [])[:6],
        "precedents": (parsed.get("precedents") or [])[:6],
        "tweet_text": _clamp_tweet(
            parsed.get("tweet_text") or f"VAR Audit — {match.title}: {parsed.get('headline', 'Post-match breakdown')} #PL #VAR"
        ),
        "commentary_turns": clean_turns,
        "audit_markdown": audit_markdown,
        "sources": sources,
    }


def build_dry_run_analysis(match: MatchInfo) -> dict[str, Any]:
    """Deterministic local fixture analysis used by --dry-run (no API key required)."""
    md = (
        f"### Dry-Run Audit: {match.title}\n\n"
        "Simulated local test output — run without `--dry-run` (with `GEMINI_API_KEY`) "
        "for live Google Search-grounded KMI analysis and historical precedents."
    )
    parsed = {
        "match_title": match.title,
        "referee": match.referee or "TBD (Dry Run)",
        "var_official": "TBD (Dry Run)",
        "headline": f"{match.title} — Dry-Run Pipeline Check",
        "overall_consistency": "No Major VAR Flashpoints",
        "audit_confidence": "Low",
        "summary": (
            f"Automated dry-run processed {match.title} at {match.venue or 'match venue'}. "
            "No live Gemini search was invoked in dry-run mode."
        ),
        "epl_vs_uefa_note": "Live EPL vs UEFA deltas populate automatically once GEMINI_API_KEY is configured.",
        "incidents": [
            {
                "minute": "FT",
                "type": "Routine",
                "description": f"Scoreboard verified via ESPN API ({match.home_score}–{match.away_score}).",
                "on_field_verdict": "Correct",
                "var_verdict": "N/A",
                "law_ref": "Dry-Run Placeholder",
                "consistency": "No Major VAR Flashpoints",
            }
        ],
        "precedents": [],
        "tweet_text": f"Post-match VAR Audit: {match.title}. Full breakdown and two-voice booth reaction inside. #PL #VAR",
        "commentary_turns": [
            {
                "speaker": "HOST",
                "text": f"Full time at {match.venue or 'the stadium'}, {match.home_team} {match.home_score}, {match.away_team} {match.away_score}. What's the booth verdict?",
            },
            {
                "speaker": "COMMENTATOR",
                "text": "I tell ya what, this is our dry-run sound check! The scoreboard feed came through loud and clear. Plug in your Gemini key and we'll be ripping into every VAR check like it's Saturday night at the Emirates!",
            },
            {
                "speaker": "HOST",
                "text": "Clean audio, clean video card, ready for kickoff.",
            },
            {
                "speaker": "COMMENTATOR",
                "text": "No doubt about it. See ya at full time!",
            },
        ],
    }
    return normalize_analysis(parsed, match, md, [])
