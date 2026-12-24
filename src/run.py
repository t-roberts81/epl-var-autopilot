from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from .analyzer import analyze_match, build_dry_run_analysis
from .config import DATA_DIR, MATCHES_DIR, PROCESSED_PATH, SITE_DIR, load_settings
from .fixtures import MatchInfo, enrich_match_details, fetch_completed_matches, fetch_match_by_id
from .media import generate_match_media
from .site_builder import rebuild_index, render_match_page
from .x_publisher import publish_to_x


def _load_processed() -> list[dict[str, Any]]:
    if not PROCESSED_PATH.exists():
        return []
    return json.loads(PROCESSED_PATH.read_text(encoding="utf-8"))


def _save_processed(rows: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_PATH.write_text(json.dumps(rows, indent=2), encoding="utf-8")


def process_single_match(
    match: MatchInfo,
    *,
    dry_run: bool,
    skip_media: bool,
    skip_x: bool,
) -> dict[str, Any]:
    settings = load_settings()
    match = enrich_match_details(match)
    print(f"[INFO] Auditing {match.title} (event {match.event_id}, ref={match.referee or 'unknown'})")

    analysis = build_dry_run_analysis(match) if dry_run else analyze_match(match, settings)

    match_dir = MATCHES_DIR / match.slug
    match_dir.mkdir(parents=True, exist_ok=True)

    media_info: dict[str, Any] = {}
    video_path: Path | None = None
    if not skip_media:
        media_info = generate_match_media(analysis, match_dir, settings)
        video_path = match_dir / media_info["video_file"]
        print(f"[INFO] Media built: {video_path} ({media_info['duration_sec']}s, {media_info['video_mb']} MB)")

    x_result: dict[str, Any] = {"posted": False, "reason": "skipped"}
    if not skip_x and not dry_run:
        x_result = publish_to_x(analysis, video_path, settings)
        print(f"[INFO] X publish: {x_result}")

    analysis["media"] = media_info
    analysis["x_post"] = x_result
    (match_dir / "analysis.json").write_text(json.dumps(analysis, indent=2), encoding="utf-8")
    render_match_page(analysis, match_dir, x_result=x_result)

    return {
        "event_id": match.event_id,
        "slug": match.slug,
        "date_iso": match.date_iso,
        "match_title": match.title,
        "overall_consistency": analysis["overall_consistency"],
        "audit_confidence": analysis["audit_confidence"],
        "x_url": x_result.get("url"),
        "dry_run": dry_run,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EPL VAR Autopilot — post-match audit, audio/video & X publisher")
    parser.add_argument("--dry-run", action="store_true", help="Skip Gemini API & X posting; test feed/media/site end-to-end")
    parser.add_argument("--date", help="Specific UTC date YYYYMMDD (ignores lookback filter)")
    parser.add_argument("--match-id", help="Process a single ESPN EPL event ID")
    parser.add_argument("--force", action="store_true", help="Re-process even if already in data/processed.json")
    parser.add_argument("--skip-media", action="store_true", help="Skip TTS audio & MP4 rendering")
    parser.add_argument("--skip-x", action="store_true", help="Skip X posting")
    parser.add_argument("--rebuild-site", action="store_true", help="Only rebuild site/index.html")
    parser.add_argument("--max-matches", type=int, help="Override MAX_MATCHES_PER_RUN")
    args = parser.parse_args(argv)

    if args.rebuild_site:
        out = rebuild_index(SITE_DIR, MATCHES_DIR)
        print(f"[INFO] Rebuilt {out}")
        return 0

    settings = load_settings()
    processed = _load_processed()
    done_ids = {r["event_id"] for r in processed if not r.get("dry_run")}

    if args.match_id:
        candidates = [fetch_match_by_id(args.match_id)]
    elif args.date:
        candidates = fetch_completed_matches(dates=[args.date], lookback_hours=0)
    else:
        candidates = fetch_completed_matches(lookback_hours=settings.lookback_hours)

    if not args.force:
        candidates = [m for m in candidates if m.event_id not in done_ids]

    limit = args.max_matches if args.max_matches is not None else settings.max_matches_per_run
    candidates = candidates[:limit]

    if not candidates:
        print("[INFO] No new completed EPL matches to audit.")
        rebuild_index(SITE_DIR, MATCHES_DIR)
        return 0

    for match in candidates:
        record = process_single_match(
            match,
            dry_run=args.dry_run,
            skip_media=args.skip_media,
            skip_x=args.skip_x,
        )
        # Do not permanently mark dry-run records as done in processed.json
        if not args.dry_run:
            processed = [r for r in processed if r["event_id"] != record["event_id"]]
            processed.append(record)
            _save_processed(processed)

    index_path = rebuild_index(SITE_DIR, MATCHES_DIR)
    print(f"[INFO] Archive updated: {index_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
