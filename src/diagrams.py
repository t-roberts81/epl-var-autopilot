from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

BG_TOP = (11, 16, 30)
CARD_BG = (16, 24, 44)
CARD_BORDER = (52, 68, 108)
TEXT_MAIN = (242, 245, 250)
TEXT_MUTED = (165, 178, 206)
ACCENT_TEAL = (0, 224, 184)
ACCENT_RED = (239, 68, 68)
ACCENT_AMBER = (245, 158, 11)
ACCENT_GREEN = (34, 197, 94)
ACCENT_BLUE = (59, 130, 246)
TURF_DARK = (16, 56, 42)
TURF_LIGHT = (20, 68, 50)
LINE_WHITE = (210, 228, 220)


def _find_font(bold: bool = False, mono: bool = False) -> str:
    candidates = (
        ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"]
        if mono
        else (
            [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            ]
            if bold
            else [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            ]
        )
    )
    for c in candidates:
        if Path(c).exists():
            return c
    return ""


def _font(size: int, bold: bool = False, mono: bool = False):
    p = _find_font(bold=bold, mono=mono)
    return ImageFont.truetype(p, size) if p else ImageFont.load_default()


def _verdict_color(text: str) -> tuple[int, int, int]:
    low = (text or "").lower()
    if any(k in low for k in ("incorrect", "inconsistent", "missed", "error", "overturn")):
        return ACCENT_RED
    if any(k in low for k in ("subjective", "grey", "divergent", "borderline")):
        return ACCENT_AMBER
    return ACCENT_GREEN


def pick_primary_incident(data: dict[str, Any]) -> dict[str, Any] | None:
    """Choose the most significant/controversial incident to visualize."""
    incidents = data.get("incidents") or []
    if not incidents:
        return None

    def score(inc: dict[str, Any]) -> int:
        s = 0
        blob = f"{inc.get('var_verdict', '')} {inc.get('on_field_verdict', '')} {inc.get('consistency', '')}".lower()
        if "missed" in blob or "incorrect" in blob or "inconsistent" in blob or "error" in blob:
            s += 10
        if "subjective" in blob or "divergent" in blob or "grey" in blob:
            s += 4
        t = (inc.get("type") or "").lower()
        if any(k in t for k in ("handball", "offside", "red", "2nd yellow", "second yellow", "penalty")):
            s += 3
        return s

    return max(incidents, key=score)


def classify_diagram_kind(incident: dict[str, Any] | None) -> str:
    if not incident:
        return "overview"
    blob = f"{incident.get('type', '')} {incident.get('description', '')} {incident.get('law_ref', '')}".lower()
    if "handball" in blob or "arm" in blob or "hand " in blob:
        return "handball"
    if "offside" in blob or "saot" in blob or "line of sight" in blob:
        return "offside"
    if any(k in blob for k in ("red card", "second yellow", "2nd yellow", "sending", "violent conduct", "serious foul", "dogso", "dismissal")):
        return "card"
    if any(k in blob for k in ("penalty", "foul", "goalkeeper", "keeper", "holding", "block", "challenge", "tackle")):
        return "penalty"
    return "overview"


def _rounded(draw: ImageDraw.ImageDraw, xy, radius=12, fill=CARD_BG, outline=CARD_BORDER, width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def _draw_pitch_stripes(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, stripes: int = 8):
    w = (x1 - x0) / stripes
    for i in range(stripes):
        col = TURF_DARK if i % 2 == 0 else TURF_LIGHT
        draw.rectangle((int(x0 + i * w), y0, int(x0 + (i + 1) * w) + 1, y1), fill=col)
    draw.rectangle((x0, y0, x1, y1), outline=LINE_WHITE, width=2)


def _draw_handball(draw: ImageDraw.ImageDraw, inc: dict[str, Any], box: tuple[int, int, int, int]):
    x0, y0, x1, y1 = box
    mid = (x0 + x1) // 2
    vcol = _verdict_color(f"{inc.get('var_verdict', '')} {inc.get('on_field_verdict', '')}")
    is_error = vcol == ACCENT_RED

    # Header strip
    title = f"INCIDENT DIAGRAM  •  HANDBALL CHECK ({inc.get('minute', '')})  •  LAW 12"
    draw.text((x0 + 4, y0), title, font=_font(15, bold=True), fill=ACCENT_AMBER)

    # Left panel: natural/tucked reference
    ly0 = y0 + 28
    _rounded(draw, (x0, ly0, mid - 12, y1), radius=12, fill=(17, 26, 46), outline=ACCENT_BLUE, width=2)
    draw.text((x0 + 20, ly0 + 16), "LAW 12 TEST A: TUCKED / NATURAL", font=_font(13, mono=True), fill=ACCENT_BLUE)
    cx, cy = (x0 + mid - 12) // 2, ly0 + 118
    draw.ellipse((cx - 18, cy - 62, cx + 18, cy - 26), fill=(90, 110, 150))
    draw.rounded_rectangle((cx - 34, cy - 22, cx + 34, cy + 54), radius=10, fill=(65, 84, 124))
    draw.line([(cx - 34, cy - 8), (cx - 44, cy + 22), (cx - 14, cy + 18)], fill=ACCENT_GREEN, width=10, joint="curve")
    draw.ellipse((cx - 50, cy + 16, cx - 38, cy + 28), fill=ACCENT_GREEN)
    draw.ellipse((cx - 60, cy + 6, cx - 36, cy + 30), fill=(248, 250, 252), outline=ACCENT_GREEN, width=3)
    draw.text((x0 + 20, y1 - 66), "Within body silhouette", font=_font(16, bold=True), fill=TEXT_MAIN)
    draw.text((x0 + 20, y1 - 40), "Protected under PL 'less is more'", font=_font(13), fill=ACCENT_GREEN)

    # Right panel: silhouette / contact assessment
    _rounded(draw, (mid + 12, ly0, x1, y1), radius=12, fill=(30, 18, 28) if is_error else (16, 26, 42), outline=vcol, width=3)
    draw.text((mid + 32, ly0 + 16), "LAW 12 TEST B: SILHOUETTE CHECK", font=_font(13, mono=True), fill=vcol)
    cx2, cy2 = (mid + 12 + x1) // 2, ly0 + 118
    draw.ellipse((cx2 - 18, cy2 - 62, cx2 + 18, cy2 - 26), fill=(90, 110, 150))
    draw.rounded_rectangle((cx2 - 34, cy2 - 22, cx2 + 34, cy2 + 54), radius=10, fill=(65, 84, 124))
    arm_col = ACCENT_RED if is_error else ACCENT_AMBER
    draw.line([(cx2 + 34, cy2 - 12), (cx2 + 86, cy2 - 30), (cx2 + 106, cy2 - 12)], fill=arm_col, width=10, joint="curve")
    draw.ellipse((cx2 + 80, cy2 - 36, cx2 + 92, cy2 - 24), fill=arm_col)
    draw.ellipse((cx2 + 96, cy2 - 36, cx2 + 120, cy2 - 12), fill=(255, 255, 255), outline=arm_col, width=3)
    draw.line([(cx2 + 36, cy2 + 28), (cx2 + 106, cy2 + 28)], fill=ACCENT_AMBER, width=2)
    draw.text((cx2 + 40, cy2 + 34), "+silhouette", font=_font(11, mono=True), fill=ACCENT_AMBER)

    desc_line = textwrap.shorten(inc.get("description", "Arm position review"), width=42, placeholder="…")
    draw.text((mid + 32, y1 - 66), desc_line, font=_font(15, bold=True), fill=TEXT_MAIN)
    status = f"On-Field: {inc.get('on_field_verdict', '')}  •  VAR: {inc.get('var_verdict', '')}"
    draw.text((mid + 32, y1 - 40), textwrap.shorten(status, width=48, placeholder="…"), font=_font(13), fill=vcol)


def _draw_offside(draw: ImageDraw.ImageDraw, inc: dict[str, Any], box: tuple[int, int, int, int]):
    x0, y0, x1, y1 = box
    vcol = _verdict_color(f"{inc.get('var_verdict', '')} {inc.get('on_field_verdict', '')}")
    draw.text((x0 + 4, y0), f"INCIDENT DIAGRAM  •  SAOT / OFFSIDE LINE ({inc.get('minute', '')})  •  LAW 11", font=_font(15, bold=True), fill=ACCENT_TEAL)

    py0 = y0 + 28
    px_mid = x0 + 575
    _draw_pitch_stripes(draw, x0, py0, px_mid, y1, stripes=7)

    # Penalty box lines on right side of turf
    bx0 = px_mid - 165
    draw.rectangle((bx0, py0 + 36, px_mid, y1 - 36), outline=LINE_WHITE, width=2)
    draw.rectangle((px_mid - 64, py0 + 82, px_mid, y1 - 82), outline=LINE_WHITE, width=2)

    # Defender line (blue) & attacker line (red/green)
    def_x = px_mid - 155
    att_x = px_mid - 122 if vcol == ACCENT_RED else px_mid - 170
    draw.line([(def_x, py0), (def_x, y1)], fill=ACCENT_BLUE, width=4)
    draw.line([(att_x, py0), (att_x, y1)], fill=vcol, width=4)

    # Players
    draw.ellipse((def_x - 11, py0 + 96, def_x + 11, py0 + 118), fill=ACCENT_BLUE, outline=TEXT_MAIN, width=2)
    draw.ellipse((att_x - 11, py0 + 150, att_x + 11, py0 + 172), fill=vcol, outline=TEXT_MAIN, width=2)
    # Kick point & dashed pass arrow
    kx, ky = x0 + 115, py0 + 185
    draw.ellipse((kx - 7, ky - 7, kx + 7, ky + 7), fill=ACCENT_AMBER)
    draw.line([(kx, ky), (att_x - 12, py0 + 162)], fill=ACCENT_AMBER, width=3)
    draw.text((x0 + 14, y1 - 26), "Blue: 2nd-last defender   •   Amber: Kick point", font=_font(11, mono=True), fill=LINE_WHITE)

    # Right info panel
    _rounded(draw, (px_mid + 16, py0, x1, y1), radius=12, fill=CARD_BG, outline=vcol, width=2)
    draw.text((px_mid + 34, py0 + 18), "LAW 11 + SAOT CHECK", font=_font(13, mono=True), fill=ACCENT_TEAL)
    lines = textwrap.wrap(inc.get("description", "Offside position / interference check"), width=30)[:3]
    ly = py0 + 50
    for ln in lines:
        draw.text((px_mid + 34, ly), ln, font=_font(16, bold=True), fill=TEXT_MAIN)
        ly += 24
    draw.text((px_mid + 34, y1 - 102), "Arms excluded (T-shirt line)", font=_font(13), fill=TEXT_MUTED)
    draw.text((px_mid + 34, y1 - 74), f"On-Field: {inc.get('on_field_verdict', '')}", font=_font(13, mono=True), fill=TEXT_MAIN)
    draw.text((px_mid + 34, y1 - 46), f"VAR: {inc.get('var_verdict', '')}", font=_font(13, mono=True), fill=vcol)


def _draw_card(draw: ImageDraw.ImageDraw, inc: dict[str, Any], box: tuple[int, int, int, int]):
    x0, y0, x1, y1 = box
    vcol = _verdict_color(f"{inc.get('var_verdict', '')} {inc.get('on_field_verdict', '')}")
    is_second_yellow = "second" in f"{inc.get('type', '')} {inc.get('description', '')}".lower() or "2nd" in (inc.get("type") or "").lower()
    draw.text((x0 + 4, y0), f"INCIDENT DIAGRAM  •  DISCIPLINARY CHECK ({inc.get('minute', '')})  •  LAW 12", font=_font(15, bold=True), fill=ACCENT_RED)

    cy0 = y0 + 28
    # Left card graphic
    _rounded(draw, (x0, cy0, x0 + 290, y1), radius=14, fill=CARD_BG, outline=vcol, width=3)
    if is_second_yellow:
        draw.rounded_rectangle((x0 + 78, cy0 + 40, x0 + 148, cy0 + 132), radius=8, fill=ACCENT_AMBER, outline=TEXT_MAIN, width=2)
        draw.rounded_rectangle((x0 + 132, cy0 + 58, x0 + 202, cy0 + 150), radius=8, fill=ACCENT_RED, outline=TEXT_MAIN, width=2)
        draw.text((x0 + 46, cy0 + 172), "2nd YELLOW → RED", font=_font(18, bold=True), fill=TEXT_MAIN)
        draw.text((x0 + 28, cy0 + 200), "2026/27: Cancel-only VAR", font=_font(13, mono=True), fill=ACCENT_TEAL)
    else:
        draw.rounded_rectangle((x0 + 104, cy0 + 40, x0 + 186, cy0 + 150), radius=10, fill=ACCENT_RED, outline=TEXT_MAIN, width=3)
        draw.text((x0 + 62, cy0 + 172), "RED CARD CHECK", font=_font(18, bold=True), fill=TEXT_MAIN)
        draw.text((x0 + 42, cy0 + 200), "SFP / VC / DOGSO", font=_font(14, mono=True), fill=ACCENT_AMBER)

    # Right diagnostic checklist
    _rounded(draw, (x0 + 312, cy0, x1, y1), radius=12, fill=CARD_BG, outline=CARD_BORDER, width=2)
    draw.text((x0 + 336, cy0 + 18), "DIAGNOSTIC FACTORS", font=_font(13, mono=True), fill=ACCENT_TEAL)
    lines = textwrap.wrap(inc.get("description", "Challenge / misconduct review"), width=50)[:2]
    ly = cy0 + 48
    for ln in lines:
        draw.text((x0 + 336, ly), ln, font=_font(17, bold=True), fill=TEXT_MAIN)
        ly += 24

    pills = ["Speed & Intensity", "Point of Contact", "Player Control", "Safety / Force"]
    px = x0 + 336
    py = cy0 + 118
    for i, label in enumerate(pills):
        bx = px + (i % 2) * 268
        by = py + (i // 2) * 44
        _rounded(draw, (bx, by, bx + 250, by + 34), radius=8, fill=(22, 32, 58), outline=ACCENT_BLUE, width=1)
        draw.text((bx + 14, by + 9), f"•  {label}", font=_font(14, mono=True), fill=TEXT_MAIN)

    draw.text((x0 + 336, y1 - 42), f"On-Field: {inc.get('on_field_verdict', '')}   •   VAR: {inc.get('var_verdict', '')}", font=_font(14, mono=True), fill=vcol)


def _draw_penalty_box(draw: ImageDraw.ImageDraw, inc: dict[str, Any], box: tuple[int, int, int, int]):
    x0, y0, x1, y1 = box
    vcol = _verdict_color(f"{inc.get('var_verdict', '')} {inc.get('on_field_verdict', '')}")
    draw.text((x0 + 4, y0), f"INCIDENT DIAGRAM  •  PENALTY-AREA REVIEW ({inc.get('minute', '')})  •  {inc.get('law_ref', 'LAW 12').upper()}", font=_font(15, bold=True), fill=ACCENT_AMBER)

    py0 = y0 + 28
    px_mid = x0 + 540
    _draw_pitch_stripes(draw, x0, py0, px_mid, y1, stripes=6)

    # Top-down penalty area (goal on right)
    draw.rectangle((px_mid - 290, py0 + 26, px_mid, y1 - 26), outline=LINE_WHITE, width=2)
    draw.rectangle((px_mid - 102, py0 + 72, px_mid, y1 - 72), outline=LINE_WHITE, width=2)
    # Penalty spot & arc
    draw.ellipse((px_mid - 196, (py0 + y1) // 2 - 4, px_mid - 188, (py0 + y1) // 2 + 4), fill=LINE_WHITE)
    draw.arc((px_mid - 332, (py0 + y1) // 2 - 58, px_mid - 246, (py0 + y1) // 2 + 58), start=118, end=242, fill=LINE_WHITE, width=2)
    # Goal line bar
    draw.rectangle((px_mid - 6, (py0 + y1) // 2 - 36, px_mid + 4, (py0 + y1) // 2 + 36), fill=ACCENT_TEAL)

    # Highlight contact zone (keeper zone vs box spot)
    is_gk = any(k in (inc.get("description") or "").lower() for k in ("keeper", "goalkeeper", "donnarumma", "raya", "alisson"))
    zx = px_mid - 74 if is_gk else px_mid - 178
    zy = (py0 + y1) // 2 - 12
    draw.ellipse((zx - 34, zy - 34, zx + 34, zy + 34), outline=vcol, width=4)
    draw.ellipse((zx - 18, zy - 18, zx + 18, zy + 18), fill=vcol)
    draw.text((x0 + 18, y1 - 26), "GK / 6-yard emphasis (2026/27)" if is_gk else "Box contact review zone", font=_font(11, mono=True), fill=LINE_WHITE)

    # Right summary box
    _rounded(draw, (px_mid + 16, py0, x1, y1), radius=12, fill=CARD_BG, outline=vcol, width=2)
    draw.text((px_mid + 34, py0 + 18), "TWO-STAGE KMI CHECK", font=_font(13, mono=True), fill=ACCENT_TEAL)
    lines = textwrap.wrap(inc.get("description", "Penalty-area incident"), width=31)[:4]
    ly = py0 + 48
    for ln in lines:
        draw.text((px_mid + 34, ly), ln, font=_font(16, bold=True), fill=TEXT_MAIN)
        ly += 24
    draw.text((px_mid + 34, y1 - 76), f"On-Field: {inc.get('on_field_verdict', '')}", font=_font(13, mono=True), fill=TEXT_MAIN)
    draw.text((px_mid + 34, y1 - 46), f"VAR: {inc.get('var_verdict', '')}", font=_font(13, mono=True), fill=vcol)


def _draw_overview(draw: ImageDraw.ImageDraw, data: dict[str, Any], box: tuple[int, int, int, int]):
    x0, y0, x1, y1 = box
    draw.text((x0 + 4, y0), "MATCH OVERVIEW  •  CLEAN / ROUTINE OFFICIATING CHECK", font=_font(15, bold=True), fill=ACCENT_TEAL)
    py0 = y0 + 28
    _draw_pitch_stripes(draw, x0, py0, x1, y1, stripes=10)
    mid_x = (x0 + x1) // 2
    mid_y = (py0 + y1) // 2
    draw.line([(mid_x, py0), (mid_x, y1)], fill=LINE_WHITE, width=2)
    draw.ellipse((mid_x - 48, mid_y - 48, mid_x + 48, mid_y + 48), outline=LINE_WHITE, width=2)
    _rounded(draw, (mid_x - 245, mid_y - 46, mid_x + 245, mid_y + 46), radius=12, fill=(11, 16, 30), outline=ACCENT_GREEN, width=3)
    draw.text((mid_x - 208, mid_y - 26), textwrap.shorten(data.get("overall_consistency", "No Major VAR Flashpoints").upper(), width=34, placeholder="…"), font=_font(20, bold=True), fill=ACCENT_GREEN)
    draw.text((mid_x - 165, mid_y + 8), f"Ref: {data.get('referee', 'Unknown')}  •  VAR: {data.get('var_official', 'Unknown')}", font=_font(13), fill=TEXT_MUTED)


def draw_incident_panel(img: Image.Image, data: dict[str, Any], box: tuple[int, int, int, int] = (28, 76, 932, 372)) -> str:
    """Draw the auto-selected tactical/incident diagram onto img inside box; returns diagram kind."""
    inc = pick_primary_incident(data)
    kind = classify_diagram_kind(inc)
    draw = ImageDraw.Draw(img)
    if kind == "handball" and inc:
        _draw_handball(draw, inc, box)
    elif kind == "offside" and inc:
        _draw_offside(draw, inc, box)
    elif kind == "card" and inc:
        _draw_card(draw, inc, box)
    elif kind == "penalty" and inc:
        _draw_penalty_box(draw, inc, box)
    else:
        _draw_overview(draw, data, box)
    return kind


def save_incident_diagram_png(data: dict[str, Any], out_path: Path) -> str:
    """Save standalone 960x360 tactical incident diagram PNG for embedding on GitHub Pages."""
    img = Image.new("RGB", (960, 360), BG_TOP)
    kind = draw_incident_panel(img, data, box=(24, 18, 936, 336))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return kind
