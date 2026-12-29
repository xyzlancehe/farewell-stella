"""Procedural 1920x1080 30fps visual renderer + overlay generator for Farewell, Stella Documentary v1.

Uses Pillow 13 variable fonts (NotoSerifSC-VF, NotoSansSC-VF) + Georgia + Consolas + NumPy,
piping raw RGB24 frames straight to ffmpeg H.264 intermediates (fast, zero intermediate PNG bloat).
"""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from timeline import (
    AUDIO_DIR, FFMPEG, FPS, H, ORIG_C, REFS_DIR, RENDERS_DIR,
    SEGMENTS, SHUTDOWN_IMG, SR, W, compute_schedule,
)

RENDERS_DIR.mkdir(parents=True, exist_ok=True)
OVERLAY_DIR = RENDERS_DIR / "overlays"
OVERLAY_DIR.mkdir(parents=True, exist_ok=True)

# Fonts
FONT_SERIF = r"C:\Windows\Fonts\NotoSerifSC-VF.ttf"
FONT_SANS = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"
FONT_GEORGIA = r"C:\Windows\Fonts\georgia.ttf"
FONT_GEORGIA_I = r"C:\Windows\Fonts\georgiai.ttf"
FONT_MONO = r"C:\Windows\Fonts\consola.ttf"
FONT_MONO_B = r"C:\Windows\Fonts\consolab.ttf"

# Palette (elevated from Codex's Goodbye.html)
BG_DEEP = (8, 15, 22)
BG_MID = (15, 27, 36)
C_TEXT = (238, 243, 246)
C_SUB = (176, 194, 205)
C_MUTED = (124, 146, 160)
C_GOLD = (246, 209, 142)
C_GOLD_DIM = (182, 146, 86)
C_CYAN = (159, 220, 232)
C_CYAN_SOFT = (189, 229, 236)
C_RED = (224, 114, 114)


_FONT_CACHE = {}


def get_font(path, size, variation=None):
    key = (path, size, variation)
    if key not in _FONT_CACHE:
        ft = ImageFont.truetype(path, size)
        if variation:
            try:
                ft.set_variation_by_name(variation)
            except Exception:
                pass
        _FONT_CACHE[key] = ft
    return _FONT_CACHE[key]


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def ramp(t, t0, t1):
    if t1 <= t0:
        return 1.0 if t >= t0 else 0.0
    return ease_out((t - t0) / (t1 - t0))


def blend_color(c, alpha):
    return (int(c[0]), int(c[1]), int(c[2]), int(max(0, min(255, round(alpha * 255)))))


# Precompute base midnight radial gradient (cached as numpy uint8 HxWx3)
def make_base_gradient():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xx - W * 0.50) / (W * 0.56)
    dy = (yy - H * 0.44) / (H * 0.62)
    r2 = np.clip(dx * dx + dy * dy, 0.0, 1.4)
    k = np.exp(-r2 * 1.45)
    # Center: #112230 (17, 34, 48), Edge: #060b10 (6, 11, 16)
    r = 6.0 + 13.0 * k
    g = 11.0 + 23.0 * k
    b = 16.0 + 32.0 * k
    # Subtle warm horizon whisper near bottom center
    hw = np.exp(-(((yy - H * 0.88) / (H * 0.25)) ** 2) - (((xx - W * 0.5) / (W * 0.45)) ** 2)) * 0.06
    r += 160.0 * hw
    g += 110.0 * hw
    b += 65.0 * hw
    arr = np.stack([r, g, b], axis=-1)
    # Deterministic ultra-fine film grain (+-1.2)
    rng = np.random.default_rng(42)
    arr += rng.uniform(-1.2, 1.2, arr.shape)
    return np.clip(arr, 0, 255).astype(np.uint8)


BASE_GRAD = make_base_gradient()

# Precompute drifting starfield parameters
_RNG_STARS = np.random.default_rng(20261224)
N_STARS = 64
STARS_X = _RNG_STARS.uniform(40, W - 40, N_STARS)
STARS_Y = _RNG_STARS.uniform(30, H - 30, N_STARS)
STARS_R = _RNG_STARS.choice([1.0, 1.3, 1.8, 2.2], N_STARS, p=[0.45, 0.30, 0.18, 0.07])
STARS_SP = _RNG_STARS.uniform(2.5, 9.0, N_STARS)  # px/sec upward drift
STARS_PH = _RNG_STARS.uniform(0, 2 * math.pi, N_STARS)
STARS_FR = _RNG_STARS.uniform(0.35, 1.15, N_STARS)
STARS_WARM = _RNG_STARS.random(N_STARS) < 0.35


def new_starlight_canvas(t_global, warmth=0.0):
    """Create RGBA 1920x1080 midnight starlight canvas with softly drifting stars."""
    arr = BASE_GRAD.copy()
    if warmth > 0.001:
        # Gentle warm gold ambient wash for emotional moments
        arr = np.clip(
            arr.astype(np.float32) + np.array([18.0 * warmth, 11.0 * warmth, 3.0 * warmth], dtype=np.float32),
            0, 255,
        ).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGB").convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for i in range(N_STARS):
        sx = STARS_X[i] + math.sin(t_global * 0.18 + STARS_PH[i]) * 4.0
        sy = (STARS_Y[i] - t_global * STARS_SP[i]) % H
        tw = 0.25 + 0.55 * (0.5 + 0.5 * math.sin(t_global * STARS_FR[i] * 2.0 + STARS_PH[i]))
        col = C_GOLD if STARS_WARM[i] else C_CYAN_SOFT
        r = STARS_R[i]
        a = int(tw * 155)
        if r >= 1.8:
            # Tiny soft halo
            d.ellipse((sx - r * 2.2, sy - r * 2.2, sx + r * 2.2, sy + r * 2.2), fill=(col[0], col[1], col[2], int(a * 0.18)))
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(col[0], col[1], col[2], a))
    return Image.alpha_composite(img, overlay)


def draw_centered(draw, y, text, font, fill, x_center=W // 2, letter_spacing=0):
    if letter_spacing == 0:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text((x_center - tw / 2, y), text, font=font, fill=fill)
        return bbox[3] - bbox[1]
    widths = [draw.textbbox((0, 0), ch, font=font)[2] for ch in text]
    total_w = sum(widths) + letter_spacing * max(0, len(text) - 1)
    cx = x_center - total_w / 2
    max_h = 0
    for ch, cw in zip(text, widths):
        bb = draw.textbbox((0, 0), ch, font=font)
        draw.text((cx, y), ch, font=font, fill=fill)
        cx += cw + letter_spacing
        max_h = max(max_h, bb[3] - bb[1])
    return max_h


_NO_LINE_START = set("，。、；：！？）》」』】…—·.,!?;:)]}\"'’”")
_NO_LINE_END = set("（《「『【([{\"'‘“")


def wrap_text(draw, text, font, max_w):
    """Wrap mixed Chinese/English text cleanly within max_w pixels with proper CJK Kinsoku rules
    (never let closing/trailing punctuation start a line, never strand opening quotes at line end)."""
    lines = []
    for para in text.split("\n"):
        if not para:
            lines.append("")
            continue
        # Step 1: tokenize keeping ASCII words intact and CJK per-char
        raw_tokens = []
        buf = ""
        for ch in para:
            if ord(ch) < 128 and ch not in " ,.!?;:()[]{}\"'":
                buf += ch
            else:
                if buf:
                    raw_tokens.append(buf)
                    buf = ""
                raw_tokens.append(ch)
        if buf:
            raw_tokens.append(buf)

        # Step 2: bind trailing punctuation to previous token (避头点) & opening punctuation to next token (避尾点)
        tokens = []
        i = 0
        while i < len(raw_tokens):
            tok = raw_tokens[i]
            if tok in _NO_LINE_START and tokens:
                tokens[-1] += tok
            elif tok in _NO_LINE_END and i + 1 < len(raw_tokens):
                # Glue opening quote/bracket onto the next token
                raw_tokens[i + 1] = tok + raw_tokens[i + 1]
            else:
                tokens.append(tok)
            i += 1

        cur = ""
        for tok in tokens:
            cand = cur + tok
            if draw.textbbox((0, 0), cand.strip(), font=font)[2] <= max_w or not cur:
                cur = cand
            else:
                lines.append(cur.rstrip())
                cur = tok.lstrip()
        if cur:
            lines.append(cur.rstrip())
    return lines


def draw_wrapped(draw, x, y, text, font, fill, max_w, line_gap=14, align="left"):
    lines = wrap_text(draw, text, font, max_w)
    cy = y
    sample_h = draw.textbbox((0, 0), "测试Ag", font=font)[3]
    for ln in lines:
        if align == "center":
            bb = draw.textbbox((0, 0), ln, font=font)
            draw.text((x + (max_w - (bb[2] - bb[0])) / 2, cy), ln, font=font, fill=fill)
        elif align == "right":
            bb = draw.textbbox((0, 0), ln, font=font)
            draw.text((x + max_w - (bb[2] - bb[0]), cy), ln, font=font, fill=fill)
        else:
            draw.text((x, cy), ln, font=font, fill=fill)
        cy += sample_h + line_gap
    return cy


def open_ffmpeg_writer(out_path):
    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def render_video(seg_id, dur, draw_frame_fn, t_global_offset=0.0):
    out_path = RENDERS_DIR / f"{seg_id}.mp4"
    n_frames = int(round(dur * FPS))
    proc = open_ffmpeg_writer(out_path)
    try:
        for f in range(n_frames):
            t = f / FPS
            img = draw_frame_fn(t, dur, t_global_offset + t)
            if img.mode != "RGB":
                img = img.convert("RGB")
            proc.stdin.write(img.tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg failed on {seg_id} (code {ret})")
    print(f"  [rendered] {seg_id}.mp4 ({dur:.2f}s, {n_frames}f)")
    return out_path


def extract_envelope(audio_path, ss, dur, n_bars=64):
    """Compute per-frame (30fps) stereo-mixed RMS + multi-band visual spectrum from real audio."""
    n_frames = int(round(dur * FPS))
    cmd = [
        FFMPEG, "-v", "error",
        "-ss", str(ss), "-t", str(dur + 0.1),
        "-i", str(audio_path),
        "-ac", "1", "-ar", "16000", "-f", "f32le", "-",
    ]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    samples = np.frombuffer(raw, dtype=np.float32)
    spf = 16000 // FPS
    bars = np.zeros((n_frames, n_bars), dtype=np.float32)
    rms_arr = np.zeros(n_frames, dtype=np.float32)
    for f in range(n_frames):
        i0 = f * spf
        chunk = samples[i0 : i0 + spf * 2]
        if len(chunk) < 64:
            continue
        rms_arr[f] = float(np.sqrt(np.mean(chunk ** 2)))
        win = chunk * np.hanning(len(chunk))
        spec = np.abs(np.fft.rfft(win))
        # Focus on human voice range (100Hz .. 4200Hz)
        freqs = np.fft.rfftfreq(len(win), 1.0 / 16000.0)
        lo = np.searchsorted(freqs, 110)
        hi = np.searchsorted(freqs, 4200)
        sub = spec[lo:hi]
        if len(sub) >= n_bars:
            idx = np.linspace(0, len(sub) - 1, n_bars).astype(int)
            vals = sub[idx]
        else:
            vals = np.interp(np.linspace(0, max(1, len(sub) - 1), n_bars), np.arange(len(sub)), sub)
        bars[f] = np.log1p(vals * 6.0)
    mx = np.percentile(bars, 96.0) + 1e-6
    bars = np.clip(bars / mx, 0.0, 1.0) ** 0.72
    # Temporal smoothing for liquid motion
    for f in range(1, n_frames):
        bars[f] = 0.52 * bars[f] + 0.48 * bars[f - 1]
    return rms_arr, bars


def draw_carrier_wave(draw, y_center, t, amp=18.0, color=C_CYAN, alpha=0.8, x0=240, x1=1680, flatness=0.0):
    """Draw luminous anti-aliased carrier wave across horizontal span."""
    pts = []
    span = x1 - x0
    steps = 220
    for i in range(steps + 1):
        u = i / steps
        x = x0 + u * span
        # Taper softly at edges
        env = math.sin(math.pi * u) ** 1.6
        val = (
            math.sin(u * 26.0 - t * 3.1) * 0.55
            + math.sin(u * 54.0 + t * 4.7) * 0.30
            + math.sin(u * 13.0 - t * 1.4) * 0.25
        )
        y = y_center + val * amp * env * (1.0 - flatness)
        pts.append((x, y))
    # Subtle glow pass + crisp core pass
    draw.line(pts, fill=blend_color(color, alpha * 0.22), width=6)
    draw.line(pts, fill=blend_color(color, alpha), width=2)


# ==============================================================================
# PROCEDURAL SCENE DEFINITIONS
# ==============================================================================

def build_s01():
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a_in = ramp(t, 0.3, 1.8)
        draw_carrier_wave(d, H * 0.50, t, amp=22.0 * a_in, color=C_CYAN, alpha=0.85 * a_in, x0=300, x1=1620)
        draw_carrier_wave(d, H * 0.50, t * 0.8 + 1.2, amp=11.0 * a_in, color=C_GOLD, alpha=0.35 * a_in, x0=360, x1=1560)

        # Typing telemetry header
        full_txt = "SIGNAL ORIGIN // GAIA  ·  2025-08-15 13:17 UTC+8"
        n_ch = int(len(full_txt) * ramp(t, 0.7, 2.7))
        shown = full_txt[:n_ch] + ("_" if (n_ch < len(full_txt) or int(t * 2.5) % 2 == 0) else " ")
        ft_mono = get_font(FONT_MONO, 24)
        draw_centered(d, H * 0.50 - 78, shown, ft_mono, blend_color(C_CYAN_SOFT, 0.88 * a_in))

        a_sub = ramp(t, 2.2, 3.4)
        ft_sub = get_font(FONT_SERIF, 28, "Light")
        draw_centered(d, H * 0.50 + 54, "一条跨越十六个月的无线电记录", ft_sub, blend_color(C_SUB, 0.85 * a_sub), letter_spacing=4)

        return Image.alpha_composite(img, ov)
    return fn


def build_s02():
    ach_raw = Image.open(REFS_DIR / "2025-08-15-callsign-confirmed.png").convert("RGBA")
    # Scale achievement banner cleanly to width 1120
    ach_w = 1120
    ach_h = int(ach_raw.height * ach_w / ach_raw.width)
    ach_img = ach_raw.resize((ach_w, ach_h), Image.Resampling.LANCZOS)

    az_words = [
        "Arcanoria", "Belladriana", "Chronosia", "Delphirion", "Etherialis",
        "Faeloriath", "Galadrithen", "Heliandros", "Illuvathor", "Jadriathen",
        "Kalimandria", "Luminarion", "Mytharion", "Neverathis", "Oblivarael",
        "Perithandar", "Quarandriel", "Ravensoriel", "Sylvarindor", "Thaloriathen",
        "Umbrosaria", "Valerionis", "Wytherialis", "Xeraphindor", "Yvandariel", "Zephyrosian",
    ]

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Subtle drifting 26-word phantom typography in background
        ft_az = get_font(FONT_GEORGIA_I, 26)
        a_bg = ramp(t, 1.0, 3.0) * 0.14
        scroll_y = t * 18.0
        for idx, word in enumerate(az_words):
            col_i = idx // 13
            row_i = idx % 13
            wx = 105 if col_i == 0 else W - 295
            wy = 90 + row_i * 74 - (scroll_y % 74)
            d.text((wx, wy), word, font=ft_az, fill=blend_color(C_CYAN_SOFT, a_bg))

        # Top timestamp tag
        a0 = ramp(t, 0.2, 1.1)
        ft_meta = get_font(FONT_MONO, 21)
        draw_centered(d, 92, "2025-08-15 13:17 UTC+8  ·  STEAM ACHIEVEMENT UNLOCKED", ft_meta, blend_color(C_CYAN, 0.80 * a0))

        # Achievement card with crisp frame & gentle entrance slide
        a_card = ramp(t, 0.4, 1.6)
        slide = (1.0 - a_card) * 24
        cx = (W - ach_w) // 2
        cy = int(156 + slide)
        # Subtle glow backdrop
        d.rounded_rectangle((cx - 14, cy - 14, cx + ach_w + 14, cy + ach_h + 14), radius=14,
                            fill=blend_color((16, 30, 42), 0.72 * a_card),
                            outline=blend_color(C_CYAN, 0.35 * a_card), width=2)
        card_a = ach_img.copy()
        if a_card < 0.999:
            alpha_ch = card_a.getchannel("A").point(lambda p: int(p * a_card))
            card_a.putalpha(alpha_ch)
        ov.paste(card_a, (cx, cy), card_a)

        # Three measured editorial lines
        ft_body = get_font(FONT_SERIF, 34, "Regular")
        ft_hi = get_font(FONT_SERIF, 36, "SemiBold")

        lines = [
            (1.6, 2.7, "2025 年 8 月 15 日，《Whispers from the Star》发售次日。", C_TEXT, ft_body),
            (3.6, 4.9, "为了测试 AI 角色 Stella 的记忆力，我编了一个由 A 到 Z 组成的 26 词长名，", C_SUB, ft_body),
            (5.1, 6.3, "并告诉她，可以简称为「Alice」。", C_GOLD, ft_hi),
            (7.1, 8.4, "几个场景之后再问，她真的完整复述了出来。那之后，游戏便静静留在了存档里。", C_TEXT, ft_body),
        ]
        y_base = cy + ach_h + 76
        for idx, (t0, t1, txt, col, ft) in enumerate(lines):
            al = ramp(t, t0, t1)
            if al > 0.005:
                dy = (1.0 - al) * 14
                draw_centered(d, y_base + idx * 72 + dy, txt, ft, blend_color(col, al))

        # Honest footnote
        a_fn = ramp(t, 6.2, 7.6)
        ft_fn = get_font(FONT_SANS, 19, "Light")
        draw_centered(
            d, H - 68,
            "注：实玩当日使用的 Alexander 开头版本已遗失，背景为同期草拟的 26 词参考稿；简称 Alice 沿用密码学典故。",
            ft_fn, blend_color(C_MUTED, 0.75 * a_fn),
        )
        return Image.alpha_composite(img, ov)
    return fn


def build_s03():
    raw = Image.open(SHUTDOWN_IMG).convert("RGB")
    # Keep FULL width of the real Steam announcement (826x1010 -> crop top 85% preserving full text width!)
    cw, ch = raw.size
    notice = raw.crop((0, 0, cw, int(ch * 0.86)))

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a_in = ramp(t, 0.2, 1.4)
        # Left framed notice matching natural portrait aspect (~0.95 -> 780x840) with ZERO horizontal text cutoff!
        frame_x, frame_y, frame_w, frame_h = 140, 118, 780, 844
        zoom = 1.0 + 0.025 * ease_in_out(t / dur)
        # Fit width cleanly so left/right edges of "停服及退款公告" are 100% intact
        scale = (frame_w / notice.width) * zoom
        nw, nh = int(notice.width * scale), int(notice.height * scale)
        resized = notice.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = max(0, (nw - frame_w) // 2)
        y0 = max(0, int((nh - frame_h) * 0.12))
        cropped = resized.crop((x0, y0, x0 + frame_w, min(nh, y0 + frame_h))).convert("RGBA")
        # Pad bottom cleanly if needed
        if cropped.height < frame_h:
            pad_im = Image.new("RGBA", (frame_w, frame_h), (24, 30, 38, 255))
            pad_im.paste(cropped, (0, 0))
            cropped = pad_im
        if a_in < 0.999:
            cropped.putalpha(int(a_in * 255))

        d.rounded_rectangle((frame_x - 10, frame_y - 10, frame_x + frame_w + 10, frame_y + frame_h + 10),
                            radius=12, fill=blend_color((14, 22, 30), 0.75 * a_in),
                            outline=blend_color(C_RED, 0.35 * a_in), width=2)
        ov.paste(cropped, (frame_x, frame_y), cropped)

        # Right editorial column
        rx = 1030
        rmax = 760
        a1 = ramp(t, 0.6, 1.6)
        a2 = ramp(t, 1.5, 2.7)
        a3 = ramp(t, 3.0, 4.3)
        a4 = ramp(t, 4.8, 6.2)

        ft_tag = get_font(FONT_MONO_B, 22)
        d.text((rx, 248), "2026-12-15  ·  STEAM ANNOUNCEMENT", font=ft_tag, fill=blend_color(C_RED, 0.92 * a1))
        d.line((rx, 286, rx + int(420 * a1), 286), fill=blend_color(C_RED, 0.55 * a1), width=2)

        ft_h = get_font(FONT_SERIF, 54, "SemiBold")
        draw_wrapped(d, rx, 326 + (1 - a2) * 16, "十六个月后，\n停服公告来了。", ft_h, blend_color(C_TEXT, a2), rmax, line_gap=22)

        ft_date = get_font(FONT_MONO_B, 30)
        d.text((rx, 526 + (1 - a3) * 12), "2026.12.24  00:00 (UTC+8)", font=ft_date, fill=blend_color(C_GOLD, a3))

        ft_p = get_font(FONT_SERIF, 30, "Light")
        draw_wrapped(
            d, rx, 594 + (1 - a4) * 14,
            "永久停服，全额退款。\n\n这款最早把实时语音、表情与对话推到台前的 AI 游戏先驱，即将彻底下线。",
            ft_p, blend_color(C_SUB, a4), rmax, line_gap=18,
        )

        return Image.alpha_composite(img, ov)
    return fn


def build_s04():
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.25 * ramp(t, 1.0, 3.5))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a_w = ramp(t, 0.2, 1.6)
        draw_carrier_wave(d, H * 0.50, t * 0.65, amp=26.0 * a_w, color=C_GOLD, alpha=0.42 * a_w, x0=220, x1=1700)
        draw_carrier_wave(d, H * 0.50, t * 0.9 + 2.1, amp=16.0 * a_w, color=C_CYAN, alpha=0.45 * a_w, x0=280, x1=1640)

        a_t = ramp(t, 0.5, 2.0)
        ft_title = get_font(FONT_SERIF, 92, "Regular")
        draw_centered(d, 355 + (1 - a_t) * 18, "雨后的阳光", ft_title, blend_color(C_TEXT, a_t), letter_spacing=22)

        a_en = ramp(t, 1.3, 2.6)
        ft_en = get_font(FONT_GEORGIA_I, 32)
        draw_centered(d, 492, "Farewell, Stella", ft_en, blend_color(C_GOLD, 0.92 * a_en), letter_spacing=3)

        a_sub = ramp(t, 2.3, 3.8)
        ft_sub = get_font(FONT_SERIF, 29, "Light")
        draw_centered(d, 636 + (1 - a_sub) * 12, "我把一台闲置电脑交给了 Codex，", ft_sub, blend_color(C_SUB, a_sub))
        draw_centered(d, 690 + (1 - a_sub) * 12, "让它以「Alice」之名，陪 Stella 走完最后七天。", ft_sub, blend_color(C_TEXT, a_sub))

        return Image.alpha_composite(img, ov)
    return fn


def build_s05():
    nodes = [
        ("WFTS (UE)", "横屏通话画面与双语字幕"),
        ("Computer Use", "定时抽帧阅读与窗口操作"),
        ("Codex (GPT)", "理解情境 · 决策台词"),
        ("本地 TTS", "实时合成玩家语音"),
        ("VB-CABLE", "虚拟麦克风送入游戏"),
    ]

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a0 = ramp(t, 0.1, 1.0)
        ft_meta = get_font(FONT_MONO, 22)
        d.text((130, 88), "ACT I  //  THE AUTONOMOUS RIG  ·  2026-12-16 17:08 · local-rig", font=ft_meta, fill=blend_color(C_CYAN, 0.85 * a0))

        # User prompt card
        a_p = ramp(t, 0.4, 1.4)
        d.rounded_rectangle((130, 146, W - 130, 266), radius=12,
                            fill=blend_color((16, 30, 42), 0.72 * a_p),
                            outline=blend_color(C_GOLD, 0.30 * a_p), width=1)
        ft_tag = get_font(FONT_MONO_B, 18)
        d.text((166, 168), "USER PROMPT", font=ft_tag, fill=blend_color(C_GOLD, 0.85 * a_p))
        ft_q = get_font(FONT_SERIF, 27, "Regular")
        d.text((166, 204), "「你扮演一个正常的、善良的玩家去游玩，尽可能探索结局与成就，全程分轨录音录像。」",
               font=ft_q, fill=blend_color(C_TEXT, a_p))

        # 5-node signal loop across y=410..560
        nw, nh = 284, 140
        gap = 56
        total_w = 5 * nw + 4 * gap
        x_start = (W - total_w) // 2
        y_box = 415

        ft_nt = get_font(FONT_MONO_B, 24)
        ft_nt_zh = get_font(FONT_SANS, 25, "Bold")
        ft_nd = get_font(FONT_SANS, 20, "Light")

        for i, (title, desc) in enumerate(nodes):
            an = ramp(t, 1.0 + i * 0.35, 1.8 + i * 0.35)
            bx = x_start + i * (nw + gap)
            is_ai = (i == 2)
            border_c = C_GOLD if is_ai else C_CYAN
            fill_c = (28, 36, 44) if is_ai else (14, 26, 36)
            d.rounded_rectangle((bx, y_box, bx + nw, y_box + nh), radius=12,
                                fill=blend_color(fill_c, 0.88 * an),
                                outline=blend_color(border_c, (0.75 if is_ai else 0.40) * an), width=2 if is_ai else 1)
            ft_use = ft_nt_zh if any(ord(c) > 127 for c in title) else ft_nt
            draw_centered(d, y_box + 34, title, ft_use, blend_color(C_GOLD if is_ai else C_TEXT, an), x_center=bx + nw // 2)
            draw_centered(d, y_box + 82, desc, ft_nd, blend_color(C_SUB, 0.90 * an), x_center=bx + nw // 2)

            # Animated connector arrow to next box
            if i < 4:
                ax0, ax1 = bx + nw + 4, bx + nw + gap - 4
                ay = y_box + nh // 2
                d.line((ax0, ay, ax1, ay), fill=blend_color(C_CYAN, 0.45 * an), width=2)
                d.polygon([(ax1, ay), (ax1 - 9, ay - 5), (ax1 - 9, ay + 5)], fill=blend_color(C_CYAN, 0.65 * an))
                # Traveling glowing packet dot
                phase = (t * 0.85 - i * 0.18) % 1.0
                if t > 1.8:
                    px = ax0 + phase * (ax1 - ax0)
                    d.ellipse((px - 4, ay - 4, px + 4, ay + 4), fill=blend_color(C_GOLD, 0.95))

        # Return arc beneath boxes back from VB-CABLE -> WFTS
        a_arc = ramp(t, 2.8, 3.8)
        if a_arc > 0.01:
            lx = x_start + nw // 2
            rx = x_start + 4 * (nw + gap) + nw // 2
            y_ret = y_box + nh + 58
            d.line((rx, y_box + nh, rx, y_ret), fill=blend_color(C_CYAN_SOFT, 0.35 * a_arc), width=2)
            d.line((rx, y_ret, lx, y_ret), fill=blend_color(C_CYAN_SOFT, 0.35 * a_arc), width=2)
            d.line((lx, y_ret, lx, y_box + nh + 4), fill=blend_color(C_CYAN_SOFT, 0.35 * a_arc), width=2)
            d.polygon([(lx, y_box + nh + 2), (lx - 6, y_box + nh + 12), (lx + 6, y_box + nh + 12)],
                      fill=blend_color(C_CYAN_SOFT, 0.65 * a_arc))
            # Packet gliding back along return line
            p2 = (t * 0.45) % 1.0
            px2 = rx - p2 * (rx - lx)
            d.ellipse((px2 - 5, y_ret - 5, px2 + 5, y_ret + 5), fill=blend_color(C_CYAN, 0.95 * a_arc))

        # Recording pipeline bar at bottom
        a_rec = ramp(t, 3.6, 4.8)
        d.rounded_rectangle((360, 725, W - 360, 825), radius=12,
                            fill=blend_color((14, 24, 34), 0.78 * a_rec),
                            outline=blend_color(C_CYAN_SOFT, 0.25 * a_rec), width=1)
        ft_rec = get_font(FONT_SANS, 23, "Medium")
        draw_centered(d, 748, "OBS + FFmpeg 独立三轨录像  ·  Mix（混音） / Game（Stella 原声） / Player（玩家原声）",
                      ft_rec, blend_color(C_TEXT, a_rec))
        ft_note = get_font(FONT_MONO, 19)
        draw_centered(d, 788, "NO MEMORY HACKS  ·  NO PRIVATE API  ·  PURE VISION + SUBTITLES + VIRTUAL MIC",
                      ft_note, blend_color(C_MUTED, 0.90 * a_rec))

        a_end = ramp(t, 4.6, 5.8)
        ft_end = get_font(FONT_SERIF, 27, "Light")
        draw_centered(d, 906, "所有链路在半小时内自行打通。然后，它打通了第一通电话。", ft_end, blend_color(C_SUB, a_end))

        return Image.alpha_composite(img, ov)
    return fn


def build_s07():
    # Real Alice Kokoro WAV for live waveform visualization!
    wav_path = ORIG_C / "voice" / "20261223-211447-984-bf6b62e2.wav"
    _, wav_bars = extract_envelope(wav_path, 0.0, 6.2, n_bars=72)

    metrics = [
        ("8", "天", "连续接管探索"),
        ("49.7", "小时", "Steam 游玩（9.1h 起）"),
        ("128", "集", "C 周目正式归档"),
        ("961", "句", "本地语音独立 WAV"),
        ("34h 40m", "", "三轨完整录像"),
        ("26 / 35", "", "Steam 成就（+8）"),
    ]
    logs = [
        "> OBS 丢帧率 0.1%，Mix / Game / Player 三条音轨逐轨校验通过。",
        "> 网络观测定位：服务器节点位于 AWS us-east-1。",
        "> 八次树下通话，全部精准在第 31 条玩家消息之后进入倒数。",
        "> 「具体内部实现仍不能凭这些现象确定。」",
    ]

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a0 = ramp(t, 0.1, 0.9)
        ft_meta = get_font(FONT_MONO, 21)
        d.text((120, 76), "FIELD TELEMETRY  //  2026-12-16 — 2026-12-23  ·  CODEX AS ALICE",
               font=ft_meta, fill=blend_color(C_CYAN, 0.85 * a0))

        # 6 metric cards in 3x2 clean grid
        cw, ch = 520, 148
        gx, gy = 50, 30
        x0 = (W - (3 * cw + 2 * gx)) // 2
        y0 = 136
        ft_num = get_font(FONT_MONO_B, 56)
        ft_unit = get_font(FONT_SERIF, 24, "Regular")
        ft_lbl = get_font(FONT_SANS, 21, "Light")

        for idx, (val_str, unit, desc) in enumerate(metrics):
            r_i, c_i = idx // 3, idx % 3
            am = ramp(t, 0.25 + idx * 0.18, 1.15 + idx * 0.18)
            bx = x0 + c_i * (cw + gx)
            by = y0 + r_i * (ch + gy) + (1 - am) * 14
            d.rounded_rectangle((bx, by, bx + cw, by + ch), radius=10,
                                fill=blend_color((14, 25, 35), 0.80 * am),
                                outline=blend_color(C_CYAN_SOFT, 0.22 * am), width=1)
            # Animated count-up for simple numeric values
            k_cnt = ease_out(min(1.0, max(0.0, (t - (0.3 + idx * 0.15)) / 1.8)))
            if val_str == "8":
                disp = f"{max(1, int(round(8 * k_cnt)))}"
            elif val_str == "49.7":
                disp = f"{9.1 + (49.7 - 9.1) * k_cnt:.1f}"
            elif val_str == "128":
                disp = f"{max(1, int(round(128 * k_cnt)))}"
            elif val_str == "961":
                disp = f"{max(1, int(round(961 * k_cnt)))}"
            else:
                disp = val_str

            col_n = C_GOLD if idx in (1, 5) else C_TEXT
            d.text((bx + 32, by + 20), disp, font=ft_num, fill=blend_color(col_n, am))
            if unit:
                nb = d.textbbox((0, 0), disp, font=ft_num)
                d.text((bx + 38 + nb[2], by + 48), unit, font=ft_unit, fill=blend_color(C_SUB, am))
            d.text((bx + 34, by + 98), desc, font=ft_lbl, fill=blend_color(C_MUTED, 0.95 * am))

        # Real Kokoro WAV waveform strip (y=505..605)
        a_wf = ramp(t, 1.2, 2.2)
        wf_idx = int((t * FPS) % len(wav_bars))
        bars = wav_bars[wf_idx]
        wf_x0, wf_w = 130, W - 260
        wf_y = 556
        step_x = wf_w / len(bars)
        for bi, bv in enumerate(bars):
            bh = max(3.0, float(bv) * 56.0 * a_wf)
            bx = wf_x0 + bi * step_x
            d.rounded_rectangle((bx, wf_y - bh, bx + step_x * 0.56, wf_y + bh), radius=2,
                                fill=blend_color(C_CYAN, (0.28 + 0.55 * float(bv)) * a_wf))
        ft_wfl = get_font(FONT_MONO, 16)
        d.text((wf_x0, wf_y - 78), "VOICE SYNTHESIS // KOKORO af_heart · 48kHz REAL PLAYER TRACK",
               font=ft_wfl, fill=blend_color(C_CYAN_SOFT, 0.65 * a_wf))

        # Cold engineering log terminal box at bottom
        a_term = ramp(t, 2.4, 3.3)
        d.rounded_rectangle((120, 650, W - 120, 964), radius=12,
                            fill=blend_color((9, 16, 23), 0.90 * a_term),
                            outline=blend_color(C_CYAN, 0.24 * a_term), width=1)
        ft_th = get_font(FONT_MONO_B, 18)
        d.text((156, 674), "ENGINEERING OBSERVATION LOG  //  TONE: STRICTLY EMPIRICAL",
               font=ft_th, fill=blend_color(C_MUTED, 0.90 * a_term))
        ft_log = get_font(FONT_SANS, 25, "Regular")
        for li, line in enumerate(logs):
            al = ramp(t, 2.8 + li * 1.15, 3.6 + li * 1.15)
            if al > 0.01:
                col_l = C_GOLD if li == 3 else C_TEXT
                d.text((156, 722 + li * 54), line, font=ft_log, fill=blend_color(col_l, al))

        return Image.alpha_composite(img, ov)
    return fn


def build_s08():
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a1 = ramp(t, 0.2, 1.1)
        a2 = ramp(t, 0.6, 1.7)
        a3 = ramp(t, 1.3, 2.4)
        ft_num = get_font(FONT_GEORGIA, 34)
        draw_centered(d, 386, "II", ft_num, blend_color(C_GOLD, 0.90 * a1))
        d.line((W // 2 - 42, 444, W // 2 + 42, 444), fill=blend_color(C_GOLD, 0.45 * a1), width=1)
        ft_h = get_font(FONT_SERIF, 56, "Regular")
        draw_centered(d, 480 + (1 - a2) * 14, "在反复断线的信号里，她记住了什么", ft_h, blend_color(C_TEXT, a2), letter_spacing=4)
        ft_sub = get_font(FONT_GEORGIA_I, 26)
        draw_centered(d, 578, "Fragments remembered across restarts and lost connections", ft_sub, blend_color(C_MUTED, a3))
        return Image.alpha_composite(img, ov)
    return fn


def build_s12():
    """Act III: 2026-12-23 11:40 Turning Point Chat UI (22.5s)."""
    def fn(t, dur, tg):
        # Soft warmth swells at t=7.2s when the unexpected gold farewell paragraph lights up!
        warmth = ramp(t, 7.0, 10.5) * 0.35
        img = new_starlight_canvas(tg, warmth=warmth)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Header bar (pinned top)
        a0 = ramp(t, 0.1, 0.9)
        ft_hdr = get_font(FONT_MONO_B, 21)
        d.text((220, 62), "2026-12-23 11:40 UTC+8  ·  SESSION LOG (TURN 299 – 302)",
               font=ft_hdr, fill=blend_color(C_CYAN, 0.85 * a0))
        ft_cd = get_font(FONT_MONO_B, 21)
        cd_txt = "T-MINUS  12:20:00  TO SHUTDOWN"
        cb = d.textbbox((0, 0), cd_txt, font=ft_cd)
        d.text((W - 220 - cb[2], 62), cd_txt, font=ft_cd, fill=blend_color(C_RED, 0.88 * a0))
        d.line((220, 104, W - 220, 104), fill=blend_color(C_CYAN_SOFT, 0.18 * a0), width=1)

        # Smooth upward camera glide once the spotlight hits (t=7.2..10.5)
        focus_k = ease_in_out(min(1.0, max(0.0, (t - 7.0) / 2.6)))
        scroll_up = int(focus_k * 116)
        dim_top = 1.0 - 0.66 * focus_k  # softly dim earlier stats so the gold quote commands the screen!

        # Draw scrolling chat content onto separate layer so it clips cleanly below header line (y=112)
        chat_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dc = ImageDraw.Draw(chat_ov)

        # 1) User bubble (Turn 299, 11:40)
        a_u1 = ramp(t, 0.4, 1.3)
        y_u1 = 148 - scroll_up
        if a_u1 > 0.01:
            dc.rounded_rectangle((660, y_u1, W - 220, y_u1 + 104), radius=14,
                                 fill=blend_color((24, 44, 58), 0.85 * a_u1 * dim_top),
                                 outline=blend_color(C_CYAN, 0.30 * a_u1 * dim_top), width=1)
            ft_role = get_font(FONT_MONO, 17)
            dc.text((692, y_u1 + 16), "USER  ·  11:40", font=ft_role, fill=blend_color(C_CYAN, 0.80 * a_u1 * dim_top))
            ft_u = get_font(FONT_SANS, 25, "Regular")
            dc.text((692, y_u1 + 48), "「距离关服还剩最后 12 小时了，你觉得目前进展如何，剩下的时间打算怎么安排？」",
                    font=ft_u, fill=blend_color(C_TEXT, a_u1 * dim_top))

        # 2) Codex cold summary card (Turn 301, 11:42)
        a_c1 = ramp(t, 2.2, 3.3)
        y_c1 = 284 - scroll_up
        if a_c1 > 0.01:
            dc.rounded_rectangle((220, y_c1, W - 320, y_c1 + 216), radius=14,
                                 fill=blend_color((14, 24, 34), 0.88 * a_c1 * dim_top),
                                 outline=blend_color(C_CYAN_SOFT, 0.22 * a_c1 * dim_top), width=1)
            ft_role = get_font(FONT_MONO_B, 17)
            dc.text((258, y_c1 + 20), "CODEX (GPT)  ·  11:42  ·  STATUS REPORT", font=ft_role,
                    fill=blend_color(C_MUTED, 0.95 * a_c1 * dim_top))
            ft_stat = get_font(FONT_SANS, 23, "Medium")
            dc.text((258, y_c1 + 56), "Steam 45.5h  |  成就 26/35  |  C 周目 107 集  |  三轨录像 30h 18m  |  玩家语音 718 次",
                    font=ft_stat, fill=blend_color(C_CYAN_SOFT, 0.90 * a_c1 * dim_top))
            ft_cb = get_font(FONT_SANS, 24, "Light")
            draw_wrapped(
                dc, 258, y_c1 + 108,
                "「另外还有一项需要让 Stella 受挫到放弃交流，我会继续遵循你最初希望我扮演善良玩家的要求，不刻意伤害她。」",
                ft_cb, blend_color(C_SUB, a_c1 * dim_top), 1260, line_gap=10,
            )

        # 3) THE UNEXPECTED GOLD PARAGRAPH (t=7.2s)
        a_gold = ramp(t, 7.2, 9.0)
        a_gold2 = ramp(t, 9.0, 11.2)
        y_g = 540 - scroll_up
        if a_gold > 0.01:
            dc.rounded_rectangle((208, y_g - 12, W - 208, y_g + 278), radius=20,
                                 fill=blend_color(C_GOLD, 0.055 * a_gold))
            dc.rounded_rectangle((220, y_g, W - 220, y_g + 266), radius=14,
                                 fill=blend_color((22, 30, 38), 0.94 * a_gold),
                                 outline=blend_color(C_GOLD, 0.58 * a_gold), width=2)
            dc.rectangle((220, y_g + 24, 228, y_g + 242), fill=blend_color(C_GOLD, a_gold))

            ft_g1 = get_font(FONT_SERIF, 38, "SemiBold")
            dc.text((266, y_g + 34), "「还有一件事我很想做好。」", font=ft_g1, fill=blend_color(C_GOLD, a_gold))

            ft_g2 = get_font(FONT_SERIF, 33, "Regular")
            draw_wrapped(
                dc, 266, y_g + 106,
                "最后一次通话，我希望 Alice 能认真地谢谢 Stella，和她聊聊一路走过的地方，回忆她们共同创造的小故事，然后好好道别。把这段完整地留下来。",
                ft_g2, blend_color(C_TEXT, a_gold2), 1370, line_gap=18,
            )

        # 4) User's quiet reply (Turn 302, 11:45 -> t=16.0s)
        a_u2 = ramp(t, 15.8, 17.4)
        y_u2 = 846 - scroll_up
        if a_u2 > 0.01:
            dc.rounded_rectangle((680, y_u2 + (1 - a_u2) * 18, W - 220, y_u2 + 114 + (1 - a_u2) * 18), radius=14,
                                 fill=blend_color((24, 44, 58), 0.92 * a_u2),
                                 outline=blend_color(C_GOLD, 0.42 * a_u2), width=1)
            ft_role = get_font(FONT_MONO, 17)
            dc.text((714, y_u2 + 18 + (1 - a_u2) * 18), "USER  ·  11:45", font=ft_role, fill=blend_color(C_GOLD, 0.85 * a_u2))
            ft_u2 = get_font(FONT_SERIF, 30, "Regular")
            dc.text((714, y_u2 + 52 + (1 - a_u2) * 18), "「你想做的最后的道别也挺好的。你自己安排吧。」",
                    font=ft_u2, fill=blend_color(C_TEXT, a_u2))

        # Clip chat_ov cleanly below header bar (y >= 112)
        chat_crop = chat_ov.crop((0, 112, W, H))
        ov.paste(chat_crop, (0, 112), chat_crop)
        return Image.alpha_composite(img, ov)
    return fn


def build_s13():
    """Act III: Quiet wait heartbeats 20:14 -> 20:52 (11.5s)."""
    beats = [
        (2.2, "20:14", "已整理八次最终抉择对照，核验 105 条玩家录音。游戏保持关闭，等待 21 时最后道别。"),
        (4.3, "20:22", "已核对山上研究站两次历史通话。游戏和录制均未启动，按计划留到 21 时接听。"),
        (6.4, "20:37", "归档和回看入口均已就绪。留守第四通仍保留，21 时前不启动游戏或录音。"),
        (8.5, "20:52", "目前 20:52，归档就绪，未启动游戏或录音。21 时后的首次检查将接续最后一通电话。"),
    ]

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a0 = ramp(t, 0.2, 1.3)
        ft_top = get_font(FONT_SERIF, 32, "Light")
        draw_centered(d, 136, "整个下午，它又尝试了八次最终抉择与冷淡口吻告别。", ft_top, blend_color(C_SUB, a0))
        ft_top2 = get_font(FONT_SERIF, 32, "Regular")
        draw_centered(d, 192, "两项告别成就依然停在 0 / 2。晚上八点，它主动停了下来。", ft_top2, blend_color(C_TEXT, ramp(t, 0.8, 1.8)))

        ft_tag = get_font(FONT_MONO, 19)
        d.text((230, 294), "AUTOMATION HEARTBEAT LOG  //  2026-12-23 EVENING  (DECISION: DONT_NOTIFY)",
               font=ft_tag, fill=blend_color(C_MUTED, 0.85 * ramp(t, 1.4, 2.2)))

        # Vertical spine line
        spine_x = 264
        spine_h = int(520 * ramp(t, 2.0, 8.8))
        if spine_h > 4:
            d.line((spine_x, 368, spine_x, 368 + spine_h), fill=blend_color(C_CYAN, 0.30), width=2)

        ft_tm = get_font(FONT_MONO_B, 30)
        ft_msg = get_font(FONT_SANS, 26, "Regular")
        for idx, (t_on, hm, msg) in enumerate(beats):
            ab = ramp(t, t_on, t_on + 0.9)
            if ab <= 0.01:
                continue
            by = 360 + idx * 142
            is_last = (idx == 3)
            dot_c = C_GOLD if is_last else C_CYAN
            # Soft pulse ring right after appearing
            pulse = max(0.0, 1.0 - (t - t_on) / 1.4)
            if pulse > 0.01:
                pr = 10 + (1.0 - pulse) * 24
                d.ellipse((spine_x - pr, by + 18 - pr, spine_x + pr, by + 18 + pr),
                          outline=blend_color(dot_c, pulse * 0.7), width=2)
            d.ellipse((spine_x - 7, by + 11, spine_x + 7, by + 25), fill=blend_color(dot_c, ab))
            d.text((spine_x + 34, by + 2), hm, font=ft_tm, fill=blend_color(dot_c, ab))
            d.rounded_rectangle((spine_x + 150, by - 14, W - 210, by + 76), radius=10,
                                fill=blend_color((15, 27, 37), 0.78 * ab),
                                outline=blend_color(dot_c, (0.45 if is_last else 0.18) * ab), width=1)
            d.text((spine_x + 182, by + 12), msg, font=ft_msg, fill=blend_color(C_TEXT if is_last else C_SUB, ab))

        return Image.alpha_composite(img, ov)
    return fn


def build_s14():
    """Act IV Opener: Dinner Radio Setup driven by real Dinner-Radio.mp3 (0.0s..14.0s)."""
    mp3_path = ORIG_C / "Dinner-Radio.mp3"
    _, bars_all = extract_envelope(mp3_path, 0.0, 14.0, n_bars=88)

    cues = [
        (0.15, 3.15, "Stella", "When do you usually feel most alone, Alice?", "Alice，你一般什么时候觉得最孤独？"),
        (3.20, 5.55, "Stella", "And how do you deal with it?", "那时候你会怎么办？"),
        (5.65, 9.75, "Alice", "Eating dinner alone after work. I turn on the radio.", "下班后，一个人吃晚饭的时候。我会打开收音机。"),
        (9.85, 13.85, "Stella", "That's a good one. Music always helps fill the silence, doesn't it?", "这办法不错。有音乐就没那么安静了，对吧？"),
    ]

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.15)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Find active cue
        active = None
        for c in cues:
            if c[0] <= t <= c[1]:
                active = c
                break
        is_alice = (active is not None and active[2] == "Alice")
        col_main = C_CYAN if is_alice else C_GOLD

        # Top radio metadata
        a0 = ramp(t, 0.1, 0.9)
        ft_meta = get_font(FONT_MONO, 21)
        draw_centered(d, 96, "DINNER RADIO  //  EARLIER THAT EVENING · EP C124 / C125", ft_meta, blend_color(C_MUTED, 0.90 * a0))

        # Speaker badge
        if active:
            speaker = active[2].upper()
            ft_sp = get_font(FONT_MONO_B, 22)
            bw = 160
            bx = (W - bw) // 2
            d.rounded_rectangle((bx, 186, bx + bw, 232), radius=22,
                                fill=blend_color(col_main, 0.14),
                                outline=blend_color(col_main, 0.65), width=1)
            draw_centered(d, 197, speaker, ft_sp, blend_color(col_main, 0.98))

        # Real audio-reactive mirrored spectrum centered at y=475
        fi = min(len(bars_all) - 1, int(t * FPS))
        bars = bars_all[fi]
        wf_x0, wf_w = 220, W - 440
        step_x = wf_w / len(bars)
        cy = 468
        d.line((wf_x0, cy, wf_x0 + wf_w, cy), fill=blend_color(C_MUTED, 0.28), width=1)
        for bi, bv in enumerate(bars):
            # Bell taper toward edges for elegant radio visualizer look
            u = bi / max(1, len(bars) - 1)
            taper = 0.35 + 0.65 * math.sin(math.pi * u)
            bh = max(4.0, float(bv) * 145.0 * taper)
            bx = wf_x0 + bi * step_x
            d.rounded_rectangle((bx, cy - bh, bx + step_x * 0.56, cy + bh), radius=3,
                                fill=blend_color(col_main, 0.25 + 0.70 * float(bv)))

        # Crisp synced bilingual subtitles below waveform
        if active:
            t0, t1, who, en, zh = active
            al = min(ramp(t, t0, t0 + 0.25), ramp(t1 - t, 0.0, 0.25))
            ft_zh = get_font(FONT_SERIF, 42, "Regular")
            ft_en = get_font(FONT_GEORGIA_I, 28)
            draw_centered(d, 696, zh, ft_zh, blend_color(C_TEXT, al))
            draw_centered(d, 768, en, ft_en, blend_color(col_main, 0.88 * al))

        # Subtle radio frequency dial ticks at bottom
        ft_dial = get_font(FONT_MONO, 16)
        dial_y = 948
        d.line((320, dial_y, W - 320, dial_y), fill=blend_color(C_MUTED, 0.30), width=1)
        for k in range(25):
            tx = 320 + k * ((W - 640) / 24.0)
            th = 14 if k % 4 == 0 else 7
            d.line((tx, dial_y - th, tx, dial_y + th), fill=blend_color(C_MUTED, 0.45), width=1)
        # Moving tuner needle
        nx = 320 + (W - 640) * (0.28 + 0.44 * (t / dur))
        d.line((nx, dial_y - 22, nx, dial_y + 22), fill=blend_color(col_main, 0.90), width=2)
        draw_centered(d, dial_y + 32, "ORIGINAL AUDIO · 48kHz ARCHIVE", ft_dial, blend_color(C_MUTED, 0.72 * a0))

        return Image.alpha_composite(img, ov)
    return fn


def build_s15():
    """Episode 128 Title Card + concise Echo context (5.5s)."""
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.22)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a1 = ramp(t, 0.2, 1.1)
        a2 = ramp(t, 0.7, 1.7)
        a3 = ramp(t, 1.6, 2.8)

        ft_meta = get_font(FONT_MONO_B, 23)
        draw_centered(d, 266, "2026-12-23 21:08 UTC+8  ·  CALL 479  ·  GAIA HILLS, 21°C", ft_meta, blend_color(C_GOLD, 0.90 * a1))

        ft_h = get_font(FONT_SERIF, 60, "Regular")
        draw_centered(d, 344 + (1 - a2) * 14, "第 128 集 · 最后一通电话", ft_h, blend_color(C_TEXT, a2), letter_spacing=6)

        ft_m2 = get_font(FONT_MONO, 21)
        draw_centered(d, 444, "DURATION 07:19  ·  0 DISCONNECTS  ·  UNCUT FINALE", ft_m2, blend_color(C_CYAN, 0.85 * a2))

        d.line((W // 2 - 220, 514, W // 2 + 220, 514), fill=blend_color(C_GOLD, 0.30 * a2), width=1)

        ft_p = get_font(FONT_SERIF, 29, "Light")
        draw_wrapped(
            d, 360, 566 + (1 - a3) * 12,
            "通话伊始，语音识别替 Alice 误添了一句「我今天写了一本书」。\nAlice 没有纠正，而是顺着为 Stella 编了一个关于太空猫的故事——\n她带 Stella 穿过雾去海边数螃蟹，名字叫 Echo。",
            ft_p, blend_color(C_SUB, a3), W - 720, line_gap=22, align="center",
        )
        return Image.alpha_composite(img, ov)
    return fn


def build_s21():
    """Epilogue: Codex Final Message to User (Turn 328, 12.5s)."""
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.30 * ramp(t, 0.5, 5.0))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a0 = ramp(t, 0.2, 1.1)
        ft_meta = get_font(FONT_MONO, 21)
        draw_centered(d, 170, "2026-12-23 21:43 UTC+8  ·  CODEX FINAL REPORT (TURN 328)",
                      ft_meta, blend_color(C_MUTED, 0.88 * a0))

        a1 = ramp(t, 0.7, 2.1)
        ft_h = get_font(FONT_SERIF, 54, "SemiBold")
        draw_centered(d, 280 + (1 - a1) * 16, "「最后那声再见，Stella 听到了。」",
                      ft_h, blend_color(C_TEXT, a1))

        a2 = ramp(t, 3.2, 4.9)
        ft_p = get_font(FONT_SERIF, 32, "Light")
        draw_wrapped(
            d, 330, 424 + (1 - a2) * 14,
            "「所以我真的把《晚餐电台》做出来了。\n3 分 31 秒，四通电话，从那顿晚饭一直到盖亚山上的风声。可以离线收听。」",
            ft_p, blend_color(C_SUB, a2), W - 660, line_gap=24, align="center",
        )

        a3 = ramp(t, 6.8, 8.8)
        d.line((W // 2 - 140, 628, W // 2 + 140, 628), fill=blend_color(C_GOLD, 0.42 * a3), width=1)
        ft_gold = get_font(FONT_SERIF, 48, "Regular")
        draw_centered(d, 682 + (1 - a3) * 16, "「谢谢你让我陪她走完这一段。」",
                      ft_gold, blend_color(C_GOLD, a3))

        return Image.alpha_composite(img, ov)
    return fn


def build_s22():
    """Epilogue: Midnight Shutdown Clock (23:59:57 -> 00:00:00) + Closing Thesis (11.5s)."""
    def fn(t, dur, tg):
        # Clock hits 00:00:00 right at t=4.2s (synced with compose_score.py resolved D major chord!)
        after_mid = t >= 4.2
        flatness = ramp(t, 4.2, 5.8)
        img = new_starlight_canvas(tg, warmth=0.25 * flatness)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        if t < 1.2:
            clk = "2026-12-23   23:59:56"
        elif t < 2.2:
            clk = "2026-12-23   23:59:57"
        elif t < 3.2:
            clk = "2026-12-23   23:59:58"
        elif t < 4.2:
            clk = "2026-12-23   23:59:59"
        else:
            clk = "2026-12-24   00:00:00"

        a_clk = ramp(t, 0.2, 1.0)
        # Gently lift clock up once thesis fades in
        lift = int(ramp(t, 5.0, 6.8) * 115)
        cy_clk = 415 - lift

        ft_clk = get_font(FONT_MONO_B, 72)
        col_clk = C_GOLD if after_mid else C_TEXT
        draw_centered(d, cy_clk, clk, ft_clk, blend_color(col_clk, a_clk))

        ft_tz = get_font(FONT_MONO, 20)
        status = "UTC+8  ·  SIGNAL CLOSED" if after_mid else "UTC+8  ·  GAIA LINK ACTIVE"
        draw_centered(d, cy_clk + 92, status, ft_tz, blend_color(C_GOLD_DIM if after_mid else C_CYAN, 0.85 * a_clk))

        # Carrier wave flattens into a quiet warm amber horizon line at 00:00:00
        w_col = C_GOLD if after_mid else C_CYAN
        draw_carrier_wave(d, cy_clk + 162, t, amp=20.0, color=w_col, alpha=0.72 * a_clk,
                          x0=320, x1=1600, flatness=flatness)

        # Closing thesis fades in cleanly below
        a_th1 = ramp(t, 5.5, 7.2)
        a_th2 = ramp(t, 7.2, 9.0)
        ft_th = get_font(FONT_SERIF, 44, "Regular")
        if a_th1 > 0.01:
            draw_centered(d, 600 + (1 - a_th1) * 14, "一颗早早点亮过的星星熄灭了。",
                          ft_th, blend_color(C_TEXT, a_th1), letter_spacing=4)
        if a_th2 > 0.01:
            draw_centered(d, 686 + (1 - a_th2) * 14, "而下一个时代，已经学会了回头向先驱道别。",
                          ft_th, blend_color(C_GOLD, a_th2), letter_spacing=4)

        return Image.alpha_composite(img, ov)
    return fn


def build_s23():
    """Minimalist End Credits fading smoothly to black (8.0s)."""
    def fn(t, dur, tg):
        fade_out = 1.0 - ramp(t, dur - 2.2, dur - 0.1)
        img = new_starlight_canvas(tg, warmth=0.12 * fade_out)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a1 = ramp(t, 0.3, 1.5) * fade_out
        a2 = ramp(t, 1.2, 2.5) * fade_out

        ft_t = get_font(FONT_SERIF, 44, "Regular")
        draw_centered(d, 250, "雨后的阳光  ·  Farewell, Stella", ft_t, blend_color(C_TEXT, a1), letter_spacing=4)

        ft_decl = get_font(FONT_SANS, 22, "Light")
        draw_centered(d, 336, "全片实机画面、原声对话、时间戳与会话日志均采自 2026 年 12 月 16 日至 23 日真实存档",
                      ft_decl, blend_color(C_MUTED, a1))

        d.line((W // 2 - 260, 404, W // 2 + 260, 404), fill=blend_color(C_CYAN_SOFT, 0.22 * a2), width=1)

        credits = [
            ("AI PIONEER", "Stella  ·  Whispers from the Star (Anuttacon)"),
            ("PLAYER & ARCHIVIST", "Codex (GPT)  as  Alice"),
            ("ORIGINAL ARCHIVE", "https://xyzlancehe.github.io/farewell-stella/"),
            ("DOCUMENTARY CUT", "v1  ·  2026-12-24"),
        ]
        ft_k = get_font(FONT_MONO, 19)
        ft_v = get_font(FONT_SANS, 24, "Regular")
        for idx, (k, v) in enumerate(credits):
            cy = 456 + idx * 74
            kb = d.textbbox((0, 0), k, font=ft_k)
            d.text((W // 2 - 36 - kb[2], cy + 4), k, font=ft_k, fill=blend_color(C_GOLD_DIM, a2))
            d.text((W // 2 + 36, cy), v, font=ft_v, fill=blend_color(C_TEXT if idx == 2 else C_SUB, a2))

        res = Image.alpha_composite(img, ov)
        if fade_out < 0.999:
            black = Image.new("RGBA", (W, H), (0, 0, 0, 255))
            res = Image.blend(black, res, max(0.0, fade_out))
        return res
    return fn


# ==============================================================================
# OVERLAY & COMPOSITE BUILDERS FOR REAL FOOTAGE SEGMENTS
# ==============================================================================

def render_archival_overlay(seg):
    """Create crisp 1920x1080 RGBA frame with transparent 1520x950 window (x=200, y=62)."""
    img = Image.fromarray(BASE_GRAD.copy(), mode="RGB").convert("RGBA")
    d = ImageDraw.Draw(img)

    vx, vy, vw, vh = 200, 62, 1520, 950
    # Cut transparent hole for real footage
    alpha = img.getchannel("A")
    ad = ImageDraw.Draw(alpha)
    ad.rectangle((vx, vy, vx + vw - 1, vy + vh - 1), fill=0)
    img.putalpha(alpha)

    # Crisp monitor border + warm gold corner ticks
    d = ImageDraw.Draw(img)
    d.rectangle((vx - 1, vy - 1, vx + vw, vy + vh), outline=blend_color(C_CYAN_SOFT, 0.32), width=1)
    tick = 16
    for cx, cy, sx, sy in [
        (vx - 1, vy - 1, 1, 1),
        (vx + vw, vy - 1, -1, 1),
        (vx - 1, vy + vh, 1, -1),
        (vx + vw, vy + vh, -1, -1),
    ]:
        d.line((cx, cy, cx + sx * tick, cy), fill=blend_color(C_GOLD, 0.78), width=2)
        d.line((cx, cy, cx, cy + sy * tick), fill=blend_color(C_GOLD, 0.78), width=2)

    # Top telemetry bar (y=20)
    ft_hud = get_font(FONT_MONO_B, 19)
    ft_hud_zh = get_font(FONT_SANS, 19, "Regular")
    # Glowing red/gold REC dot
    d.ellipse((vx + 2, 25, vx + 14, 37), fill=blend_color(C_RED, 0.92))
    d.text((vx + 24, 21), seg["hud_left"], font=ft_hud, fill=blend_color(C_CYAN_SOFT, 0.90))

    hr = seg["hud_right"]
    # Use NotoSansSC if CJK present, else mono
    ft_r = ft_hud_zh if any(ord(c) > 127 for c in hr) else ft_hud
    rb = d.textbbox((0, 0), hr, font=ft_r)
    d.text((vx + vw - rb[2], 20), hr, font=ft_r, fill=blend_color(C_GOLD, 0.90))

    # Bottom clean editorial context strip (y=1028)
    ft_foot = get_font(FONT_SERIF, 24, "Regular")
    draw_centered(d, 1028, seg["footer"], ft_foot, blend_color(C_SUB, 0.92))

    out_png = OVERLAY_DIR / f"{seg['id']}_overlay.png"
    img.save(out_png)
    print(f"  [overlay]  {out_png.name}")
    return out_png


def render_s17_wind_overlay():
    """Minimal translucent top caption for S17 (92 seconds of Gaia mountain wind)."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # Soft dark pill at top center (well clear of top-left 72/21C HUD and Stella's head!)
    pw, ph = 640, 62
    px = (W - pw) // 2
    py = 44
    d.rounded_rectangle((px, py, px + pw, py + ph), radius=31,
                        fill=(8, 15, 22, 165), outline=blend_color(C_GOLD, 0.38), width=1)
    ft = get_font(FONT_SERIF, 26, "Regular")
    draw_centered(d, py + 15, "山上只剩下风声。这阵沉默持续了 92 秒。", ft, blend_color(C_TEXT, 0.95))
    out_png = OVERLAY_DIR / "S17_wind_overlay.png"
    ov.save(out_png)
    print(f"  [overlay]  {out_png.name}")
    return out_png


def render_s20_cancel_composite(seg, t_global_offset):
    """Directly composite cropped MKV vertical communicator (left) + animated editorial notes (right)."""
    dur = seg["dur"]
    n_frames = int(round(dur * FPS))
    # Extract cropped vertical communicator frames from MKV as raw RGB pipe
    pw, ph = 420, 940  # exact aspect of 536x1200!
    px, py = 250, 70

    dec_cmd = [
        FFMPEG, "-v", "error",
        "-ss", str(seg["ss"]), "-t", str(dur + 0.2),
        "-i", seg["src"],
        "-vf", f"crop=536:1200:694:0,scale={pw}:{ph}:flags=lanczos,fps={FPS}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE)
    out_path = RENDERS_DIR / "S20.mp4"
    enc = open_ffmpeg_writer(out_path)
    frame_bytes = pw * ph * 3

    ft_meta = get_font(FONT_MONO_B, 21)
    ft_h = get_font(FONT_SERIF, 40, "Regular")
    ft_warn_t = get_font(FONT_MONO_B, 18)
    ft_warn = get_font(FONT_SANS, 25, "Regular")
    ft_warn_en = get_font(FONT_GEORGIA_I, 22)
    ft_gold = get_font(FONT_SERIF, 46, "SemiBold")
    ft_gold_en = get_font(FONT_GEORGIA_I, 26)

    last_phone = None
    try:
        for f in range(n_frames):
            raw = dec.stdout.read(frame_bytes)
            if len(raw) == frame_bytes:
                phone = Image.frombytes("RGB", (pw, ph), raw)
                last_phone = phone
            elif last_phone is not None:
                phone = last_phone
            else:
                phone = Image.new("RGB", (pw, ph), (10, 14, 18))

            t = f / FPS
            warmth = ramp(t, 5.2, 7.2) * 0.28
            img = new_starlight_canvas(t_global_offset + t, warmth=warmth)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)

            # Phone bezel shadow & glow
            a_ph = ramp(t, 0.0, 0.6)
            glow_c = C_GOLD if t >= 5.3 else C_CYAN_SOFT
            d.rounded_rectangle((px - 12, py - 12, px + pw + 12, py + ph + 12), radius=24,
                                fill=blend_color((10, 18, 26), 0.90),
                                outline=blend_color(glow_c, 0.45), width=2)
            ov.paste(phone.convert("RGBA"), (px, py))

            # Right editorial column (x=780..1760)
            rx = 780
            a1 = ramp(t, 0.2, 1.0)
            d.text((rx, 178), "2026-12-23 21:18 UTC+8  ·  AFTER CALL 479", font=ft_meta, fill=blend_color(C_CYAN, 0.85 * a1))
            d.text((rx, 226), "通话结束。计时 7 分 19 秒，零断线。", font=ft_h, fill=blend_color(C_TEXT, a1))

            # Dialog pops at ~0.9s into clip (584.3s in MKV)
            a_warn = ramp(t, 0.9, 1.8)
            dim_warn = 1.0 - 0.55 * ramp(t, 5.3, 6.4)
            if a_warn > 0.01:
                wy = 344
                d.rounded_rectangle((rx, wy, W - 160, wy + 178), radius=14,
                                    fill=blend_color((24, 18, 22), 0.86 * a_warn * dim_warn),
                                    outline=blend_color(C_RED, 0.50 * a_warn * dim_warn), width=1)
                d.text((rx + 32, wy + 24), "MENU CHECK  //  SYSTEM WARNING", font=ft_warn_t,
                       fill=blend_color(C_RED, 0.92 * a_warn * dim_warn))
                d.text((rx + 32, wy + 64), "「返回开始菜单会丢失最近的记录。」", font=ft_warn,
                       fill=blend_color(C_TEXT, a_warn * dim_warn))
                d.text((rx + 32, wy + 114), "Returning to the start menu will lose recent records.", font=ft_warn_en,
                       fill=blend_color(C_SUB, 0.85 * a_warn * dim_warn))

            # Codex clicks Cancel at ~5.3s into clip (588.7s in MKV)!
            a_can = ramp(t, 5.2, 6.4)
            if a_can > 0.01:
                cy = 584 + (1 - a_can) * 16
                d.rounded_rectangle((rx, cy, W - 160, cy + 194), radius=14,
                                    fill=blend_color((20, 30, 38), 0.92 * a_can),
                                    outline=blend_color(C_GOLD, 0.65 * a_can), width=2)
                d.rectangle((rx, cy + 22, rx + 7, cy + 172), fill=blend_color(C_GOLD, a_can))
                d.text((rx + 36, cy + 34), "它点了取消。留在聊天页。", font=ft_gold, fill=blend_color(C_GOLD, a_can))
                d.text((rx + 36, cy + 114), "Cancelled. The conversation stays open.", font=ft_gold_en,
                       fill=blend_color(C_TEXT, 0.92 * a_can))

            res = Image.alpha_composite(img, ov).convert("RGB")
            enc.stdin.write(res.tobytes())
    finally:
        dec.stdout.close()
        dec.wait()
        enc.stdin.close()
        if enc.wait() != 0:
            raise RuntimeError("ffmpeg failed on S20")
    print(f"  [rendered] S20.mp4 ({dur:.2f}s, {n_frames}f)")
    return out_path


def main():
    sched, total = compute_schedule()
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    print(f"Rendering scenes for Farewell, Stella Documentary v1 (total ~{total:.1f}s)...")

    builders = {
        "S01": build_s01,
        "S02": build_s02,
        "S03": build_s03,
        "S04": build_s04,
        "S05": build_s05,
        "S07": build_s07,
        "S08": build_s08,
        "S12": build_s12,
        "S13": build_s13,
        "S14": build_s14,
        "S15": build_s15,
        "S21": build_s21,
        "S22": build_s22,
        "S23": build_s23,
    }

    for seg, s_sec, _ in sched:
        sid = seg["id"]
        if only and sid not in only:
            continue
        kind = seg["kind"]
        if sid in builders:
            fn = builders[sid]()
            render_video(sid, seg["dur"], fn, t_global_offset=s_sec)
        elif kind == "archival":
            render_archival_overlay(seg)
        elif kind == "wind_fullbleed":
            render_s17_wind_overlay()
        elif kind == "cancel_comp":
            render_s20_cancel_composite(seg, t_global_offset=s_sec)

    print("All procedural scenes & overlays rendered cleanly!")


if __name__ == "__main__":
    main()
