from __future__ import annotations

import asyncio
import json
import math
import re
import subprocess
import textwrap
from pathlib import Path
from typing import Any

import edge_tts
from PIL import Image, ImageDraw, ImageFont

from .config import Settings
from .diagrams import draw_incident_panel, save_incident_diagram_png

W, H = 960, 540
FPS = 12
GAP_MS = 240

BG_TOP = (11, 16, 30)
BG_BOT = (18, 25, 45)
CARD_BG = (22, 31, 56)
CARD_BORDER = (52, 68, 108)
TEXT_MAIN = (242, 245, 250)
TEXT_MUTED = (165, 178, 206)
ACCENT_TEAL = (0, 224, 184)
ACCENT_RED = (239, 68, 68)
ACCENT_AMBER = (245, 158, 11)
ACCENT_GREEN = (34, 197, 94)
ACCENT_BLUE = (59, 130, 246)
HOST_COLOR = (56, 189, 248)
COMM_COLOR = (245, 158, 11)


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


def _ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def _status_color(label: str) -> tuple[int, int, int]:
    low = label.lower()
    if "inconsistent" in low or "incorrect" in low or "missed" in low:
        return ACCENT_RED
    if "divergent" in low or "grey" in low:
        return ACCENT_AMBER
    if "consistent" in low or "correct" in low or "no major" in low:
        return ACCENT_GREEN
    return ACCENT_BLUE


def _draw_bg() -> Image.Image:
    img = Image.new("RGB", (W, H), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        r = int(BG_TOP[0] * (1 - t) + BG_BOT[0] * t)
        g = int(BG_TOP[1] * (1 - t) + BG_BOT[1] * t)
        b = int(BG_TOP[2] * (1 - t) + BG_BOT[2] * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))
    for x in range(0, W, 48):
        draw.line([(x, 0), (x, H)], fill=(20, 29, 52), width=1)
    for y in range(0, H, 48):
        draw.line([(0, y), (W, y)], fill=(20, 29, 52), width=1)
    return img


def _rounded(draw, xy, radius=12, fill=CARD_BG, outline=CARD_BORDER, width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def _header(draw, data: dict[str, Any]):
    _rounded(draw, (28, 18, 430, 62), radius=10, fill=(14, 21, 38), outline=(56, 75, 118), width=2)
    draw.rectangle((38, 27, 44, 53), fill=ACCENT_TEAL)
    score = f"{data['home_abbr']}  {data['home_score']} – {data['away_score']}  {data['away_abbr']}"
    draw.text((56, 29), score, font=_font(18, bold=True), fill=TEXT_MAIN)
    draw.line([(265, 27), (265, 53)], fill=(60, 78, 120), width=2)
    draw.text((280, 31), f"FT • {data['date_iso'][:10]}", font=_font(14, mono=True), fill=ACCENT_AMBER)

    _rounded(draw, (648, 18, 932, 62), radius=10, fill=(14, 21, 38), outline=(56, 75, 118), width=2)
    draw.text((666, 31), f"VAR AUDIT • EPL {data['season']}", font=_font(14, mono=True), fill=ACCENT_TEAL)


def _paginate(text: str, width: int = 74, lines_per_page: int = 3) -> list[list[str]]:
    lines = textwrap.wrap(text, width=width)
    if not lines:
        return [[]]
    return [lines[i : i + lines_per_page] for i in range(0, len(lines), lines_per_page)]


def _lower_third(draw, speaker: str, lines: list[str], p_idx: int, total_pages: int):
    _rounded(draw, (28, 398, 932, 512), radius=12, fill=(10, 14, 26), outline=(56, 75, 118), width=2)
    col = HOST_COLOR if speaker == "HOST" else COMM_COLOR
    label = "HOST • STUDIO DESK" if speaker == "HOST" else "COMMENTATOR • BOOTH HIT"
    draw.rounded_rectangle((42, 384, 292 if speaker == "HOST" else 340, 410), radius=6, fill=col)
    draw.text((54, 389), label, font=_font(12, bold=True), fill=(10, 14, 24))

    y = 423
    for line in lines:
        draw.text((48, y), line, font=_font(17), fill=TEXT_MAIN)
        y += 25
    if total_pages > 1:
        draw.text((882, 486), f"{p_idx + 1}/{total_pages}", font=_font(12, mono=True), fill=TEXT_MUTED)


def _scene_for_turn(idx: int, total: int, data: dict[str, Any]) -> str:
    if idx == 0:
        return "intro"
    if idx == total - 1:
        return "verdict"
    if idx == 1 or (total >= 8 and idx == 2):
        return "diagram"
    ratio = idx / max(1, total - 1)
    if ratio < 0.55 and data.get("incidents"):
        return "incidents"
    if ratio < 0.80 and data.get("precedents"):
        return "precedents"
    return "verdict"


def _draw_scene(img: Image.Image, scene: str, data: dict[str, Any]):
    draw = ImageDraw.Draw(img)
    _header(draw, data)

    if scene == "diagram":
        draw_incident_panel(img, data, box=(28, 76, 932, 372))
        return

    if scene == "intro":
        _rounded(draw, (28, 82, 932, 368), radius=14)
        draw.text((56, 108), f"{data['venue'] or 'PREMIER LEAGUE'}  •  FULL TIME AUDIT", font=_font(14, mono=True), fill=ACCENT_TEAL)
        headline_lines = textwrap.wrap(data["headline"], width=34)[:2]
        hy = 142
        for hl in headline_lines:
            draw.text((56, hy), hl, font=_font(31, bold=True), fill=TEXT_MAIN)
            hy += 40
        summary_lines = textwrap.wrap(data.get("summary", ""), width=70)[:2]
        sy = 236
        for sl in summary_lines:
            draw.text((56, sy), sl, font=_font(17), fill=TEXT_MUTED)
            sy += 24
        pills = [
            ("REFEREE", data.get("referee", "Unknown"), ACCENT_AMBER),
            ("VAR", data.get("var_official", "Unknown"), ACCENT_BLUE),
            ("CONFIDENCE", data.get("audit_confidence", "Medium"), _status_color(data["overall_consistency"])),
        ]
        px = 56
        for k, v, col in pills:
            _rounded(draw, (px, 294, px + 266, 348), radius=10, fill=(14, 21, 38), outline=col, width=2)
            draw.text((px + 14, 304), k, font=_font(11, mono=True), fill=col)
            draw.text((px + 14, 322), textwrap.shorten(str(v), width=24, placeholder="…"), font=_font(16, bold=True), fill=TEXT_MAIN)
            px += 290

    elif scene == "incidents":
        draw.text((34, 78), "KEY MATCH INCIDENTS  •  TWO-STAGE KMI ASSESSMENT", font=_font(16, bold=True), fill=ACCENT_TEAL)
        items = (data.get("incidents") or [])[:4]
        y = 112
        for inc in items:
            col = _status_color(inc.get("var_verdict", "") + " " + inc.get("on_field_verdict", ""))
            _rounded(draw, (28, y, 932, y + 58), radius=10, fill=(16, 24, 44), outline=(52, 68, 108), width=2)
            draw.rectangle((38, y + 10, 44, y + 48), fill=col)
            title = f"{inc.get('minute', '')}  [{inc.get('type', 'Check')}]  {textwrap.shorten(inc.get('description', ''), width=54, placeholder='…')}"
            draw.text((58, y + 10), title, font=_font(15, bold=True), fill=TEXT_MAIN)
            sub = f"{inc.get('law_ref', '')}  •  On-Field: {inc.get('on_field_verdict', '')}  •  VAR: {inc.get('var_verdict', '')}"
            draw.text((58, y + 34), textwrap.shorten(sub, width=92, placeholder="…"), font=_font(12), fill=TEXT_MUTED)
            y += 66

    elif scene == "precedents":
        draw.text((34, 78), "COMPARABLE HISTORICAL PRECEDENTS (2019/20–PRESENT)", font=_font(16, bold=True), fill=ACCENT_AMBER)
        items = (data.get("precedents") or [])[:4]
        y = 112
        for prec in items:
            _rounded(draw, (28, y, 932, y + 58), radius=10, fill=(16, 24, 44), outline=(52, 68, 108), width=2)
            draw.rectangle((38, y + 10, 44, y + 48), fill=ACCENT_AMBER)
            draw.text((58, y + 10), textwrap.shorten(prec.get("match", ""), width=52, placeholder="…"), font=_font(15, bold=True), fill=TEXT_MAIN)
            draw.text((58, y + 34), textwrap.shorten(f"{prec.get('era', '')}  •  {prec.get('similarity', '')}", width=68, placeholder="…"), font=_font(12), fill=TEXT_MUTED)
            _rounded(draw, (715, y + 14, 916, y + 44), radius=6, fill=(24, 34, 58), outline=ACCENT_TEAL, width=1)
            draw.text((726, y + 22), textwrap.shorten(prec.get("outcome", ""), width=21, placeholder="…"), font=_font(12, mono=True), fill=ACCENT_TEAL)
            y += 66

    else:
        col = _status_color(data["overall_consistency"])
        draw.text((34, 78), "EPL vs UEFA COMPARISON  &  CONSISTENCY VERDICT", font=_font(16, bold=True), fill=ACCENT_TEAL)
        _rounded(draw, (28, 112, 932, 242), radius=12, fill=(16, 24, 44), outline=ACCENT_BLUE, width=2)
        draw.text((52, 130), "EPL vs UEFA DELTA", font=_font(13, mono=True), fill=ACCENT_BLUE)
        note_lines = textwrap.wrap(data.get("epl_vs_uefa_note") or data.get("summary", ""), width=72)[:3]
        ny = 158
        for nl in note_lines:
            draw.text((52, ny), nl, font=_font(18), fill=TEXT_MAIN)
            ny += 26

        _rounded(draw, (28, 266, 932, 368), radius=12, fill=(32, 18, 28) if col == ACCENT_RED else (16, 28, 38), outline=col, width=3)
        draw.text((52, 288), f"CONSISTENCY VERDICT  •  CONFIDENCE: {data.get('audit_confidence', 'Medium').upper()}", font=_font(13, mono=True), fill=ACCENT_AMBER)
        draw.text((52, 316), textwrap.shorten(data["overall_consistency"].upper(), width=54, placeholder="…"), font=_font(24, bold=True), fill=TEXT_MAIN)


async def _save_with_retry(
    text: str,
    voices: list[tuple[str, str, str]],
    out_path: Path,
    max_attempts_per_voice: int = 3,
) -> None:
    last_err: Exception | None = None
    for voice, rate, pitch in voices:
        for attempt in range(1, max_attempts_per_voice + 1):
            try:
                comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
                await comm.save(str(out_path))
                if out_path.exists() and out_path.stat().st_size > 0:
                    return
            except Exception as exc:
                last_err = exc
                await asyncio.sleep(0.8 * attempt)
    if last_err is not None:
        raise last_err
    raise RuntimeError(f"Failed to synthesize audio for: {out_path.name}")


def normalize_for_tts(text: str) -> str:
    """Fix tricky sports-broadcast pronunciations for TTS without altering captions."""
    text = re.sub(r"\bmic['’]?d[\s-]+up\b", "Miked up", text, flags=re.I)
    return text


async def _synth_turns(turns: list[dict[str, str]], seg_dir: Path, settings: Settings) -> list[dict[str, Any]]:
    meta: list[dict[str, Any]] = []
    for idx, turn in enumerate(turns):
        spk = turn["speaker"]
        text = turn["text"]
        spoken_text = normalize_for_tts(text)
        seg_path = seg_dir / f"turn_{idx:02d}_{spk.lower()}.mp3"
        if spk == "HOST":
            candidates = [
                (settings.host_voice, "+0%", "+0Hz"),
                ("en-US-AndrewNeural", "+0%", "+0Hz"),
                ("en-US-BrianMultilingualNeural", "+0%", "+0Hz"),
            ]
        else:
            candidates = [
                (settings.commentator_voice, settings.commentator_rate, settings.commentator_pitch),
                ("en-GB-OliverNeural", "+0%", "+0Hz"),
                ("en-US-RogerNeural", "+0%", "+0Hz"),
            ]
        await _save_with_retry(spoken_text, candidates, seg_path)
        dur = _ffprobe_duration(seg_path)
        meta.append({"idx": idx, "speaker": spk, "text": text, "path": str(seg_path), "duration": dur})
        await asyncio.sleep(0.35)
    return meta


BROADCAST_EQ = (
    "highpass=f=80,"
    "equalizer=f=160:t=q:w=1.2:g=2.0,"
    "equalizer=f=4200:t=q:w=1.5:g=-1.8,"
    "equalizer=f=9500:t=q:w=1.2:g=1.2,"
    "acompressor=threshold=-20dB:ratio=2.5:attack=15:release=180:makeup=2dB"
)


def _concat_audio(meta: list[dict[str, Any]], audio_out: Path) -> float:
    raw_wav = audio_out.parent / "_master_raw.wav"
    inputs: list[str] = []
    filter_parts: list[str] = []
    n = len(meta)
    for i, item in enumerate(meta):
        inputs += ["-i", item["path"]]
        # Apply gentle room/broadcast polish cleanly per turn at 48kHz stereo
        filter_parts.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,{BROADCAST_EQ}[a{i}]")
        if i < n - 1:
            filter_parts.append(f"aevalsrc=0:c=stereo:s=48000:d={GAP_MS/1000.0:.3f}[s{i}]")
    order = []
    for i in range(n):
        order.append(f"[a{i}]")
        if i < n - 1:
            order.append(f"[s{i}]")
    filter_str = ";".join(filter_parts) + ";" + "".join(order) + f"concat=n={2*n - 1}:v=0:a=1[out]"

    # Step A: concat into lossless PCM WAV
    subprocess.check_call(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        + inputs
        + ["-filter_complex", filter_str, "-map", "[out]", "-c:a", "pcm_s16le", str(raw_wav)]
    )

    # Step B: two-pass loudnorm (eliminates single-pass volume pumping)
    probe = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(raw_wav),
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stderr = probe.stderr
    json_start = stderr.rfind("{")
    json_end = stderr.rfind("}") + 1
    if json_start != -1 and json_end > json_start:
        stats = json.loads(stderr[json_start:json_end])
        norm_filter = (
            "loudnorm=I=-16:TP=-1.5:LRA=11:linear=true"
            f":measured_I={stats['input_i']}"
            f":measured_LRA={stats['input_lra']}"
            f":measured_TP={stats['input_tp']}"
            f":measured_thresh={stats['input_thresh']}"
            f":offset={stats['target_offset']}"
        )
    else:
        norm_filter = "loudnorm=I=-16:TP=-1.5:LRA=11"

    subprocess.check_call(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(raw_wav),
            "-af",
            norm_filter,
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            str(audio_out),
        ]
    )
    raw_wav.unlink(missing_ok=True)
    total_dur = _ffprobe_duration(audio_out)

    cursor = 0.0
    for i, item in enumerate(meta):
        item["start"] = cursor
        item["end"] = cursor + item["duration"]
        cursor = item["end"] + (GAP_MS / 1000.0 if i < n - 1 else 0.0)
    return total_dur


def _render_video(meta: list[dict[str, Any]], data: dict[str, Any], audio_path: Path, total_dur: float, video_out: Path):
    base_bg = _draw_bg()
    turn_frames: list[list[Image.Image]] = []
    turn_splits: list[list[float]] = []

    for i, item in enumerate(meta):
        scene = _scene_for_turn(i, len(meta), data)
        pages = _paginate(item["text"], width=74, lines_per_page=3)
        counts = [max(1, sum(len(l) for l in p)) for p in pages]
        total_chars = sum(counts)
        cum = 0.0
        frames = []
        splits = []
        for p_idx, lines in enumerate(pages):
            img = base_bg.copy()
            _draw_scene(img, scene, data)
            _lower_third(ImageDraw.Draw(img), item["speaker"], lines, p_idx, len(pages))
            frames.append(img)
            cum += (counts[p_idx] / total_chars) * item["duration"]
            splits.append(item["start"] + cum)
        turn_frames.append(frames)
        turn_splits.append(splits)

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{W}x{H}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "28",
        "-tune",
        "stillimage",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-ac",
        "2",
        "-ar",
        "48000",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(video_out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total_frames = int(math.ceil(total_dur * FPS))
    for f_idx in range(total_frames):
        t = f_idx / FPS
        active = len(meta) - 1
        for i, item in enumerate(meta):
            if t <= item["end"] + (GAP_MS / 2000.0):
                active = i
                break
        splits = turn_splits[active]
        p_idx = len(splits) - 1
        for j, cutoff in enumerate(splits):
            if t <= cutoff:
                p_idx = j
                break
        frame = turn_frames[active][p_idx].copy()
        draw = ImageDraw.Draw(frame)
        prog = min(1.0, t / max(0.01, total_dur))
        draw.rectangle((0, H - 6, W, H), fill=(25, 34, 56))
        draw.rectangle((0, H - 6, int(W * prog), H), fill=ACCENT_TEAL)

        speaking = meta[active]["start"] <= t <= meta[active]["end"]
        bcol = HOST_COLOR if meta[active]["speaker"] == "HOST" else COMM_COLOR
        bx, by_mid = 852, 397
        for k in range(5):
            amp = int(4 + 9 * abs(math.sin(t * (7.0 + k * 1.8) + k))) if speaking else 2
            draw.rounded_rectangle((bx + k * 10, by_mid - amp, bx + k * 10 + 6, by_mid + amp), radius=2, fill=bcol)
        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg exited with code {proc.returncode}")


def generate_match_media(data: dict[str, Any], out_dir: Path, settings: Settings) -> dict[str, Any]:
    """Synthesize two-voice audio (.mp3) + X-ready broadcast card video (.mp4)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    seg_dir = out_dir / "_segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    meta = asyncio.run(_synth_turns(data["commentary_turns"], seg_dir, settings))
    audio_path = out_dir / "commentary.mp3"
    video_path = out_dir / "review.mp4"
    diagram_path = out_dir / "incident_diagram.png"
    diagram_kind = save_incident_diagram_png(data, diagram_path)
    total_dur = _concat_audio(meta, audio_path)
    _render_video(meta, data, audio_path, total_dur, video_path)

    # Save clean timing metadata and delete raw turn clips to keep git repo lightweight
    (out_dir / "timeline.json").write_text(
        json.dumps(
            {
                "total_duration": total_dur,
                "turns": [
                    {k: v for k, v in item.items() if k != "path"}
                    for item in meta
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    for f in seg_dir.glob("*.mp3"):
        f.unlink(missing_ok=True)
    seg_dir.rmdir()

    return {
        "audio_file": "commentary.mp3",
        "video_file": "review.mp4",
        "diagram_file": "incident_diagram.png",
        "diagram_kind": diagram_kind,
        "duration_sec": round(total_dur, 2),
        "video_mb": round(video_path.stat().st_size / 1e6, 2),
    }
