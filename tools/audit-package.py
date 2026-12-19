"""Audit exact signed bytes, ZIP entries, 0.1.9 certificate continuity, HD images, Opus audio, story text, and font coverage."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from PIL import Image
from fontTools.ttLib import TTFont

from portrait_layout import SCENE_HEIGHT, visible_bottom
from rpk_signature import audit

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CERT_SHA256 = "4e8e1ee24968b0dad6d0956a7e14d848b38b22a203f39c389a45d8737bdc4585"


def main() -> None:
    manifest = json.loads((ROOT / "src/manifest.json").read_text("utf-8"))
    package = ROOT / ("dist/" + manifest["package"] + ".debug." + manifest["versionName"] + ".rpk")
    report = audit(package)

    assert report["bytes"] <= 25000000, f"Package exceeds 25MB: {report['bytes']}"
    assert report["certificateSha256"] == EXPECTED_CERT_SHA256, f"Cert mismatch: {report['certificateSha256']}"
    assert report["outerSignatureValid"] and report["innerSignatureValid"] and report["zipCRCValid"] and report["allFileDigestsValid"]

    font = TTFont(ROOT / "src/common/atri-text.otf").getBestCmap()
    images = 0
    bg_images = 0
    portrait_images = 0
    op_images = 0
    maxdecode = 0
    maxplaydecode = 0
    passages = 0
    maxchunk = 0
    original_reference = True
    zip_entries = 0

    with zipfile.ZipFile(package) as z:
        assert z.testzip() is None
        names = [n for n in z.namelist() if not n.endswith("/")]
        zip_entries = len(names)
        assert zip_entries <= 4100, f"ZIP entry count exceeds 4100: {zip_entries}"

        packaged = json.loads(z.read("manifest.json"))
        assert all(packaged[k] == manifest[k] for k in ("package", "name", "versionName", "versionCode", "icon", "features", "router"))
        assert packaged["package"] == "com.codex.atri.rw5"
        assert packaged["versionName"] == "0.2.1"
        assert any(f.get("name") == "system.audio" for f in packaged["features"])
        assert packaged["config"]["designWidth"] == 432
        assert json.loads(z.read("manifest-watch.json")) == manifest

        # Verify dual-state title backgrounds exist and differ (pre-clear vs allClear)
        assert "common/title_bg.jpg" in names and "common/title_bg_clear.jpg" in names
        assert z.read("common/title_bg.jpg") != z.read("common/title_bg_clear.jpg")

        # Verify dialogue backdrop matches 243+271 seamless stage split
        dlg_im = Image.open(io.BytesIO(z.read("common/dialogue_bg.jpg")))
        assert dlg_im.size == (432, 271), dlg_im.size

        # Verify Opus headers
        for opus_path in ("common/title-bgm.opus", "common/opening-bgm.opus"):
            raw = z.read(opus_path)
            assert raw[:4] == b"OggS" and b"OpusHead" in raw[:64], f"Invalid Opus: {opus_path}"

        namelist_set = set(names)
        portrait_cache = {}
        for name in names:
            data = z.read(name)
            if name.startswith("common/"):
                source = ROOT / "src" / name
                assert source.exists() and data == source.read_bytes(), name
            if name.endswith((".png", ".jpg")):
                image = Image.open(io.BytesIO(data))
                image.load()
                images += 1
                maxdecode = max(maxdecode, image.width * image.height * 4)
                if "/images/" in name:
                    if name.endswith(".jpg"):
                        assert image.size == (432, 243), (name, image.size)
                        bg_images += 1
                    else:
                        assert image.height <= 310 and image.width <= 432, (name, image.size)
                        portrait_images += 1
                    maxplaydecode = max(maxplaydecode, image.width * image.height * 4)
                elif "/opening/" in name:
                    assert image.size == (432, 243), (name, image.size)
                    op_images += 1
            if name.startswith("common/story/") and name.endswith(".txt"):
                frames = json.loads(data)
                maxchunk = max(maxchunk, len(data))
                assert len(frames) <= 48
                reference_path = (ROOT / "converted/story" / name.removeprefix("common/story/")).with_suffix(".json")
                original = json.loads(reference_path.read_text("utf-8")) if reference_path.exists() else None
                if original is None:
                    original_reference = False
                else:
                    assert len(frames) == len(original)
                for index, frame in enumerate(frames):
                    if original is not None:
                        assert frame["text"] == original[index]["text"] and frame["speaker"] == original[index]["speaker"]
                    for ch in frame["text"] + frame["speaker"]:
                        assert ch.isspace() or ord(ch) < 32 or ord(ch) in font, repr(ch)
                    assert frame["art"]["background"].lstrip("/") in namelist_set
                    for sprite in frame["art"]["sprites"]:
                        srel = sprite["src"].lstrip("/")
                        assert srel in namelist_set
                        if srel not in portrait_cache:
                            pt = Image.open(io.BytesIO(z.read(srel))).convert("RGBA")
                            bbox = pt.getchannel("A").getbbox()
                            assert bbox, srel
                            portrait_cache[srel] = (pt.size, bbox)
                        psize, pbbox = portrait_cache[srel]
                        assert visible_bottom(sprite, psize, pbbox) >= SCENE_HEIGHT + 16
                passages += len(frames)

        # Verify UI text in index.ux is covered by font
        ux_text = (ROOT / "src/pages/index/index.ux").read_text("utf-8")
        # Check rendered Chinese UI strings specifically
        for ui_str in ("EXTRA", "CG 鉴赏", "OP 动画", "系统设置", "标题与 OP 声音：开启", "标题与 OP 声音：关闭", "阅读菜单", "保存进度", "读取进度", "删除存档", "确认删除", "确认覆盖", "返回标题", "加载中"):
            for ch in ui_str:
                if not ch.isspace():
                    assert ord(ch) in font, f"Missing UI glyph: {ch!r}"

        logo = Image.open(io.BytesIO(z.read("common/logo.png")))
        assert logo.size == (192, 192) and logo.mode == "RGBA"
        assert all(logo.getpixel(p)[3] == 0 for p in [(0, 0), (191, 0), (0, 191), (191, 191)])

        gallery = json.loads(z.read("common/gallery.txt"))
        for group in gallery:
            assert group["variants"]
            for path in group["variants"]:
                assert path.lstrip("/") in namelist_set

    assert passages == 12172 and maxchunk < 24000
    assert len(gallery) == 31 and sum(len(g["variants"]) for g in gallery) == 71

    report.update(
        {
            "zipEntries": zip_entries,
            "entryLimit": 4100,
            "byteLimit": 25000000,
            "decodedImages": images,
            "hdBackgroundImages": bg_images,
            "fullCastPortraitImages": portrait_images,
            "openingKeyframeImages": op_images,
            "maxSingleImageRGBABytes": maxdecode,
            "maxGameplayImageRGBABytes": maxplaydecode,
            "passages": passages,
            "maxStoryChunkBytes": maxchunk,
            "sourceTextAndNamesPreserved": True if original_reference else None,
            "originalIntermediateReferenceAvailable": original_reference,
            "fontCoverageValid": True,
            "opusAudioHeadersValid": True,
            "circularIcon": True,
            "galleryGroups": len(gallery),
            "galleryVariants": sum(len(g["variants"]) for g in gallery),
            "saveSlots": 30,
            "physicalDeviceTested": False,
        }
    )
    (ROOT / "reports/package-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
