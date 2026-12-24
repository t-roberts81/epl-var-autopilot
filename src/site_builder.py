from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .config import MATCHES_DIR, SITE_DIR

STYLE = """
:root {
  --bg: #0b101e;
  --card: #141c33;
  --border: #283659;
  --text: #f2f5fa;
  --muted: #9eb0d1;
  --teal: #00e0b8;
  --amber: #f59e0b;
  --red: #ef4444;
  --green: #22c55e;
  --blue: #3b82f6;
}
* { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }
a { color: var(--teal); text-decoration: none; }
a:hover { text-decoration: underline; }
.wrap { max-width: 980px; margin: 0 auto; padding: 24px 16px 48px; }
header { border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 24px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 12px; }
h1 { margin: 0; font-size: 1.55rem; }
h2 { margin: 22px 0 10px; font-size: 1.15rem; }
.sub { color: var(--muted); font-size: 0.9rem; }
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 24px; }
.stat { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px; }
.stat .num { font-size: 1.6rem; font-weight: 700; }
.stat .lbl { color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.05em; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; margin-bottom: 14px; }
.card-top { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; align-items: center; }
.badge { display: inline-block; font-size: 0.72rem; font-family: ui-monospace, SFMono-Regular, monospace; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--border); }
.b-red { color: var(--red); border-color: var(--red); background: rgba(239,68,68,.12); }
.b-amber { color: var(--amber); border-color: var(--amber); background: rgba(245,158,11,.12); }
.b-green { color: var(--green); border-color: var(--green); background: rgba(34,197,94,.12); }
.b-blue { color: var(--blue); border-color: var(--blue); background: rgba(59,130,246,.12); }
video, audio { width: 100%; border-radius: 10px; background: #000; margin-top: 8px; }
table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); vertical-align: top; }
th { color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; }
.turn { padding: 8px 10px; border-left: 3px solid var(--border); margin-bottom: 8px; background: rgba(255,255,255,.02); border-radius: 6px; }
.turn-host { border-color: #38bdf8; }
.turn-comm { border-color: var(--amber); }
.turn strong { font-family: ui-monospace, monospace; font-size: 0.78rem; margin-right: 6px; }
pre.md { white-space: pre-wrap; font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.82rem; color: var(--muted); background: #0d1324; padding: 14px; border-radius: 10px; border: 1px solid var(--border); overflow-x: auto; }
.table-wrap { overflow-x: auto; }
"""


def _badge_class(label: str) -> str:
    low = (label or "").lower()
    if "inconsistent" in low or "incorrect" in low or "missed" in low:
        return "b-red"
    if "divergent" in low or "grey" in low:
        return "b-amber"
    if "consistent" in low or "correct" in low or "no major" in low:
        return "b-green"
    return "b-blue"


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def render_match_page(analysis: dict[str, Any], match_dir: Path, x_result: dict[str, Any] | None = None) -> Path:
    match_dir.mkdir(parents=True, exist_ok=True)
    video_exists = (match_dir / "review.mp4").exists()
    audio_exists = (match_dir / "commentary.mp3").exists()
    diagram_exists = (match_dir / "incident_diagram.png").exists()

    diagram_html = (
        '<div class="card"><h2>Tactical Incident Diagram</h2>'
        '<img src="incident_diagram.png" alt="Tactical VAR Incident Diagram" '
        'style="width:100%;border-radius:10px;border:1px solid var(--border);display:block;margin-top:8px" /></div>'
        if diagram_exists
        else ""
    )

    media_html = ""
    if video_exists:
        media_html += '<div class="card"><h2>Two-Voice VAR Review Video</h2><video controls playsinline preload="metadata"><source src="review.mp4" type="video/mp4"></video>'
        if audio_exists:
            media_html += '<div class="sub" style="margin-top:8px">Audio-only MP3:</div><audio controls preload="metadata"><source src="commentary.mp3" type="audio/mpeg"></audio>'
        media_html += "</div>"
    elif audio_exists:
        media_html += '<div class="card"><h2>Two-Voice Commentary Audio</h2><audio controls preload="metadata"><source src="commentary.mp3" type="audio/mpeg"></audio></div>'
    media_html += diagram_html

    inc_rows = ""
    for inc in analysis.get("incidents") or []:
        inc_rows += (
            f"<tr><td>{_esc(inc.get('minute'))}</td>"
            f"<td><strong>{_esc(inc.get('type'))}</strong><br><span class='sub'>{_esc(inc.get('description'))}</span></td>"
            f"<td>{_esc(inc.get('law_ref'))}</td>"
            f"<td><span class='badge {_badge_class(inc.get('on_field_verdict', ''))}'>{_esc(inc.get('on_field_verdict'))}</span></td>"
            f"<td><span class='badge {_badge_class(inc.get('var_verdict', ''))}'>{_esc(inc.get('var_verdict'))}</span></td></tr>"
        )
    inc_section = (
        f"<div class='card'><h2>Key Match Incidents (Two-Stage KMI View)</h2><div class='table-wrap'><table>"
        f"<thead><tr><th>Min</th><th>Incident</th><th>Law</th><th>On-Field</th><th>VAR</th></tr></thead>"
        f"<tbody>{inc_rows}</tbody></table></div></div>"
        if inc_rows
        else ""
    )

    prec_rows = ""
    for p in analysis.get("precedents") or []:
        prec_rows += (
            f"<tr><td><strong>{_esc(p.get('match'))}</strong></td>"
            f"<td>{_esc(p.get('era'))}</td>"
            f"<td>{_esc(p.get('similarity'))}</td>"
            f"<td>{_esc(p.get('outcome'))}</td></tr>"
        )
    prec_section = (
        f"<div class='card'><h2>Comparable Historical Precedents (2019/20–Present)</h2><div class='table-wrap'><table>"
        f"<thead><tr><th>Match</th><th>Law Era</th><th>Comparison</th><th>Outcome</th></tr></thead>"
        f"<tbody>{prec_rows}</tbody></table></div></div>"
        if prec_rows
        else ""
    )

    turns_html = ""
    for t in analysis.get("commentary_turns") or []:
        cls = "turn-host" if t.get("speaker") == "HOST" else "turn-comm"
        turns_html += f"<div class='turn {cls}'><strong>{_esc(t.get('speaker'))}</strong>{_esc(t.get('text'))}</div>"

    sources_html = ""
    if analysis.get("sources"):
        li = "".join(
            f"<li><a href='{_esc(s.get('url'))}' target='_blank' rel='noopener'>{_esc(s.get('title'))}</a></li>"
            for s in analysis["sources"]
        )
        sources_html = f"<div class='card'><h2>Verified Sources</h2><ul>{li}</ul></div>"

    x_link_html = ""
    if x_result and x_result.get("url"):
        x_link_html = f"<span class='badge b-blue'><a href='{_esc(x_result['url'])}' target='_blank' rel='noopener'>Posted on X</a></span>"

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_esc(analysis['match_title'])} — EPL VAR Audit</title>
  <style>{STYLE}</style>
</head>
<body>
  <div class="wrap">
    <p><a href="../../index.html">&larr; Back to Archive</a></p>
    <header>
      <div>
        <div class="sub">EPL {_esc(analysis['season'])} • {_esc(analysis['date_iso'][:10])} • {_esc(analysis['venue'])}</div>
        <h1>{_esc(analysis['match_title'])} — {_esc(analysis['headline'])}</h1>
      </div>
      <div>
        <span class="badge {_badge_class(analysis['overall_consistency'])}">{_esc(analysis['overall_consistency'])}</span>
        {x_link_html}
      </div>
    </header>
    <div class="card">
      <div class="sub">Referee: <strong>{_esc(analysis['referee'])}</strong> &nbsp;|&nbsp; VAR: <strong>{_esc(analysis['var_official'])}</strong> &nbsp;|&nbsp; Confidence: <strong>{_esc(analysis['audit_confidence'])}</strong></div>
      <p>{_esc(analysis['summary'])}</p>
      {f"<p class='sub'><strong>EPL vs UEFA:</strong> {_esc(analysis['epl_vs_uefa_note'])}</p>" if analysis.get("epl_vs_uefa_note") else ""}
    </div>
    {media_html}
    {inc_section}
    {prec_section}
    <div class="card"><h2>Two-Voice Booth Script</h2>{turns_html}</div>
    <div class="card"><h2>Full KMI-Style Audit Notes</h2><pre class="md">{_esc(analysis.get('audit_markdown', ''))}</pre></div>
    {sources_html}
    <p class="sub">Automated analysis grounded with Gemini Google Search. Commentary persona is inspired by Tommy Smyth's broadcast style (synthesized via edge-tts).</p>
  </div>
</body>
</html>
"""
    out = match_dir / "index.html"
    out.write_text(page, encoding="utf-8")
    return out


def rebuild_index(site_dir: Path = SITE_DIR, matches_dir: Path = MATCHES_DIR) -> Path:
    """Scan all match folders containing analysis.json and rebuild site/index.html."""
    entries: list[dict[str, Any]] = []
    if matches_dir.exists():
        for mdir in sorted(matches_dir.iterdir(), reverse=True):
            aj = mdir / "analysis.json"
            if not aj.exists():
                continue
            try:
                data = json.loads(aj.read_text(encoding="utf-8"))
                data["_has_video"] = (mdir / "review.mp4").exists()
                data["_has_audio"] = (mdir / "commentary.mp3").exists()
                data["_slug_dir"] = mdir.name
                entries.append(data)
            except Exception:
                continue

    entries.sort(key=lambda d: d.get("date_iso", ""), reverse=True)
    total = len(entries)
    inconsistent = sum(1 for e in entries if "inconsistent" in e.get("overall_consistency", "").lower())
    consistent = sum(
        1
        for e in entries
        if any(k in e.get("overall_consistency", "").lower() for k in ("consistent", "no major"))
        and "inconsistent" not in e.get("overall_consistency", "").lower()
    )
    grey = total - inconsistent - consistent

    cards_html = ""
    for e in entries:
        media_tag = " • Video + Audio" if e["_has_video"] else (" • Audio" if e["_has_audio"] else "")
        cards_html += f"""
        <div class="card">
          <div class="card-top">
            <div>
              <div class="sub">{_esc(e.get('date_iso', '')[:10])} • EPL {_esc(e.get('season', ''))}{media_tag}</div>
              <h2 style="margin:4px 0"><a href="matches/{_esc(e['_slug_dir'])}/index.html">{_esc(e.get('match_title'))}</a></h2>
            </div>
            <span class="badge {_badge_class(e.get('overall_consistency', ''))}">{_esc(e.get('overall_consistency', ''))}</span>
          </div>
          <p style="margin:8px 0 4px"><strong>{_esc(e.get('headline', ''))}</strong></p>
          <p class="sub" style="margin:0">{_esc(e.get('summary', ''))}</p>
        </div>"""

    if not cards_html:
        cards_html = '<div class="card"><p class="sub">No matches audited yet. Run <code>python -m src.run</code> after full time.</p></div>'

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>EPL VAR Autopilot — Post-Match Audits &amp; Commentary</title>
  <style>{STYLE}</style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <div class="sub">IFAB 2026/27 • Pro Ref (formerly PGMOL) • UEFA Delta</div>
        <h1>EPL VAR Autopilot Archive</h1>
      </div>
      <span class="badge b-blue">Automated Post-Match</span>
    </header>
    <div class="stats">
      <div class="stat"><div class="num">{total}</div><div class="lbl">Matches Audited</div></div>
      <div class="stat"><div class="num" style="color:var(--green)">{consistent}</div><div class="lbl">Consistent / Clean</div></div>
      <div class="stat"><div class="num" style="color:var(--red)">{inconsistent}</div><div class="lbl">Inconsistent</div></div>
      <div class="stat"><div class="num" style="color:var(--amber)">{grey}</div><div class="lbl">Divergent / Grey</div></div>
    </div>
    {cards_html}
  </div>
</body>
</html>
"""
    site_dir.mkdir(parents=True, exist_ok=True)
    out = site_dir / "index.html"
    out.write_text(index_html, encoding="utf-8")
    return out
