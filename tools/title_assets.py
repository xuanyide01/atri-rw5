"""Original title art/buttons with dual-state background (pre-clear vs allClear) and crisp 4:4:4 top CG."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter


def build_title(source: Path, probe: Path, out: Path) -> None:
    def make_bg(src_name: str, dst_name: str, crop_box: tuple[int, int, int, int]) -> None:
        title = Image.new("RGB", (432, 514))
        draw = ImageDraw.Draw(title)
        for y in range(243, 514):
            t = (y - 243) / 271
            draw.line((0, y, 431, y), fill=tuple(round(a + (b - a) * t) for a, b in zip((236, 247, 253), (213, 234, 247))))
        for offset in range(4):
            draw.arc((250 - offset * 22, 324 - offset * 12, 572 + offset * 18, 601 + offset * 16), 170, 320, fill="#bad9eb", width=1)
        # Symmetrical menu card covering all 5 rows (y=262..487), left blue accent line (y=266..482)
        draw.rounded_rectangle((18, 252, 413, 496), radius=15, fill="#f2f9fd", outline="#bed9e9", width=1)
        draw.line((34, 266, 34, 482), fill="#92bdd6", width=2)
        draw.line((48, 492, 390, 492), fill="#d6e9f4", width=1)

        with Image.open(source / "data/image" / src_name) as image:
            cropped = image.convert("RGB").crop(crop_box)
            top = cropped.resize((432, 243), Image.Resampling.LANCZOS)
            top = top.filter(ImageFilter.UnsharpMask(radius=0.8, percent=70, threshold=2))
            title.paste(top, (0, 0))
        title.save(out / dst_name, format="JPEG", quality=96, subsampling=0, optimize=True)

    # title_base.png is rigidly shifted by (dx=+32, dy=+1) relative to title_base2.png.
    # Crop both to matching 1248x702 (exact 16:9) regions so switching causes 0-px shift.
    make_bg("title_base.png", "title_bg.jpg", (32, 1, 1280, 703))
    make_bg("title_base2.png", "title_bg_clear.jpg", (0, 0, 1248, 702))

    with Image.open(source / "data/image/title_logo_cn.png") as image:
        rgba = image.convert("RGBA")
        cropped = rgba.crop(rgba.getbbox())
        cropped.thumbnail((224, 98), Image.Resampling.LANCZOS)
        r, g, b, a = cropped.split()
        rgb_sharp = Image.merge("RGB", (r, g, b)).filter(ImageFilter.UnsharpMask(radius=0.6, percent=50, threshold=2))
        r2, g2, b2 = rgb_sharp.split()
        logo = Image.merge("RGBA", (r2, g2, b2, a))
        logo.save(out / "title_logo.png", optimize=True)

    for unused_name in ("title_true_end_locked.png", "title_chapter.png"):
        unused = out / unused_name
        if unused.exists():
            unused.unlink()

    # Dialogue backdrop (432x271) matching the 243+271 stage split and title ocean-blue palette.
    dlg = Image.new("RGB", (432, 271))
    d_draw = ImageDraw.Draw(dlg)
    for y in range(271):
        t = y / 270
        d_draw.line((0, y, 431, y), fill=tuple(round(a + (b - a) * t) for a, b in zip((236, 247, 253), (213, 234, 247))))
    d_draw.line((0, 0, 431, 0), fill="#9ec8e2", width=1)
    d_draw.rounded_rectangle((16, 36, 415, 206), radius=12, fill="#f5fbfe", outline="#bed9e9", width=1)
    dlg.save(out / "dialogue_bg.jpg", format="JPEG", quality=94, subsampling=0, optimize=True)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    build_title(root / "probe/extracted", root / "probe", root / "src/common")
    print("TITLE_ASSETS_OK")
