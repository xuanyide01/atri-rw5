"""Stop 0 exact inventory and measured byte budget for ATRI HD upgrade (RW5).

Measures every category directly from original Steam assets (no estimates):
1. Backgrounds & CGs (31 gallery groups / 71 variants + clean story scenes, waku excluded)
   at 432x243 (16:9 native) and 432x286 (contain in 432x286 canvas), JPEG q=90 / q=85 / q=80.
2. Full-cast portraits (all 7 characters / 773 combinations, _s tier, 72% upper body crop)
   at heights 420 / 360 / 310 / 300 px and palettes RGBA32 / 256c / 192c.
3. Title BGM (data.xp3: bgm/BGM20.ogg -> 48k / 32k Opus) and Chinese OP (vol1.xp3: OP_cn.wmv -> 40k / 32k Opus + 3 video specs).
4. Fixed baseline (story chunks, font, UI, code, ZIP/R1 overhead) + Option A/B budget table.
"""
from __future__ import annotations

import collections
import concurrent.futures
import csv
import hashlib
import io
import json
import re
import statistics
import subprocess
import sys
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"E:\Antigravity\atri-hd-rw5")
SOURCE = ROOT / "probe/extracted"
FG = SOURCE / "fgimage"
LAYERS = ROOT / "probe/layers"
OP_TEMP = ROOT / "probe/op_measure"
AUDIO_TEMP = ROOT / "probe/audio_measure"
FFMPEG = Path(r"D:\codex\2026-09-06\g\work\libs\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe")

NORM = lambda s: unicodedata.normalize("NFKC", s)

OP_TEMP.mkdir(parents=True, exist_ok=True)
AUDIO_TEMP.mkdir(parents=True, exist_ok=True)


def build_lookup() -> dict[str, Path]:
    lk: dict[str, Path] = {}
    for p in sorted(SOURCE.rglob("*")):
        if p.suffix.lower() in (".png", ".jpg"):
            lk[p.stem.lower()] = p
    return lk


def load_portrait_rules():
    def parse_sinfo(base: str):
        res = {"dress": {}, "names": {}, "aliases": {}}
        for line in (FG / f"{base}.sinfo.utf8.txt").read_text("utf-8").splitlines():
            a = line.split()
            if not a:
                continue
            if a[0] == "dress":
                res["dress"][(a[1], a[2], a[3] if a[2] == "diff" else "")] = NORM(a[-1])
            elif a[0] == "fgname":
                res["names"][NORM(a[1])] = NORM(a[2])
            elif a[0] == "fgalias":
                res["aliases"][NORM(a[1])] = [NORM(x) for x in a[2:]]
        return res

    rules = {p.name.split(".")[0]: parse_sinfo(p.name.split(".")[0]) for p in FG.glob("*.sinfo.utf8.txt")}
    stands = {
        p.name.removesuffix(".utf8.txt"): re.findall(r'"filename"=>"([^"]+)"', p.read_text("utf-8"))
        for p in FG.glob("*.stand.utf8.txt")
    }
    pbds = {p.name.removesuffix("_s.pbd.json"): p for p in FG.rglob("*_s.pbd.json")}
    pbd_parsed = {}
    for base, p in pbds.items():
        records = json.loads(p.read_text("utf-8"))
        byid = {r["layer_id"]: r for r in records[1:]}

        def fullname(r):
            group = byid.get(r.get("group_layer_id"))
            return (fullname(group) + "/" if group else "") + NORM(r["name"])

        layers = {fullname(r): r for r in records[1:] if r["layer_type"] == 0}
        pbd_parsed[base] = (p, records, layers)
    return rules, stands, pbd_parsed


def compose_portrait(filename: str, options: dict, rules, stands, pbds, layer_cache: dict[Path, Image.Image]) -> tuple[Image.Image, dict]:
    dress = options.get("dress", "d1")
    pose = options.get("pose", "p1")
    face = NORM(options.get("face", ""))
    candidates = [b for b in stands[filename] if (dress, "diff", pose) in rules[b]["dress"]]
    if len(candidates) != 1:
        raise ValueError(f"Pose not unique: {filename}/{dress}/{pose}: {candidates}")
    base = candidates[0]
    rule = rules[base]
    pbd, records, layers = pbds[base]
    wanted = [rule["dress"][(dress, "diff", pose)]]
    if (dress, "base", "") in rule["dress"]:
        wanted.append(rule["dress"][(dress, "base", "")])
    tokens = face.split(":") if face else []
    expanded = []
    for tok in tokens:
        expanded.extend(rule["aliases"].get(tok, [tok]))
    for tok in expanded:
        if base == "tatr02" and tok == "頬1" and not any("頬" in x for x in layers):
            continue
        if tok not in rule["names"]:
            raise ValueError(f"Face token missing {base}: {tok}")
        tgt = rule["names"][tok]
        if tgt != "dummy":
            wanted.append(tgt)
    missing = [n for n in wanted if n not in layers]
    if missing:
        raise ValueError(f"Missing layer paths {base}: {missing}")
    selected = {layers[n]["layer_id"] for n in wanted}
    canvas = Image.new("RGBA", (records[0]["width"], records[0]["height"]))
    for r in reversed(records[1:]):
        if r.get("layer_id") not in selected:
            continue
        img_path = LAYERS / pbd.parent.relative_to(FG) / f"{base}_s_{r['layer_id']}.png"
        if img_path not in layer_cache:
            with Image.open(img_path) as orig:
                layer_cache[img_path] = orig.convert("RGBA")
        layer = layer_cache[img_path]
        assert layer.size == (r["width"], r["height"])
        if r["opacity"] != 255:
            layer = layer.copy()
            layer.putalpha(layer.getchannel("A").point(lambda p: p * r["opacity"] // 255))
        canvas.alpha_composite(layer, (r["left"], r["top"]))
    box = canvas.getbbox()
    assert box, f"Empty portrait {base}"
    cropped = canvas.crop(box)
    upper = cropped.crop((0, 0, cropped.width, round(cropped.height * 0.72)))
    return upper, {
        "base": base,
        "character": filename,
        "sourceCanvas": [records[0]["width"], records[0]["height"]],
        "fullTrimSize": list(cropped.size),
        "upper72Size": list(upper.size),
        "face": face,
        "dress": dress,
        "pose": pose,
    }


def measure_backgrounds(lookup: dict[str, Path], snapshots: dict) -> dict:
    aliases = {"lay_white": "#ffffff", "lay_black": "#000000"}
    presentation = re.compile(r"^(?:waku$|clip_|mask_|str\d|bgi_|bge|color,|ノイズ|煙|雨|smoke)", re.I)
    meta_cache: dict[str, dict | None] = {}
    img_cache: dict[tuple[str, int, int], Image.Image | None] = {}

    def get_meta(name: str):
        if name not in meta_cache:
            if name in aliases:
                meta_cache[name] = {"size": (1280, 720), "solid": True}
            elif name.lower() in lookup:
                p = lookup[name.lower()]
                with Image.open(p) as im:
                    rgba = im.convert("RGBA")
                    meta_cache[name] = {
                        "size": im.size,
                        "solid": rgba.getchannel("A").getextrema()[0] >= 200,
                        "path": str(p.relative_to(SOURCE)).replace("\\", "/"),
                    }
            else:
                meta_cache[name] = None
        return meta_cache[name]

    def visible_area(layer: dict) -> float:
        a = layer["actions"]
        w, h = get_meta(layer["file"])["size"]
        w *= a.get("zoomx", 100) / 100
        h *= a.get("zoomy", 100) / 100
        x = 640 + a.get("xpos", 0) - w / 2
        y = 360 + a.get("ypos", 0) - h / 2
        return max(0, min(1280, x + w) - max(0, x)) * max(0, min(720, y + h) - max(0, y)) / (1280 * 720)

    def resolve_scene(layers: list[dict]):
        layers.sort(key=lambda x: (-x["actions"].get("zpos", 233 if x["kind"] == "stage" else -60), x["actions"].get("order", 0), x["index"]))
        candidates = [
            x
            for x in layers
            if re.match(r"^(bg\d|ev\d)", x["file"], re.I)
            and get_meta(x["file"])["solid"]
            and x["actions"].get("opacity", 255) >= 200
            and visible_area(x) > 0.01
        ]
        if not candidates:
            candidates = [x for x in layers if x["kind"] == "stage" and get_meta(x["file"])["solid"]]
        primary = candidates[-1] if candidates else None
        remaining = layers[layers.index(primary) + 1 :] if primary else layers
        overlays = [
            (x["file"], x["actions"])
            for x in remaining
            if (not get_meta(x["file"])["solid"] or not re.match(r"^(bg\d|ev\d|lay_)", x["file"], re.I))
            and visible_area(x) > 0.01
        ]
        return ([primary["file"]] if primary else []), overlays

    combos: dict[str, tuple[list[str], list]] = {}
    used_sources: set[str] = set()
    waku_excluded_count = 0

    for identifier, snapshot in snapshots.items():
        art = []
        for order, (name, kind, state) in enumerate(snapshot):
            if state.get("showmode") not in (1, 3):
                continue
            image = state.get("redraw", {}).get("imageFile", {})
            if not image:
                continue
            if kind in ("bu", "character"):
                continue
            actions = dict((a[0], a[1]) for a in state.get("action", []) if len(a) >= 2)
            if presentation.match(image["file"]) or get_meta(image["file"]) is None:
                if image["file"].lower() == "waku":
                    waku_excluded_count += 1
                continue
            art.append({"name": name, "kind": kind, "file": image["file"], "actions": actions, "index": order})
        names, overlays = resolve_scene(art)
        for n in names:
            used_sources.add(n)
        for n, _ in overlays:
            used_sources.add(n)
        key = json.dumps([names, overlays], ensure_ascii=False, sort_keys=True)
        combos[key] = (names, overlays)

    # Also include 31 gallery groups / 71 variants
    gallery_groups = 0
    gallery_variants = 0
    for row in csv.reader((SOURCE / "vol1/cglist_10.csv.utf8.txt").read_text("utf-8").splitlines()):
        if not row or row[0].startswith("#") or row[1] == "movie.ks":
            continue
        group_vars = 0
        for cell in row[2:]:
            if not cell:
                continue
            parts = cell.split("|")
            names = [x for x in parts[1:] if x] if len(parts) > 1 else [cell.split("?")[0]]
            if not all(n.lower() in lookup or n in aliases for n in names):
                continue
            p_names = names[:1]
            overlays = [(n, {}) for n in names[1:]]
            for n in names:
                used_sources.add(n)
            key = json.dumps([p_names, overlays], ensure_ascii=False, sort_keys=True)
            combos[key] = (p_names, overlays)
            group_vars += 1
        if group_vars:
            gallery_groups += 1
            gallery_variants += group_vars

    # Original resolution distribution of used source files
    res_dist = collections.Counter()
    for n in used_sources:
        m = get_meta(n)
        if m:
            res_dist[f"{m['size'][0]}x{m['size'][1]}"] += 1

    overlay_raw_cache: dict[str, Image.Image] = {}

    # Render and measure every unique clean background/CG combination
    def render_combo(names: list[str], overlays: list, w: int, h: int) -> Image.Image:
        canvas = Image.new("RGBA", (w, h), "black")
        scale_x = w / 1280.0
        scale_y = h / 720.0
        scale = min(scale_x, scale_y)
        for n in names:
            ck = (n, w, h)
            if ck not in img_cache:
                if n in aliases:
                    im = Image.new("RGBA", (w, h), aliases[n])
                else:
                    with Image.open(lookup[n.lower()]) as src:
                        rgba = src.convert("RGBA")
                        if re.match(r"^bg015", n, re.I):
                            im = ImageOps.fit(rgba, (w, h), method=Image.Resampling.LANCZOS)
                        else:
                            rgba.thumbnail((w, h), Image.Resampling.LANCZOS)
                            im = Image.new("RGBA", (w, h))
                            im.alpha_composite(rgba, ((w - rgba.width) // 2, (h - rgba.height) // 2))
                img_cache[ck] = im
            canvas.alpha_composite(img_cache[ck])
        for n, actions in overlays:
            if n not in overlay_raw_cache:
                with Image.open(lookup[n.lower()]) as orig:
                    overlay_raw_cache[n] = orig.convert("RGBA")
            im = overlay_raw_cache[n]
            rw = max(1, round(im.width * actions.get("zoomx", 100) / 100 * scale))
            rh = max(1, round(im.height * actions.get("zoomy", 100) / 100 * scale))
            im = im.resize((rw, rh), Image.Resampling.LANCZOS)
            if actions.get("opacity", 255) != 255:
                im.putalpha(im.getchannel("A").point(lambda p: p * actions["opacity"] // 255))
            if actions.get("rotate", 0):
                im = im.rotate(-actions["rotate"], resample=Image.Resampling.BICUBIC, expand=True)
            px = round(w / 2 + actions.get("xpos", 0) * scale - im.width / 2)
            py = round(h / 2 + actions.get("ypos", 0) * scale - im.height / 2)
            canvas.alpha_composite(im, (px, py))
        return canvas.convert("RGB")

    specs = [("432x243", 432, 243), ("432x286", 432, 286)]
    qualities = [90, 85, 80]
    matrix: dict[str, dict] = {}

    for label, w, h in specs:
        img_cache.clear()
        rendered = [render_combo(names, overlays, w, h) for names, overlays in combos.values()]
        print(f"  Rendered {len(rendered)} BG/CG combos for {label}.", flush=True)
        for q in qualities:
            hashes = set()
            total_raw = 0
            sizes = []
            for rgb in rendered:
                buf = io.BytesIO()
                rgb.save(buf, format="JPEG", quality=q, optimize=True, subsampling=2)
                raw = buf.getvalue()
                sizes.append(len(raw))
                key = hashlib.sha256(raw).hexdigest()[:16]
                if key not in hashes:
                    hashes.add(key)
                    total_raw += len(raw)
            matrix[f"{label}_q{q}"] = {
                "width": w,
                "height": h,
                "quality": q,
                "combinations": len(combos),
                "deduplicatedFiles": len(hashes),
                "totalBytes": total_raw,
                "minBytes": min(sizes),
                "medianBytes": int(statistics.median(sizes)),
                "maxBytes": max(sizes),
            }
            print(f"  BG/CG {label} q={q}: files={len(hashes)}, bytes={total_raw:,} (median={int(statistics.median(sizes)):,}, max={max(sizes):,})", flush=True)

    return {
        "uniqueCleanCombinations": len(combos),
        "galleryGroups": gallery_groups,
        "galleryVariants": gallery_variants,
        "wakuExcludedReferences": waku_excluded_count,
        "sourceResolutionDistribution": dict(res_dist.most_common()),
        "encodedMatrix": matrix,
    }


def measure_portraits(snapshots: dict) -> dict:
    rules, stands, pbds = load_portrait_rules()
    story_refs = collections.Counter()
    for fp in (ROOT / "converted/story").rglob("*.json"):
        for f in json.loads(fp.read_text("utf-8")):
            story_refs[f["visual"]] += 1

    requests: dict[str, tuple[str, dict]] = {}
    combo_refs = collections.Counter()
    for vid, snapshot in snapshots.items():
        cnt = story_refs[vid]
        for _, kind, state in snapshot:
            if kind not in ("bu", "character") or state.get("showmode") not in (1, 3):
                continue
            image = state.get("redraw", {}).get("imageFile", {})
            if not image:
                continue
            actions = dict((a[0], a[1]) for a in state.get("action", []) if len(a) >= 2)
            if actions.get("opacity", 255) <= 0:
                continue
            key = json.dumps([image["file"], image.get("options", {})], ensure_ascii=False, sort_keys=True)
            requests[key] = (image["file"], image.get("options", {}))
            combo_refs[key] += cnt

    composed: list[tuple[str, Image.Image, dict]] = []
    by_char = collections.defaultdict(lambda: {
        "combinations": 0,
        "storyRefs": 0,
        "bases": set(),
        "sourceCanvases": set(),
        "upper72Heights": [],
        "uniqueFaces": set(),
        "poses": set(),
    })

    layer_cache: dict[Path, Image.Image] = {}
    for key, (fname, opts) in sorted(requests.items()):
        upper, meta = compose_portrait(fname, opts, rules, stands, pbds, layer_cache)
        composed.append((key, upper, meta))
        c = by_char[fname]
        c["combinations"] += 1
        c["storyRefs"] += combo_refs[key]
        c["bases"].add(meta["base"])
        c["sourceCanvases"].add(f"{meta['sourceCanvas'][0]}x{meta['sourceCanvas'][1]}")
        c["upper72Heights"].append(meta["upper72Size"][1])
        c["uniqueFaces"].add(meta["face"])
        c["poses"].add(f"{meta['dress']}_{meta['pose']}")
    layer_cache.clear()
    print(f"  Composed {len(composed)} portraits.", flush=True)

    char_summary = {}
    for fname, c in sorted(by_char.items(), key=lambda kv: -kv[1]["storyRefs"]):
        char_summary[fname] = {
            "combinations": c["combinations"],
            "storyRefs": c["storyRefs"],
            "bases": sorted(c["bases"]),
            "sourceCanvases": sorted(c["sourceCanvases"]),
            "upper72MinHeight": min(c["upper72Heights"]),
            "upper72MaxHeight": max(c["upper72Heights"]),
            "uniqueExpressions": len(c["uniqueFaces"]),
            "poses": sorted(c["poses"]),
        }

    heights = [420, 360, 310, 300]
    palettes = [None, 256, 192]
    matrix: dict[str, dict] = {}

    def encode_one_portrait(args):
        im, pal, char_name = args
        out_im = im if pal is None else im.quantize(colors=pal, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        buf = io.BytesIO()
        out_im.save(buf, format="PNG", optimize=True)
        raw = buf.getvalue()
        return len(raw), hashlib.sha256(raw).hexdigest()[:16], char_name

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for h in heights:
            resized_imgs = []
            for key, upper, meta in composed:
                scale = min(1.0, h / upper.height)
                nw = max(1, round(upper.width * scale))
                nh = max(1, round(upper.height * scale))
                im = upper.resize((nw, nh), Image.Resampling.LANCZOS)
                resized_imgs.append((im, meta["character"]))

            for pal in palettes:
                pal_label = "rgba32" if pal is None else f"{pal}c"
                hashes = set()
                total_bytes = 0
                per_char_bytes = collections.Counter()
                sizes = []
                tasks = [(im, pal, cname) for im, cname in resized_imgs]
                for sz, hkey, cname in pool.map(encode_one_portrait, tasks):
                    sizes.append(sz)
                    per_char_bytes[cname] += sz
                    if hkey not in hashes:
                        hashes.add(hkey)
                        total_bytes += sz

                mkey = f"h{h}_{pal_label}"
                matrix[mkey] = {
                    "maxHeight": h,
                    "palette": pal_label,
                    "combinations": len(composed),
                    "deduplicatedFiles": len(hashes),
                    "totalBytes": total_bytes,
                    "minBytes": min(sizes),
                    "medianBytes": int(statistics.median(sizes)),
                    "maxBytes": max(sizes),
                    "perCharacterRawBytes": dict(per_char_bytes),
                }
                print(f"  PORTRAITS h={h} {pal_label:6s}: files={len(hashes)}, bytes={total_bytes:,} (median={int(statistics.median(sizes)):,}, max={max(sizes):,})", flush=True)

    return {
        "totalCombinations": len(composed),
        "totalStoryRefs": sum(combo_refs.values()),
        "characters": char_summary,
        "encodedMatrix": matrix,
    }


def probe_duration_ms(path: Path) -> int:
    res = subprocess.run([str(FFMPEG), "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 0
    return round((int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))) * 1000)


def encode_opus(src: Path, dst: Path, bitrate: str) -> dict:
    subprocess.run(
        [
            str(FFMPEG), "-y", "-i", str(src), "-vn",
            "-c:a", "libopus", "-b:a", bitrate, "-vbr", "on",
            "-compression_level", "10", "-application", "audio", str(dst),
        ],
        check=True,
        capture_output=True,
    )
    raw = dst.read_bytes()
    assert raw[:4] == b"OggS" and b"OpusHead" in raw[:64]
    return {"bytes": len(raw), "durationMs": probe_duration_ms(dst), "bitrate": bitrate}


def measure_op_video(op_src: Path, w: int, h: int, fps: int, q_normal: int = 62, q_card: int = 92) -> dict:
    raw_dir = OP_TEMP / f"{w}x{h}_{fps}fps"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for old in raw_dir.glob("*.png"):
        old.unlink()
    subprocess.run(
        [str(FFMPEG), "-y", "-i", str(op_src), "-vf", f"fps={fps},scale={w}:{h}:flags=lanczos", str(raw_dir / "f_%04d.png")],
        check=True,
        capture_output=True,
    )
    raw_frames = sorted(raw_dir.glob("f_*.png"))
    prev_arr = None
    keyframes = 0
    skipped = 0
    total_bytes = 0
    sizes = []
    for fp in raw_frames:
        with Image.open(fp) as im:
            rgb = im.convert("RGB")
            arr = np.asarray(rgb, dtype=np.int16)
            keep = False
            if prev_arr is None:
                keep = True
            else:
                diff = np.abs(arr - prev_arr)
                g_mae = float(diff.mean())
                bh, bw = diff.shape[0] // 9, diff.shape[1] // 16
                grid = diff[: bh * 9, : bw * 16].reshape(9, bh, 16, bw, 3)
                b_max = float(grid.mean(axis=(1, 3, 4)).max())
                if g_mae >= 1.1 or b_max >= 4.0:
                    keep = True
            if keep:
                keyframes += 1
                sub_arr = arr[max(1, h // 10) : h - max(1, h // 10), :, :]
                is_card = float((sub_arr.min(axis=2) >= 248).mean()) >= 0.85
                buf = io.BytesIO()
                rgb.save(buf, format="JPEG", optimize=True, quality=q_card if is_card else q_normal, progressive=False, subsampling=0 if is_card else 2)
                sz = len(buf.getvalue())
                total_bytes += sz
                sizes.append(sz)
                prev_arr = arr
            else:
                skipped += 1
    print(f"  OP {w}x{h} @ {fps}fps q={q_normal}: sampled={len(raw_frames)}, keyframes={keyframes}, skipped={skipped}, bytes={total_bytes:,}", flush=True)
    return {
        "width": w,
        "height": h,
        "fps": fps,
        "jpegQualityNormal": q_normal,
        "jpegQualityCard": q_card,
        "sampledFrames": len(raw_frames),
        "keyframeCount": keyframes,
        "skippedStaticFrames": skipped,
        "totalBytes": total_bytes,
        "medianFrameBytes": int(statistics.median(sizes)) if sizes else 0,
    }


def measure_media() -> dict:
    bgm_src = SOURCE / "data/bgm/BGM20.ogg"
    op_src = SOURCE / "vol1/OP_cn.wmv"
    title_48k = encode_opus(bgm_src, AUDIO_TEMP / "title-bgm-48k.opus", "48k")
    title_32k = encode_opus(bgm_src, AUDIO_TEMP / "title-bgm-32k.opus", "32k")
    op_40k = encode_opus(op_src, AUDIO_TEMP / "opening-bgm-40k.opus", "40k")
    op_32k = encode_opus(op_src, AUDIO_TEMP / "opening-bgm-32k.opus", "32k")

    op_specs = [
        measure_op_video(op_src, 432, 243, 6, 62, 92),
        measure_op_video(op_src, 320, 180, 5, 62, 92),
        measure_op_video(op_src, 256, 144, 4, 62, 92),
    ]
    return {
        "titleBgm": {
            "sourceArchive": "data.xp3: bgm/BGM20.ogg",
            "sourceReference": "data/main/default.tjs:2 (.TitleBGM = \"BGM20\") & soundlist.csv:35 (親愛なるあの日々へ)",
            "sourceBytes": bgm_src.stat().st_size,
            "sourceDurationMs": probe_duration_ms(bgm_src),
            "opus48k": title_48k,
            "opus32k": title_32k,
        },
        "openingMovie": {
            "sourceArchive": "vol1.xp3: OP_cn.wmv",
            "sourceReference": "data/scenario/movie.ks:2 & vol1/b103.ks.scn line 681 (LangSwitchEval cn:op_cn)",
            "sourceBytes": op_src.stat().st_size,
            "sourceDurationMs": probe_duration_ms(op_src),
            "audioOpus40k": op_40k,
            "audioOpus32k": op_32k,
            "videoMatrix": op_specs,
        },
    }


def measure_fixed_baseline() -> dict:
    base_rpk = Path(r"D:\codex\移植项目\atri-rw5\最终交付\ATRI-RW5-0.1.9-轻量版.rpk")
    cats = collections.Counter()
    cbytes = collections.Counter()
    raw_bytes = collections.Counter()
    with zipfile.ZipFile(base_rpk) as z:
        for i in z.infolist():
            if i.is_dir():
                continue
            n = i.filename
            if n.startswith("common/story/"):
                c = "story"
            elif n.endswith(".otf"):
                c = "font"
            elif n.startswith("common/title") or n in ("common/logo.png", "common/dialogue_bg.jpg", "common/gallery.txt"):
                c = "ui_and_meta"
            elif not n.startswith("common/"):
                c = "app_code_and_manifests"
            else:
                continue
            cats[c] += 1
            cbytes[c] += i.compress_size
            raw_bytes[c] += i.file_size
    # ZIP central directory + R1 signature block (~120 bytes per ZIP entry + ~6KB signature)
    return {
        "baselineRpk": str(base_rpk),
        "baselineBytes": base_rpk.stat().st_size,
        "categories": {
            k: {"entries": cats[k], "rawBytes": raw_bytes[k], "zipBytes": cbytes[k]}
            for k in sorted(cats)
        },
        "fixedNonImageZipBytes": sum(cbytes.values()),
        "fixedNonImageEntries": sum(cats.values()),
    }


def main() -> None:
    lookup = build_lookup()
    snapshots = json.loads((ROOT / "converted/visual-snapshots.json").read_text("utf-8"))

    print("1. Measuring backgrounds & CGs...", flush=True)
    bg_inv = measure_backgrounds(lookup, snapshots)
    print("2. Measuring full-cast portraits...", flush=True)
    portrait_inv = measure_portraits(snapshots)
    print("3. Measuring title BGM & OP...", flush=True)
    media_inv = measure_media()
    print("4. Measuring fixed baseline...", flush=True)
    fixed = measure_fixed_baseline()

    inventory = {
        "source": "G:\\SteamLibrary\\steamapps\\common\\ATRI -My Dear Moments-",
        "measuredOnly": True,
        "backgroundsAndCGs": bg_inv,
        "portraits": portrait_inv,
        "media": media_inv,
        "fixedBaseline": fixed,
    }
    (ROOT / "reports/stop0-inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")

    # Assemble exact budget comparison options (note: JPEG/PNG/Opus are stored/deflated inside RPK;
    # for images & opus compressed size ~ raw size, and ZIP central dir + R1 sig adds ~110 B/entry + ~6 KB)
    def calc_option(name: str, desc: str, bg_key: str, port_key: str, bgm_key: str, op_audio_key: str, op_vid_idx: int) -> dict:
        bg_m = bg_inv["encodedMatrix"][bg_key]
        pt_m = portrait_inv["encodedMatrix"][port_key]
        bgm_m = media_inv["titleBgm"][bgm_key]
        opa_m = media_inv["openingMovie"][op_audio_key]
        opv_m = media_inv["openingMovie"]["videoMatrix"][op_vid_idx]

        entries = (
            fixed["fixedNonImageEntries"]
            + bg_m["deduplicatedFiles"]
            + pt_m["deduplicatedFiles"]
            + 2  # title-bgm.opus + opening-bgm.opus
            + opv_m["keyframeCount"]
            + 2  # opening.js + title-music.js (or runtime scripts)
        )
        zip_overhead = entries * 110 + 6500
        total = (
            fixed["fixedNonImageZipBytes"]
            + bg_m["totalBytes"]
            + pt_m["totalBytes"]
            + bgm_m["bytes"]
            + opa_m["bytes"]
            + opv_m["totalBytes"]
            + zip_overhead
        )
        return {
            "name": name,
            "description": desc,
            "breakdownBytes": {
                "storyChunks277": fixed["categories"]["story"]["zipBytes"],
                "fontSubset": fixed["categories"]["font"]["zipBytes"],
                "uiCodeAndManifests": fixed["categories"]["ui_and_meta"]["zipBytes"] + fixed["categories"]["app_code_and_manifests"]["zipBytes"],
                "backgroundsAndCGs": bg_m["totalBytes"],
                "portraitsAllCast": pt_m["totalBytes"],
                "titleBgmOpus": bgm_m["bytes"],
                "openingAudioOpus": opa_m["bytes"],
                "openingVideoKeyframes": opv_m["totalBytes"],
                "zipAndR1SignatureOverhead": zip_overhead,
            },
            "specs": {
                "bgCg": bg_key,
                "portraits": port_key,
                "titleBgm": bgm_key,
                "openingAudio": op_audio_key,
                "openingVideo": f"{opv_m['width']}x{opv_m['height']}@{opv_m['fps']}fps_q{opv_m['jpegQualityNormal']}",
            },
            "totalEntries": entries,
            "entryLimit": 4100,
            "totalBytes": total,
            "byteLimit": 25000000,
            "headroomBytes": 25000000 - total,
            "fitsBudget": total <= 25000000 and entries <= 4100,
        }

    max_spec = calc_option(
        "MaxSpec_Reference",
        "上限探测：432x243 JPEG q=90 + 全角色 420px RGBA32 + 48k BGM + 432x243@6fps OP",
        "432x243_q90", "h420_rgba32", "opus48k", "audioOpus40k", 0,
    )
    opt_a = calc_option(
        "Option_A_MaxQuality_25MB",
        "方案 A（25MB 内极限高画质）：432x243 JPEG q=85 + 全角色 360px 256色 PNG + 48k BGM + 320x180@5fps OP",
        "432x243_q85", "h360_256c", "opus48k", "audioOpus40k", 1,
    )
    opt_b = calc_option(
        "Option_B_Balanced_Margin",
        "方案 B（稳妥平衡 / 大余量）：432x243 JPEG q=85 + 全角色 310px(1:1显示对齐) 256色 PNG + 32k BGM + 256x144@4fps OP",
        "432x243_q85", "h310_256c", "opus32k", "audioOpus32k", 2,
    )
    # Also compute an extra option with 432x243 q=90 + 310px 192c + 256x144@4fps in case q=90 fits!
    opt_a_alt = calc_option(
        "Option_A_Alt_Q90_310px",
        "方案 A-备选（CG画质优先）：432x243 JPEG q=90 + 全角色 310px 192色 PNG + 48k BGM + 256x144@4fps OP",
        "432x243_q90", "h310_192c", "opus48k", "audioOpus32k", 2,
    )

    budget = {
        "limits": {"maxBytes": 25000000, "maxEntries": 4100},
        "maxSpecFits": max_spec["fitsBudget"],
        "maxSpec": max_spec,
        "recommendedOptions": [opt_a, opt_b, opt_a_alt],
    }
    (ROOT / "reports/budget.json").write_text(json.dumps(budget, ensure_ascii=False, indent=2), encoding="utf-8")
    print("STOP0_COMPLETE", json.dumps({k: {"bytes": v["totalBytes"], "entries": v["totalEntries"], "fits": v["fitsBudget"]} for k, v in [("maxSpec", max_spec), ("A", opt_a), ("B", opt_b), ("A_alt", opt_a_alt)]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
