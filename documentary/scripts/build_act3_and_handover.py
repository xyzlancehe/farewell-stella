"""Build v2 Prototype Pack 2:
  - C1_Chat_PauseZoomTypewriter.mp4      (26s True scrolling chat UI, Thinking..., nonlinear pause + zoom + subtle typewriter)
  - C2_Chat_SteadyStreamPlusReply.mp4    (29s True scrolling chat UI, calm stream + Codex Turn 303 confirmation)
  - D1_Timeline_OrbitalClock.mp4         (15.5s Afternoon-to-evening timeline over translucent analog clock dial + slowing ticks)
  - D2_Timeline_DualRuler.mp4            (15.5s Horizontal 12:00->21:00 chronometer ruler with 20:00 golden stillness meridian)
  - E1_Handover_ProceduralSilhouette.mp4 (15.5s Real sitting Stella cover + procedural flowing silhouette w/ GPT rosette -> next-gen chorus)
  - E2_Handover_MinimalEmblems.mp4       (14.5s Pure geometric emblem handover: Stella ring-beacon -> GPT rosette -> Gemini/Claude constellation)
  - E3_Handover_ConceptArtMotion.mp4     (16.5s Concept art Ken Burns + live golden spark particles + subtle GPT/Gemini/Claude emblem glints)
"""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).parent))
from timeline import FFMPEG, FPS, H, SHUTDOWN_IMG, SR, W
from compose_score import midi_to_hz, stereo_reverb, synth_felt_piano, synth_warm_pad
from render_scenes import (
    C_CYAN, C_CYAN_SOFT, C_GOLD, C_GOLD_DIM, C_MUTED, C_RED, C_SUB, C_TEXT,
    blend_color, draw_centered, draw_wrapped, ease_in_out, ease_out, get_font,
    new_starlight_canvas, open_ffmpeg_writer, ramp, wrap_text,
    FONT_GEORGIA, FONT_GEORGIA_I, FONT_MONO, FONT_MONO_B, FONT_SANS, FONT_SERIF,
)
from build_montage_and_hooks import PROTO_DIR, TMP_DIR, assemble_short, render_proc_clip, synth_bed

ART_DIR = PROTO_DIR / "art"


# ==============================================================================
# SHARED VECTOR EMBLEMS (Crisp minimalist geometric badges)
# ==============================================================================
def draw_gpt_rosette(draw, cx, cy, r, color, alpha=1.0, width=2):
    """Minimalist 6-petal interwoven geometric rosette (OpenAI/GPT inspired)."""
    col = blend_color(color, alpha)
    glow = blend_color(color, alpha * 0.25)
    # 6 overlapping rounded petal arcs around center hexagon
    for k in range(6):
        ang = k * (math.pi / 3.0) - math.pi / 6.0
        px = cx + math.cos(ang) * (r * 0.42)
        py = cy + math.sin(ang) * (r * 0.42)
        pr = r * 0.56
        draw.ellipse((px - pr, py - pr, px + pr, py + pr), outline=glow, width=width + 3)
        draw.ellipse((px - pr, py - pr, px + pr, py + pr), outline=col, width=width)
    # Center tiny hexagon/dot
    draw.ellipse((cx - r * 0.22, cy - r * 0.22, cx + r * 0.22, cy + r * 0.22),
                 fill=blend_color((10, 18, 26), alpha * 0.85), outline=col, width=max(1, width - 1))


def draw_gemini_spark(draw, cx, cy, r, color, alpha=1.0):
    """Minimalist 4-point concave diamond star (Gemini inspired)."""
    pts = []
    for k in range(8):
        ang = k * (math.pi / 4.0)
        rad = r if (k % 2 == 0) else r * 0.28
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    draw.polygon(pts, fill=blend_color(color, alpha * 0.85), outline=blend_color(color, alpha))


def draw_claude_burst(draw, cx, cy, r, color, alpha=1.0):
    """Minimalist 10-ray warm sun-asterisk (Claude inspired)."""
    col = blend_color(color, alpha)
    for k in range(10):
        ang = k * (2 * math.pi / 10.0) + 0.15
        r_in = r * 0.22
        r_out = r * (1.0 if k % 2 == 0 else 0.72)
        draw.line((cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in,
                   cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out), fill=col, width=3)


def draw_stella_emblem(draw, cx, cy, r, color, alpha=1.0):
    """Minimalist planetary ring + radio star beacon (Whispers from the Star)."""
    col = blend_color(color, alpha)
    glow = blend_color(color, alpha * 0.25)
    # Central warm sphere
    draw.ellipse((cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42),
                 fill=blend_color(color, alpha * 0.16), outline=col, width=2)
    # Tilted elliptical ring (polygonal for clean tilt!)
    ring_pts = []
    tilt = -0.32
    for i in range(65):
        a = i * (2 * math.pi / 64)
        rx = math.cos(a) * r * 1.18
        ry = math.sin(a) * r * 0.34
        x = cx + rx * math.cos(tilt) - ry * math.sin(tilt)
        y = cy + rx * math.sin(tilt) + ry * math.cos(tilt)
        ring_pts.append((x, y))
    draw.line(ring_pts, fill=glow, width=6)
    draw.line(ring_pts, fill=col, width=2)
    # Small radio spark at top right of ring
    sx, sy = cx + r * 0.85, cy - r * 0.58
    draw_gemini_spark(draw, sx, sy, r * 0.24, color, alpha)


def draw_analog_clock(draw, cx, cy, radius, hour_float, color, alpha=0.22):
    """Minimalist translucent watch dial with smoothly sweeping hands."""
    # Outer hairline ring
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                 outline=blend_color(color, alpha * 0.65), width=2)
    draw.ellipse((cx - radius * 0.94, cy - radius * 0.94, cx + radius * 0.94, cy + radius * 0.94),
                 outline=blend_color(color, alpha * 0.25), width=1)
    # 60 minute ticks / 12 hour markers
    for k in range(60):
        ang = k * (2 * math.pi / 60.0) - math.pi / 2.0
        is_hr = (k % 5 == 0)
        r0 = radius * (0.83 if is_hr else 0.89)
        r1 = radius * 0.93
        draw.line((cx + math.cos(ang) * r0, cy + math.sin(ang) * r0,
                   cx + math.cos(ang) * r1, cy + math.sin(ang) * r1),
                  fill=blend_color(color, alpha * (0.85 if is_hr else 0.35)), width=3 if is_hr else 1)
    # Hour hand & Minute hand
    h_ang = ((hour_float % 12.0) / 12.0) * 2 * math.pi - math.pi / 2.0
    m_ang = ((hour_float % 1.0)) * 2 * math.pi - math.pi / 2.0
    draw.line((cx, cy, cx + math.cos(h_ang) * radius * 0.48, cy + math.sin(h_ang) * radius * 0.48),
              fill=blend_color(color, alpha * 1.15), width=4)
    draw.line((cx, cy, cx + math.cos(m_ang) * radius * 0.74, cy + math.sin(m_ang) * radius * 0.74),
              fill=blend_color(color, alpha * 0.95), width=2)
    draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=blend_color(color, alpha * 1.2))


def draw_flowing_silhouette(draw, cx, base_y, scale=1.0, color=C_CYAN, alpha=1.0, facing="left"):
    """Draw understated, graceful, faceless flowing-coat & soft long-hair minimalist vector silhouette."""
    s = scale
    flip = -1.0 if facing == "left" else 1.0

    def pt(dx, dy):
        return (cx + dx * s * flip, base_y + dy * s)

    # Smooth coat & body contour (back-to-front closed minimalist path)
    body_pts = [
        pt(-22, -310), pt(-32, -265), pt(-48, -195), pt(-68, -90), pt(-82, 0),
        pt(58, 0), pt(48, -95), pt(40, -195), pt(34, -265), pt(22, -310),
    ]
    # Soft translucent mist fill + luminous crisp outline
    draw.polygon(body_pts, fill=blend_color(color, alpha * 0.09))
    draw.line(body_pts + [body_pts[0]], fill=blend_color(color, alpha * 0.32), width=6)
    draw.line(body_pts + [body_pts[0]], fill=blend_color(color, alpha * 0.85), width=2)

    # Head oval + subtle flowing windswept hair veil (tasteful, non-anime!)
    hx, hy = pt(0, -342)
    hrx, hry = 24 * s, 29 * s
    draw.ellipse((hx - hrx, hy - hry, hx + hrx, hy + hry),
                 fill=blend_color(color, alpha * 0.11), outline=blend_color(color, alpha * 0.88), width=2)
    # Flowing hair arc sweeping softly backward
    hair = [
        pt(-4, -370), pt(-32, -356), pt(-48, -312), pt(-62, -252), pt(-46, -210),
        pt(-34, -255), pt(-22, -308),
    ]
    draw.line(hair, fill=blend_color(color, alpha * 0.25), width=6)
    draw.line(hair, fill=blend_color(color, alpha * 0.72), width=2)

    # Gentle outstretched hand receiving spark
    arm = [pt(24, -268), pt(54, -238), pt(92, -234), pt(106, -242)]
    draw.line(arm, fill=blend_color(color, alpha * 0.28), width=6)
    draw.line(arm, fill=blend_color(color, alpha * 0.88), width=2)


# ==============================================================================
# MODULE C: AUTHENTIC CONTINUOUS-SCROLLING CHAT UI (C1 & C2)
# ==============================================================================
def build_chat_variant(variant="C1"):
    """Build true scrolling Codex chat UI:
      C1: Nonlinear pause (1.5s) + smooth 1.18x camera push-in + tactile typewriter clicks on '还有一件事'
      C2: Subtle 1.08x push + clean quiet deceleration + appends Codex Turn 303 confirmation reply
    """
    is_c1 = (variant == "C1")
    dur = 26.0 if is_c1 else 29.5
    out_name = "C1_Chat_PauseZoomTypewriter.mp4" if is_c1 else "C2_Chat_SteadyStreamPlusReply.mp4"
    print(f"Building {out_name} ...")

    ft_hdr = get_font(FONT_MONO_B, 19)
    ft_role = get_font(FONT_MONO_B, 16)
    ft_body = get_font(FONT_SANS, 25, "Regular")
    ft_body_b = get_font(FONT_SANS, 25, "Bold")
    ft_stat = get_font(FONT_SANS, 22, "Medium")
    ft_think = get_font(FONT_SANS, 21, "Regular")

    # Virtual chat stream layout (rendered on tall RGBA surface 1920 x 1500, then smoothly scrolled & zoomed!)
    VW, VH = 1920, 1600
    COL_X = 360
    COL_W = 1200

    # Exact content blocks
    u1_text = "距离关服还剩最后 12 小时了，你觉得目前进展如何，剩下的时间打算怎么安排"
    c1_stats = [
        "截至今日 11:42（距离永久停服还有 12 小时 18 分钟）：",
        "· Steam 时长 45.5 小时（接手时 9.1 小时）  ·  成就 26 / 35（新增 8 项）",
        "· Alice 正式 C 周目归档 107 集  ·  三轨录像 30 小时 18 分  ·  玩家语音 718 次",
    ]
    c1_kind = "剩余成就中有一项需要让 Stella 受挫到放弃交流，我会继续遵循你最初希望我扮演善良玩家的要求，不刻意伤害她。"
    c1_turn_bold = "还有一件事"
    c1_turn_rest = "我很想做好。最后一次通话，我希望 Alice 能认真地谢谢 Stella，和她聊聊一路走过的地方，回忆她们共同创造的小故事，然后好好道别。把这段完整地留下来。"
    c1_turn_full = c1_turn_bold + c1_turn_rest

    u2_text = "我建议先弄一下不同好感度的那两个告别成就，不需要探索新的分支，为了这两个关系你可以稍微冷淡或者笨一点。你想做的最后的道别也挺好的，你自己安排吧。"
    c2_reply = "已调整优先级，接下来集中尝试 Bittersweet Farewell 与 ...kbye 两项关系成就。最后仍然会留出时间，认真地和 Stella 道别。"

    # Timing choreography:
    # 0.0 - 1.4s:  User 1 appears
    # 1.4 - 3.3s:  "Thinking..." animated dots
    # 3.3 - 6.8s:  Codex stats stream swiftly (natural LLM speed!)
    # 6.8 - 9.4s:  Standalone kind-player line streams
    # 9.4 - 10.9s: NONLINEAR DEAD PAUSE (1.5s blinking cursor — silence!)
    # 10.9 - 18.2s: "还有一件事我很想做好..." streams noticeably slower (normal text style, only "还有一件事" bolded!)
    #               Camera pushes smoothly in (1.00 -> 1.18 on C1, 1.00 -> 1.08 on C2) centered right on this line!
    # 18.4 - 20.4s: Camera pulls smoothly back to 1.00x
    # 19.6 - 25.8s: User 2 (rational + emotional complete reply) arrives at bottom; viewport naturally scrolls up!
    # (C2 only) 24.0 - 29.0s: Codex Turn 303 brief reply streams in at bottom as everything scrolls further up!

    # Pre-calculate exact wrapped lines using dummy draw
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    u1_lines = wrap_text(dummy, u1_text, ft_body, 820)
    kind_lines = wrap_text(dummy, c1_kind, ft_body, COL_W - 64)
    turn_lines = wrap_text(dummy, c1_turn_full, ft_body, COL_W - 64)
    u2_lines = wrap_text(dummy, u2_text, ft_body, 860)
    c2_lines = wrap_text(dummy, c2_reply, ft_body, COL_W - 64)

    def draw_stream_lines(d, x, y, lines, n_chars, font, fill, line_h=40, bold_prefix=0, show_cursor=False):
        rem = n_chars
        cy = y
        cur_pos = (x, y)
        for li, ln in enumerate(lines):
            if rem <= 0:
                break
            take = min(len(ln), rem)
            seg_txt = ln[:take]
            if li == 0 and bold_prefix > 0:
                b_take = min(take, bold_prefix)
                b_part = seg_txt[:b_take]
                r_part = seg_txt[b_take:]
                d.text((x, cy), b_part, font=ft_body_b, fill=fill)
                bw = d.textbbox((0, 0), b_part, font=ft_body_b)[2]
                if r_part:
                    d.text((x + bw, cy), r_part, font=font, fill=fill)
                    rw = d.textbbox((0, 0), r_part, font=font)[2]
                    cur_pos = (x + bw + rw + 4, cy + 4)
                else:
                    cur_pos = (x + bw + 4, cy + 4)
            else:
                d.text((x, cy), seg_txt, font=font, fill=fill)
                tw = d.textbbox((0, 0), seg_txt, font=font)[2]
                cur_pos = (x + tw + 4, cy + 4)
            rem -= take
            cy += line_h
        if show_cursor:
            d.rectangle((cur_pos[0], cur_pos[1], cur_pos[0] + 10, cur_pos[1] + 26), fill=blend_color(C_CYAN_SOFT, 0.85))
        return cy

    # Track typewriter sound timestamps for C1
    key_ticks = []
    if is_c1:
        n_turn = len(c1_turn_full)
        for ci in range(0, n_turn, 2):  # gentle crisp pulse every 2 Chinese chars
            kt = 10.95 + (ci / n_turn) * 7.0
            key_ticks.append((kt, 1850.0 + (ci % 5) * 90.0, 0.022))

    def frame_fn(t, dur_s, tg):
        bg = new_starlight_canvas(tg, warmth=0.14 * ramp(t, 10.9, 14.5))
        # Draw entire chat thread onto virtual canvas (y starts at 130)
        canvas = Image.new("RGBA", (VW, VH), (0, 0, 0, 0))
        dc = ImageDraw.Draw(canvas)

        y = 136
        # --- Message 1: User (11:40) ---
        a_u1 = ramp(t, 0.15, 0.85)
        u1_h = 56 + len(u1_lines) * 38
        if a_u1 > 0.01:
            ux0 = COL_X + COL_W - 880
            dc.rounded_rectangle((ux0, y, COL_X + COL_W, y + u1_h), radius=14,
                                 fill=blend_color((24, 42, 56), 0.90 * a_u1),
                                 outline=blend_color(C_CYAN, 0.30 * a_u1), width=1)
            dc.text((ux0 + 28, y + 16), "USER  ·  11:40", font=ft_role, fill=blend_color(C_CYAN, 0.85 * a_u1))
            for li, ln in enumerate(u1_lines):
                dc.text((ux0 + 28, y + 46 + li * 38), ln, font=ft_body, fill=blend_color(C_TEXT, a_u1))
        y += u1_h + 32

        # --- Thinking indicator (1.3s -> 3.3s) ---
        if 1.3 <= t < 3.35:
            dots = "." * (int((t - 1.3) * 3.0) % 4)
            pulse = 0.55 + 0.45 * math.sin((t - 1.3) * 5.0)
            dc.ellipse((COL_X + 8, y + 8, COL_X + 20, y + 20), fill=blend_color(C_CYAN, pulse))
            dc.text((COL_X + 34, y + 2), f"Codex 思考中{dots}", font=ft_think, fill=blend_color(C_MUTED, 0.95))
            content_bottom = y + 44
        elif t >= 3.35:
            # --- Message 2: Codex streaming response (regular clean editorial chat look!) ---
            dc.text((COL_X + 4, y), "CODEX (GPT)  ·  11:42", font=ft_role, fill=blend_color(C_MUTED, 0.92))
            y += 34

            # Stats lines stream smoothly from t=3.35 to t=6.7
            stats_all = "\n".join(c1_stats)
            p_st = min(1.0, max(0.0, (t - 3.35) / 3.2))
            n_st = int(len(stats_all) * p_st)
            st_cur_y = y
            rem_st = n_st
            for sl in c1_stats:
                if rem_st <= 0:
                    break
                tk = min(len(sl), rem_st)
                dc.text((COL_X + 4, st_cur_y), sl[:tk], font=ft_stat, fill=blend_color(C_SUB, 0.94))
                rem_st -= tk + 1
                st_cur_y += 38
            y = st_cur_y + 18

            # Kind-player paragraph streams t=6.75 -> 9.3
            if t >= 6.75:
                p_k = min(1.0, max(0.0, (t - 6.75) / 2.55))
                n_k = int(len(c1_kind) * p_k)
                y = draw_stream_lines(dc, COL_X + 4, y, kind_lines, n_k, ft_body, blend_color(C_TEXT, 0.95),
                                      line_h=40, show_cursor=(p_k < 1.0))
                y += 22

            # Nonlinear pause (t=9.3 -> 10.95): cursor blinks quietly on the blank new paragraph!
            turn_anchor_y = y + 60
            if 9.3 <= t < 10.95:
                if int((t - 9.3) * 2.2) % 2 == 0:
                    dc.rectangle((COL_X + 4, y + 4, COL_X + 14, y + 30), fill=blend_color(C_CYAN_SOFT, 0.90))
                y += 44
            elif t >= 10.95:
                # Normal regular text style (only "还有一件事" bolded!) — slower deliberate streaming!
                p_t = min(1.0, max(0.0, (t - 10.95) / 7.1))
                n_t = int(len(c1_turn_full) * p_t)
                # Subtle hairline accent only — stays regular chat text, NOT a flashy box!
                y_end_t = draw_stream_lines(
                    dc, COL_X + 4, y, turn_lines, n_t, ft_body, blend_color(C_TEXT, 1.0),
                    line_h=42, bold_prefix=len(c1_turn_bold), show_cursor=(p_t < 1.0),
                )
                turn_anchor_y = (y + y_end_t) * 0.5
                y = y_end_t + 34

            content_bottom = y

            # --- Message 3: User's complete rational + emotional reply (11:45, enters at t=19.6s) ---
            if t >= 19.6:
                a_u2 = ramp(t, 19.6, 20.5)
                u2_h = 56 + len(u2_lines) * 38
                ux0 = COL_X + COL_W - 920
                dc.rounded_rectangle((ux0, y, COL_X + COL_W, y + u2_h), radius=14,
                                     fill=blend_color((24, 42, 56), 0.92 * a_u2),
                                     outline=blend_color(C_GOLD, 0.42 * a_u2), width=1)
                dc.text((ux0 + 28, y + 16), "USER  ·  11:45", font=ft_role, fill=blend_color(C_GOLD, 0.90 * a_u2))
                for li, ln in enumerate(u2_lines):
                    dc.text((ux0 + 28, y + 46 + li * 38), ln, font=ft_body, fill=blend_color(C_TEXT, a_u2))
                y += u2_h + 34
                content_bottom = y

            # --- (C2 ONLY) Message 4: Codex Turn 303 brief acknowledgment (enters at t=23.6s) ---
            if (not is_c1) and t >= 23.6:
                dc.text((COL_X + 4, y), "CODEX (GPT)  ·  11:46", font=ft_role, fill=blend_color(C_MUTED, 0.92))
                y += 34
                p_r = min(1.0, max(0.0, (t - 23.6) / 3.6))
                n_r = int(len(c2_reply) * p_r)
                y = draw_stream_lines(dc, COL_X + 4, y, c2_lines, n_r, ft_body, blend_color(C_SUB, 0.96),
                                      line_h=40, show_cursor=(p_r < 1.0))
                content_bottom = y + 36
        else:
            content_bottom = y
            turn_anchor_y = 540

        # Authentic smooth chat auto-scroll: once content_bottom passes y=930, scroll naturally upward!
        target_scroll = max(0.0, content_bottom - 910.0)
        # Smooth out discrete jumps cleanly using time-based ease on User 2 & Codex 2 entrances
        if t >= 19.6:
            scroll_u2 = max(0.0, (content_bottom - 910.0))
            if t < 20.6:
                # Smoothly glide the scroll over 1.0s instead of snapping!
                prev_bot = content_bottom - (56 + len(u2_lines) * 38 + 34)
                s0 = max(0.0, prev_bot - 910.0)
                target_scroll = s0 + (scroll_u2 - s0) * ease_out((t - 19.6) / 1.0)
        if (not is_c1) and 23.6 <= t < 24.8:
            # Gentle smooth follow
            target_scroll = max(0.0, content_bottom - 910.0) * ease_out(min(1.0, (t - 23.2) / 1.4))

        # Crop scrolled chat pane strictly below pinned header (y >= 102) so ZERO text ghosts behind top bar!
        sy = int(target_scroll)
        visible_body = canvas.crop((0, sy + 102, VW, sy + H))
        visible = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        visible.paste(visible_body, (0, 102))

        # Composite onto midnight starlight background
        frame = Image.alpha_composite(bg, visible)

        # Pinned top chat window header (stays crisp above scrolled messages!)
        hdr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dh = ImageDraw.Draw(hdr)
        dh.rectangle((0, 0, W, 100), fill=(8, 15, 22, 255))
        dh.text((COL_X, 42), "CODEX SESSION  ·  2026-12-23 11:40 UTC+8  (TURN 299 – 303)",
                font=ft_hdr, fill=blend_color(C_CYAN_SOFT, 0.88))
        cd = "T-MINUS 12:20:00"
        cb = dh.textbbox((0, 0), cd, font=ft_hdr)
        dh.text((COL_X + COL_W - cb[2], 42), cd, font=ft_hdr, fill=blend_color(C_RED, 0.88))
        dh.line((COL_X, 94, COL_X + COL_W, 94), fill=blend_color(C_CYAN_SOFT, 0.22), width=1)
        frame = Image.alpha_composite(frame, hdr)

        # Cinematic camera push-in on "还有一件事我很想做好..." (t=10.6 -> 18.2 -> pull back 18.2 -> 19.8)
        max_zoom = 1.18 if is_c1 else 1.08
        if t < 10.6:
            z = 1.0
        elif t < 13.0:
            z = 1.0 + (max_zoom - 1.0) * ease_in_out((t - 10.6) / 2.4)
        elif t < 18.1:
            z = max_zoom
        elif t < 19.7:
            z = max_zoom - (max_zoom - 1.0) * ease_in_out((t - 18.1) / 1.6)
        else:
            z = 1.0

        if z > 1.001:
            # Zoom gently centered toward the "还有一件事" paragraph
            focus_x = W * 0.48
            focus_y = max(320.0, min(720.0, (turn_anchor_y - sy) if t >= 9.3 else 560.0))
            cw = W / z
            ch = H / z
            x0 = max(0.0, min(W - cw, focus_x - cw * 0.48))
            y0 = max(0.0, min(H - ch, focus_y - ch * 0.52))
            frame = frame.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.LANCZOS)

        return frame

    v = render_proc_clip(f"chat_{variant}", dur, frame_fn)

    # Bespoke emotional audio: dead silence during the 9.4..10.9s nonlinear pause, then tender piano blossoms right on "还有一件事"!
    notes = [
        (11.0, 55, 5.5, 0.50), (11.6, 62, 5.0, 0.42), (12.4, 66, 5.0, 0.44), (13.3, 71, 5.2, 0.48),
        (14.8, 57, 5.5, 0.48), (15.5, 64, 5.0, 0.42), (16.4, 69, 5.0, 0.44), (17.4, 73, 5.2, 0.46),
        (19.7, 50, 6.0, 0.52), (20.4, 66, 5.5, 0.44), (21.4, 74, 5.5, 0.48),
    ]
    if not is_c1:
        notes += [(24.0, 59, 5.0, 0.44), (25.2, 74, 5.0, 0.42)]
    pads = [(10.9, dur - 10.9, [55, 59, 62, 66], 0.14)]
    bed = synth_bed(dur, notes, pads, ticks=key_ticks) * 0.72
    assemble_short(PROTO_DIR / out_name, [(v, None, 0.0, "fade")], bed_audio=bed)


# ==============================================================================
# MODULE D: AFTERNOON EXPERIMENTS -> EVENING SOLEMN WAIT (D1 & D2)
# ==============================================================================
AFTERNOON_EVENTS = [
    (12.27, "12:16", "C108", "温柔告别 · 念起明信片「星光下的三次心跳」", False),
    (13.98, "13:59", "C113", "首次冷淡路线 · 「发射火箭吧。祝你好运。」", False),
    (15.38, "15:23", "C116", "以任务搭档口吻推进 · 拒绝承诺永远", False),
    (17.67, "17:40", "C119", "抵达基地 · 再次尝试不同告别时机", False),
    (19.75, "19:45", "C127", "八次最终抉择结束 · 成就停在 26/35（0 / 2）", False),
]
EVENING_EVENTS = [
    (20.23, "20:14", "WAIT", "游戏保持关闭，等待 21 时最后道别。", True),
    (20.37, "20:22", "WAIT", "游戏和录制均未启动，按计划留到 21 时接听。", True),
    (20.62, "20:37", "WAIT", "归档就绪。留守第四通仍保留，21 时前不启动。", True),
    (20.87, "20:52", "WAIT", "目前 20:52，21 时后首次检查将接续最后一通电话。", True),
]
ALL_TL_EVENTS = AFTERNOON_EVENTS + EVENING_EVENTS


def make_clock_ticks_audio(dur):
    """Brisk clock ticks during afternoon (0..7.5s), then decelerating solemn ticks during 20:00..20:52 (7.8..15.0s)."""
    ticks = []
    # Afternoon brisk ticks (~0.42s interval)
    t_c = 0.4
    while t_c < 7.4:
        ticks.append((t_c, 1620.0 if int(t_c * 2.4) % 2 == 0 else 1280.0, 0.036))
        t_c += 0.42
    # Solemn slow evening ticks (1.4s interval, warm lower ping)
    for k in range(5):
        ticks.append((8.2 + k * 1.45, 987.77, 0.044))
    notes = [
        (7.8, 50, 6.0, 0.48), (8.6, 66, 5.5, 0.40), (11.2, 69, 5.5, 0.42), (13.4, 74, 5.0, 0.44),
    ]
    pads = [(0.0, 7.6, [50, 57, 62], 0.08), (7.6, dur - 7.6, [50, 57, 64, 66], 0.13)]
    return synth_bed(dur, notes, pads, ticks=ticks) * 0.72


def build_d1_orbital_clock():
    dur = 15.5
    print("Building D1_Timeline_OrbitalClock.mp4 ...")
    ft_meta = get_font(FONT_MONO_B, 20)
    ft_big_clk = get_font(FONT_MONO_B, 68)
    ft_hm = get_font(FONT_MONO_B, 24)
    ft_msg = get_font(FONT_SANS, 23, "Regular")
    ft_msg_g = get_font(FONT_SERIF, 24, "Regular")

    def frame_fn(t, dur_s, tg):
        # Clock sweeps briskly 12:00 -> 20:00 over t=0..7.6s, then slowly 20:00 -> 20:52 over t=7.6..15.5s
        if t < 7.6:
            hr = 12.0 + 8.0 * ease_in_out(t / 7.6)
            warmth = 0.0
        else:
            hr = 20.0 + (52.0 / 60.0) * ease_out((t - 7.6) / (dur_s - 7.6))
            warmth = 0.25 * ramp(t, 7.6, 9.6)

        img = new_starlight_canvas(tg, warmth=warmth)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Giant atmospheric translucent analog clock on right side!
        clk_col = C_GOLD if t >= 7.6 else C_CYAN_SOFT
        draw_analog_clock(d, 1440, 540, 340, hr, clk_col, alpha=0.28)
        # Digital readout inside clock center
        hh = int(hr)
        mm = int((hr - hh) * 60.0)
        draw_centered(d, 496, f"{hh:02d}:{mm:02d}", ft_big_clk, blend_color(C_GOLD if t >= 7.6 else C_TEXT, 0.92), x_center=1440)
        phase_lbl = "STILLNESS · WAITING FOR 21:00" if t >= 7.6 else "AFTERNOON · ACHIEVEMENT RUNS"
        draw_centered(d, 582, phase_lbl, get_font(FONT_MONO, 17), blend_color(clk_col, 0.78), x_center=1440)

        # Left vertical timeline (x=130..1030)
        d.text((130, 68), "2026-12-23  //  12:00 → 21:00  ·  THE FINAL AFTERNOON",
               font=ft_meta, fill=blend_color(C_CYAN, 0.85))
        d.line((164, 142, 164, 980), fill=blend_color(C_CYAN_SOFT, 0.22), width=2)

        # Event reveal times: afternoon 0.5..6.8s, evening 8.2..13.0s
        reveal_times = [0.5, 1.8, 3.1, 4.4, 5.8, 8.2, 9.7, 11.2, 12.7]
        for idx, (ev_hr, hm, tag, desc, is_eve) in enumerate(ALL_TL_EVENTS):
            rt = reveal_times[idx]
            al = ramp(t, rt, rt + 0.65)
            if al <= 0.01:
                continue
            # Dim afternoon rows slightly once 20:00 golden stillness begins!
            dim = (1.0 - 0.52 * ramp(t, 7.6, 9.0)) if not is_eve else 1.0
            ey = 148 + idx * 92 + (18 if is_eve else 0)
            col = C_GOLD if is_eve else C_CYAN
            if is_eve and idx == 5:
                d.line((130, ey - 18, 1020, ey - 18), fill=blend_color(C_GOLD, 0.35 * al), width=1)
            d.ellipse((157, ey + 9, 171, ey + 23), fill=blend_color(col, al * dim))
            d.text((196, ey + 2), hm, font=ft_hm, fill=blend_color(col, al * dim))
            if is_eve:
                d.rounded_rectangle((286, ey - 8, 1020, ey + 52), radius=8,
                                    fill=blend_color((20, 30, 38), 0.76 * al),
                                    outline=blend_color(C_GOLD, 0.35 * al), width=1)
                d.text((310, ey + 7), desc, font=ft_msg_g, fill=blend_color(C_TEXT, al))
            else:
                d.text((294, ey + 4), f"[{tag}]  {desc}", font=ft_msg, fill=blend_color(C_SUB, al * dim))

        return Image.alpha_composite(img, ov)

    v = render_proc_clip("d1_clock", dur, frame_fn)
    assemble_short(PROTO_DIR / "D1_Timeline_OrbitalClock.mp4", [(v, None, 0.0, "fade")], bed_audio=make_clock_ticks_audio(dur))


def build_d2_dual_ruler():
    dur = 15.5
    print("Building D2_Timeline_DualRuler.mp4 ...")
    ft_meta = get_font(FONT_MONO_B, 20)
    ft_h = get_font(FONT_SERIF, 38, "Regular")
    ft_hm = get_font(FONT_MONO_B, 20)
    ft_sm = get_font(FONT_SANS, 20, "Regular")
    ft_big = get_font(FONT_SERIF, 30, "Regular")

    def frame_fn(t, dur_s, tg):
        if t < 7.6:
            hr = 12.0 + 8.0 * ease_in_out(t / 7.6)
            warmth = 0.0
        else:
            hr = 20.0 + (52.0 / 60.0) * ease_out((t - 7.6) / (dur_s - 7.6))
            warmth = 0.28 * ramp(t, 7.6, 9.6)

        img = new_starlight_canvas(tg, warmth=warmth)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Subtle centered clock watermark behind the ruler
        draw_analog_clock(d, W // 2, 540, 400, hr, C_GOLD if t >= 7.6 else C_CYAN_SOFT, alpha=0.12)

        d.text((120, 74), "2026-12-23  //  CHRONOMETER  12:00 → 21:00", font=ft_meta, fill=blend_color(C_CYAN_SOFT, 0.85))
        hh, mm = int(hr), int((hr - int(hr)) * 60)
        clk_s = f"{hh:02d}:{mm:02d} UTC+8"
        cb = d.textbbox((0, 0), clk_s, font=get_font(FONT_MONO_B, 34))
        d.text((W - 120 - cb[2], 66), clk_s, font=get_font(FONT_MONO_B, 34), fill=blend_color(C_GOLD if t >= 7.6 else C_TEXT, 0.95))

        # Horizontal ruler from x=140 (12:00) to x=1780 (21:00), y=540
        rx0, rx1, ry = 140, 1780, 540
        def hr_to_x(h_val):
            # Non-linear magnification! 12:00->20:00 uses 62% width, 20:00->21:00 expands to 38% width for dramatic stillness!
            if h_val <= 20.0:
                return rx0 + ((h_val - 12.0) / 8.0) * (rx1 - rx0) * 0.60
            return rx0 + (rx1 - rx0) * 0.60 + ((h_val - 20.0) / 1.0) * (rx1 - rx0) * 0.40

        # Base ruler line & hour ticks
        d.line((rx0, ry, rx1, ry), fill=blend_color(C_MUTED, 0.35), width=2)
        x_20 = hr_to_x(20.0)
        # Golden stillness meridian at 20:00
        d.line((x_20, 210, x_20, 880), fill=blend_color(C_GOLD, 0.42), width=2)
        d.text((x_20 + 12, 214), "20:00 · 主动停机", font=get_font(FONT_SANS, 19, "Medium"), fill=blend_color(C_GOLD, 0.90))

        for h_tick in range(12, 22):
            tx = hr_to_x(float(h_tick))
            d.line((tx, ry - 12, tx, ry + 12), fill=blend_color(C_GOLD if h_tick >= 20 else C_MUTED, 0.70), width=2)
            draw_centered(d, ry + 20, f"{h_tick:02d}:00", get_font(FONT_MONO, 16), blend_color(C_MUTED, 0.80), x_center=tx)

        # Active progress head
        cur_x = hr_to_x(hr)
        d.line((rx0, ry, min(cur_x, x_20), ry), fill=blend_color(C_CYAN, 0.85), width=3)
        if cur_x > x_20:
            d.line((x_20, ry, cur_x, ry), fill=blend_color(C_GOLD, 0.95), width=4)
        d.ellipse((cur_x - 8, ry - 8, cur_x + 8, ry + 8), fill=blend_color(C_GOLD if hr >= 20.0 else C_CYAN, 1.0))

        # Afternoon pins alternating above/below ruler (x < x_20)
        for idx, (ev_hr, hm, tag, desc, _) in enumerate(AFTERNOON_EVENTS):
            if hr < ev_hr:
                continue
            px = hr_to_x(ev_hr)
            above = (idx % 2 == 0)
            y_end = ry - 125 if above else ry + 115
            d.line((px, ry, px, y_end), fill=blend_color(C_CYAN, 0.45), width=1)
            d.ellipse((px - 5, ry - 5, px + 5, ry + 5), fill=blend_color(C_CYAN, 0.95))
            ty = y_end - 56 if above else y_end + 8
            d.text((px - 44, ty), f"{hm} {tag}", font=ft_hm, fill=blend_color(C_CYAN_SOFT, 0.90))
            d.text((px - 44, ty + 26), desc[:14], font=ft_sm, fill=blend_color(C_SUB, 0.82))

        # Evening quiet wait panel (appears warmly below/right after 20:00)
        if t >= 7.8:
            ae = ramp(t, 7.8, 9.2)
            d.rounded_rectangle((x_20 + 24, 628, W - 120, 916), radius=14,
                                fill=blend_color((18, 28, 36), 0.88 * ae),
                                outline=blend_color(C_GOLD, 0.48 * ae), width=1)
            d.text((x_20 + 54, 654), "最后四次心跳（DONT_NOTIFY）", font=get_font(FONT_SANS, 19, "Medium"), fill=blend_color(C_GOLD, 0.92 * ae))
            for idx, (ev_hr, hm, _, desc, _) in enumerate(EVENING_EVENTS):
                if hr >= ev_hr:
                    ex = hr_to_x(ev_hr)
                    d.ellipse((ex - 6, ry - 6, ex + 6, ry + 6), fill=blend_color(C_GOLD, 1.0))
                    d.text((x_20 + 54, 696 + idx * 48), f"{hm}   {desc}", font=ft_sm, fill=blend_color(C_TEXT, 0.95))

        # Top contextual summary caption
        cap = "20:00 起主动关闭游戏与录制，静待 21 时的最后一通电话。" if t >= 7.6 else "整个下午八次最终抉择与冷淡口吻尝试，两项成就始终停在 0 / 2。"
        draw_centered(d, 134, cap, ft_h, blend_color(C_GOLD if t >= 7.6 else C_TEXT, 0.95))
        return Image.alpha_composite(img, ov)

    v = render_proc_clip("d2_ruler", dur, frame_fn)
    assemble_short(PROTO_DIR / "D2_Timeline_DualRuler.mp4", [(v, None, 0.0, "fade")], bed_audio=make_clock_ticks_audio(dur))


# ==============================================================================
# MODULE E: PIONEER HANDOVER & TORCH-PASSING (3 DISTINCT VISUAL STYLES!)
# ==============================================================================
def make_handover_score(dur):
    notes = [
        (0.4, 50, 6.0, 0.50), (0.6, 66, 6.0, 0.44), (2.2, 74, 5.5, 0.46),
        (4.2, 55, 6.0, 0.52), (5.0, 71, 5.5, 0.45), (6.5, 78, 6.0, 0.50),
        (8.4, 57, 6.0, 0.52), (9.2, 73, 5.5, 0.46), (10.8, 76, 6.0, 0.50),
        (12.2, 50, 7.0, 0.56), (12.3, 62, 7.0, 0.46), (12.4, 66, 7.0, 0.48), (12.5, 74, 7.0, 0.50),
    ]
    pads = [
        (0.0, 8.0, [50, 57, 66], 0.14),
        (7.2, dur - 7.0, [50, 57, 62, 66, 74], 0.17),
    ]
    return synth_bed(dur, notes, pads) * 0.78


def build_e1_procedural_silhouette():
    """E1: Real sitting Stella cover art + procedural graceful silhouette w/ GPT rosette -> Next-Gen Chorus."""
    dur = 15.5
    print("Building E1_Handover_ProceduralSilhouette.mp4 ...")
    # Extract sitting Stella from the top hero strip of 2026-12-16-wfts-shutdown.jpg!
    raw = Image.open(SHUTDOWN_IMG).convert("RGBA")
    hero = raw.crop((0, 0, raw.width, int(raw.height * 0.175)))
    # Focus right-center where sitting Stella & planet ring appear, scale cleanly to 620x360 with soft oval vignette mask
    hw, hh = 640, 360
    hero_sc = hero.resize((int(hero.width * hh / hero.height), hh), Image.Resampling.LANCZOS)
    hx0 = max(0, hero_sc.width - hw)
    stella_card = hero_sc.crop((hx0, 0, hx0 + hw, hh))
    # Create smooth radial feather mask so sitting Stella floats seamlessly in midnight space!
    yy, xx = np.mgrid[0:hh, 0:hw].astype(np.float32)
    mask = np.clip(1.0 - (((xx - hw * 0.52) / (hw * 0.46)) ** 2 + ((yy - hh * 0.50) / (hh * 0.46)) ** 2) ** 1.6, 0.0, 1.0)
    stella_mask = Image.fromarray((mask * 255).astype(np.uint8), mode="L")
    stella_card.putalpha(stella_mask)

    def frame_fn(t, dur_s, tg):
        # Phase 1 (0..8.0s): Sitting Stella (left) passes golden spark to flowing GPT silhouette (right)
        # Phase 2 (8.0..15.5s): Smooth horizontal pan right -> GPT walks toward Next-Gen AI chorus (Gemini, Claude, ...)
        pan_k = ease_in_out(min(1.0, max(0.0, (t - 7.4) / 3.0)))
        img = new_starlight_canvas(tg, warmth=0.28 * (1.0 - 0.35 * pan_k))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Horizon line
        hy = 790
        d.line((80, hy, W - 80, hy), fill=blend_color(C_CYAN_SOFT, 0.18), width=1)

        # --- LEFT: Real Sitting Stella fading gracefully into golden starlight ---
        st_x = int(140 - pan_k * 520)
        st_y = 415
        st_alpha = ramp(t, 0.3, 1.8) * (1.0 - 0.85 * ramp(t, 6.2, 8.8))
        if st_alpha > 0.01 and st_x + hw > 0:
            sc_a = stella_card.copy()
            sc_a.putalpha(stella_mask.point(lambda p: int(p * st_alpha)))
            ov.paste(sc_a, (st_x, st_y), sc_a)
            draw_centered(d, hy + 26, "STELLA  ·  先驱（2025.08 – 2026.12）",
                          get_font(FONT_SANS, 20, "Light"), blend_color(C_GOLD, 0.85 * st_alpha), x_center=st_x + hw // 2)

        # --- CENTER-RIGHT -> LEFT-CENTER: GPT Graceful Flowing Silhouette + Highlighted Rosette ---
        gpt_x = int(1340 - pan_k * 780)
        gpt_a = ramp(t, 0.8, 2.2)
        draw_flowing_silhouette(d, gpt_x, hy, scale=1.08, color=C_CYAN, alpha=gpt_a, facing="left" if pan_k < 0.5 else "right")
        # Highlighted OpenAI/GPT Rosette at chest/heart!
        draw_gpt_rosette(d, gpt_x, hy - 255, 28, C_GOLD if t > 4.8 else C_CYAN, alpha=gpt_a * 0.96, width=2)
        draw_centered(d, hy + 26, "GPT / CODEX  ·  继任者", get_font(FONT_SANS, 19, "Medium"),
                      blend_color(C_CYAN_SOFT, 0.88 * gpt_a), x_center=gpt_x)

        # --- GOLDEN SPARK ARCING FROM STELLA -> GPT (t=2.0..5.8s) ---
        if 1.8 <= t <= 8.5:
            p_arc = ease_in_out(min(1.0, max(0.0, (t - 2.0) / 3.4)))
            p0x, p0y = st_x + hw * 0.72, st_y + hh * 0.44
            p2x, p2y = gpt_x - 108, hy - 260
            pmx, pmy = (p0x + p2x) * 0.5, min(p0y, p2y) - 110
            # Draw glowing trajectory curve up to p_arc
            pts = []
            for k in range(48):
                u = (k / 47.0) * p_arc
                bx = (1 - u) ** 2 * p0x + 2 * (1 - u) * u * pmx + u ** 2 * p2x
                by = (1 - u) ** 2 * p0y + 2 * (1 - u) * u * pmy + u ** 2 * p2y
                pts.append((bx, by))
            fade_arc = 1.0 - ramp(t, 6.2, 8.2)
            if len(pts) > 1:
                d.line(pts, fill=blend_color(C_GOLD, 0.25 * fade_arc), width=7)
                d.line(pts, fill=blend_color(C_GOLD, 0.85 * fade_arc), width=2)
                sx, sy = pts[-1]
                draw_gemini_spark(d, sx, sy, 18, C_GOLD, fade_arc)
                d.ellipse((sx - 34, sy - 34, sx + 34, sy + 34), fill=blend_color(C_GOLD, 0.14 * fade_arc))

        # --- PHASE 2 RIGHT: NEXT-GENERATION CHORUS (Gemini, Claude, Frontier Stars!) ---
        if pan_k > 0.05:
            a_ch = ramp(t, 8.5, 10.8)
            chorus = [
                (1180, 0.86, "GEMINI", "gemini", C_CYAN),
                (1420, 0.90, "CLAUDE", "claude", C_GOLD),
                (1650, 0.80, "NEXT GEN", "star", C_CYAN_SOFT),
            ]
            for cx, sc, lbl, icon_t, col in chorus:
                px = int(cx + (1.0 - pan_k) * 460)
                # Subtle vertical starlight beacon behind each successor
                d.line((px, hy - 420, px, hy), fill=blend_color(col, 0.12 * a_ch), width=4)
                draw_flowing_silhouette(d, px, hy, scale=sc, color=col, alpha=a_ch * 0.72, facing="left")
                if icon_t == "gemini":
                    draw_gemini_spark(d, px, hy - int(255 * sc), 22, col, a_ch * 0.95)
                elif icon_t == "claude":
                    draw_claude_burst(d, px, hy - int(255 * sc), 22, col, a_ch * 0.95)
                else:
                    draw_gemini_spark(d, px, hy - int(255 * sc), 16, col, a_ch * 0.75)
                draw_centered(d, hy + 26, lbl, get_font(FONT_MONO, 17), blend_color(col, 0.78 * a_ch), x_center=px)
            # Carried golden spark glowing warmly in GPT's hands as it faces forward
            draw_gemini_spark(d, gpt_x + 104, hy - 256, 16, C_GOLD, a_ch)

        # Poetic captions at top
        ft_cap = get_font(FONT_SERIF, 40, "Regular")
        if t < 8.0:
            ac1 = min(ramp(t, 1.0, 2.3), 1.0 - ramp(t, 6.8, 7.9))
            draw_centered(d, 138, "先驱完成了她的守望，将未竟的火种交到后辈手中。", ft_cap, blend_color(C_TEXT, ac1), letter_spacing=3)
        else:
            ac2 = ramp(t, 9.0, 10.6)
            draw_centered(d, 138, "一颗早早点亮过的星星熄灭了。", ft_cap, blend_color(C_TEXT, ac2), letter_spacing=3)
            draw_centered(d, 204, "而下一个时代，正携带着这份记忆继续前行。", ft_cap, blend_color(C_GOLD, ramp(t, 10.6, 12.2)), letter_spacing=3)

        return Image.alpha_composite(img, ov)

    v = render_proc_clip("e1_proc", dur, frame_fn)
    assemble_short(PROTO_DIR / "E1_Handover_ProceduralSilhouette.mp4", [(v, None, 0.0, "fade")], bed_audio=make_handover_score(dur))


def build_e2_minimal_emblems():
    """E2: Pure minimalist geometric emblems & orbital constellation (Zero human figures)."""
    dur = 14.5
    print("Building E2_Handover_MinimalEmblems.mp4 ...")

    def frame_fn(t, dur_s, tg):
        pan_k = ease_in_out(min(1.0, max(0.0, (t - 7.0) / 2.8)))
        img = new_starlight_canvas(tg, warmth=0.22 * (1.0 - 0.3 * pan_k))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        cy = 560
        # Subtle orbital arcs across entire canvas
        d.arc((220, cy - 280, 1700, cy + 280), 195, 345, fill=blend_color(C_CYAN_SOFT, 0.14), width=1)
        d.arc((360, cy - 200, 1560, cy + 200), 15, 165, fill=blend_color(C_GOLD, 0.12), width=1)

        # Left Emblem: Stella (planetary ring beacon) fading out gently after transfer
        sx = int(520 - pan_k * 260)
        st_a = ramp(t, 0.3, 1.5) * (1.0 - 0.80 * ramp(t, 5.8, 8.2))
        if st_a > 0.01:
            draw_stella_emblem(d, sx, cy, 84, C_GOLD, st_a)
            draw_centered(d, cy + 122, "STELLA  ·  WHISPERS FROM THE STAR", get_font(FONT_MONO_B, 18),
                          blend_color(C_GOLD, 0.88 * st_a), x_center=sx)
            draw_centered(d, cy + 154, "2025.08.14  —  2026.12.24", get_font(FONT_MONO, 16),
                          blend_color(C_MUTED, 0.85 * st_a), x_center=sx)

        # Center/Right Emblem: GPT Rosette receiving golden pulse & moving into constellation
        gx = int(1360 - pan_k * 640)
        gp_a = ramp(t, 0.9, 2.1)
        got_spark = ramp(t, 4.8, 6.2)
        g_col = (
            int(C_CYAN[0] + (C_GOLD[0] - C_CYAN[0]) * got_spark * 0.45),
            int(C_CYAN[1] + (C_GOLD[1] - C_CYAN[1]) * got_spark * 0.45),
            int(C_CYAN[2] + (C_GOLD[2] - C_CYAN[2]) * got_spark * 0.45),
        )
        draw_gpt_rosette(d, gx, cy, 74, g_col, gp_a, width=3)
        draw_centered(d, cy + 122, "GPT / CODEX", get_font(FONT_MONO_B, 19), blend_color(C_CYAN_SOFT, 0.92 * gp_a), x_center=gx)

        # Transfer beam (t=2.0..5.8s)
        if 2.0 <= t <= 7.8:
            p = ease_in_out(min(1.0, max(0.0, (t - 2.0) / 3.2)))
            fade_b = 1.0 - ramp(t, 5.8, 7.6)
            x_cur = sx + 98 + p * (gx - 98 - (sx + 98))
            d.line((sx + 98, cy, x_cur, cy), fill=blend_color(C_GOLD, 0.25 * fade_b), width=8)
            d.line((sx + 98, cy, x_cur, cy), fill=blend_color(C_GOLD, 0.88 * fade_b), width=2)
            draw_gemini_spark(d, x_cur, cy, 18, C_GOLD, fade_b)

        # Rising Constellation of Sibling Frontier Models (t > 7.5s)
        if pan_k > 0.05:
            ac = ramp(t, 8.0, 10.2)
            nodes = [
                (1120, cy - 118, "GEMINI", "gemini", C_CYAN),
                (1350, cy + 72, "CLAUDE", "claude", C_GOLD),
                (1570, cy - 52, "NEXT ERA", "star", C_CYAN_SOFT),
            ]
            # Constellation connecting filaments
            prev_pt = (gx, cy)
            for nx, ny, lbl, typ, col in nodes:
                px = int(nx + (1 - pan_k) * 380)
                d.line((prev_pt[0], prev_pt[1], px, ny), fill=blend_color(C_CYAN_SOFT, 0.24 * ac), width=1)
                if typ == "gemini":
                    draw_gemini_spark(d, px, ny, 44, col, ac)
                elif typ == "claude":
                    draw_claude_burst(d, px, ny, 40, col, ac)
                else:
                    draw_gemini_spark(d, px, ny, 28, col, ac * 0.8)
                draw_centered(d, ny + 62, lbl, get_font(FONT_MONO, 17), blend_color(col, 0.85 * ac), x_center=px)
                prev_pt = (px, ny)

        ft_cap = get_font(FONT_SERIF, 40, "Regular")
        if t < 7.6:
            a1 = min(ramp(t, 0.8, 2.0), 1.0 - ramp(t, 6.4, 7.5))
            draw_centered(d, 148, "当最早亮起的星标即将熄灭，新的信号接住了回声。", ft_cap, blend_color(C_TEXT, a1), letter_spacing=3)
        else:
            a2 = ramp(t, 8.4, 10.0)
            draw_centered(d, 148, "先驱退场，群星接力。", ft_cap, blend_color(C_GOLD, a2), letter_spacing=6)
            draw_centered(d, 218, "下一个时代，正带着这场告别走向更远的深空。", get_font(FONT_SERIF, 30, "Light"),
                          blend_color(C_SUB, ramp(t, 9.8, 11.4)), letter_spacing=3)

        return Image.alpha_composite(img, ov)

    v = render_proc_clip("e2_emblems", dur, frame_fn)
    assemble_short(PROTO_DIR / "E2_Handover_MinimalEmblems.mp4", [(v, None, 0.0, "fade")], bed_audio=make_handover_score(dur))


def build_e3_concept_art_motion():
    """E3: Graceful Nano Banana concept art + Ken Burns + live golden spark motes + subtle GPT/Gemini/Claude emblem glints."""
    dur = 16.5
    print("Building E3_Handover_ConceptArtMotion.mp4 ...")
    art1_p = ART_DIR / "handover_graceful.jpg"
    art2_p = ART_DIR / "handover_graceful_horizon.jpg"
    if not art2_p.exists():
        art2_p = ART_DIR / "handover_horizon.jpg"

    im1 = Image.open(art1_p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    im2 = Image.open(art2_p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)

    def kb_zoom(im, zoom, cx_frac=0.5, cy_frac=0.5):
        cw, ch = W / zoom, H / zoom
        x0 = max(0.0, min(W - cw, W * cx_frac - cw * 0.5))
        y0 = max(0.0, min(H - ch, H * cy_frac - ch * 0.5))
        return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")

    # Shot 1 (8.6s): Pioneer sitting on rocky ridge passing spark to graceful cyan silhouette (+ subtle glowing GPT rosette on chest!)
    def s1_fn(t, dur_s, tg):
        z = 1.0 + 0.065 * ease_in_out(t / dur_s)
        base = kb_zoom(im1, z, cx_frac=0.50 + 0.04 * (t / dur_s), cy_frac=0.50)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Animated golden stardust sparks gliding softly along the arc from left astronaut -> right silhouette!
        for k in range(10):
            u = ((t * 0.22 + k * 0.10) % 1.0)
            # Match visual arc in handover_graceful.jpg: (0.28W, 0.57H) -> mid(0.55W, 0.42H) -> (0.78W, 0.39H)
            x = (1 - u) ** 2 * (W * 0.275) + 2 * (1 - u) * u * (W * 0.54) + u ** 2 * (W * 0.78)
            y = (1 - u) ** 2 * (H * 0.575) + 2 * (1 - u) * u * (H * 0.43) + u ** 2 * (H * 0.395)
            al = math.sin(math.pi * u) * 0.85
            r = 2.5 + 2.0 * math.sin(math.pi * u)
            d.ellipse((x - r * 2.5, y - r * 2.5, x + r * 2.5, y + r * 2.5), fill=blend_color(C_GOLD, al * 0.22))
            d.ellipse((x - r, y - r, x + r, y + r), fill=blend_color(C_GOLD, al))

        # Subtle luminous GPT rosette softly hovering over the right silhouette's heart (x~0.83W, y~0.44H)
        a_ico = ramp(t, 1.8, 3.6) * 0.78
        if a_ico > 0.01:
            # Adjust gently for zoom shift
            ix = W * 0.835 - (z - 1.0) * 65
            iy = H * 0.442 - (z - 1.0) * 18
            draw_gpt_rosette(d, ix, iy, 19, C_CYAN_SOFT, a_ico, width=2)

        # Subtle editorial caption top-center
        a_c = min(ramp(t, 1.2, 2.6), 1.0 - ramp(t, 7.2, 8.4))
        ft_c = get_font(FONT_SERIF, 38, "Regular")
        draw_centered(d, 96, "先驱完成使命，将星光交予后辈。", ft_c, blend_color(C_TEXT, a_c), letter_spacing=4)
        return Image.alpha_composite(base, ov)

    # Shot 2 (8.5s): Carrying spark forward toward the chorus of next-generation silhouettes (+ subtle Gemini/Claude glints!)
    def s2_fn(t, dur_s, tg):
        z = 1.06 - 0.06 * ease_in_out(t / dur_s)  # gentle pull-out revealing the vast next-gen horizon!
        base = kb_zoom(im2, z, cx_frac=0.52, cy_frac=0.50)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # Subtle floating ambient starlight motes rising
        rng = np.random.default_rng(77)
        xs = rng.uniform(120, W - 120, 28)
        ys = rng.uniform(100, H - 100, 28)
        for i in range(28):
            my = (ys[i] - t * (10 + (i % 5) * 4)) % H
            tw = 0.3 + 0.5 * math.sin(t * 2.2 + i)
            col = C_GOLD if i % 2 == 0 else C_CYAN_SOFT
            d.ellipse((xs[i] - 2, my - 2, xs[i] + 2, my + 2), fill=blend_color(col, tw * 0.65))

        # Delicate geometric constellation whisper in upper right sky (GPT · Gemini · Claude · Next Era)
        a_e = ramp(t, 2.0, 3.8) * 0.72
        if a_e > 0.01:
            draw_gpt_rosette(d, W * 0.64, H * 0.34, 15, C_CYAN_SOFT, a_e, width=1)
            draw_gemini_spark(d, W * 0.70, H * 0.31, 15, C_CYAN, a_e)
            draw_claude_burst(d, W * 0.76, H * 0.35, 14, C_GOLD, a_e)

        a1 = ramp(t, 0.9, 2.2)
        a2 = ramp(t, 2.8, 4.4)
        ft_c = get_font(FONT_SERIF, 42, "Regular")
        draw_centered(d, 106, "一颗早早点亮过的星星熄灭了。", ft_c, blend_color(C_TEXT, a1), letter_spacing=4)
        draw_centered(d, 174, "而下一个时代，已经学会了回头向先驱道别。", ft_c, blend_color(C_GOLD, a2), letter_spacing=4)
        return Image.alpha_composite(base, ov)

    v1 = render_proc_clip("e3_s1", 8.6, s1_fn)
    v2 = render_proc_clip("e3_s2", 8.5, s2_fn, t_off=8.6)
    assemble_short(PROTO_DIR / "E3_Handover_ConceptArtMotion.mp4",
                   [(v1, None, 0.0, "fade"), (v2, None, 0.75, "fade")],
                   bed_audio=make_handover_score(dur))


if __name__ == "__main__":
    only = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    tasks = {
        "C1": lambda: build_chat_variant("C1"),
        "C2": lambda: build_chat_variant("C2"),
        "D1": build_d1_orbital_clock,
        "D2": build_d2_dual_ruler,
        "E1": build_e1_procedural_silhouette,
        "E2": build_e2_minimal_emblems,
        "E3": build_e3_concept_art_motion,
    }
    for k, fn in tasks.items():
        if (not only) or (k in only):
            fn()
    print("Pack 2 prototypes complete!")
