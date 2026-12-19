"""Stop 1.3: Render side-by-side comparison images (0.1.9 vs 0.2.0) for CG and Portraits."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"E:\Antigravity\atri-hd-rw5")
OLD_RPK = Path(r"D:\codex\移植项目\atri-rw5\最终交付\ATRI-RW5-0.1.9-轻量版.rpk")
FONT_PATH = ROOT / "src/common/atri-text.otf"
OUT_DIR = ROOT / "reports"


def load_font(size: int):
    try:
        return ImageFont.truetype(str(FONT_PATH), size)
    except Exception:
        return ImageFont.load_default()


def main() -> None:
    font_title = load_font(22)
    font_sub = load_font(16)

    new_gal = json.loads((ROOT / "src/common/gallery.txt").read_text("utf-8"))
    with zipfile.ZipFile(OLD_RPK) as z:
        old_gal = json.loads(z.read("common/gallery.txt"))
        old_cg_bytes = z.read(old_gal[0]["variants"][0].lstrip("/"))
        old_cg = Image.open(io.BytesIO(old_cg_bytes)).convert("RGB")

        new_cg_path = ROOT / "src" / new_gal[0]["variants"][0].lstrip("/")
        new_cg_raw = new_cg_path.read_bytes()
        new_cg = Image.open(io.BytesIO(new_cg_raw)).convert("RGB")

        # Compare CG (scale old 320x180 up with NEAREST to 432x243 so pixel clarity gap vs native 432x243 is clearly visible, plus show actual size)
        old_cg_disp = old_cg.resize((432, 243), Image.Resampling.NEAREST)
        cg_canvas = Image.new("RGB", (924, 340), "#eef6fb")
        draw = ImageDraw.Draw(cg_canvas)
        draw.text((20, 12), "CG 对照：0.1.9 (320×180) vs 0.2.1 (432×243 原图重导)", fill="#173f5b", font=font_title)
        cg_canvas.paste(old_cg_disp, (20, 52))
        cg_canvas.paste(new_cg, (472, 52))
        draw.text((20, 304), f"旧 0.1.9: {old_cg.width}×{old_cg.height} · {len(old_cg_bytes):,} B (放大显示)", fill="#5a768d", font=font_sub)
        draw.text((472, 304), f"新 0.2.1: {new_cg.width}×{new_cg.height} · {len(new_cg_raw):,} B (原生 432×243 q=80)", fill="#176690", font=font_sub)
        cg_canvas.save(OUT_DIR / "compare-cg.png", optimize=True)

        # Find an Atri portrait frame & a Minamo/Ryuji restored portrait frame from b102/b101
        old_b102 = json.loads(z.read("common/story/b102/start-000.txt"))
        new_b102 = json.loads((ROOT / "src/common/story/b102/start-000.txt").read_text("utf-8"))
        atri_idx = next(i for i, f in enumerate(old_b102) if f["art"]["sprites"])
        old_atri_src = old_b102[atri_idx]["art"]["sprites"][0]["src"].lstrip("/")
        old_atri_raw = z.read(old_atri_src)
        old_atri = Image.open(io.BytesIO(old_atri_raw)).convert("RGBA")

        new_atri_src = new_b102[atri_idx]["art"]["sprites"][0]["src"].lstrip("/")
        new_atri_raw = (ROOT / "src" / new_atri_src).read_bytes()
        new_atri = Image.open(io.BytesIO(new_atri_raw)).convert("RGBA")

        # Find a non-Atri character portrait in new b101 or b102 (where old had 0 sprites)
        other_old_f = None
        other_new_f = None
        for p in sorted((ROOT / "src/common/story").rglob("*.txt")):
            rel = p.relative_to(ROOT / "src").as_posix()
            nf_list = json.loads(p.read_text("utf-8"))
            of_list = json.loads(z.read(rel))
            for of, nf in zip(of_list, nf_list):
                if not of["art"]["sprites"] and nf["art"]["sprites"] and nf.get("speaker"):
                    other_old_f = of
                    other_new_f = nf
                    break
            if other_new_f:
                break

        other_new_src = other_new_f["art"]["sprites"][0]["src"].lstrip("/")
        other_new_raw = (ROOT / "src" / other_new_src).read_bytes()
        other_new = Image.open(io.BytesIO(other_new_raw)).convert("RGBA")

        pt_canvas = Image.new("RGB", (980, 420), "#eef6fb")
        pd = ImageDraw.Draw(pt_canvas)
        pd.text((20, 12), "立绘对照：亚托莉 (216px -> 310px) 与恢复角色立绘 (0.1.9 已删 -> 0.2.1 全 7 角色)", fill="#173f5b", font=font_title)

        # Panel 1: Old Atri (upscaled NEAREST to 310px height for visual comparison on same scale)
        old_scale = 310 / old_atri.height
        old_atri_disp = old_atri.resize((round(old_atri.width * old_scale), 310), Image.Resampling.NEAREST)
        pd.rectangle((20, 52, 240, 362), fill="#d8eaf5", outline="#92bdd6")
        pt_canvas.paste(old_atri_disp, (130 - old_atri_disp.width // 2, 52), old_atri_disp)
        pd.text((20, 372), f"旧亚托莉: {old_atri.width}×{old_atri.height}\n{len(old_atri_raw):,} B (192色)", fill="#5a768d", font=font_sub)

        # Panel 2: New Atri
        pd.rectangle((260, 52, 480, 362), fill="#d8eaf5", outline="#176690")
        pt_canvas.paste(new_atri, (370 - new_atri.width // 2, 52), new_atri)
        pd.text((260, 372), f"新亚托莉: {new_atri.width}×{new_atri.height}\n{len(new_atri_raw):,} B (310px)", fill="#176690", font=font_sub)

        # Panel 3: Old Other Character (Deleted)
        pd.rectangle((510, 52, 730, 362), fill="#e5eef4", outline="#b4c8d8")
        pd.text((545, 195), "0.1.9 已删除\n(无立绘)", fill="#7a93a8", font=font_title)
        pd.text((510, 372), f"旧其他角色 ({other_new_f['speaker']})\n0 张", fill="#5a768d", font=font_sub)

        # Panel 4: New Restored Other Character (encoded 200px scaled to 310px display)
        pd.rectangle((750, 52, 960, 362), fill="#d8eaf5", outline="#176690")
        other_disp = other_new.resize((round(other_new.width * 310 / other_new.height), 310), Image.Resampling.LANCZOS)
        pt_canvas.paste(other_disp, (855 - other_disp.width // 2, 52), other_disp)
        pd.text((750, 372), f"新恢复 ({other_new_f['speaker']}): {other_new.width}×{other_new.height}\n{len(other_new_raw):,} B (128色)", fill="#176690", font=font_sub)

        pt_canvas.save(OUT_DIR / "compare-portrait.png", optimize=True)
        print("COMPARISONS_OK", str(OUT_DIR / "compare-cg.png"), str(OUT_DIR / "compare-portrait.png"))


if __name__ == "__main__":
    main()
