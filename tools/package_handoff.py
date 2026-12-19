"""Stop 3.2: Package handoff-to-user deliverables and SHA256SUMS.txt."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(r"E:\Antigravity\atri-hd-rw5")
HANDOFF = ROOT / "handoff-to-user"
SCREENSHOTS = HANDOFF / "screenshots"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if HANDOFF.exists():
        shutil.rmtree(HANDOFF)
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((ROOT / "src/manifest.json").read_text("utf-8"))
    version = manifest["versionName"]
    rpk_src = ROOT / f"dist/{manifest['package']}.debug.{version}.rpk"
    assert rpk_src.exists(), f"Missing built RPK: {rpk_src}"

    rpk_dst = HANDOFF / f"ATRI-RW5-{version}-正式版.rpk"
    bin_dst = HANDOFF / f"ATRI-RW5-{version}-正式版.bin"
    shutil.copy2(rpk_src, rpk_dst)
    shutil.copy2(rpk_src, bin_dst)

    for fname in ("README.md",):
        shutil.copy2(ROOT / fname, HANDOFF / fname)
    for fname in ("package-audit.json", "budget.json"):
        shutil.copy2(ROOT / "reports" / fname, HANDOFF / fname)

    for shot in ("compare-cg.png", "compare-portrait.png", "screen-title.png", "screen-title-clear.png", "screen-portrait.png", "screen-portrait-long.png", "screen-extra.png", "screen-config.png", "screen-cg.png", "screen-op.png"):
        src_shot = ROOT / "reports" / shot
        assert src_shot.exists(), f"Missing screenshot: {src_shot}"
        shutil.copy2(src_shot, SCREENSHOTS / shot)

    # Create source zip excluding probe/, build/, dist/, handoff-to-user/, __pycache__
    src_zip = HANDOFF / f"ATRI-RW5-{version}-正式版-源码.zip"
    include_roots = ("src", "runtime", "tools", "tests", "licenses", "reports")
    include_files = ("package.json", "LICENSE", "README.md", "WORK_PROGRESS.md", "converted/graph.json")
    with zipfile.ZipFile(src_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for rel in include_files:
            fp = ROOT / rel
            if fp.exists():
                z.write(fp, "atri-hd-rw5/" + rel)
        for folder in include_roots:
            base = ROOT / folder
            if not base.exists():
                continue
            for fp in sorted(base.rglob("*")):
                if fp.is_dir():
                    continue
                if "__pycache__" in fp.parts or "compat-toolkit" in fp.parts:
                    continue
                z.write(fp, "atri-hd-rw5/" + fp.relative_to(ROOT).as_posix())

    sums = []
    for fp in sorted(HANDOFF.rglob("*")):
        if fp.is_file() and fp.name != "SHA256SUMS.txt":
            rel = fp.relative_to(HANDOFF).as_posix()
            sums.append(f"{sha256_file(fp)}  {rel}")
    (HANDOFF / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print("HANDOFF_OK", json.dumps({"files": len(sums), "rpkBytes": rpk_dst.stat().st_size, "srcZipBytes": src_zip.stat().st_size}, ensure_ascii=False))


if __name__ == "__main__":
    main()
