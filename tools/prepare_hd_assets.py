"""Stop 1.1: Regenerate HD 432x243 JPEG q=80 backgrounds/CGs (waku removed) and 310px 192-color full-cast portraits."""
from __future__ import annotations

import collections
import concurrent.futures
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from portrait_layout import PORTRAIT_HEIGHT, SCENE_HEIGHT, aligned_sprite, visible_bottom
from stop0_budget import build_lookup, compose_portrait, load_portrait_rules

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(r"E:\Antigravity\atri-hd-rw5")
SOURCE = ROOT / "probe/extracted"
OUT = ROOT / "src/common"
IMAGES = OUT / "images"
IMAGES.mkdir(parents=True, exist_ok=True)

BG_WIDTH = 432
BG_HEIGHT = 243
BG_QUALITY = 80
ATRI_PORTRAIT_MAX_H = PORTRAIT_HEIGHT  # 310px
ATRI_PORTRAIT_COLORS = 192
OTHER_PORTRAIT_MAX_H = 200
OTHER_PORTRAIT_COLORS = 128

ALIASES = {"lay_white": "#ffffff", "lay_black": "#000000"}
PRESENTATION = re.compile(r"^(?:waku$|clip_|mask_|str\d|bgi_|bge|color,|ノイズ|煙|雨|smoke)", re.I)


def load_cn_image_map() -> dict[str, str]:
    cn_map: dict[str, str] = {}
    map_path = SOURCE / "data/main/imagenamemap.txt.utf8.txt"
    for line in map_path.read_text("utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) >= 3 and 'CurrentLanguageTag=="cn"' in parts[2]:
            cn_map[parts[0].lower()] = parts[1]
    return cn_map


def main() -> None:
    lookup = build_lookup()
    cn_map = load_cn_image_map()
    cn_swaps_used: dict[str, str] = {}

    def resolve_image_path(name: str) -> Path | None:
        mapped = cn_map.get(name.lower())
        if mapped and mapped.lower() in lookup:
            cn_swaps_used[name] = mapped
            return lookup[mapped.lower()]
        return lookup.get(name.lower())

    snapshots = json.loads((ROOT / "converted/visual-snapshots.json").read_text("utf-8"))
    meta_cache: dict[str, dict | None] = {}
    img_cache: dict[str, Image.Image] = {}
    overlay_cache: dict[str, Image.Image] = {}

    def get_meta(name: str):
        if name not in meta_cache:
            if name in ALIASES:
                meta_cache[name] = {"size": (1280, 720), "solid": True}
            else:
                p = resolve_image_path(name)
                if p is not None:
                    with Image.open(p) as im:
                        rgba = im.convert("RGBA")
                        meta_cache[name] = {
                            "size": im.size,
                            "solid": rgba.getchannel("A").getextrema()[0] >= 200,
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
        return ([primary["file"]] if primary else []), primary, overlays

    stored_bg: dict[str, dict] = {}
    cached_bg: dict[str, str] = {}
    ignored: set[str] = set()

    def build_background(names: list[str], overlays: list) -> str:
        key = json.dumps([names, overlays or []], ensure_ascii=False, sort_keys=True)
        if key in cached_bg:
            return cached_bg[key]
        canvas = Image.new("RGBA", (BG_WIDTH, BG_HEIGHT), "black")
        scale = min(BG_WIDTH / 1280.0, BG_HEIGHT / 720.0)
        for n in names:
            if n not in img_cache:
                if n in ALIASES:
                    im = Image.new("RGBA", (BG_WIDTH, BG_HEIGHT), ALIASES[n])
                else:
                    src_p = resolve_image_path(n)
                    assert src_p is not None, n
                    with Image.open(src_p) as src:
                        rgba = src.convert("RGBA")
                        if re.match(r"^bg015", n, re.I):
                            im = ImageOps.fit(rgba, (BG_WIDTH, BG_HEIGHT), method=Image.Resampling.LANCZOS)
                        else:
                            rgba.thumbnail((BG_WIDTH, BG_HEIGHT), Image.Resampling.LANCZOS)
                            im = Image.new("RGBA", (BG_WIDTH, BG_HEIGHT))
                            im.alpha_composite(rgba, ((BG_WIDTH - rgba.width) // 2, (BG_HEIGHT - rgba.height) // 2))
                img_cache[n] = im
            canvas.alpha_composite(img_cache[n])
        for n, actions in overlays or []:
            if n not in overlay_cache:
                ov_p = resolve_image_path(n)
                assert ov_p is not None, n
                with Image.open(ov_p) as orig:
                    overlay_cache[n] = orig.convert("RGBA")
            im = overlay_cache[n]
            rw = max(1, round(im.width * actions.get("zoomx", 100) / 100 * scale))
            rh = max(1, round(im.height * actions.get("zoomy", 100) / 100 * scale))
            im = im.resize((rw, rh), Image.Resampling.LANCZOS)
            if actions.get("opacity", 255) != 255:
                im.putalpha(im.getchannel("A").point(lambda p: p * actions["opacity"] // 255))
            if actions.get("rotate", 0):
                im = im.rotate(-actions["rotate"], resample=Image.Resampling.BICUBIC, expand=True)
            px = round(BG_WIDTH / 2 + actions.get("xpos", 0) * scale - im.width / 2)
            py = round(BG_HEIGHT / 2 + actions.get("ypos", 0) * scale - im.height / 2)
            canvas.alpha_composite(im, (px, py))

        buf = io.BytesIO()
        canvas.convert("RGB").save(buf, format="JPEG", quality=BG_QUALITY, optimize=True, subsampling=2)
        raw = buf.getvalue()
        h = hashlib.sha256(raw).hexdigest()[:16] + ".jpg"
        (IMAGES / h).write_bytes(raw)
        stored_bg[h] = {"size": [BG_WIDTH, BG_HEIGHT], "bytes": len(raw)}
        cached_bg[key] = "/common/images/" + h
        return cached_bg[key]

    # Collect all portrait requests & compose at 310px 192 colors
    print("1. Composing & encoding all 7-character portraits (310px, 192c PNG)...", flush=True)
    rules, stands, pbds = load_portrait_rules()
    portrait_reqs: dict[str, tuple[str, dict]] = {}
    for snapshot in snapshots.values():
        for _, kind, state in snapshot:
            if kind not in ("bu", "character") or state.get("showmode") not in (1, 3):
                continue
            img = state.get("redraw", {}).get("imageFile", {})
            if not img:
                continue
            key = json.dumps([img["file"], img.get("options", {})], ensure_ascii=False, sort_keys=True)
            portrait_reqs[key] = (img["file"], img.get("options", {}))

    layer_cache: dict[Path, Image.Image] = {}
    composed_items = []
    for key, (fname, opts) in sorted(portrait_reqs.items()):
        upper, meta = compose_portrait(fname, opts, rules, stands, pbds, layer_cache)
        composed_items.append((key, upper, meta))
    layer_cache.clear()

    def encode_portrait(item):
        key, upper, meta = item
        is_atri = meta["base"].startswith("tatr")
        max_h = ATRI_PORTRAIT_MAX_H if is_atri else OTHER_PORTRAIT_MAX_H
        colors = ATRI_PORTRAIT_COLORS if is_atri else OTHER_PORTRAIT_COLORS
        scale = min(1.0, max_h / upper.height)
        nw = max(1, round(upper.width * scale))
        nh = max(1, round(upper.height * scale))
        resized = upper.resize((nw, nh), Image.Resampling.LANCZOS)
        quant = resized.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        buf = io.BytesIO()
        quant.save(buf, format="PNG", optimize=True)
        raw = buf.getvalue()
        bbox = quant.convert("RGBA").getchannel("A").getbbox()
        assert bbox, f"Empty alpha bbox for {key}"
        return key, raw, quant.size, bbox, meta

    portrait_assets: dict[str, dict] = {}
    stored_pt: dict[str, dict] = {}
    char_bytes = collections.Counter()
    char_files: dict[str, set[str]] = collections.defaultdict(set)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for key, raw, size, bbox, meta in pool.map(encode_portrait, composed_items):
            h = hashlib.sha256(raw).hexdigest()[:16] + ".png"
            (IMAGES / h).write_bytes(raw)
            stored_pt[h] = {"size": list(size), "bytes": len(raw), "character": meta["character"], "base": meta["base"]}
            char_bytes[meta["character"]] += len(raw)
            char_files[meta["character"]].add(h)
            portrait_assets[key] = {
                "src": "/common/images/" + h,
                "size": size,
                "bbox": bbox,
                "character": meta["character"],
                "base": meta["base"],
            }

    # Verify deduplicated portrait bytes per character
    char_dedup_bytes = {
        ch: sum(stored_pt[h]["bytes"] for h in hashes) for ch, hashes in sorted(char_files.items())
    }
    print(f"   Portraits: {len(portrait_assets)} combos -> {len(stored_pt)} unique PNGs ({sum(x['bytes'] for x in stored_pt.values()):,} B)", flush=True)

    # Resolve all 4,799 visual snapshots
    print("2. Rendering 432x243 JPEG q=80 backgrounds & aligning full-cast sprites...", flush=True)
    visuals: dict[str, dict] = {}
    provenance: dict[str, dict] = {}
    total_sprite_refs = 0
    char_story_refs = collections.Counter()
    waku_excluded = 0

    for identifier, snapshot in snapshots.items():
        art = []
        people = []
        excluded = []
        for order, (name, kind, state) in enumerate(snapshot):
            if state.get("showmode") not in (1, 3):
                continue
            image = state.get("redraw", {}).get("imageFile", {})
            if not image:
                continue
            actions = dict((a[0], a[1]) for a in state.get("action", []) if len(a) >= 2)
            if kind in ("bu", "character"):
                key = json.dumps([image["file"], image.get("options", {})], ensure_ascii=False, sort_keys=True)
                assert key in portrait_assets, (identifier, key)
                people.append((float(actions.get("xpos", 0)), order, actions, key))
            elif PRESENTATION.match(image["file"]) or get_meta(image["file"]) is None:
                if image["file"].lower() == "waku":
                    waku_excluded += 1
                ignored.add(image["file"])
                excluded.append(image["file"])
            else:
                art.append({"name": name, "kind": kind, "file": image["file"], "actions": actions, "index": order})

        names, primary, overlays = resolve_scene(art)
        bg = build_background(names, overlays)
        provenance[identifier] = {
            "primary": primary["file"] if primary else None,
            "overlays": [x[0] for x in overlays],
            "omittedPresentation": excluded,
            "background": bg,
        }

        visible_people = []
        for x, order, actions, key in people:
            opacity = actions.get("opacity", 255)
            if opacity <= 0:
                continue
            rank = (-actions.get("zpos", 0), actions.get("order", 0), order)
            primary_rank = (
                (-primary["actions"].get("zpos", 233 if primary["kind"] == "stage" else -60), primary["actions"].get("order", 0), primary["index"])
                if primary
                else None
            )
            if primary_rank is not None and rank < primary_rank:
                continue
            pa = portrait_assets[key]
            visible_people.append((x, order, opacity, pa))

        visible_people.sort(key=lambda item: (item[0], item[1]))
        sprites = []
        count_vis = min(3, len(visible_people))
        for i, (_, _, opacity, pa) in enumerate(visible_people[:3]):
            center = 216 if count_vis == 1 else (108 + 216 * i if count_vis == 2 else 72 + 144 * i)
            base_sprite = {"src": pa["src"], "width": pa["size"][0], "height": pa["size"][1], "left": round(center - pa["size"][0] / 2), "top": 0, "opacity": opacity / 255}
            sp = aligned_sprite(base_sprite, pa["size"], single=(count_vis == 1))
            vb = visible_bottom(sp, pa["size"], pa["bbox"])
            assert vb >= SCENE_HEIGHT + 16, f"Portrait floating ({vb} < {SCENE_HEIGHT + 16}) in {identifier}: {pa['src']}"
            sprites.append(sp)
            total_sprite_refs += 1
            char_story_refs[pa["character"]] += 1

        visuals[identifier] = {"background": bg, "sprites": sprites}

    # Build 31-group / 71-variant gallery
    print("3. Rendering 31-group / 71-variant CG gallery...", flush=True)
    gallery = []
    for row in csv.reader((SOURCE / "vol1/cglist_10.csv.utf8.txt").read_text("utf-8").splitlines()):
        if not row or row[0].startswith("#") or row[1] == "movie.ks":
            continue
        variants = []
        for cell in row[2:]:
            if not cell:
                continue
            parts = cell.split("|")
            names = [x for x in parts[1:] if x] if len(parts) > 1 else [cell.split("?")[0]]
            if not all(n.lower() in lookup or n in ALIASES for n in names):
                ignored.update(n for n in names if n.lower() not in lookup and n not in ALIASES)
                continue
            variants.append(build_background(names[:1], [(n, {}) for n in names[1:]]))
        if variants:
            gallery.append({"label": "CG " + row[0].removeprefix("thum_").upper(), "variants": variants})

    assert len(gallery) == 31, len(gallery)
    assert sum(len(g["variants"]) for g in gallery) == 71, sum(len(g["variants"]) for g in gallery)

    # Write story chunks & check maxChunkBytes
    print("4. Writing story chunks & cleaning obsolete images...", flush=True)
    max_chunk_bytes = 0
    chunk_count = 0
    passages = 0
    for path in sorted((ROOT / "converted/story").rglob("*.json")):
        frames = json.loads(path.read_text("utf-8"))
        for frame in frames:
            frame["art"] = visuals[frame.pop("visual")]
            frame.pop("sourceIndex", None)
        passages += len(frames)
        dst = OUT / "story" / path.relative_to(ROOT / "converted/story")
        dst.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(frames, ensure_ascii=False, separators=(",", ":"))
        dst.with_suffix(".txt").write_text(payload, encoding="utf-8")
        sz = len(payload.encode("utf-8"))
        max_chunk_bytes = max(max_chunk_bytes, sz)
        chunk_count += 1

    assert passages == 12172, passages
    assert chunk_count == 277, chunk_count

    (OUT / "gallery.txt").write_text(json.dumps(gallery, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (ROOT / "converted/visual-map.json").write_text(json.dumps(provenance, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # Ensure 0.1.7 choice policy is applied on converted/graph.json & src/common/graph.js
    graph = json.loads((ROOT / "converted/graph.json").read_text("utf-8"))
    for node in graph["nodes"].values():
        for chunk in node["chunks"]:
            chunk["file"] = str(Path(chunk["file"]).with_suffix(".txt")).replace("\\", "/")
    (OUT / "graph.js").write_text("export const graph=" + json.dumps(graph, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "tools/apply-choice-policy.py")], check=True)

    # Remove obsolete image hashes from src/common/images
    keep_files = set(stored_bg) | set(stored_pt)
    removed_old = 0
    for old in IMAGES.iterdir():
        if old.is_file() and re.fullmatch(r"[0-9a-f]{16}\.(png|jpg)", old.name) and old.name not in keep_files:
            old.unlink()
            removed_old += 1

    report = {
        "variant": "HD Upgrade Option A (Full Cast, Zero Expression Pruning)",
        "bgSize": [BG_WIDTH, BG_HEIGHT],
        "bgJpegQuality": BG_QUALITY,
        "bgCount": len(stored_bg),
        "bgBytes": sum(x["bytes"] for x in stored_bg.values()),
        "cnMappedImages": cn_swaps_used,
        "atriPortraitMaxHeight": ATRI_PORTRAIT_MAX_H,
        "atriPortraitPalette": ATRI_PORTRAIT_COLORS,
        "otherPortraitMaxHeight": OTHER_PORTRAIT_MAX_H,
        "otherPortraitPalette": OTHER_PORTRAIT_COLORS,
        "portraitMaxHeight": ATRI_PORTRAIT_MAX_H,
        "portraitPalette": ATRI_PORTRAIT_COLORS,
        "portraitCombinations": len(portrait_assets),
        "portraitCount": len(stored_pt),
        "portraitBytes": sum(x["bytes"] for x in stored_pt.values()),
        "portraitPerCharacterFiles": {ch: len(hashes) for ch, hashes in sorted(char_files.items())},
        "portraitPerCharacterBytes": char_dedup_bytes,
        "visibleSpriteInstancesAcrossVisualSnapshots": total_sprite_refs,
        "wakuExcludedReferences": waku_excluded,
        "galleryGroups": len(gallery),
        "galleryVariants": sum(len(g["variants"]) for g in gallery),
        "storyPassages": passages,
        "storyChunks": chunk_count,
        "maxStoryChunkBytes": max_chunk_bytes,
        "removedObsoleteImageFiles": removed_old,
        "omittedPresentationReferences": sorted(ignored),
    }
    (ROOT / "reports/hd-assets-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("HD_ASSETS_OK", json.dumps({k: v for k, v in report.items() if k != "omittedPresentationReferences"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
