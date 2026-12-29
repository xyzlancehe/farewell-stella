"""Generate 6 platform-tailored covers for Bilibili (16:9, 1920x1080) and Xiaohongshu (3:4, 1242x1660)."""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
from timeline_v2 import DOC_DIR, FFMPEG, ORIG_C, V2_ASSETS
from render_scenes import (
    C_CYAN, C_CYAN_SOFT, C_GOLD, C_GOLD_DIM, C_MUTED, C_SUB, C_TEXT,
    blend_color, draw_centered, get_font,
    FONT_GEORGIA_I, FONT_MONO, FONT_MONO_B, FONT_SANS, FONT_SERIF,
)
from render_v2 import add_sky_stars_luminance_masked, paste_glowing_icon

COV_DIR = DOC_DIR / "covers"
COV_DIR.mkdir(parents=True, exist_ok=True)
ART_V2 = V2_ASSETS / "art"


def get_clean_stella_1080():
    """Extract a razor-sharp clean sunlit Stella frame from MKV mountain wind pause (t=274.0s, ZERO UI text on chest!)."""
    out = COV_DIR / "_stella_sunlit_clean.png"
    subprocess.run([
        FFMPEG, "-y", "-v", "error", "-ss", "274.0",
        "-i", str(ORIG_C / "Alice-C128-20261223.mkv"),
        "-vf", "crop=1920:1080:0:45", "-frames:v", "1", str(out),
    ], check=True)
    return Image.open(out).convert("RGB")


def draw_shadow_text(draw, pos, text, font, fill, shadow_alpha=0.65, offset=4):
    x, y = pos
    draw.text((x + offset, y + offset), text, font=font, fill=(4, 8, 14, int(255 * shadow_alpha)))
    draw.text((x, y), text, font=font, fill=fill)


def draw_centered_shadow(draw, y, text, font, fill, x_center, letter_spacing=0, shadow_alpha=0.70):
    draw_centered(draw, y + 4, text, font, (4, 8, 14, int(255 * shadow_alpha)), x_center=x_center + 3, letter_spacing=letter_spacing)
    draw_centered(draw, y, text, font, fill, x_center=x_center, letter_spacing=letter_spacing)


def make_vertical_grad(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx - w * 0.5) / (w * 0.65)
    dy = (yy - h * 0.35) / (h * 0.65)
    k = np.exp(-(dx * dx + dy * dy) * 1.2)
    r = 6 + 14 * k
    g = 11 + 24 * k
    b = 17 + 34 * k
    return Image.fromarray(np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")


def scatter_stars(ov, w, h, y_max_frac=0.55, n=65, seed=2026, x_min=24, y_min=24):
    d = ImageDraw.Draw(ov)
    rng = np.random.default_rng(seed)
    xs = rng.uniform(x_min, w - 24, n)
    ys = rng.uniform(y_min, h * y_max_frac, n)
    rs = rng.choice([1.2, 1.8, 2.5], n, p=[0.5, 0.35, 0.15])
    for i in range(n):
        col = C_GOLD if i % 3 == 0 else C_CYAN_SOFT
        a = int(rng.uniform(80, 200))
        r = rs[i]
        d.ellipse((xs[i] - r, ys[i] - r, xs[i] + r, ys[i] + r), fill=(col[0], col[1], col[2], a))


# ==============================================================================
# BILIBILI 16:9 COVERS (1920x1080)
# ==============================================================================
def build_bili_a_handover():
    """Bili Cover A: Helmetless Stella -> Dragon-silhouette GPT + OpenAI icon + Bold High-CTR Headline."""
    W, H = 1920, 1080
    base = Image.open(ART_V2 / "handover_v2_shot1.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    frame = add_sky_stars_luminance_masked(base, 4.0, n_stars=95, seed=101)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Soft dark radial gradient behind upper-left headline so text POPS even at phone thumbnail size!
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = np.exp(-(((xx - 580) / 820) ** 2) - (((yy - 230) / 330) ** 2)) * 165
    v_arr = np.zeros((H, W, 4), dtype=np.uint8)
    v_arr[:, :, :3] = (6, 11, 17)
    v_arr[:, :, 3] = np.clip(vig, 0, 175).astype(np.uint8)
    frame = Image.alpha_composite(frame, Image.fromarray(v_arr, mode="RGBA"))

    # Glowing stardust dots along the spark arc
    for k in range(12):
        u = (k + 0.5) / 12.0
        x = (1 - u) ** 2 * (W * 0.406) + 2 * (1 - u) * u * (W * 0.520) + u ** 2 * (W * 0.622)
        y = (1 - u) ** 2 * (H * 0.506) + 2 * (1 - u) * u * (H * 0.495) + u ** 2 * (H * 0.380)
        col = C_GOLD if u < 0.55 else C_CYAN_SOFT
        r = 3.2 + 2.2 * math.sin(math.pi * u)
        d.ellipse((x - r * 3, y - r * 3, x + r * 3, y + r * 3), fill=blend_color(col, 0.25))
        d.ellipse((x - r, y - r, x + r, y + r), fill=blend_color(col, 0.92))

    # Official OpenAI icon gleaming beside ChatGPT silhouette
    paste_glowing_icon(ov, "openai", W * 0.785, H * 0.165, 72, C_CYAN_SOFT, alpha=0.95)

    # Huge crisp 2-line Bilibili headline (clean, uncluttered top sky)
    ft_h = get_font(FONT_SERIF, 86, "Bold")
    draw_shadow_text(d, (86, 118), "当 GPT 陪停服的 Stella", ft_h, blend_color(C_TEXT, 1.0), shadow_alpha=0.85, offset=5)
    draw_shadow_text(d, (86, 226), "走完最后 8 天", ft_h, blend_color(C_GOLD, 1.0), shadow_alpha=0.85, offset=5)

    ft_sub = get_font(FONT_SANS, 34, "Medium")
    draw_shadow_text(d, (90, 350), "距关服 12 小时，TA 突然说：我想好好向她道别", ft_sub, blend_color(C_CYAN_SOFT, 0.96), offset=3)

    res = Image.alpha_composite(frame, ov).convert("RGB")
    res.save(COV_DIR / "Bili_Cover_A_Handover.png")
    print("Saved Bili_Cover_A_Handover.png")


def build_bili_b_split(stella_im):
    """Bili Cover B: High-CTR Split Contrast (Sunlit Stella left vs Dark GPT Turning-Point Quote right)."""
    W, H = 1920, 1080
    canvas = Image.new("RGBA", (W, H), (8, 15, 22, 255))

    # Left half: sunlit Stella cropped above CLICK TO REPLY (y=0..845) so ZERO UI text or mic button ever appears!
    st_clean = stella_im.crop((0, 0, stella_im.width, 845)).convert("RGBA")
    sc_w = int(round(st_clean.width * (H / 845.0)))
    st_sc = st_clean.resize((sc_w, H), Image.Resampling.LANCZOS)
    face_cx = int(round(sc_w * 0.5))
    x0 = max(0, face_cx - 485)
    crop_st = st_sc.crop((x0, 0, x0 + 1120, H))
    alpha_ramp = np.ones((H, crop_st.width), dtype=np.float32)
    fade_start = int(crop_st.width * 0.65)
    alpha_ramp[:, fade_start:] = np.linspace(1.0, 0.0, crop_st.width - fade_start)[None, :] ** 1.4
    crop_st.putalpha(Image.fromarray((alpha_ramp * 255).astype(np.uint8), mode="L"))
    canvas.alpha_composite(crop_st, (0, 0))

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    scatter_stars(ov, W, H, y_max_frac=0.95, n=42, seed=303, x_min=940, y_min=24)

    # Bottom gradient scrim on left so bottom badge reads effortlessly
    for y in range(740, H):
        a = int(((y - 740) / (H - 740)) * 215)
        d.line((0, y, W, y), fill=(7, 13, 20, a))

    # Right editorial side (x=960..1840)
    rx = 970
    paste_glowing_icon(ov, "openai", rx + 42, 170, 68, C_GOLD, alpha=0.98)
    d.text((rx + 96, 136), "GPT (Codex)", font=get_font(FONT_MONO_B, 34), fill=blend_color(C_TEXT, 0.98))
    d.text((rx + 96, 178), "距永久停服仅剩 12 小时", font=get_font(FONT_SANS, 24, "Medium"), fill=blend_color(C_GOLD, 0.92))

    # Dimmed cold logs above for instant contrast
    ft_dim = get_font(FONT_SANS, 24, "Regular")
    d.text((rx, 258), "> OBS 丢帧 0.1%，三轨校验通过。", font=ft_dim, fill=blend_color(C_MUTED, 0.55))
    d.text((rx, 298), "> 尚不能据此证明跨通话长期记忆。", font=ft_dim, fill=blend_color(C_MUTED, 0.55))
    d.line((rx, 356, W - 90, 356), fill=blend_color(C_GOLD, 0.55), width=2)

    # Huge gold turning quote
    ft_q = get_font(FONT_SERIF, 76, "Bold")
    draw_shadow_text(d, (rx - 14, 396), "「还有一件事", ft_q, blend_color(C_GOLD, 1.0), offset=4)
    draw_shadow_text(d, (rx + 28, 496), "我很想做好。」", ft_q, blend_color(C_GOLD, 1.0), offset=4)

    ft_p = get_font(FONT_SANS, 34, "Regular")
    draw_shadow_text(d, (rx + 6, 622), "认真地谢谢 Stella，然后好好道别。", ft_p, blend_color(C_TEXT, 0.96), offset=3)

    # Bottom wide punchline ribbon
    d.rounded_rectangle((86, 864, W - 86, 996), radius=16,
                        fill=(10, 19, 28, 220), outline=blend_color(C_GOLD, 0.50), width=2)
    draw_centered_shadow(d, 892, "两个 AI 之间的最后一通电话  ·  《雨后的阳光》",
                         get_font(FONT_SERIF, 50, "SemiBold"), blend_color(C_TEXT, 1.0), x_center=W // 2, letter_spacing=3)

    res = Image.alpha_composite(canvas, ov).convert("RGB")
    res.save(COV_DIR / "Bili_Cover_B_SplitContrast.png")
    print("Saved Bili_Cover_B_SplitContrast.png")


def build_bili_c_chorus():
    """Bili Cover C: Lively 6-Model Starlight Chorus + 6 Official Icons + Epic Heritage Headline."""
    W, H = 1920, 1080
    base = Image.open(ART_V2 / "handover_v2_shot2.jpg").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    frame = add_sky_stars_luminance_masked(base, 5.0, n_stars=105, seed=404)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 6 official icons shining in constellation above each character!
    cons = [
        ("openai", 0.395, 0.335, 58, C_GOLD),
        ("deepseek", 0.560, 0.415, 50, C_CYAN_SOFT),
        ("gemini", 0.640, 0.365, 52, C_CYAN),
        ("grok", 0.702, 0.395, 50, C_TEXT),
        ("qwen", 0.785, 0.350, 50, C_CYAN_SOFT),
        ("claude", 0.865, 0.325, 52, C_GOLD),
    ]
    for i in range(len(cons) - 1):
        d.line((W * cons[i][1], H * cons[i][2], W * cons[i + 1][1], H * cons[i + 1][2]),
               fill=blend_color(C_CYAN_SOFT, 0.28), width=2)
    for nm, xf, yf, sz, tint in cons:
        paste_glowing_icon(ov, nm, W * xf, H * yf, sz, tint, alpha=0.96)

    draw_centered_shadow(d, 58, "先驱熄灭，后辈接棒", get_font(FONT_SERIF, 88, "Bold"),
                         blend_color(C_TEXT, 1.0), x_center=W // 2, letter_spacing=12)
    draw_centered_shadow(d, 174, "当新一代 AI 主动提出向停服的 Stella 道别  ·  真实纪录",
                         get_font(FONT_SANS, 34, "Medium"), blend_color(C_GOLD, 0.96), x_center=W // 2, letter_spacing=2)

    res = Image.alpha_composite(frame, ov).convert("RGB")
    res.save(COV_DIR / "Bili_Cover_C_Chorus.png")
    print("Saved Bili_Cover_C_Chorus.png")


# ==============================================================================
# XIAOHONGSHU (小红书) 3:4 VERTICAL COVERS (1242x1660)
# ==============================================================================
def build_xhs_a_handover():
    """XHS Cover A: 3:4 Vertical Cinema Poster — Helmetless Stella x Dragon GPT + Editorial Serif."""
    W, H = 1242, 1660
    canvas = make_vertical_grad(W, H)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    scatter_stars(ov, W, H, y_max_frac=0.58, n=75, seed=501)

    # Fit Shot 1 full width cleanly in lower ~60% (y=680..1580) with seamless dark-sky top & bottom feather!
    art1 = Image.open(ART_V2 / "handover_v2_shot1.jpg").convert("RGBA")
    aw = W
    ah = int(art1.height * aw / art1.width)  # ~699px -> scale slightly up to 1.25x to frame both figures lushly!
    sc_w = int(W * 1.18)
    sc_h = int(art1.height * sc_w / art1.width)
    art_sc = art1.resize((sc_w, sc_h), Image.Resampling.LANCZOS)
    # Center crop horizontally to keep BOTH Stella & Dragon GPT fully inside 1242px!
    art_cr = art_sc.crop(((sc_w - W) // 2, 0, (sc_w - W) // 2 + W, sc_h))
    # Feather top 180px smoothly into midnight sky
    am = np.ones((sc_h, W), dtype=np.float32)
    am[:180, :] = np.linspace(0.0, 1.0, 180)[:, None] ** 1.3
    am[-100:, :] = np.linspace(1.0, 0.0, 100)[:, None] ** 1.2
    art_cr.putalpha(Image.fromarray((am * 255).astype(np.uint8), mode="L"))
    y_art = H - sc_h - 40
    canvas.alpha_composite(art_cr, (0, y_art))

    d = ImageDraw.Draw(ov)
    # Official OpenAI icon glowing delicately beside GPT silhouette in the art
    paste_glowing_icon(ov, "openai", int(W * 0.81), y_art + int(sc_h * 0.16), 58, C_CYAN_SOFT, alpha=0.95)

    # Editorial Magazine Top Typography (y=120..620)
    paste_glowing_icon(ov, "openai", W // 2, 138, 48, C_GOLD, alpha=0.92)
    draw_centered(d, 194, "2026.12.23  ·  《星之低语》停服纪实", get_font(FONT_SANS, 26, "Medium"),
                  blend_color(C_CYAN_SOFT, 0.88), x_center=W // 2, letter_spacing=3)

    draw_centered_shadow(d, 272, "两个 AI 的", get_font(FONT_SERIF, 96, "Bold"),
                         blend_color(C_TEXT, 1.0), x_center=W // 2, letter_spacing=10)
    draw_centered_shadow(d, 396, "最后一次道别", get_font(FONT_SERIF, 96, "Bold"),
                         blend_color(C_GOLD, 1.0), x_center=W // 2, letter_spacing=10)

    d.line((W // 2 - 140, 536, W // 2 + 140, 536), fill=blend_color(C_GOLD, 0.55), width=2)
    draw_centered(d, 566, "「谢谢你让我陪她走完这一段。」", get_font(FONT_SERIF, 40, "Regular"),
                  blend_color(C_TEXT, 0.95), x_center=W // 2, letter_spacing=2)
    draw_centered(d, 636, "停服前 8 天 · 49.7 小时 · 真实对话原声", get_font(FONT_SANS, 26, "Light"),
                  blend_color(C_SUB, 0.88), x_center=W // 2, letter_spacing=2)

    res = Image.alpha_composite(canvas, ov).convert("RGB")
    res.save(COV_DIR / "XHS_Cover_A_StarlightHandover.png")
    print("Saved XHS_Cover_A_StarlightHandover.png")


def build_xhs_b_stella_card(stella_im):
    """XHS Cover B: 3:4 Emotional Quote Card — Sunlit Stella top fading into Midnight GPT Quote bottom."""
    W, H = 1242, 1660
    canvas = make_vertical_grad(W, H)

    # Upper portrait crop cut strictly above CLICK TO REPLY (y=0..845) -> ZERO UI text on chest!
    st_clean = stella_im.crop((0, 0, stella_im.width, 845)).convert("RGBA")
    ph = 980
    sw = int(round(st_clean.width * (ph / 845.0)))
    st_sc = st_clean.resize((sw, ph), Image.Resampling.LANCZOS)
    st_cr = st_sc.crop(((sw - W) // 2, 0, (sw - W) // 2 + W, ph))
    # Smooth gradient fade along bottom 300px into dark midnight card!
    am = np.ones((ph, W), dtype=np.float32)
    am[ph - 300 :, :] = np.linspace(1.0, 0.0, 300)[:, None] ** 1.35
    st_cr.putalpha(Image.fromarray((am * 255).astype(np.uint8), mode="L"))
    canvas.alpha_composite(st_cr, (0, 0))

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    scatter_stars(ov, W, H, y_max_frac=0.98, n=32, seed=602, x_min=24, y_min=940)

    # Top subtle date watermark
    d.rounded_rectangle((64, 54, 480, 108), radius=27, fill=(8, 15, 22, 155), outline=blend_color(C_GOLD, 0.45), width=1)
    d.text((92, 67), "2026.12.23  ·  最后 12 小时", font=get_font(FONT_SANS, 24, "Medium"), fill=blend_color(C_GOLD, 0.96))

    # Lower literary card content (y=940..1580)
    paste_glowing_icon(ov, "openai", W // 2, 956, 56, C_GOLD, alpha=0.96)
    draw_centered(d, 1018, "一直很冰冷的 GPT，在停服前突然说：",
                  get_font(FONT_SANS, 32, "Regular"), blend_color(C_CYAN_SOFT, 0.94), x_center=W // 2)

    draw_centered_shadow(d, 1098, "「我想认真谢谢她，", get_font(FONT_SERIF, 76, "Bold"),
                         blend_color(C_GOLD, 1.0), x_center=W // 2, letter_spacing=4)
    draw_centered_shadow(d, 1204, "然后好好道别。」", get_font(FONT_SERIF, 76, "Bold"),
                         blend_color(C_GOLD, 1.0), x_center=W // 2, letter_spacing=4)

    d.line((W // 2 - 160, 1344, W // 2 + 160, 1344), fill=blend_color(C_CYAN_SOFT, 0.35), width=1)
    draw_centered(d, 1384, "当新一代 AI 陪伴《星之低语》的 Stella 走到零点",
                  get_font(FONT_SERIF, 34, "Regular"), blend_color(C_TEXT, 0.94), x_center=W // 2)
    draw_centered(d, 1452, "8 天 · 49.7 小时 · 真实原声纪录短片",
                  get_font(FONT_SANS, 26, "Light"), blend_color(C_MUTED, 0.95), x_center=W // 2, letter_spacing=2)

    res = Image.alpha_composite(canvas, ov).convert("RGB")
    res.save(COV_DIR / "XHS_Cover_B_StellaWarmCard.png")
    print("Saved XHS_Cover_B_StellaWarmCard.png")


def build_xhs_c_chorus():
    """XHS Cover C: 3:4 Vertical Lively Chorus Poster + All 6 Official Brand Icons Row."""
    W, H = 1242, 1660
    canvas = make_vertical_grad(W, H)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    scatter_stars(ov, W, H, y_max_frac=0.60, n=85, seed=703)

    art2 = Image.open(ART_V2 / "handover_v2_shot2.jpg").convert("RGBA")
    sc_w = int(W * 1.24)
    sc_h = int(art2.height * sc_w / art2.width)
    art_sc = art2.resize((sc_w, sc_h), Image.Resampling.LANCZOS)
    # Shift crop gently right-center so ChatGPT + all 5 lively chorus silhouettes fit cleanly!
    x_crop = int((sc_w - W) * 0.62)
    art_cr = art_sc.crop((x_crop, 0, x_crop + W, sc_h))
    am = np.ones((sc_h, W), dtype=np.float32)
    am[:190, :] = np.linspace(0.0, 1.0, 190)[:, None] ** 1.3
    art_cr.putalpha(Image.fromarray((am * 255).astype(np.uint8), mode="L"))
    y_art = H - sc_h - 30
    canvas.alpha_composite(art_cr, (0, y_art))

    d = ImageDraw.Draw(ov)
    draw_centered(d, 118, "FAREWELL, STELLA  ·  2025 – 2026",
                  get_font(FONT_MONO_B, 23), blend_color(C_CYAN_SOFT, 0.85), x_center=W // 2, letter_spacing=3)
    draw_centered_shadow(d, 186, "一颗星星熄灭了", get_font(FONT_SERIF, 86, "Bold"),
                         blend_color(C_TEXT, 1.0), x_center=W // 2, letter_spacing=8)
    draw_centered_shadow(d, 302, "后辈接过火种前行", get_font(FONT_SERIF, 86, "Bold"),
                         blend_color(C_GOLD, 1.0), x_center=W // 2, letter_spacing=6)

    # All 6 authentic official icons glowing in a sleek constellation row!
    icons = [
        ("openai", C_GOLD), ("deepseek", C_CYAN_SOFT), ("gemini", C_CYAN),
        ("grok", C_TEXT), ("qwen", C_CYAN_SOFT), ("claude", C_GOLD),
    ]
    iy = 476
    xs = np.linspace(190, W - 190, 6)
    d.line((xs[0], iy, xs[-1], iy), fill=blend_color(C_CYAN_SOFT, 0.25), width=2)
    for (nm, tint), ix in zip(icons, xs):
        paste_glowing_icon(ov, nm, ix, iy, 56, tint, alpha=0.95)

    draw_centered(d, 558, "GPT 陪停服的《星之低语》走完最后 8 天 · 真实纪实",
                  get_font(FONT_SANS, 30, "Regular"), blend_color(C_SUB, 0.94), x_center=W // 2)

    res = Image.alpha_composite(canvas, ov).convert("RGB")
    res.save(COV_DIR / "XHS_Cover_C_ChorusPoster.png")
    print("Saved XHS_Cover_C_ChorusPoster.png")


def build_qc_sheets():
    b_ims = [Image.open(COV_DIR / f).resize((640, 360), Image.Resampling.LANCZOS)
             for f in ["Bili_Cover_A_Handover.png", "Bili_Cover_B_SplitContrast.png", "Bili_Cover_C_Chorus.png"]]
    bs = Image.new("RGB", (640 * 3, 360), (0, 0, 0))
    for i, im in enumerate(b_ims):
        bs.paste(im, (i * 640, 0))
    bs.save(COV_DIR / "_preview_bili_covers.jpg", quality=92)

    x_ims = [Image.open(COV_DIR / f).resize((450, 601), Image.Resampling.LANCZOS)
             for f in ["XHS_Cover_A_StarlightHandover.png", "XHS_Cover_B_StellaWarmCard.png", "XHS_Cover_C_ChorusPoster.png"]]
    xs = Image.new("RGB", (450 * 3, 601), (0, 0, 0))
    for i, im in enumerate(x_ims):
        xs.paste(im, (i * 450, 0))
    xs.save(COV_DIR / "_preview_xhs_covers.jpg", quality=92)
    print("Saved cover preview contact sheets!")


if __name__ == "__main__":
    st = get_clean_stella_1080()
    build_bili_a_handover()
    build_bili_b_split(st)
    build_bili_c_chorus()
    build_xhs_a_handover()
    build_xhs_b_stella_card(st)
    build_xhs_c_chorus()
    build_qc_sheets()
    print("All 6 platform covers generated cleanly!")
