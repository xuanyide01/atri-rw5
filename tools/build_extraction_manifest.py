"""Build complete XP3 extraction manifest using MD5 filename matching (no Adler-32 collisions)."""
from __future__ import annotations

import hashlib
import json
import struct
import zlib
from pathlib import Path
from xp3 import chunks, index

STEAM_ROOT = Path(r"G:\SteamLibrary\steamapps\common\ATRI -My Dear Moments-")
ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "probe"
PROBE.mkdir(parents=True, exist_ok=True)


def read_raw_index(xp3_path: Path) -> bytes:
    with xp3_path.open("rb") as f:
        f.seek(11)
        offset = struct.unpack("<Q", f.read(8))[0]
        parts = []
        for _ in range(16):
            f.seek(offset)
            flag = f.read(1)[0]
            size = struct.unpack("<Q", f.read(8))[0]
            if flag & 1:
                f.read(8)
            part = f.read(size)
            if flag & 1:
                part = zlib.decompress(part)
            parts.append(part)
            if not (flag & 128):
                break
            offset = struct.unpack("<Q", f.read(8))[0]
        return b"".join(parts)


def main() -> None:
    manifest = []
    stats = {}
    for archive_name in ["data.xp3", "vol1.xp3", "bgimage.xp3", "fgimage.xp3"]:
        xp3_path = STEAM_ROOT / archive_name
        entries = index(xp3_path)
        raw_idx = read_raw_index(xp3_path)
        md5_map: dict[str, str] = {}
        warning_count = 0
        for tag, payload in chunks(raw_idx):
            if tag == "hnfn" and len(payload) >= 6:
                _, n = struct.unpack_from("<IH", payload)
                if n > 0 and 6 + 2 * n <= len(payload):
                    name = payload[6 : 6 + 2 * n].decode("utf-16-le", errors="replace")
                    if name.startswith("$$$ This is a protected archive."):
                        warning_count += 1
                        continue
                    lower = name.lower()
                    for enc in ("utf-8", "utf-16-le"):
                        digest = hashlib.md5(lower.encode(enc)).hexdigest()
                        md5_map[digest] = name

        resolved_count = 0
        skipped_warning = 0
        for entry in entries:
            ename = entry["name"]
            if ename == "startup.tjs":
                resolved = ename
            elif ename in md5_map:
                resolved = md5_map[ename]
                resolved_count += 1
            elif ename == "0a784000b881a52857d00317f545af36":
                skipped_warning += 1
                continue
            else:
                raise RuntimeError(f"Unresolved XP3 entry in {archive_name}: {ename}")
            manifest.append(
                {
                    "archive": archive_name,
                    "resolvedName": resolved.replace("\\", "/"),
                    "flags": entry["flags"],
                    "original": entry["original"],
                    "adler": entry["adler"],
                    "segments": entry["segments"],
                }
            )
        stats[archive_name] = {
            "totalEntries": len(entries),
            "resolvedEntries": resolved_count + (1 if archive_name == "data.xp3" else 0),
            "skippedWarning": skipped_warning,
            "warningHnfn": warning_count,
        }

    out_path = PROBE / "extraction-manifest.json"
    out_path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"manifestCount": len(manifest), "archives": stats}, ensure_ascii=False))


if __name__ == "__main__":
    main()
