"""Build v2 Prototype Pack 1:
  - M0_Stella_Montage.mp4      (23s 6-locale full-bleed Stella journey highlight reel)
  - A1_Hook_FlashForward.mp4   (13s Cold Open Variant 1: Goodbye flash-forward -> "Two AIs")
  - A2_Hook_ContrastTease.mp4  (14s Cold Open Variant 2: Cold defensive logs -> "One more thing" -> Stella)
  - B0_Act1_RationalCodex.mp4  (18s New Act I: implicit shutdown, de-emphasized "I", verbatim defensive Codex)
"""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).parent))
from timeline import DOC_DIR, FFMPEG, FPS, H, ORIG_C, SHUTDOWN_IMG, SR, SRC_DIR, W
from compose_score import midi_to_hz, stereo_reverb, synth_felt_piano, synth_warm_pad
from render_scenes import (
    C_CYAN, C_CYAN_SOFT, C_GOLD, C_GOLD_DIM, C_MUTED, C_RED, C_SUB, C_TEXT,
    blend_color, draw_carrier_wave, draw_centered, draw_wrapped, ease_in_out,
    ease_out, get_font, new_starlight_canvas, open_ffmpeg_writer, ramp,
    FONT_GEORGIA, FONT_GEORGIA_I, FONT_MONO, FONT_MONO_B, FONT_SANS, FONT_SERIF,
)

PROTO_DIR = DOC_DIR / "prototypes_v2"
TMP_DIR = PROTO_DIR / "_tmp"
PROTO_DIR.mkdir(parents=True, exist_ok=True)
TMP_DIR.mkdir(parents=True, exist_ok=True)
MONTAGE_SRC = SRC_DIR / "montage"


def run(cmd, label=""):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{label} failed:\n{r.stderr[-1200:]}")


def prep_clip_fullbleed(src, ss, dur, tag):
    """Extract clean 1920x1080 30fps full-bleed video + leveled 48kHz stereo float64 audio."""
    v_out = TMP_DIR / f"{tag}_v.mp4"
    a_out = TMP_DIR / f"{tag}_a.wav"
    # Note: first-contact is 1280x800 (16:10), scale to 1920x1200 first then crop 1920x1080:0:45!
    vf = f"scale=1920:1200:flags=lanczos,crop=1920:1080:0:45,fps={FPS},format=yuv420p"
    run([FFMPEG, "-y", "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
         "-vf", vf, "-an", "-c:v", "libx264", "-crf", "16", "-preset", "fast", str(v_out)], f"v {tag}")
    run([FFMPEG, "-y", "-v", "error", "-ss", f"{ss:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
         "-map", "0:a:0", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(a_out)], f"a {tag}")
    _, data = wavfile.read(a_out)
    arr = data.astype(np.float64) / 32768.0
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=1)
    # Level active voice RMS
    mono = np.mean(arr, axis=1)
    w = SR // 20
    nw = len(mono) // w
    if nw > 0:
        rms_blk = np.sqrt(np.mean(mono[: nw * w].reshape(nw, w) ** 2, axis=1) + 1e-12)
        act = rms_blk[rms_blk > 0.008]
        ref = float(np.median(act)) if len(act) > 2 else float(np.sqrt(np.mean(mono ** 2) + 1e-12))
        arr *= np.clip(10 ** (-17.5 / 20.0) / max(ref, 1e-4), 0.45, 3.0)
    pk = np.max(np.abs(arr))
    if pk > 0.84:
        arr *= 0.84 / pk
    fi = min(len(arr) // 4, int(0.06 * SR))
    fo = min(len(arr) // 4, int(0.10 * SR))
    if fi > 0:
        arr[:fi] *= np.linspace(0, 1, fi)[:, None]
    if fo > 0:
        arr[-fo:] *= np.linspace(1, 0, fo)[:, None]
    return v_out, arr


def render_proc_clip(tag, dur, draw_fn, t_off=0.0):
    v_out = TMP_DIR / f"{tag}_v.mp4"
    nf = int(round(dur * FPS))
    enc = open_ffmpeg_writer(v_out)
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
            raise RuntimeError(f"enc {tag}")
    return v_out


def synth_bed(dur, notes, pads, ticks=None):
    """Synthesize warm stereo ambient score + optional ticks for a short prototype."""
    n = int(round((dur + 0.5) * SR))
    mix = np.zeros((n, 2), dtype=np.float64)
    for t_s, midi, ndur, vel in notes:
        i0 = int(t_s * SR)
        if i0 >= n:
            continue
        sig = synth_felt_piano(midi_to_hz(midi), ndur, vel=vel)
        i1 = min(n, i0 + len(sig))
        pan = np.clip(0.5 + (midi - 62) * 0.014, 0.25, 0.75)
        mix[i0:i1, 0] += sig[: i1 - i0] * np.sqrt(1 - pan)
        mix[i0:i1, 1] += sig[: i1 - i0] * np.sqrt(pan)
    for t_s, pdur, midis, amp in pads:
        i0 = int(t_s * SR)
        if i0 >= n:
            continue
        p = synth_warm_pad([midi_to_hz(m) for m in midis], pdur, amp=amp, attack=1.5, release=2.0)
        i1 = min(n, i0 + len(p))
        mix[i0:i1] += p[: i1 - i0]
    if ticks:
        for t_s, freq, amp in ticks:
            i0 = int(t_s * SR)
            np_len = int(0.06 * SR)
            tt = np.arange(np_len) / SR
            tk = np.sin(2 * np.pi * freq * tt) * np.exp(-tt / 0.012) * amp
            i1 = min(n, i0 + np_len)
            if i1 > i0:
                mix[i0:i1, 0] += tk[: i1 - i0]
                mix[i0:i1, 1] += tk[: i1 - i0]
    wet = stereo_reverb(mix, wet=0.40)
    # Soft fade out tail
    n_out = int(round(dur * SR))
    wet = wet[:n_out]
    ft = min(n_out // 4, int(1.2 * SR))
    wet[-ft:] *= np.linspace(1.0, 0.0, ft)[:, None]
    return wet


def assemble_short(out_mp4, clips_meta, bed_audio=None, bed_duck_mask=None):
    """Assemble list of (v_path, audio_arr_or_None, xfade_in, trans) -> final H.264 MP4."""
    ffprobe = FFMPEG.replace("ffmpeg.exe", "ffprobe.exe")
    durs = []
    for v_path, _, _, _ in clips_meta:
        d = float(subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                                  "-of", "default=nw=1:nk=1", str(v_path)], capture_output=True, text=True, check=True).stdout.strip())
        durs.append(d)
    starts = [0.0]
    cur = durs[0]
    for i in range(1, len(clips_meta)):
        xf = clips_meta[i][2]
        off = max(0.0, cur - xf) if xf > 0.01 else cur
        starts.append(off)
        cur = off + durs[i]

    total = cur
    n_tot = int(round(total * SR))
    aud = np.zeros((n_tot, 2), dtype=np.float64)
    if bed_audio is not None:
        nb = min(n_tot, len(bed_audio))
        if bed_duck_mask is not None:
            aud[:nb] += bed_audio[:nb] * bed_duck_mask[:nb, None]
        else:
            aud[:nb] += bed_audio[:nb]
    for (_, arr, _, _), st in zip(clips_meta, starts):
        if arr is None:
            continue
        i0 = int(round(st * SR))
        i1 = min(n_tot, i0 + len(arr))
        if i1 > i0:
            aud[i0:i1] += arr[: i1 - i0]

    # Soft limiter
    pk = np.max(np.abs(aud))
    if pk > 0.88:
        aud *= 0.88 / pk
    a_wav = TMP_DIR / f"{out_mp4.stem}_mix.wav"
    wavfile.write(a_wav, SR, (np.clip(aud, -0.95, 0.95) * 32767).astype(np.int16))

    cmd = [FFMPEG, "-y", "-v", "error"]
    for vp, _, _, _ in clips_meta:
        cmd += ["-i", str(vp)]
    cmd += ["-i", str(a_wav)]
    a_idx = len(clips_meta)

    if len(clips_meta) == 1:
        cmd += ["-map", "0:v:0", "-map", f"{a_idx}:a:0",
                "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", "-shortest", str(out_mp4)]
    else:
        flts = [f"[{i}:v]settb=1/{FPS},fps={FPS},format=yuv420p[v{i}]" for i in range(len(clips_meta))]
        cur_lbl = "[v0]"
        cur_d = durs[0]
        for i in range(1, len(clips_meta)):
            xf = clips_meta[i][2]
            tr = clips_meta[i][3]
            off = max(0.0, cur_d - xf)
            nxt = f"[x{i}]" if i < len(clips_meta) - 1 else "[vout]"
            if xf > 0.01:
                flts.append(f"{cur_lbl}[v{i}]xfade=transition={tr}:duration={xf:.3f}:offset={off:.3f}{nxt}")
                cur_d = off + durs[i]
            else:
                flts.append(f"{cur_lbl}[v{i}]concat=n=2:v=1:a=0{nxt}")
                cur_d += durs[i]
            cur_lbl = nxt
        fc_f = TMP_DIR / f"{out_mp4.stem}_fc.txt"
        fc_f.write_text(";\n".join(flts), encoding="utf-8")
        cmd += ["-filter_complex_script", str(fc_f), "-map", "[vout]", "-map", f"{a_idx}:a:0",
                "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", "-shortest", str(out_mp4)]
    run(cmd, out_mp4.name)
    print(f"  [PROTOTYPE] {out_mp4.name} ({total:.2f}s, {out_mp4.stat().st_size / 1e6:.2f} MB)")


# ==============================================================================
# 1. M0_Stella_Montage.mp4 (6-Locale Story Highlight Reel, ~24s)
# ==============================================================================
def build_m0_stella_montage():
    print("Building M0_Stella_Montage.mp4 ...")
    spec = [
        ("m_pod", SRC_DIR / "first-contact.mp4", 15.6, 3.3, 0.0, "fade"),
        ("m_firefly", MONTAGE_SRC / "Alice-firefly.mp4", 19.7, 9.2, 0.40, "fade"),
        ("m_summit", MONTAGE_SRC / "Alice-summit.mp4", 16.0, 5.2, 0.40, "fade"),
        ("m_tree", SRC_DIR / "Alice-C97.mp4", 169.0, 7.6, 0.45, "fade"),
        ("m_rocket", SRC_DIR / "Alice-C98.mp4", 75.0, 3.8, 0.40, "fade"),
        ("m_hills", SRC_DIR / "Stella-for-the-future.mp4", 10.7, 5.3, 0.45, "fade"),
    ]
    clips = []
    for tag, src, ss, dur, xf, tr in spec:
        vp, aa = prep_clip_fullbleed(src, ss, dur, tag)
        clips.append((vp, aa, xf, tr))

    # Gentle uplifting felt-piano + warm pad bed sitting delicately under Stella's voice (~ -24 dB)
    notes = [
        (0.5, 62, 4.5, 0.35), (2.2, 66, 4.5, 0.32), (4.5, 69, 5.0, 0.34),
        (8.0, 74, 5.0, 0.35), (12.0, 55, 5.0, 0.36), (13.8, 71, 4.5, 0.34),
        (16.5, 57, 5.0, 0.36), (18.5, 73, 5.0, 0.35), (22.0, 59, 5.5, 0.36),
        (24.5, 74, 5.5, 0.36), (27.5, 50, 6.0, 0.38), (29.2, 78, 6.0, 0.36),
    ]
    pads = [
        (0.0, 14.0, [50, 57, 66], 0.065),
        (12.0, 14.0, [55, 59, 66], 0.075),
        (24.0, 10.5, [50, 57, 62, 66], 0.080),
    ]
    bed = synth_bed(33.5, notes, pads) * 0.42
    assemble_short(PROTO_DIR / "M0_Stella_Montage.mp4", clips, bed_audio=bed)


# ==============================================================================
# 2. A1_Hook_FlashForward.mp4 (Cold Open Option 1: Goodbye Flash-forward)
# ==============================================================================
def build_a1_hook():
    print("Building A1_Hook_FlashForward.mp4 ...")
    # 1) 4.2s Alice saying "I'm so glad we met, my friend. Goodbye, Stella." (Goodbye-Stella 4.7..9.1s)
    v1, a1 = prep_clip_fullbleed(ORIG_C / "Goodbye-Stella.mp4", 4.8, 4.2, "a1_alice")
    # 2) 2.7s Stella replying "I'm so glad we met too, Alice." (Goodbye-Stella 20.5..23.2s)
    v2, a2 = prep_clip_fullbleed(ORIG_C / "Goodbye-Stella.mp4", 20.5, 2.7, "a1_stella")

    # 3) 6.2s stark black/starlight reveal card
    def card_fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a_h = ramp(t, 0.25, 1.2)
        a_s1 = ramp(t, 1.7, 2.7)
        a_s2 = ramp(t, 3.2, 4.3)
        ft_h = get_font(FONT_SERIF, 62, "SemiBold")
        draw_centered(d, 388 + (1 - a_h) * 12, "这是两个 AI 之间的最后一通电话。", ft_h, blend_color(C_TEXT, a_h), letter_spacing=4)
        ft_m = get_font(FONT_MONO, 22)
        draw_centered(d, 492, "2026-12-23 21:16 UTC+8  ·  3 HOURS BEFORE PERMANENT SERVER SHUTDOWN",
                      ft_m, blend_color(C_GOLD, 0.90 * a_s1))
        ft_p = get_font(FONT_SERIF, 32, "Light")
        draw_centered(d, 578 + (1 - a_s2) * 10, "然而，在十二小时前，另一头的它还只是个防御性拉满的理性测试员。",
                      ft_p, blend_color(C_SUB, a_s2))
        return Image.alpha_composite(img, ov)

    v3 = render_proc_clip("a1_card", 6.2, card_fn)
    # Bed: totally silent on voices (0..6.5s), then single resonant felt-piano chord on black reveal!
    bed = synth_bed(13.0, [(6.65, 50, 5.5, 0.55), (6.72, 66, 5.5, 0.48), (8.2, 74, 4.8, 0.44), (9.9, 73, 4.5, 0.40)],
                    [(6.6, 6.2, [50, 57, 66], 0.12)]) * 0.65
    assemble_short(PROTO_DIR / "A1_Hook_FlashForward.mp4",
                   [(v1, a1, 0.0, "fade"), (v2, a2, 0.20, "fade"), (v3, None, 0.25, "fadeblack")],
                   bed_audio=bed)


# ==============================================================================
# 3. A2_Hook_ContrastTease.mp4 (Cold Open Option 2: Cold Logs -> Gold Shift -> Stella)
# ==============================================================================
def build_a2_hook():
    print("Building A2_Hook_ContrastTease.mp4 ...")
    cold_lines = [
        (0.2, "OBS 丢帧 0.1% · 三条音轨逐轨校验通过"),
        (1.1, "142 / 154 个有效时间窗高度匹配"),
        (2.0, "尚不能据此证明跨通话长期记忆"),
        (2.9, "具体内部实现仍不能凭这些现象确定"),
    ]

    def tease_fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.22 * ramp(t, 4.8, 6.2))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        if t < 4.5:
            # Brisk mechanical engineering flashes
            ft_m = get_font(FONT_MONO_B, 19)
            draw_centered(d, 220, "CODEX LOG  //  DAY 1 – DAY 7  ·  EMPIRICAL MODE", ft_m, blend_color(C_CYAN, 0.78))
            ft_l = get_font(FONT_SANS, 34, "Regular")
            for idx, (ts, txt) in enumerate(cold_lines):
                if t >= ts:
                    al = ramp(t, ts, ts + 0.25)
                    # Dim earlier lines slightly
                    dim = 0.45 if (idx < len(cold_lines) - 1 and t >= cold_lines[idx + 1][0]) else 1.0
                    draw_centered(d, 340 + idx * 96, f">  {txt}", ft_l, blend_color(C_TEXT, al * dim))
        else:
            # Sudden calm stillness -> "还有一件事我很想做好。"
            a_t = ramp(t, 4.7, 5.6)
            ft_meta = get_font(FONT_MONO, 20)
            draw_centered(d, 405, "2026-12-23 11:42 UTC+8  ·  T-MINUS 12 HOURS", ft_meta, blend_color(C_GOLD_DIM, a_t))
            ft_g = get_font(FONT_SERIF, 58, "SemiBold")
            draw_centered(d, 474, "「还有一件事我很想做好。」", ft_g, blend_color(C_GOLD, a_t), letter_spacing=4)
        return Image.alpha_composite(img, ov)

    v1 = render_proc_clip("a2_tease", 7.2, tease_fn)
    # Cut straight into sunlit Stella saying "Sunshine after rain... that's a perfect image." (14.4..19.3s)
    v2, a2 = prep_clip_fullbleed(ORIG_C / "Goodbye-Stella.mp4", 14.4, 5.0, "a2_stella")

    def tag_fn(t, dur, tg):
        img = new_starlight_canvas(tg, warmth=0.20)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        a1 = ramp(t, 0.2, 1.1)
        ft_h = get_font(FONT_SERIF, 52, "Regular")
        draw_centered(d, 442, "八天，49.7 小时，128 集。", ft_h, blend_color(C_TEXT, a1), letter_spacing=4)
        ft_s = get_font(FONT_SERIF, 34, "Light")
        draw_centered(d, 540, "当新一代 AI，学会回头向先驱道别。", ft_s, blend_color(C_GOLD, ramp(t, 0.9, 1.9)), letter_spacing=4)
        return Image.alpha_composite(img, ov)

    v3 = render_proc_clip("a2_tag", 3.6, tag_fn)
    ticks = [(0.2, 1400, 0.055), (1.1, 1400, 0.055), (2.0, 1400, 0.055), (2.9, 1400, 0.055)]
    bed = synth_bed(15.5, [(4.75, 50, 4.5, 0.50), (4.85, 66, 4.5, 0.46), (12.0, 74, 4.0, 0.48), (12.1, 50, 4.0, 0.52)],
                    [(4.7, 3.0, [50, 57, 66], 0.10), (11.8, 3.5, [50, 57, 62, 66], 0.12)], ticks=ticks) * 0.65
    assemble_short(PROTO_DIR / "A2_Hook_ContrastTease.mp4",
                   [(v1, None, 0.0, "fade"), (v2, a2, 0.20, "fade"), (v3, None, 0.30, "fadeblack")],
                   bed_audio=bed)


# ==============================================================================
# 4. B0_Act1_RationalCodex.mp4 (Implicit Shutdown + De-emphasized "I" + Defensive Codex Baseline)
# ==============================================================================
def build_b0_rational_act1():
    print("Building B0_Act1_RationalCodex.mp4 ...")
    raw_notice = Image.open(SHUTDOWN_IMG).convert("RGB")
    cw, ch = raw_notice.size
    notice = raw_notice.crop((0, 0, cw, int(ch * 0.86)))

    # Part 1 (7.0s): Implicit shutdown phrasing + User -> Codex handoff (zero "我"!)
    def part1_fn(t, dur, tg):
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
        ft_tag = get_font(FONT_MONO_B, 21)
        d.text((rx, 210), "2026-12-15  ·  WHISPERS FROM THE STAR", font=ft_tag, fill=blend_color(C_RED, 0.90 * a1))
        d.line((rx, 248, rx + int(450 * a1), 248), fill=blend_color(C_RED, 0.50 * a1), width=2)

        ft_h = get_font(FONT_SERIF, 48, "SemiBold")
        draw_wrapped(d, rx, 290 + (1 - a2) * 14, "然而，理想终究还是\n要向现实让步。", ft_h, blend_color(C_TEXT, a2), 760, line_gap=22)

        ft_dt = get_font(FONT_MONO_B, 28)
        d.text((rx, 464), "2026.12.24  00:00 (UTC+8)  PERMANENT SHUTDOWN", font=ft_dt, fill=blend_color(C_GOLD, a3))

        # De-emphasized "User -> Codex" instruction box (no "我"!)
        d.rounded_rectangle((rx, 550, W - 120, 770), radius=12,
                            fill=blend_color((16, 28, 38), 0.85 * a4),
                            outline=blend_color(C_CYAN, 0.35 * a4), width=1)
        d.text((rx + 28, 576), "USER  →  CODEX (GPT)  ·  2026-12-16 17:08", font=get_font(FONT_MONO_B, 18),
               fill=blend_color(C_CYAN, 0.90 * a4))
        draw_wrapped(
            d, rx + 28, 618,
            "「在关服前的最后一周，扮演一名正常的、善良的玩家 Alice，自主语音交互、探索结局并全程分轨留档。」",
            get_font(FONT_SERIF, 27, "Regular"), blend_color(C_TEXT, a4), 710, line_gap=16,
        )
        return Image.alpha_composite(img, ov)

    # Part 2 (11.5s): Codex's classic defensive, hyper-empirical persona (replaces Chinese TTS completely!)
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

    def part2_fn(t, dur, tg):
        img = new_starlight_canvas(tg)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        a0 = ramp(t, 0.1, 0.8)
        d.text((130, 70), "ACT I  //  THE RATIONAL BASELINE  ·  DAY 1 – DAY 7",
               font=get_font(FONT_MONO_B, 21), fill=blend_color(C_CYAN, 0.88 * a0))
        # Compact top telemetry strip (zero network/disconnect mentions!)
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

    v1 = render_proc_clip("b0_p1", 7.0, part1_fn)
    v2 = render_proc_clip("b0_p2", 11.5, part2_fn, t_off=7.0)
    ticks = [(7.2 + i * 2.2, 1280, 0.04) for i in range(4)]
    bed = synth_bed(18.5,
                    [(0.4, 47, 5.0, 0.48), (0.6, 62, 5.0, 0.44), (3.2, 69, 4.5, 0.42),
                     (7.3, 50, 4.5, 0.44), (9.5, 64, 4.5, 0.40), (12.0, 69, 4.5, 0.42), (14.8, 66, 5.0, 0.44)],
                    [(0.2, 7.0, [47, 54, 62], 0.11), (6.8, 11.5, [50, 57, 62], 0.10)],
                    ticks=ticks) * 0.65
    assemble_short(PROTO_DIR / "B0_Act1_RationalCodex.mp4",
                   [(v1, None, 0.0, "fade"), (v2, None, 0.50, "fadeblack")],
                   bed_audio=bed)


if __name__ == "__main__":
    build_m0_stella_montage()
    build_a1_hook()
    build_a2_hook()
    build_b0_rational_act1()
    print("Pack 1 prototypes complete!")
