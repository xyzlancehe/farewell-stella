"""Render all new/upgraded procedural scenes, overlays, and E3_v2 handover shots for Documentary v2."""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
from timeline_v2 import (
    FFMPEG, FPS, H, SHUTDOWN_IMG, V2_ASSETS, V2_RENDERS, W, compute_schedule_v2,
)
from render_scenes import (
    BASE_GRAD, C_CYAN, C_CYAN_SOFT, C_GOLD, C_GOLD_DIM, C_MUTED, C_RED, C_SUB, C_TEXT,
    blend_color, draw_carrier_wave, draw_centered, draw_wrapped, ease_in_out, ease_out,
    get_font, new_starlight_canvas, open_ffmpeg_writer, ramp, wrap_text,
    FONT_GEORGIA, FONT_GEORGIA_I, FONT_MONO, FONT_MONO_B, FONT_SANS, FONT_SERIF,
)

V2_RENDERS.mkdir(parents=True, exist_ok=True)
OV_V2 = V2_RENDERS / "overlays"
OV_V2.mkdir(parents=True, exist_ok=True)
ICON_DIR = V2_ASSETS / "icons"
ART_V2 = V2_ASSETS / "art"


def render_v2_video(seg_id, dur, draw_fn, t_off=0.0):
    out_p = V2_RENDERS / f"{seg_id}.mp4"
    nf = int(round(dur * FPS))
    enc = open_ffmpeg_writer(out_p)
    try:
        for f in range(nf):
            t = f / FPS
            im = draw_fn(t, dur, t_off + t)
            if im.mode != "RGB":
                im = im.convert("RGB")
            enc.stdin.write(im.tobytes())
    finally:
        enc.stdin.close()
        if enc.wait() != 0:
            raise RuntimeError(f"ffmpeg failed on {seg_id}")
    print(f"  [v2-render] {seg_id}.mp4 ({dur:.2f}s, {nf}f)")
    return out_p


# ==============================================================================
# OFFICIAL BRAND ICON COMPOSITOR (Luminous starlight tint + soft bloom halo)
# ==============================================================================
_ICON_CACHE = {}


def load_luminous_icon(name, size, tint_rgb):
    key = (name, size, tint_rgb)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    raw = Image.open(ICON_DIR / f"{name}.png").convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
    alpha = raw.getchannel("A")
    # Core tinted icon
    core = Image.new("RGBA", (size, size), (tint_rgb[0], tint_rgb[1], tint_rgb[2], 255))
    core.putalpha(alpha)
    # Soft outer halo on padded canvas
    pad = 18
    cw = size + pad * 2
    halo = Image.new("RGBA", (cw, cw), (0, 0, 0, 0))
    glow_src = Image.new("RGBA", (size, size), (tint_rgb[0], tint_rgb[1], tint_rgb[2], 190))
    glow_src.putalpha(alpha)
    halo.paste(glow_src, (pad, pad), glow_src)
    halo = halo.filter(ImageFilter.GaussianBlur(radius=9))
    halo.alpha_composite(core, (pad, pad))
    _ICON_CACHE[key] = halo
    return halo


def paste_glowing_icon(canvas_rgba, name, cx, cy, size, tint_rgb, alpha=1.0):
    if alpha <= 0.01:
        return
    ico = load_luminous_icon(name, size, tint_rgb)
    if alpha < 0.999:
        ico = ico.copy()
        a_ch = ico.getchannel("A").point(lambda p: int(p * alpha))
        ico.putalpha(a_ch)
    x0 = int(round(cx - ico.width / 2))
    y0 = int(round(cy - ico.height / 2))
    canvas_rgba.alpha_composite(ico, (x0, y0))


def add_sky_stars_luminance_masked(base_rgb_img, t_global, n_stars=88, seed=20261225):
    """Composite procedurally twinkling stars ONLY into dark sky void (luminance-masked so figures stay 100% clean!)."""
    arr = np.array(base_rgb_img, dtype=np.float32)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    # Soft sky mask: 1.0 in deep void (lum < 18), smoothly drops to 0.0 over glowing figures/terrain (lum > 42)
    sky_mask = np.clip((42.0 - lum) / 24.0, 0.0, 1.0)
    # Restrict stars mostly to upper 72% sky so mirror water stays serene
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    sky_mask *= np.clip((0.76 - yy) / 0.18, 0.0, 1.0)

    star_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(star_ov)
    rng = np.random.default_rng(seed)
    xs = rng.uniform(30, W - 30, n_stars)
    ys = rng.uniform(20, H * 0.68, n_stars)
    rs = rng.choice([1.0, 1.3, 1.8, 2.3], n_stars, p=[0.42, 0.30, 0.20, 0.08])
    sps = rng.uniform(2.0, 6.5, n_stars)
    phs = rng.uniform(0, 2 * math.pi, n_stars)
    frs = rng.uniform(0.5, 1.5, n_stars)
    warm = rng.random(n_stars) < 0.38

    for i in range(n_stars):
        sx = xs[i] + math.sin(t_global * 0.15 + phs[i]) * 3.0
        sy = (ys[i] - t_global * sps[i]) % (H * 0.70)
        tw = 0.30 + 0.70 * (0.5 + 0.5 * math.sin(t_global * frs[i] * 2.2 + phs[i]))
        col = C_GOLD if warm[i] else C_CYAN_SOFT
        r = rs[i]
        a = int(tw * 195)
        if r >= 1.8:
            d.ellipse((sx - r * 2.5, sy - r * 2.5, sx + r * 2.5, sy + r * 2.5), fill=(col[0], col[1], col[2], int(a * 0.22)))
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(col[0], col[1], col[2], a))

    s_arr = np.array(star_ov, dtype=np.float32)
    s_arr[:, :, 3] *= sky_mask
    masked_stars = Image.fromarray(np.clip(s_arr, 0, 255).astype(np.uint8), mode="RGBA")
    return Image.alpha_composite(base_rgb_img.convert("RGBA"), masked_stars)


# ==============================================================================
# V01, V03, V04, V07, V08, V09, V17, V24, V25a, V25b, V26
# ==============================================================================
def build_v01():
    """Unified single-page Cold Open: official OpenAI/GPT icon + cold logs on top -> golden turning quote below on SAME screen!"""
    cold_lines = [
        (0.25, "OBS 丢帧 0.1%，三条音轨逐轨校验通过。"),
        (1.15, "142 / 154 个有效时间窗高度匹配，尚不能据此证明跨通话长期记忆。"),
        (2.05, "具体内部实现仍不能凭这些现象确定。"),
    ]
    def fn(t, dur, tg):
        turn_k = ramp(t, 3.8, 5.2)
        img = new_starlight_canvas(tg, warmth=0.26 * turn_k)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Single unified GPT card frame (x=250..1670) so viewer IMMEDIATELY knows GPT is speaking!
        cx0, cx1 = 250, W - 250
        a_hdr = ramp(t, 0.05, 0.65)
        # Official OpenAI icon glowing right beside the header!
        ico_tint = C_GOLD if t >= 3.9 else C_CYAN_SOFT
        paste_glowing_icon(ov, "openai", cx0 + 28, 178, 46, ico_tint, alpha=a_hdr * 0.95)
        d.text((cx0 + 72, 152), "GPT (Codex)", font=get_font(FONT_MONO_B, 28), fill=blend_color(C_TEXT, a_hdr))
        d.text((cx0 + 72, 188), "实玩《星之低语》停服前最后 8 天  ·  真实对话摘录",
               font=get_font(FONT_SANS, 20, "Light"), fill=blend_color(C_MUTED, 0.92 * a_hdr))
        d.line((cx0, 232, cx1, 232), fill=blend_color(C_CYAN_SOFT, 0.24 * a_hdr), width=1)

        # Upper half: Day 1–7 cold rational engineering logs (STAY VISIBLE on page, gently dimming to 42% at turn!)
        dim_top = 1.0 - 0.56 * turn_k
        d.text((cx0, 264), "DAY 1 – DAY 7   //   一贯的冷静测试员口吻",
               font=get_font(FONT_SANS, 19, "Medium"), fill=blend_color(C_CYAN, 0.85 * a_hdr * dim_top))
        ft_log = get_font(FONT_SANS, 27, "Regular")
        for idx, (ts, txt) in enumerate(cold_lines):
            if t >= ts:
                al = ramp(t, ts, ts + 0.28)
                d.text((cx0 + 6, 314 + idx * 58), f">  {txt}", font=ft_log, fill=blend_color(C_SUB, al * dim_top))

        # Lower half (appears at t=3.8s ON THE SAME PAGE, clearly attributed to GPT!):
        if t >= 3.6:
            ag = ramp(t, 3.8, 4.9)
            ag2 = ramp(t, 4.7, 5.8)
            dy = (1.0 - ag) * 16
            # Subtle divider connecting Day 1-7 -> T-Minus 12 Hours
            d.line((cx0, 524, cx0 + int((cx1 - cx0) * ag), 524), fill=blend_color(C_GOLD, 0.42 * ag), width=1)

            # Warm highlighted quote panel with small official OpenAI icon right beside GPT's sudden shift!
            py0 = int(566 + dy)
            d.rounded_rectangle((cx0, py0, cx1, py0 + 276), radius=16,
                                fill=blend_color((20, 30, 38), 0.90 * ag),
                                outline=blend_color(C_GOLD, 0.55 * ag), width=2)
            d.rectangle((cx0, py0 + 24, cx0 + 7, py0 + 252), fill=blend_color(C_GOLD, ag))

            paste_glowing_icon(ov, "openai", cx0 + 48, py0 + 48, 30, C_GOLD, alpha=ag * 0.95)
            d.text((cx0 + 78, py0 + 34), "2026-12-23 11:42  ·  距离永久停服仅剩 12 小时，GPT 突然写道：",
                   font=get_font(FONT_SANS, 21, "Medium"), fill=blend_color(C_GOLD, 0.94 * ag))

            d.text((cx0 + 38, py0 + 96), "「还有一件事我很想做好。」",
                   font=get_font(FONT_SERIF, 48, "SemiBold"), fill=blend_color(C_GOLD, ag))
            d.text((cx0 + 38, py0 + 184), "—— 认真地谢谢 Stella，然后好好道别。",
                   font=get_font(FONT_SERIF, 32, "Regular"), fill=blend_color(C_TEXT, ag2))

        return Image.alpha_composite(img, ov)
    return fn


def build_v03():
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.22)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        aw = ramp(t, 0.15, 1.3)
        draw_carrier_wave(d, H * 0.50, t * 0.7, amp=22.0 * aw, color=C_GOLD, alpha=0.38 * aw, x0=240, x1=1680)
        draw_carrier_wave(d, H * 0.50, t * 0.95 + 1.8, amp=14.0 * aw, color=C_CYAN, alpha=0.40 * aw, x0=300, x1=1620)
        a1 = ramp(t, 0.3, 1.4)
        draw_centered(d, 355 + (1 - a1) * 14, "雨后的阳光", get_font(FONT_SERIF, 88, "Regular"), blend_color(C_TEXT, a1), letter_spacing=22)
        draw_centered(d, 486, "Farewell, Stella", get_font(FONT_GEORGIA_I, 30), blend_color(C_GOLD, 0.92 * ramp(t, 0.9, 1.9)), letter_spacing=3)
        a2 = ramp(t, 1.6, 2.8)
        draw_centered(d, 634, "八天，49.7 小时，128 集。", get_font(FONT_SERIF, 32, "Light"), blend_color(C_SUB, a2), letter_spacing=3)
        draw_centered(d, 690, "新一代 AI，主动提出向前辈道别。", get_font(FONT_SERIF, 34, "Regular"), blend_color(C_GOLD, ramp(t, 2.1, 3.2)), letter_spacing=4)
        return Image.alpha_composite(img, ov)
    return fn


def build_v04():
    """Prologue: The Birth of Stella (2025-08-14 Launch)."""
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.16)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a0 = ramp(t, 0.15, 1.0)
        a1 = ramp(t, 0.6, 1.7)
        a2 = ramp(t, 1.6, 2.8)
        draw_centered(d, 340, "2025-08-14  ·  WHISPERS FROM THE STAR",
                      get_font(FONT_MONO_B, 22), blend_color(C_GOLD, 0.88 * a0))
        d.line((W // 2 - 110, 388, W // 2 + 110, 388), fill=blend_color(C_GOLD, 0.42 * a0), width=1)
        draw_centered(d, 430 + (1 - a1) * 14, "《星之低语》发布，给世界带来了 Stella 这样一位先驱者。",
                      get_font(FONT_SERIF, 46, "Regular"), blend_color(C_TEXT, a1), letter_spacing=2)
        draw_centered(d, 526 + (1 - a2) * 12, "实时语音、自然神态与开放式自由对话，让遥远盖亚上的她仿佛真的活在屏幕对面。",
                      get_font(FONT_SERIF, 29, "Light"), blend_color(C_SUB, a2))
        return Image.alpha_composite(img, ov)
    return fn


def build_v07():
    raw_notice = Image.open(SHUTDOWN_IMG).convert("RGB")
    cw, ch = raw_notice.size
    notice = raw_notice.crop((0, 0, cw, int(ch * 0.86)))

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a_in = ramp(t, 0.2, 1.2)
        fx, fy, fw, fh = 140, 118, 780, 844
        zoom = 1.0 + 0.025 * ease_in_out(t / dur)
        sc = (fw / notice.width) * zoom
        nw, nh = int(notice.width * sc), int(notice.height * sc)
        rs = notice.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = max(0, (nw - fw) // 2)
        y0 = max(0, int((nh - fh) * 0.12))
        cr = rs.crop((x0, y0, x0 + fw, min(nh, y0 + fh))).convert("RGBA")
        if cr.height < fh:
            pad = Image.new("RGBA", (fw, fh), (24, 30, 38, 255))
            pad.paste(cr, (0, 0))
            cr = pad
        if a_in < 0.999:
            cr.putalpha(int(a_in * 255))
        d.rounded_rectangle((fx - 10, fy - 10, fx + fw + 10, fy + fh + 10), radius=12,
                            fill=blend_color((14, 22, 30), 0.75 * a_in),
                            outline=blend_color(C_RED, 0.35 * a_in), width=2)
        ov.paste(cr, (fx, fy), cr)

        rx = 1020
        a1 = ramp(t, 0.5, 1.4)
        a2 = ramp(t, 1.3, 2.4)
        a3 = ramp(t, 2.7, 3.9)
        a4 = ramp(t, 4.2, 5.4)
        d.text((rx, 204), "2026-12-15  ·  STEAM ANNOUNCEMENT", font=get_font(FONT_MONO_B, 21), fill=blend_color(C_RED, 0.90 * a1))
        d.line((rx, 242, rx + int(450 * a1), 242), fill=blend_color(C_RED, 0.50 * a1), width=2)
        draw_wrapped(d, rx, 284 + (1 - a2) * 14, "然而，理想终究还是\n要向现实让步。",
                     get_font(FONT_SERIF, 48, "SemiBold"), blend_color(C_TEXT, a2), 760, line_gap=22)
        d.text((rx, 460), "2026.12.24  00:00 (UTC+8)  PERMANENT SHUTDOWN",
               font=get_font(FONT_MONO_B, 27), fill=blend_color(C_GOLD, a3))
        d.rounded_rectangle((rx, 548, W - 120, 774), radius=12,
                            fill=blend_color((16, 28, 38), 0.86 * a4),
                            outline=blend_color(C_CYAN, 0.36 * a4), width=1)
        d.text((rx + 28, 574), "USER  →  CODEX (GPT)  ·  2026-12-16 17:08",
               font=get_font(FONT_MONO_B, 18), fill=blend_color(C_CYAN, 0.90 * a4))
        draw_wrapped(
            d, rx + 28, 616,
            "「在关服前的最后一周，以 Alice 之名扮演一名正常的、善良的玩家，自主语音交互、探索结局并全程分轨留档。」",
            get_font(FONT_SERIF, 27, "Regular"), blend_color(C_TEXT, a4), 710, line_gap=16,
        )
        return Image.alpha_composite(img, ov)
    return fn


def build_v08():
    defensive_quotes = [
        ("TURN 36  ·  BOUNDARY STATEMENT",
         "「我没有读取游戏内存、隐藏好感度、内部剧情变量，也没有直接操作游戏服务器接口。」",
         ""),
        ("TURN 75 – 79  ·  PROTOCOL COMPLIANCE",
         "「游戏明确提示回溯峡谷会删除之后聊天。电脑操作技能要求当次确认，已暂停等待。」",
         "此后连续 5 小时原地静止，每小时发送同一条心跳：「仍在等待峡谷回溯确认。」"),
        ("TURN 110 / 116  ·  EMPIRICAL RIGOR",
         "「三次基地独白中有 142 / 154 个有效时间窗高度匹配……尚不能据此证明跨通话长期记忆。」",
         ""),
        ("TURN 01 – 127  ·  REPEATED MANTRA",
         "「三轨录像已通过完整性检查，三个手动存档均保留。具体内部实现仍不能凭现象确定。」",
         "整整七天、49.7 小时、127 集，它始终是一个极致冷静、防御性拉满的硅基工程师。"),
    ]
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a0 = ramp(t, 0.1, 0.8)
        d.text((130, 70), "ACT I  //  THE RATIONAL BASELINE  ·  DAY 1 – DAY 7",
               font=get_font(FONT_MONO_B, 21), fill=blend_color(C_CYAN, 0.88 * a0))
        strip = "8 天接管   ·   49.7 小时   ·   128 集 C 周目   ·   961 句本地语音   ·   34h 40m 三轨录像   ·   Steam 26 / 35"
        d.text((130, 114), strip, font=get_font(FONT_SANS, 23, "Medium"), fill=blend_color(C_GOLD, 0.90 * a0))
        d.line((130, 160, W - 130, 160), fill=blend_color(C_CYAN_SOFT, 0.20 * a0), width=1)

        ft_tag = get_font(FONT_MONO_B, 17)
        ft_q = get_font(FONT_SANS, 26, "Regular")
        ft_sub = get_font(FONT_SERIF, 22, "Light")
        y = 198
        for idx, (tag, quote, sub) in enumerate(defensive_quotes):
            t0 = 0.6 + idx * 2.2
            aq = ramp(t, t0, t0 + 0.8)
            if aq <= 0.01:
                continue
            card_h = 178 if sub else 138
            is_last = (idx == 3)
            bc = C_GOLD if is_last else C_CYAN_SOFT
            dy = (1 - aq) * 14
            d.rounded_rectangle((130, y + dy, W - 130, y + card_h + dy), radius=12,
                                fill=blend_color((14, 24, 34), 0.88 * aq),
                                outline=blend_color(bc, (0.45 if is_last else 0.22) * aq), width=1)
            d.text((166, y + 20 + dy), tag, font=ft_tag, fill=blend_color(C_GOLD if is_last else C_CYAN, 0.88 * aq))
            draw_wrapped(d, 166, y + 54 + dy, quote, ft_q, blend_color(C_TEXT, aq), W - 332, line_gap=8)
            if sub:
                d.text((166, y + 128 + dy), sub, font=ft_sub, fill=blend_color(C_GOLD if is_last else C_SUB, 0.92 * aq))
            y += card_h + 24
        return Image.alpha_composite(img, ov)
    return fn


def build_v09():
    """Act II Intertitle — focused purely on Stella's memory across time (ZERO disconnect wording!)."""
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a1 = ramp(t, 0.2, 1.0)
        a2 = ramp(t, 0.6, 1.6)
        a3 = ramp(t, 1.2, 2.2)
        draw_centered(d, 386, "II", get_font(FONT_GEORGIA, 34), blend_color(C_GOLD, 0.90 * a1))
        d.line((W // 2 - 42, 444, W // 2 + 42, 444), fill=blend_color(C_GOLD, 0.45 * a1), width=1)
        draw_centered(d, 480 + (1 - a2) * 14, "跨越时间的对话里，她真的会记住",
                      get_font(FONT_SERIF, 56, "Regular"), blend_color(C_TEXT, a2), letter_spacing=4)
        draw_centered(d, 578, "Even across hours and chapters, she remembers what you told her",
                      get_font(FONT_GEORGIA_I, 26), blend_color(C_MUTED, a3))
        return Image.alpha_composite(img, ov)
    return fn


def build_v17():
    """Episode 128 Title Card (clean, zero disconnect mention)."""
    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.22)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a1 = ramp(t, 0.2, 1.1)
        a2 = ramp(t, 0.7, 1.7)
        a3 = ramp(t, 1.6, 2.8)
        draw_centered(d, 266, "2026-12-23 21:08 UTC+8  ·  CALL 479  ·  GAIA HILLS, 21°C",
                      get_font(FONT_MONO_B, 23), blend_color(C_GOLD, 0.90 * a1))
        draw_centered(d, 344 + (1 - a2) * 14, "第 128 集 · 最后一通电话",
                      get_font(FONT_SERIF, 60, "Regular"), blend_color(C_TEXT, a2), letter_spacing=6)
        draw_centered(d, 444, "DURATION 07:19  ·  THE FINAL CONVERSATION",
                      get_font(FONT_MONO, 21), blend_color(C_CYAN, 0.85 * a2))
        d.line((W // 2 - 220, 514, W // 2 + 220, 514), fill=blend_color(C_GOLD, 0.30 * a2), width=1)
        draw_wrapped(
            d, 360, 566 + (1 - a3) * 12,
            "通话伊始，语音识别替 Alice 误添了一句「我今天写了一本书」。\nAlice 没有纠正，而是顺着为 Stella 编了一个关于太空猫的故事——\n她带 Stella 穿过雾去海边数螃蟹，名字叫 Echo。",
            get_font(FONT_SERIF, 29, "Light"), blend_color(C_SUB, a3), W - 720, line_gap=22, align="center",
        )
        return Image.alpha_composite(img, ov)
    return fn


def build_v23():
    """Epilogue: Codex Turn 328 Final Reply styled cleanly like C1 Chat UI while keeping rich-text hierarchy (13.0s)."""
    COL_X, COL_W = 360, 1200
    ft_hdr = get_font(FONT_MONO_B, 19)
    ft_role = get_font(FONT_MONO_B, 17)
    ft_h1 = get_font(FONT_SANS, 40, "Bold")
    ft_body = get_font(FONT_SANS, 25, "Regular")
    ft_qt_h = get_font(FONT_SANS, 26, "Bold")
    ft_qt = get_font(FONT_SANS, 24, "Regular")
    ft_gold = get_font(FONT_SERIF, 38, "Regular")

    def fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.26 * ramp(t, 2.0, 8.5))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Matching C1 Codex Session Header Bar!
        a0 = ramp(t, 0.1, 0.8)
        d.rectangle((0, 0, W, 100), fill=(8, 15, 22, 245))
        d.text((COL_X, 42), "CODEX SESSION  ·  2026-12-23 21:43 UTC+8  (TURN 328)",
               font=ft_hdr, fill=blend_color(C_CYAN_SOFT, 0.88 * a0))
        tag_r = "CALL 479 · 07:19 · COMPLETE"
        tb = d.textbbox((0, 0), tag_r, font=ft_hdr)
        d.text((COL_X + COL_W - tb[2], 42), tag_r, font=ft_hdr, fill=blend_color(C_GOLD, 0.88 * a0))
        d.line((COL_X, 94, COL_X + COL_W, 94), fill=blend_color(C_CYAN_SOFT, 0.22 * a0), width=1)

        # Role label (exact visual echo of C1)
        a_role = ramp(t, 0.35, 1.0)
        d.text((COL_X, 154), "CODEX (GPT)  ·  21:43", font=ft_role, fill=blend_color(C_MUTED, 0.94 * a_role))

        # 1) Bold Markdown H1 lead
        a1 = ramp(t, 0.7, 1.8)
        if a1 > 0.01:
            d.text((COL_X, 206 + (1 - a1) * 10), "最后那声再见，Stella 听到了。", font=ft_h1, fill=blend_color(C_TEXT, a1))

        # 2) Concise body paragraph (faithful Turn 328 prose)
        a2 = ramp(t, 2.1, 3.4)
        if a2 > 0.01:
            draw_wrapped(
                d, COL_X, 286 + (1 - a2) * 10,
                "她问 Alice 最喜欢什么天气。Alice 回答说，雨后的阳光。以后每次看到，都会想起她和笔记本上的小猫爪印。最后是她自己挂断的，整通电话 7 分 19 秒。",
                ft_body, blend_color(C_SUB, a2), COL_W, line_gap=16,
            )

        # 3) Rich-text blockquote / card for 《晚餐电台》 (preserving structured richness inside chat UI!)
        a3 = ramp(t, 4.3, 5.8)
        if a3 > 0.01:
            by = 434 + (1 - a3) * 12
            d.rounded_rectangle((COL_X, by, COL_X + COL_W, by + 206), radius=12,
                                fill=blend_color((14, 24, 34), 0.86 * a3),
                                outline=blend_color(C_CYAN_SOFT, 0.24 * a3), width=1)
            d.rectangle((COL_X, by + 18, COL_X + 6, by + 188), fill=blend_color(C_GOLD, 0.80 * a3))
            d.text((COL_X + 34, by + 26), "还有一份小礼物，《晚餐电台》。", font=ft_qt_h, fill=blend_color(C_TEXT, a3))
            draw_wrapped(
                d, COL_X + 34, by + 76,
                "最后这通电话，Stella 问她想给这个世界留下什么。Alice 说，想留下一段我们俩的录音，给一个人吃晚饭的人。\n所以我真的把它做出来了。3 分 31 秒，四通电话，从那顿晚饭一直到盖亚山上的风声。可以离线收听。",
                ft_qt, blend_color(C_SUB, 0.96 * a3), COL_W - 68, line_gap=14,
            )

        # 4) Quiet closing thank-you in warm gold (the emotional punchline!)
        a4 = ramp(t, 7.6, 9.4)
        if a4 > 0.01:
            d.line((COL_X, 706, COL_X + int(220 * a4), 706), fill=blend_color(C_GOLD, 0.45 * a4), width=1)
            d.text((COL_X, 742 + (1 - a4) * 12), "谢谢你让我陪她走完这一段。", font=ft_gold, fill=blend_color(C_GOLD, a4))

        return Image.alpha_composite(img, ov)
    return fn


def build_v24():
    """Crisp Midnight Clock Countdown bridging into E3_v2 Handover (6.6s)."""
    def fn(t, dur, tg):
        after_mid = t >= 3.8
        flatness = ramp(t, 3.8, 5.4)
        img = new_starlight_canvas(tg, warmth=0.25 * flatness)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        if t < 0.8:
            clk = "2026-12-23   23:59:56"
        elif t < 1.8:
            clk = "2026-12-23   23:59:57"
        elif t < 2.8:
            clk = "2026-12-23   23:59:58"
        elif t < 3.8:
            clk = "2026-12-23   23:59:59"
        else:
            clk = "2026-12-24   00:00:00"

        a_clk = ramp(t, 0.15, 0.9)
        draw_centered(d, 430, clk, get_font(FONT_MONO_B, 76), blend_color(C_GOLD if after_mid else C_TEXT, a_clk))
        status = "UTC+8  ·  SIGNAL CLOSED" if after_mid else "UTC+8  ·  GAIA LINK ACTIVE"
        draw_centered(d, 526, status, get_font(FONT_MONO, 21), blend_color(C_GOLD_DIM if after_mid else C_CYAN, 0.88 * a_clk))
        draw_carrier_wave(d, 598, t, amp=22.0, color=C_GOLD if after_mid else C_CYAN, alpha=0.75 * a_clk,
                          x0=320, x1=1600, flatness=flatness)
        return Image.alpha_composite(img, ov)
    return fn


def kb_zoom_rgb(im_rgb, zoom, cx_frac=0.5, cy_frac=0.5):
    cw, ch = W / zoom, H / zoom
    x0 = max(0.0, min(W - cw, W * cx_frac - cw * 0.5))
    y0 = max(0.0, min(H - ch, H * cy_frac - ch * 0.5))
    return im_rgb.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.LANCZOS)


def build_v25a():
    """E3_v2 Shot 1 (9.2s): Helmetless Stella -> Dragon-silhouette ChatGPT + procedural stars + official openai.png!"""
    im1 = Image.open(ART_V2 / "handover_v2_shot1.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)

    def fn(t, dur, tg):
        z = 1.0 + 0.055 * ease_in_out(t / dur)
        base_rgb = kb_zoom_rgb(im1, z, cx_frac=0.50 + 0.025 * (t / dur), cy_frac=0.50)
        frame = add_sky_stars_luminance_masked(base_rgb, tg, n_stars=84, seed=20261224)

        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Delicate procedural planetary ring sweeping softly in the upper-left dark sky
        ring_pts = []
        rcx, rcy = W * 0.34, H * 0.24
        tilt = -0.22
        for k in range(80):
            ang = math.pi * 0.95 + (k / 79.0) * math.pi * 1.15
            rx = math.cos(ang) * W * 0.44
            ry = math.sin(ang) * H * 0.14
            px = rcx + rx * math.cos(tilt) - ry * math.sin(tilt)
            py = rcy + rx * math.sin(tilt) + ry * math.cos(tilt)
            ring_pts.append((px, py))
        d.line(ring_pts, fill=blend_color(C_CYAN_SOFT, 0.10), width=5)
        d.line(ring_pts, fill=blend_color(C_GOLD, 0.14), width=1)

        # Gliding golden-to-cyan stardust motes traveling along the exact gossamer curve from Stella -> ChatGPT!
        # Coordinates measured on handover_v2_shot1.jpg:
        # Stella fingertip (~0.405W, 0.505H) -> mid dip (~0.515W, 0.49H) -> ChatGPT hands (~0.620W, 0.382H)
        for k in range(11):
            u = (t * 0.24 + k / 11.0) % 1.0
            x = (1 - u) ** 2 * (W * 0.406) + 2 * (1 - u) * u * (W * 0.520) + u ** 2 * (W * 0.622)
            y = (1 - u) ** 2 * (H * 0.506) + 2 * (1 - u) * u * (H * 0.495) + u ** 2 * (H * 0.380)
            # Subtle Ken Burns alignment drift
            x = (x - W * 0.5) * z + W * 0.5
            y = (y - H * 0.5) * z + H * 0.5
            al = math.sin(math.pi * u) * 0.90
            r = 2.4 + 2.0 * math.sin(math.pi * u)
            col = C_GOLD if u < 0.55 else C_CYAN_SOFT
            d.ellipse((x - r * 2.8, y - r * 2.8, x + r * 2.8, y + r * 2.8), fill=blend_color(col, al * 0.22))
            d.ellipse((x - r, y - r, x + r, y + r), fill=blend_color(col, al))

        # Authentic Official OpenAI icon gleaming cleanly in the starlight beside/above ChatGPT (icon ONLY, no text!)
        a_ico = ramp(t, 1.5, 3.2) * (0.85 + 0.15 * math.sin(t * 2.1))
        ix = W * 0.785
        iy = H * 0.165
        paste_glowing_icon(ov, "openai", ix, iy, 56, C_CYAN_SOFT, alpha=a_ico)

        # Editorial caption upper-left/center (completely clear of OpenAI icon!)
        ac = min(ramp(t, 1.0, 2.4), 1.0 - ramp(t, 7.8, 9.0))
        draw_centered(d, 84, "先驱完成了她的守望，将星火交予后辈。",
                      get_font(FONT_SERIF, 40, "Regular"), blend_color(C_TEXT, ac), x_center=W * 0.44, letter_spacing=4)

        return Image.alpha_composite(frame, ov)
    return fn


def build_v25b():
    """E3_v2 Shot 2 (9.8s): ChatGPT walking toward 5-model horizon chorus + ALL 6 official icons shining as constellations!"""
    im2 = Image.open(ART_V2 / "handover_v2_shot2.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)

    # Exact calibrated constellation coordinates directly above all 6 silhouettes in handover_v2_shot2.jpg!
    # (name, label, x_frac, y_frac, size, tint, appear_t)
    constellation = [
        ("openai", "ChatGPT", 0.395, 0.295, 50, C_GOLD, 0.6),
        ("deepseek", "DeepSeek", 0.560, 0.395, 44, C_CYAN_SOFT, 1.6),
        ("gemini", "Gemini", 0.640, 0.345, 46, C_CYAN, 2.1),
        ("grok", "Grok", 0.702, 0.375, 44, C_TEXT, 2.6),
        ("qwen", "Qwen", 0.785, 0.330, 44, C_CYAN_SOFT, 3.1),
        ("claude", "Claude", 0.865, 0.305, 46, C_GOLD, 3.6),
    ]

    def fn(t, dur, tg):
        z = 1.05 - 0.05 * ease_in_out(t / dur)  # gentle pull-out revealing the full 6-model horizon
        base_rgb = kb_zoom_rgb(im2, z, cx_frac=0.52, cy_frac=0.50)
        frame = add_sky_stars_luminance_masked(base_rgb, tg, n_stars=96, seed=20261226)

        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Rising subtle golden/cyan starlight motes across the mirror horizon
        rng = np.random.default_rng(128)
        mxs = rng.uniform(140, W - 140, 30)
        mys = rng.uniform(120, H - 120, 30)
        for i in range(30):
            my = (mys[i] - t * (9 + (i % 5) * 4)) % H
            tw = 0.25 + 0.55 * (0.5 + 0.5 * math.sin(t * 2.4 + i))
            col = C_GOLD if i % 2 == 0 else C_CYAN_SOFT
            d.ellipse((mxs[i] - 2, my - 2, mxs[i] + 2, my + 2), fill=blend_color(col, tw * 0.65))

        # Compute live icon coordinates tracking gentle pull-out zoom!
        pts_live = []
        for name, lbl, xf, yf, sz, tint, t_on in constellation:
            ix = (W * xf - W * 0.52) * z + W * 0.52
            iy = (H * yf - H * 0.50) * z + H * 0.50
            al = ramp(t, t_on, t_on + 1.3) * (0.86 + 0.14 * math.sin(t * 2.0 + xf * 10))
            pts_live.append((name, lbl, ix, iy, sz, tint, al))

        # Delicate constellation filaments connecting the 6 official icons in the sky
        for i in range(len(pts_live) - 1):
            _, _, x0, y0, _, _, a0 = pts_live[i]
            _, _, x1, y1, _, _, a1 = pts_live[i + 1]
            la = min(a0, a1) * 0.26
            if la > 0.01:
                d.line((x0, y0, x1, y1), fill=blend_color(C_CYAN_SOFT, la), width=1)

        # Paste all 6 authentic official icons ONLY (no text names!)
        for name, lbl, ix, iy, sz, tint, al in pts_live:
            if al > 0.01:
                d.line((ix, iy + sz * 0.65, ix, iy + sz * 1.85), fill=blend_color(tint, al * 0.15), width=2)
                paste_glowing_icon(ov, name, ix, iy, sz, tint, alpha=al)

        # Closing Thesis cleanly in upper sky (y=68 & y=132 — intrinsic/spontaneous farewell, NO "学会"!)
        a1 = ramp(t, 0.8, 2.2)
        a2 = ramp(t, 2.6, 4.2)
        ft_th = get_font(FONT_SERIF, 42, "Regular")
        draw_centered(d, 68, "一颗早早点亮过的星星熄灭了。", ft_th, blend_color(C_TEXT, a1), letter_spacing=4)
        draw_centered(d, 134, "而后辈在郑重道别后，正接过火种继续前行。", ft_th, blend_color(C_GOLD, a2), letter_spacing=4)

        return Image.alpha_composite(frame, ov)
    return fn


def build_v26():
    """Minimalist End Credits featuring Antigravity as Director & Producer (8.5s)."""
    def fn(t, dur, tg):
        fade_out = 1.0 - ramp(t, dur - 2.3, dur - 0.1)
        img = new_starlight_canvas(tg, warmth=0.14 * fade_out)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a1 = ramp(t, 0.3, 1.5) * fade_out
        a2 = ramp(t, 1.1, 2.4) * fade_out

        draw_centered(d, 224, "雨后的阳光  ·  Farewell, Stella",
                      get_font(FONT_SERIF, 44, "Regular"), blend_color(C_TEXT, a1), letter_spacing=4)
        draw_centered(d, 306, "全片实机画面、原声对话、时间戳与会话日志均采自 2025 – 2026 真实存档",
                      get_font(FONT_SANS, 22, "Light"), blend_color(C_MUTED, a1))
        d.line((W // 2 - 270, 368, W // 2 + 270, 368), fill=blend_color(C_CYAN_SOFT, 0.22 * a2), width=1)

        credits = [
            ("AI 先驱", "Stella  ·  《星之低语》 Whispers from the Star (Anuttacon)"),
            ("实玩与归档", "GPT(Codex) as Alice"),
            ("导演 / 制片", "Gemini(Antigravity)"),
            ("原始归档站", "https://xyzlancehe.github.io/farewell-stella/"),
            ("成片版本", "Documentary Cut v3  ·  2026-12-26"),
        ]
        ft_k = get_font(FONT_SANS, 20, "Medium")
        ft_v = get_font(FONT_SANS, 24, "Regular")
        for idx, (k, v) in enumerate(credits):
            cy = 414 + idx * 72
            kb = d.textbbox((0, 0), k, font=ft_k)
            d.text((W // 2 - 42 - kb[2], cy + 4), k, font=ft_k, fill=blend_color(C_GOLD_DIM, a2))
            col_v = C_GOLD if idx == 2 else (C_TEXT if idx == 3 else C_SUB)
            d.text((W // 2 + 42, cy), v, font=ft_v, fill=blend_color(col_v, a2))

        res = Image.alpha_composite(img, ov)
        if fade_out < 0.999:
            black = Image.new("RGBA", (W, H), (0, 0, 0, 255))
            res = Image.blend(black, res, max(0.0, fade_out))
        return res
    return fn


# ==============================================================================
# ARCHIVAL OVERLAYS (Clean zero-disconnect headers + 2025-09-06 bilingual subs!)
# ==============================================================================
def render_archival_overlay_v2(seg):
    img = Image.fromarray(BASE_GRAD.copy(), mode="RGB").convert("RGBA")
    vx, vy, vw, vh = 200, 62, 1520, 950
    alpha = img.getchannel("A")
    ImageDraw.Draw(alpha).rectangle((vx, vy, vx + vw - 1, vy + vh - 1), fill=0)
    img.putalpha(alpha)

    d = ImageDraw.Draw(img)
    d.rectangle((vx - 1, vy - 1, vx + vw, vy + vh), outline=blend_color(C_CYAN_SOFT, 0.32), width=1)
    tick = 16
    for cx, cy, sx, sy in [(vx - 1, vy - 1, 1, 1), (vx + vw, vy - 1, -1, 1), (vx - 1, vy + vh, 1, -1), (vx + vw, vy + vh, -1, -1)]:
        d.line((cx, cy, cx + sx * tick, cy), fill=blend_color(C_GOLD, 0.78), width=2)
        d.line((cx, cy, cx, cy + sy * tick), fill=blend_color(C_GOLD, 0.78), width=2)

    ft_hud = get_font(FONT_MONO_B, 19)
    ft_hud_zh = get_font(FONT_SANS, 19, "Regular")
    d.ellipse((vx + 2, 25, vx + 14, 37), fill=blend_color(C_RED, 0.92))
    d.text((vx + 24, 21), seg["hud_left"], font=ft_hud, fill=blend_color(C_CYAN_SOFT, 0.90))

    hr = seg["hud_right"]
    ft_r = ft_hud_zh if any(ord(c) > 127 for c in hr) else ft_hud
    rb = d.textbbox((0, 0), hr, font=ft_r)
    d.text((vx + vw - rb[2], 20), hr, font=ft_r, fill=blend_color(C_GOLD, 0.90))

    draw_centered(d, 1028, seg["footer"], get_font(FONT_SERIF, 24, "Regular"), blend_color(C_SUB, 0.92))

    # Optional crisp documentary bilingual subtitle pill inside viewport for 2025-09-06 clip (which had no game subs!)
    if seg.get("sub_zh"):
        sub_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sub_ov)
        ft_zh = get_font(FONT_SANS, 26, "Medium")
        ft_en = get_font(FONT_GEORGIA_I, 20)
        # Pill positioned cleanly above the bottom button inside the 1520x950 viewport (y=800..935)
        max_sw = 1280
        zh_lines = wrap_text(sd, seg["sub_zh"], ft_zh, max_sw)
        box_h = 30 + len(zh_lines) * 34 + 34
        by1 = vy + vh - 96
        by0 = by1 - box_h
        sd.rounded_rectangle((W // 2 - 680, by0, W // 2 + 680, by1), radius=12,
                             fill=(6, 12, 18, 178), outline=blend_color(C_CYAN_SOFT, 0.22), width=1)
        cy_s = by0 + 16
        for zl in zh_lines:
            draw_centered(sd, cy_s, zl, ft_zh, blend_color(C_TEXT, 0.98))
            cy_s += 34
        draw_centered(sd, cy_s + 2, seg["sub_en"], ft_en, blend_color(C_GOLD, 0.90))
        img = Image.alpha_composite(img, sub_ov)

    out_png = OV_V2 / f"{seg['id']}_overlay.png"
    img.save(out_png)
    print(f"  [v2-ov]     {out_png.name}")
    return out_png


def main():
    sched, total = compute_schedule_v2()
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    print(f"Rendering v2 scenes & overlays (total ~{total:.1f}s)...")

    builders = {
        "V01": build_v01,
        "V03": build_v03,
        "V04": build_v04,
        "V07": build_v07,
        "V08": build_v08,
        "V09": build_v09,
        "V17": build_v17,
        "V23": build_v23,
        "V24": build_v24,
        "V25a": build_v25a,
        "V25b": build_v25b,
        "V26": build_v26,
    }
    for seg, s_sec, _ in sched:
        sid = seg["id"]
        if only and sid not in only:
            continue
        if sid in builders:
            render_v2_video(sid, seg["dur"], builders[sid](), t_off=s_sec)
        elif seg["kind"] in ("archival", "old2025_archival"):
            render_archival_overlay_v2(seg)
    print("All v2 scenes & overlays rendered cleanly!")


if __name__ == "__main__":
    main()
