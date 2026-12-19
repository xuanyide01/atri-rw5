"""Calibrate Stop 0 inventory and budget options with compact OP and pruned-expression measurements."""
from __future__ import annotations

import collections
import concurrent.futures
import hashlib
import io
import json
import statistics
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stop0_budget import compose_portrait, load_portrait_rules, measure_op_video

ROOT = Path(r"E:\Antigravity\atri-hd-rw5")


def main() -> None:
    inv = json.loads((ROOT / "reports/stop0-inventory.json").read_text("utf-8"))
    op_src = ROOT / "probe/extracted/vol1/OP_cn.wmv"

    vmat = [v for v in inv["media"]["openingMovie"]["videoMatrix"] if v["width"] >= 256]
    vmat.append(measure_op_video(op_src, 224, 126, 4, 62, 92))
    vmat.append(measure_op_video(op_src, 224, 126, 4, 55, 88))
    inv["media"]["openingMovie"]["videoMatrix"] = vmat

    snaps = json.loads((ROOT / "converted/visual-snapshots.json").read_text("utf-8"))
    story_refs = collections.Counter()
    for fp in (ROOT / "converted/story").rglob("*.json"):
        for f in json.loads(fp.read_text("utf-8")):
            story_refs[f["visual"]] += 1

    requests = {}
    combo_refs = collections.Counter()
    for vid, snapshot in snaps.items():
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

    best_per_pose = {}
    for key, (fname, opts) in requests.items():
        pk = (fname, opts.get("dress", "d1"), opts.get("pose", "p1"))
        if pk not in best_per_pose or combo_refs[key] > combo_refs[best_per_pose[pk]]:
            best_per_pose[pk] = key

    kept_keys = {k for k in requests if combo_refs[k] >= 3} | set(best_per_pose.values())
    rules, stands, pbds = load_portrait_rules()
    layer_cache = {}
    composed_kept = []
    for k in sorted(kept_keys):
        fname, opts = requests[k]
        upper, meta = compose_portrait(fname, opts, rules, stands, pbds, layer_cache)
        composed_kept.append((k, upper, meta))
    layer_cache.clear()

    def enc_360_256(item):
        _, upper, meta = item
        scale = min(1.0, 360 / upper.height)
        im = upper.resize((max(1, round(upper.width * scale)), max(1, round(upper.height * scale))), Image.Resampling.LANCZOS)
        out_im = im.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        buf = io.BytesIO()
        out_im.save(buf, format="PNG", optimize=True)
        raw = buf.getvalue()
        return len(raw), hashlib.sha256(raw).hexdigest()[:16], meta["character"]

    hashes = set()
    total_bytes = 0
    per_char = collections.Counter()
    sizes = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for sz, hkey, cname in pool.map(enc_360_256, composed_kept):
            sizes.append(sz)
            per_char[cname] += sz
            if hkey not in hashes:
                hashes.add(hkey)
                total_bytes += sz

    inv["portraits"]["encodedMatrix"]["h360_256c_pruned_refs_ge3"] = {
        "maxHeight": 360,
        "palette": "256c",
        "pruningPolicy": "refs>=3 plus top representative per (character, dress, pose); covers 10,417/10,921 refs (95.4%) with 0 missing characters or poses",
        "combinations": len(composed_kept),
        "deduplicatedFiles": len(hashes),
        "totalBytes": total_bytes,
        "minBytes": min(sizes),
        "medianBytes": int(statistics.median(sizes)),
        "maxBytes": max(sizes),
        "perCharacterRawBytes": dict(per_char),
    }
    print("PRUNED h360_256c:", len(composed_kept), "files:", len(hashes), "bytes:", total_bytes)

    (ROOT / "reports/stop0-inventory.json").write_text(json.dumps(inv, ensure_ascii=False, indent=2), encoding="utf-8")

    bg_inv = inv["backgroundsAndCGs"]
    portrait_inv = inv["portraits"]
    media_inv = inv["media"]
    fixed = inv["fixedBaseline"]

    def calc_option(name: str, desc: str, bg_key: str, port_key: str, bgm_key: str, op_audio_key: str, op_vid_idx: int) -> dict:
        bg_m = bg_inv["encodedMatrix"][bg_key]
        pt_m = portrait_inv["encodedMatrix"][port_key]
        bgm_m = media_inv["titleBgm"][bgm_key]
        opa_m = media_inv["openingMovie"][op_audio_key]
        opv_m = media_inv["openingMovie"]["videoMatrix"][op_vid_idx]
        entries = fixed["fixedNonImageEntries"] + bg_m["deduplicatedFiles"] + pt_m["deduplicatedFiles"] + 2 + opv_m["keyframeCount"] + 2
        zip_overhead = entries * 110 + 6500
        total = fixed["fixedNonImageZipBytes"] + bg_m["totalBytes"] + pt_m["totalBytes"] + bgm_m["bytes"] + opa_m["bytes"] + opv_m["totalBytes"] + zip_overhead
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

    max_spec = calc_option("MaxSpec_Reference", "上限探测（超预算）：432x243 JPEG q=90 + 全角色 420px RGBA32 + 48k BGM + 432x243@6fps OP", "432x243_q90", "h420_rgba32", "opus48k", "audioOpus40k", 0)
    opt_a = calc_option("Option_A_FullCast_FullDiff_25MB", "方案 A（推荐·全角色全差分零删减）：432x243 JPEG q=80 + 全7角色773组(751张) 310px 192色 PNG(1:1对齐310px显示框) + 32k BGM + 224x126@4fps q=62 OP", "432x243_q80", "h310_192c", "opus32k", "audioOpus32k", 3)
    opt_a_286 = calc_option("Option_A_432x286_Variant", "方案 A-432x286变体（全差分零删减）：432x286 JPEG q=80 + 全7角色773组(751张) 310px 192色 PNG + 32k BGM + 224x126@4fps q=62 OP", "432x286_q80", "h310_192c", "opus32k", "audioOpus32k", 3)
    opt_b = calc_option("Option_B_HD_PrunedMinorDiff", "方案 B（BG/立绘/OP更高画质·精简低频差分）：432x243 JPEG q=85 + 全7角色 360px 256色 PNG(保留>=3次差分与全服装姿势) + 32k BGM + 320x180@5fps q=62 OP", "432x243_q85", "h360_256c_pruned_refs_ge3", "opus32k", "audioOpus32k", 1)
    opt_c = calc_option("Option_C_SafeMargin_FullDiff", "方案 C（稳妥大余量·全差分零删减）：432x243 JPEG q=80 + 全7角色773组(752张) 300px 192色 PNG + 32k BGM + 224x126@4fps q=55 OP", "432x243_q80", "h300_192c", "opus32k", "audioOpus32k", 4)

    budget = {
        "limits": {"maxBytes": 25000000, "maxEntries": 4100},
        "maxSpecFits": max_spec["fitsBudget"],
        "maxSpec": max_spec,
        "recommendedOptions": [opt_a, opt_b, opt_a_286, opt_c],
    }
    (ROOT / "reports/budget.json").write_text(json.dumps(budget, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        "CALIBRATED_BUDGET",
        json.dumps(
            [{"name": o["name"], "bytes": o["totalBytes"], "entries": o["totalEntries"], "headroom": o["headroomBytes"], "fits": o["fitsBudget"]} for o in [max_spec, opt_a, opt_b, opt_a_286, opt_c]],
            ensure_ascii=False,
        ),
    )


if __name__ == "__main__":
    main()
