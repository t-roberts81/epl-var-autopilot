from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.analyzer import _clamp_tweet, _strip_code_fences, build_dry_run_analysis, normalize_analysis
from src.diagrams import classify_diagram_kind, pick_primary_incident, save_incident_diagram_png
from src.fixtures import MatchInfo, _parse_scoreboard_event
from src.media import normalize_for_tts
from src.research import _parse_rss_items
from src.site_builder import rebuild_index, render_match_page


class TestPipelineOffline(unittest.TestCase):
    def test_normalize_for_tts_micd_up(self):
        self.assertEqual(
            normalize_for_tts("On Match Officials Mic'd Up, mic’d up, and mic'd-up!"),
            "On Match Officials Miked up, Miked up, and Miked up!",
        )

    def test_diagram_classification_and_png(self):
        self.assertEqual(classify_diagram_kind({"type": "Handball", "description": "Arm extended"}), "handball")
        self.assertEqual(classify_diagram_kind({"type": "Goal Check", "description": "Marginal offside SAOT"}), "offside")
        self.assertEqual(classify_diagram_kind({"type": "2nd Yellow", "description": "Dismissal review"}), "card")
        self.assertEqual(classify_diagram_kind({"type": "Penalty", "description": "Foul on keeper"}), "penalty")
        self.assertEqual(classify_diagram_kind(None), "overview")

        sample = {
            "home_abbr": "ARS",
            "away_abbr": "MCI",
            "home_score": 2,
            "away_score": 2,
            "overall_consistency": "Inconsistent — Same Law Era",
            "incidents": [
                {"minute": "83'", "type": "Goal Check", "description": "Routine", "on_field_verdict": "Correct", "var_verdict": "Correct"},
                {"minute": "90+6'", "type": "Handball", "description": "Extended right arm", "on_field_verdict": "Incorrect", "var_verdict": "Incorrect — Missed Intervention"},
            ],
        }
        primary = pick_primary_incident(sample)
        self.assertEqual(primary["minute"], "90+6'")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "incident_diagram.png"
            kind = save_incident_diagram_png(sample, out)
            self.assertEqual(kind, "handball")
            self.assertTrue(out.exists() and out.stat().st_size > 5000)

    def test_parse_rss_items(self):
        xml = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>VAR error confirmed - BBC</title>
            <link>https://example.com/var-error</link>
            <pubDate>Tue, 15 Dec 2026 10:00:00 GMT</pubDate>
            <source>BBC</source>
            <description><![CDATA[<p>Howard Webb admitted a &quot;clear&quot; error.</p>]]></description>
          </item>
        </channel></rss>"""
        items = _parse_rss_items(xml, limit=5)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "BBC")
        self.assertIn('clear', items[0]["snippet"])

    def test_parse_scoreboard_event(self):
        sample = {
            "id": "401879999",
            "date": "2026-11-29T16:30Z",
            "competitions": [
                {
                    "status": {"type": {"name": "STATUS_FULL_TIME"}},
                    "venue": {"fullName": "Emirates Stadium"},
                    "competitors": [
                        {"homeAway": "home", "score": "2", "team": {"displayName": "Arsenal", "abbreviation": "ARS"}},
                        {"homeAway": "away", "score": "2", "team": {"displayName": "Manchester City", "abbreviation": "MCI"}},
                    ],
                }
            ],
        }
        m = _parse_scoreboard_event(sample)
        self.assertIsNotNone(m)
        assert m is not None
        self.assertEqual(m.title, "Arsenal 2–2 Manchester City")
        self.assertEqual(m.season, "2026/27")
        self.assertEqual(m.status, "STATUS_FULL_TIME")
        self.assertEqual(m.slug, "2026-11-29-ars-mci-401879999")

    def test_strip_code_fences_and_clamp(self):
        raw = '```json\n{"ok": true}\n```'
        self.assertEqual(json.loads(_strip_code_fences(raw)), {"ok": True})
        long_tweet = "A" * 350
        self.assertLessEqual(len(_clamp_tweet(long_tweet, 275)), 275)

    def test_normalize_analysis_defaults(self):
        m = MatchInfo("123", "2026-12-20T15:00Z", "Leeds United", "Fulham", "LEE", "FUL", 1, 0, "STATUS_FULL_TIME", "Elland Road", "", "2026/27")
        out = normalize_analysis({}, m, "Report body", [])
        self.assertEqual(out["match_title"], "Leeds United 1–0 Fulham")
        self.assertGreaterEqual(len(out["commentary_turns"]), 2)
        self.assertLessEqual(len(out["tweet_text"]), 275)

    def test_site_builder_renders_index_and_match(self):
        m = MatchInfo("999", "2026-12-20T15:00Z", "Arsenal", "Chelsea", "ARS", "CHE", 2, 1, "STATUS_FULL_TIME", "Emirates Stadium", "John Brooks", "2026/27")
        analysis = build_dry_run_analysis(m)
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            matches = site / "matches"
            mdir = matches / m.slug
            mdir.mkdir(parents=True)
            (mdir / "analysis.json").write_text(json.dumps(analysis), encoding="utf-8")
            page = render_match_page(analysis, mdir)
            idx = rebuild_index(site, matches)
            self.assertIn("Arsenal 2–1 Chelsea", page.read_text(encoding="utf-8"))
            self.assertIn("Matches Audited", idx.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
