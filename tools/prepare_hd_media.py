"""Stop 1.2: Encode ATRI Title BGM (BGM20.ogg -> 32k Opus) and Chinese OP (OP_cn.wmv -> 224x126@4fps + 32k Opus)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"E:\Antigravity\atri-hd-rw5")
FFMPEG = Path(r"D:\codex\2026-09-06\g\work\libs\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe")

BGM_SRC = ROOT / "probe/extracted/data/bgm/BGM20.ogg"
OP_SRC = ROOT / "probe/extracted/vol1/OP_cn.wmv"

RAW_DIR = ROOT / "probe/opening_raw_5fps"
DEST_OPENING = ROOT / "src/common/opening"
CONV_OPENING = ROOT / "converted/opening"
DEST_COMMON = ROOT / "src/common"

for d in (RAW_DIR, DEST_OPENING, CONV_OPENING, DEST_COMMON):
    d.mkdir(parents=True, exist_ok=True)

FPS = 5
WIDTH = 432
HEIGHT = 243
JPEG_QUALITY = 52
LOGO_JPEG_QUALITY = 80
MAE_GLOBAL_THRESH = 1.1
MAE_BLOCK_THRESH = 4.0


def probe_duration_ms(path: Path) -> int:
    res = subprocess.run([str(FFMPEG), "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 0
    return round((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) * 1000)


def encode_opus(src: Path, dst: Path, bitrate: str) -> dict:
    subprocess.run(
        [
            str(FFMPEG),
            "-y",
            "-i",
            str(src),
            "-vn",
            "-c:a",
            "libopus",
            "-b:a",
            bitrate,
            "-vbr",
            "on",
            "-compression_level",
            "10",
            "-application",
            "audio",
            str(dst),
        ],
        check=True,
        capture_output=True,
    )
    raw = dst.read_bytes()
    assert raw[:4] == b"OggS" and b"OpusHead" in raw[:64], f"Invalid Opus header in {dst}"
    return {
        "path": "/common/" + dst.name,
        "bitrate": bitrate,
        "durationMs": probe_duration_ms(dst),
        "bytes": len(raw),
    }


def block_diff_metrics(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    diff = np.abs(a - b)
    global_mae = float(diff.mean())
    bh, bw = diff.shape[0] // 9, diff.shape[1] // 16
    grid = diff[: bh * 9, : bw * 16].reshape(9, bh, 16, bw, 3)
    block_maes = grid.mean(axis=(1, 3, 4))
    return global_mae, float(block_maes.max())


def is_logo_or_card_frame(arr: np.ndarray) -> bool:
    sub = arr[24 : HEIGHT - 24, :, :]
    return float((sub.min(axis=2) >= 248).mean()) >= 0.96


def main() -> None:
    title_audio = encode_opus(BGM_SRC, DEST_COMMON / "title-bgm.opus", "32k")
    op_audio = encode_opus(OP_SRC, DEST_COMMON / "opening-bgm.opus", "32k")

    for old in list(RAW_DIR.glob("*.png")) + [p for p in DEST_OPENING.rglob("*") if p.is_file()]:
        old.unlink()

    duration_ms = probe_duration_ms(OP_SRC)
    subprocess.run(
        [
            str(FFMPEG),
            "-y",
            "-i",
            str(OP_SRC),
            "-vf",
            f"fps={FPS},scale={WIDTH}:{HEIGHT}:flags=lanczos",
            str(RAW_DIR / "f_%04d.png"),
        ],
        check=True,
        capture_output=True,
    )

    raw_frames = sorted(RAW_DIR.glob("f_*.png"))
    total_bytes = 0
    keyframes = []
    cues = []
    prev_arr: np.ndarray | None = None
    kf_idx = -1
    skipped = 0

    for i, fp in enumerate(raw_frames):
        at_ms = round(i * 1000 / FPS)
        with Image.open(fp) as im:
            rgb = im.convert("RGB")
            arr = np.asarray(rgb, dtype=np.int16)
            keep = False
            if prev_arr is None:
                keep = True
            else:
                g_mae, b_max = block_diff_metrics(arr, prev_arr)
                if g_mae >= MAE_GLOBAL_THRESH or b_max >= MAE_BLOCK_THRESH:
                    keep = True

            if keep:
                kf_idx += 1
                rel = f"{kf_idx // 48:02d}/{kf_idx % 48:02d}.jpg"
                out_p = DEST_OPENING / rel
                out_p.parent.mkdir(parents=True, exist_ok=True)
                logo_card = is_logo_or_card_frame(arr)
                q = LOGO_JPEG_QUALITY if logo_card else JPEG_QUALITY
                sub = 0 if logo_card else 2
                rgb.save(out_p, format="JPEG", optimize=True, quality=q, progressive=False, subsampling=sub)
                sz = out_p.stat().st_size
                total_bytes += sz
                keyframes.append({"index": kf_idx, "sourceFrame": i, "atMs": at_ms, "src": "/common/opening/" + rel, "bytes": sz})
                cues.append([at_ms, kf_idx])
                prev_arr = arr
            else:
                skipped += 1

    timeline = {
        "sourceArchive": "vol1.xp3: OP_cn.wmv",
        "method": "deduplicated-keyframes-cue-sync",
        "fps": FPS,
        "width": WIDTH,
        "height": HEIGHT,
        "durationMs": duration_ms,
        "sampledFrames": len(raw_frames),
        "keyframeCount": len(keyframes),
        "skippedStaticFrames": skipped,
        "totalBytes": total_bytes,
        "jpegQuality": JPEG_QUALITY,
        "cues": cues,
        "frames": keyframes,
    }
    (CONV_OPENING / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")

    opening_js = f"""// ATRI Chinese OP movie cue-synced timeline (OP_cn.wmv, {WIDTH}x{HEIGHT} deduplicated keyframes @ {FPS}fps).
export const OPENING_DURATION = {duration_ms};
export const OPENING_FRAMES = {len(keyframes)};
export const OPENING_FPS = {FPS};
export const OPENING_CUES = {json.dumps(cues, separators=(",", ":"))};

export function framePath(kfIndex) {{
  const dir = ('0' + Math.floor(kfIndex / 48)).slice(-2);
  const file = ('0' + (kfIndex % 48)).slice(-2);
  return '/common/opening/' + dir + '/' + file + '.jpg';
}}

export function cueIndexAt(elapsedMs) {{
  let lo = 0;
  let hi = OPENING_CUES.length - 1;
  let ans = 0;
  while (lo <= hi) {{
    const mid = (lo + hi) >> 1;
    if (OPENING_CUES[mid][0] <= elapsedMs) {{
      ans = mid;
      lo = mid + 1;
    }} else {{
      hi = mid - 1;
    }}
  }}
  return ans;
}}

export function makeOpeningClock(schedule, cancel, now, draw, done) {{
  let timer = null;
  let elapsed = 0;
  let started = 0;
  let running = false;
  let lastCue = -1;
  let generation = 0;

  function show() {{
    const ci = cueIndexAt(elapsed);
    if (ci === lastCue) return ci;
    lastCue = ci;
    const kf = OPENING_CUES[ci] ? OPENING_CUES[ci][1] : 0;
    draw(framePath(kf), 0, 0, kf);
    return ci;
  }}

  function position() {{
    return Math.min(OPENING_DURATION, elapsed + (running ? Math.max(0, now() - started) : 0));
  }}

  function pause() {{
    elapsed = position();
    running = false;
    generation++;
    if (timer !== null) cancel(timer);
    timer = null;
  }}

  function tick() {{
    if (!running) return;
    timer = null;
    elapsed = position();
    started = now();
    if (elapsed >= OPENING_DURATION) {{
      running = false;
      generation++;
      done();
      return;
    }}
    const ci = show();
    const nextCue = OPENING_CUES[ci + 1];
    const due = nextCue ? nextCue[0] : OPENING_DURATION;
    const token = generation;
    timer = schedule(() => {{
      if (token === generation && running) tick();
    }}, Math.max(16, Math.ceil(due - elapsed)));
  }}

  return {{
    reset() {{
      pause();
      elapsed = 0;
      lastCue = -1;
      show();
    }},
    resume() {{
      if (running) return;
      running = true;
      started = now();
      tick();
    }},
    pause,
    position,
    stop() {{
      pause();
      elapsed = 0;
      lastCue = -1;
    }},
  }};
}}
"""
    (DEST_COMMON / "opening.js").write_text(opening_js, encoding="utf-8")

    media_report = {
        "titleBgm": title_audio,
        "openingAudio": op_audio,
        "openingVideo": {k: v for k, v in timeline.items() if k not in ("frames", "cues")},
    }
    (ROOT / "reports/hd-media-report.json").write_text(json.dumps(media_report, ensure_ascii=False, indent=2), encoding="utf-8")

    # Update reports/budget.json with actual Stop 1 measured numbers
    budget_path = ROOT / "reports/budget.json"
    budget = json.loads(budget_path.read_text("utf-8"))
    assets_rep = json.loads((ROOT / "reports/hd-assets-report.json").read_text("utf-8"))
    budget["selectedOption"] = "Option_A_FullCast_FullDiff_25MB"
    budget["actualStop1"] = {
        "backgroundsAndCGs": {"files": assets_rep["bgCount"], "bytes": assets_rep["bgBytes"], "size": assets_rep["bgSize"], "quality": assets_rep["bgJpegQuality"]},
        "portraitsAllCast": {"files": assets_rep["portraitCount"], "bytes": assets_rep["portraitBytes"], "maxHeight": assets_rep["portraitMaxHeight"], "palette": assets_rep["portraitPalette"]},
        "titleBgmOpus": title_audio,
        "openingAudioOpus": op_audio,
        "openingVideoKeyframes": {"files": len(keyframes), "bytes": total_bytes, "width": WIDTH, "height": HEIGHT, "fps": FPS},
    }
    budget_path.write_text(json.dumps(budget, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HD_MEDIA_OK", json.dumps(media_report, ensure_ascii=False))


if __name__ == "__main__":
    main()
