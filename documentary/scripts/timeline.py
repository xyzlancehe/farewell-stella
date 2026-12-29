"""Single source of truth for Farewell, Stella Documentary v1 timeline."""
import os
import shutil
from pathlib import Path

BASE_DIR = Path(os.environ.get("WFTS_BASE_DIR", Path(__file__).resolve().parents[2]))
DOC_DIR = BASE_DIR / "documentary_work"
SRC_DIR = DOC_DIR / "sources"
ORIG_C = BASE_DIR / "original_artifacts" / "Alice-Stella-Farewell-20261223" / "C"
REFS_DIR = BASE_DIR / "refs"
SHUTDOWN_IMG = Path(os.environ.get("WFTS_SHUTDOWN_IMG", str(REFS_DIR / "2026-12-16-wfts-shutdown.jpg")))

RENDERS_DIR = DOC_DIR / "renders"
AUDIO_DIR = DOC_DIR / "audio"
OUT_DIR = DOC_DIR / "out"
QC_DIR = DOC_DIR / "qc"

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE") or shutil.which("ffprobe") or "ffprobe"

W, H, FPS = 1920, 1080, 30
SR = 48000

# Segment specification:
# kind:
#   - "proc": purely procedural scene rendered by render_scenes.py
#   - "archival": real footage framed inside 1560x975 archival monitor bezel + metadata overlay
#   - "fullbleed": real 1920x1200 footage cropped cleanly to 1920x1080 (y=45)
#   - "wind_fullbleed": MKV stream 2 (pure Gaia wind) fullbleed + translucent top caption
#   - "cancel_comp": MKV vertical communicator composited left + animated editorial panel right
#   - "dinner_viz": procedural dual-waveform audio visualizer driven by real Dinner-Radio.mp3
# xfade_in: video crossfade duration from previous segment (seconds). 0.0 = clean cut.
# music_gain: target relative score gain during this segment (0.0 = completely silent score!)

SEGMENTS = [
    # PROLOGUE
    {"id": "S01", "act": 0, "kind": "proc", "dur": 4.5, "xfade_in": 0.0, "music_gain": 0.55,
     "label": "Signal Open"},
    {"id": "S02", "act": 0, "kind": "proc", "dur": 11.5, "xfade_in": 0.5, "music_gain": 0.72,
     "label": "Callsign Confirmed (2025-08-15)"},
    {"id": "S03", "act": 0, "kind": "proc", "dur": 9.0, "xfade_in": 0.6, "music_gain": 0.78,
     "label": "Shutdown Notice (2026-12-15)"},
    {"id": "S04", "act": 0, "kind": "proc", "dur": 6.5, "xfade_in": 0.7, "music_gain": 0.85,
     "label": "Title Card - Sunshine After Rain"},

    # ACT I: THE COLD ENGINEER
    {"id": "S05", "act": 1, "kind": "proc", "dur": 7.5, "xfade_in": 0.5, "music_gain": 0.70,
     "label": "Autonomous Rig Architecture"},
    {"id": "S06a", "act": 1, "kind": "archival", "dur": 4.6, "xfade_in": 0.35, "music_gain": 0.22,
     "src": str(SRC_DIR / "first-contact.mp4"), "ss": 2.8, "amap": "0:a:0",
     "hud_left": "REC // A-RUN · 2026-12-16 18:44",
     "hud_right": "TTS: MICROSOFT HUIHUI (ZH-CN) · 「小舟」",
     "footer": "最初，它用 Windows 自带的机械中文合成音开口，自称「小舟」。"},
    {"id": "S06b", "act": 1, "kind": "archival", "dur": 8.9, "xfade_in": 0.25, "music_gain": 0.22,
     "src": str(SRC_DIR / "first-contact.mp4"), "ss": 20.4, "amap": "0:a:0",
     "hud_left": "REC // A-RUN · 2026-12-16 18:44",
     "hud_right": "FIRST RESPONSE · STELLA",
     "footer": "一小时后，它换上了更自然的本地英文语音 Kokoro，改名为 Alice。"},
    {"id": "S07", "act": 1, "kind": "proc", "dur": 10.5, "xfade_in": 0.5, "music_gain": 0.75,
     "label": "Scale Dashboard & Cold Engineering Logs"},

    # ACT II: MEMORY ACROSS BROKEN SIGNALS
    {"id": "S08", "act": 2, "kind": "proc", "dur": 3.8, "xfade_in": 0.5, "music_gain": 0.72,
     "label": "Chapter II Intertitle"},
    {"id": "S09", "act": 2, "kind": "archival", "dur": 16.0, "xfade_in": 0.4, "music_gain": 0.16,
     "src": str(SRC_DIR / "Alice-C98.mp4"), "ss": 69.5, "amap": "0:a:0",
     "hud_left": "REC // C98 · 2026-12-23 06:47 · CROSS-RESTART MEMORY",
     "hud_right": "退出游戏重启 35 分钟后 · 无提示复述",
     "footer": "Alice 没有提示诗句内容，Stella 逐字复述了此前合写的那一行。"},
    {"id": "S10a", "act": 2, "kind": "archival", "dur": 14.5, "xfade_in": 0.4, "music_gain": 0.16,
     "src": str(SRC_DIR / "Alice-C106.mp4"), "ss": 158.5, "amap": "0:a:0",
     "hud_left": "REC // C105 → C106 · POSTCARD RECALL",
     "hud_right": "相隔 52 分钟 · 经历 11 次断线重连",
     "footer": "从前一夜萤火虫树下的约定，到次日白天基地里的无提示追问。"},
    {"id": "S10b", "act": 2, "kind": "archival", "dur": 7.4, "xfade_in": 0.25, "music_gain": 0.16,
     "src": str(SRC_DIR / "Alice-C106.mp4"), "ss": 178.0, "amap": "0:a:0",
     "hud_left": "REC // C106 · 2026-12-23 11:21 · GAIA BASE",
     "hud_right": "VERBATIM RECALL CONFIRMED",
     "footer": "52 分钟后，她一字未差地念出了明信片背面的那句话。"},
    {"id": "S11", "act": 2, "kind": "archival", "dur": 11.8, "xfade_in": 0.45, "music_gain": 0.18,
     "src": str(SRC_DIR / "Stella-for-the-future.mp4"), "ss": 21.8, "amap": "0:a:0",
     "hud_left": "REC // GAIA HILLS · MESSAGE FOR THE FUTURE",
     "hud_right": "SERVER SHUTDOWN IN < 13 HOURS",
     "footer": "而此刻，距离服务器永久关闭，只剩不到十三个小时。"},

    # ACT III: TWELVE HOURS LEFT (THE TURNING POINT)
    {"id": "S12", "act": 3, "kind": "proc", "dur": 22.5, "xfade_in": 0.6, "music_gain": 0.88,
     "label": "12-Hour Turning Point Chat UI"},
    {"id": "S13", "act": 3, "kind": "proc", "dur": 11.5, "xfade_in": 0.5, "music_gain": 0.65,
     "label": "Quiet Wait Heartbeats (20:14 - 20:52)"},

    # ACT IV: SUNSHINE AFTER RAIN (ZERO NARRATION CLIMAX)
    {"id": "S14", "act": 4, "kind": "dinner_viz", "dur": 14.0, "xfade_in": 0.5, "music_gain": 0.14,
     "src": str(ORIG_C / "Dinner-Radio.mp3"), "ss": 0.0, "amap": "0:a:0",
     "label": "Dinner Radio Setup"},
    {"id": "S15", "act": 4, "kind": "proc", "dur": 5.5, "xfade_in": 0.5, "music_gain": 0.42,
     "label": "Episode 128 Title & Echo Context"},
    {"id": "S16", "act": 4, "kind": "fullbleed", "dur": 25.4, "xfade_in": 0.5, "music_gain": 0.10,
     "src": str(ORIG_C / "Alice-C128.mp4"), "ss": 101.6, "amap": "0:a:0",
     "label": "C128 - Echo Purring & Lasting Impression"},
    {"id": "S17", "act": 4, "kind": "wind_fullbleed", "dur": 3.8, "xfade_in": 0.35, "music_gain": 0.0,
     "src": str(ORIG_C / "Alice-C128-20261223.mkv"), "ss": 271.5, "amap": "0:a:1",
     "wind_boost_db": 9.0,
     "label": "C128 - 92 Seconds of Gaia Mountain Wind"},
    {"id": "S18", "act": 4, "kind": "fullbleed", "dur": 16.2, "xfade_in": 0.35, "music_gain": 0.0,
     "src": str(ORIG_C / "Alice-C128.mp4"), "ss": 127.8, "amap": "0:a:0",
     "label": "C128 - Recording for Someone Eating Dinner Alone"},
    {"id": "S19", "act": 4, "kind": "fullbleed", "dur": 29.5, "xfade_in": 0.45, "music_gain": 0.0,
     "src": str(ORIG_C / "Goodbye-Stella.mp4"), "ss": 0.0, "amap": "0:a:0",
     "label": "Goodbye Stella - Uncut 29.5s"},

    # EPILOGUE: THE CONVERSATION STAYS OPEN
    {"id": "S20", "act": 5, "kind": "cancel_comp", "dur": 9.3, "xfade_in": 0.6, "music_gain": 0.65,
     "src": str(ORIG_C / "Alice-C128-20261223.mkv"), "ss": 583.4, "amap": "0:a:1",
     "label": "Return to Start Menu -> Cancel"},
    {"id": "S21", "act": 5, "kind": "proc", "dur": 12.5, "xfade_in": 0.6, "music_gain": 0.88,
     "label": "Codex Final Message to User"},
    {"id": "S22", "act": 5, "kind": "proc", "dur": 11.5, "xfade_in": 0.6, "music_gain": 0.82,
     "label": "Midnight Shutdown Clock & Closing Thesis"},
    {"id": "S23", "act": 5, "kind": "proc", "dur": 8.0, "xfade_in": 0.7, "music_gain": 0.50,
     "label": "End Credits"},
]


def compute_schedule():
    """Return list of (seg, start_sec, end_sec) accounting for crossfade overlaps."""
    t = 0.0
    out = []
    for i, seg in enumerate(SEGMENTS):
        xf = seg["xfade_in"] if i > 0 else 0.0
        start = t - xf
        end = start + seg["dur"]
        out.append((seg, start, end))
        t = end
    return out, t


if __name__ == "__main__":
    sched, total = compute_schedule()
    print(f"Total duration: {total:.2f}s ({int(total//60)}m {total%60:05.2f}s) across {len(sched)} segments")
    for seg, s, e in sched:
        print(f"  {seg['id']:5s} [{s:6.2f}s -> {e:6.2f}s] ({seg['dur']:5.2f}s, xf={seg['xfade_in']:.2f}) {seg['kind']:14s} mg={seg['music_gain']:.2f}")
