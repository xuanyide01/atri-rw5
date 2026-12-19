"""Decode all FG PBD files and inspect portrait tier sizes (_s / _m / _l / _ll)."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
import importlib.util
_spec = importlib.util.spec_from_file_location("decode_pbd", Path(__file__).resolve().parent / "decode-pbd.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
decode = _mod.decode

ROOT = Path(__file__).resolve().parents[1]
FG = ROOT / "probe/extracted/fgimage"
NORM = lambda s: unicodedata.normalize("NFKC", s)


def main() -> None:
    count = 0
    for p in sorted(FG.rglob("*.pbd")):
        result = decode(p.read_bytes())
        p.with_suffix(".pbd.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        count += 1

    # Summarize canvas sizes across all PBD tiers (_s, _m, _l, _ll) and characters
    tiers: dict[str, dict] = {}
    for p in sorted(FG.rglob("*.pbd.json")):
        records = json.loads(p.read_text("utf-8"))
        hdr = records[0]
        stem = p.name.removesuffix(".pbd.json")
        m = re.match(r"^(.+?)_(s|m|l|ll)$", stem)
        base, tier = (m.group(1), m.group(2)) if m else (stem, "other")
        tiers.setdefault(base, {})[tier] = {
            "canvas": [hdr["width"], hdr["height"]],
            "layers": len(records) - 1,
        }

    # Check TLG files per tier
    tlg_counts = {"s": 0, "m": 0, "l": 0, "ll": 0, "other": 0}
    for p in FG.rglob("*.tlg"):
        m = re.search(r"_(s|m|l|ll)_\d+\.tlg$", p.name)
        tlg_counts[m.group(1) if m else "other"] += 1

    report = {
        "pbdDecoded": count,
        "tlgCounts": tlg_counts,
        "bases": tiers,
    }
    (ROOT / "reports/pbd-tiers.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PBD_DECODED", count, "TLG_COUNTS", json.dumps(tlg_counts))
    for base, info in sorted(tiers.items()):
        print(f"  {base:10s}:", {k: v["canvas"] for k, v in sorted(info.items())})


if __name__ == "__main__":
    main()
