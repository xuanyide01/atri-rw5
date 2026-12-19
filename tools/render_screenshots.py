"""Stop 2.4: Render representative 432x514 UI screenshots (initial title, cleared title, portrait play, CG, OP)."""
from __future__ import annotations

import json
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"E:\Antigravity\atri-hd-rw5")
SRC = ROOT / "src"
OUT = ROOT / "reports"
FONT_PATH = SRC / "common/atri-text.otf"


def fnt(size: int):
    return ImageFont.truetype(str(FONT_PATH), size)


def render_title_variant(bg_file: str, out_name: str, show_true: bool) -> None:
    canvas = Image.open(SRC / "common" / bg_file).convert("RGB")
    logo = Image.open(SRC / "common/title_logo.png").convert("RGBA")
    canvas.paste(logo, (10, 10), logo)

    btns = [
        ("true_end" if show_true else None),
        "start",
        "load",
        "gallery",
        "exit",
    ]
    y = 262
    for name in btns:
        if name:
            im = Image.open(SRC / f"common/title_{name}.png").convert("RGBA")
            w = round(im.width * 28 / im.height)
            im_r = im.resize((w, 28), Image.Resampling.LANCZOS)
            canvas.paste(im_r, (50, y + (45 - 28) // 2), im_r)
        y += 45
    canvas.save(OUT / out_name, optimize=True)


KINSOKU_NO_START = "。，、！？：；」』”）’…—·～.,!?:;)"
KINSOKU_NO_END = "「『（“‘"


def _is_opening_straight_quote(chars, index: int) -> bool:
    if not chars or index < 0 or chars[index][0] != '"':
        return False
    if index == 0:
        return True
    prev = chars[index - 1][0]
    return prev in ("\n", " ", "\u3000") or prev in KINSOKU_NO_END


def _is_alnum(ch: str) -> bool:
    o = ord(ch)
    return (
        ("A" <= ch <= "Z")
        or ("a" <= ch <= "z")
        or ("0" <= ch <= "9")
        or (0xFF10 <= o <= 0xFF19)
        or (0xFF21 <= o <= 0xFF3A)
        or (0xFF41 <= o <= 0xFF5A)
    )


def wrap_dialogue(text: str, font_size: int = 24) -> list[str]:
    src = str(text or "")
    if not src:
        return [""]
    chars = []
    for i, c in enumerate(src):
        cp = ord(c)
        if c == "\n":
            cw = 0.0
        elif cp >= 128:
            cw = 1.0
        elif c in "ABCDEFGHIJKLMNOPQRSTUVWXYZMW@%&":
            cw = 0.70
        elif c.islower() or c.isdigit():
            cw = 0.58
        else:
            cw = 0.42
        chars.append((c, cw, i))
    max_w = 368 / font_size
    out = []
    idx = 0
    while idx < len(chars):
        if chars[idx][0] == "\n":
            out.append("")
            idx += 1
            continue
        line = ""
        width = 0.0
        count = 0
        while idx < len(chars) and chars[idx][0] != "\n":
            c, cw, _ = chars[idx]
            if count > 0 and width + cw > max_w:
                break
            line += c
            width += cw
            idx += 1
            count += 1
        if idx < len(chars) and chars[idx][0] != "\n" and count > 1:
            if _is_alnum(chars[idx][0]) and _is_alnum(chars[idx - 1][0]):
                back = 0
                while back < count - 1 and back < 12 and _is_alnum(chars[idx - 1 - back][0]):
                    back += 1
                if 0 < back < count - 1:
                    idx -= back
                    line = line[:-back]
                    count -= back
            if count > 1 and idx < len(chars) and chars[idx][0] != "\n":
                prev_ch = chars[idx - 1][0]
                next_ch = chars[idx][0]
                no_end = prev_ch in KINSOKU_NO_END or _is_opening_straight_quote(chars, idx - 1)
                no_start = next_ch in KINSOKU_NO_START or (
                    next_ch == '"' and not _is_opening_straight_quote(chars, idx)
                )
                if no_end or (no_start and count > 2):
                    idx -= 1
                    line = line[:-1]
        out.append(line)
        if idx < len(chars) and chars[idx][0] == "\n":
            idx += 1
    return out or [""]


def _render_scene_frame(chap: str, frame: dict, out_name: str, font_size: int = 24) -> None:
    canvas = Image.new("RGB", (432, 514), "#000000")
    bg = Image.open(SRC / frame["art"]["background"].lstrip("/")).convert("RGB")
    canvas.paste(bg.resize((432, 243), Image.Resampling.LANCZOS), (0, 0))

    for sp in frame["art"]["sprites"]:
        pim = Image.open(SRC / sp["src"].lstrip("/")).convert("RGBA")
        pim = pim.resize((sp["width"], sp["height"]), Image.Resampling.LANCZOS)
        if sp.get("opacity", 1) < 1:
            pim.putalpha(pim.getchannel("A").point(lambda v: round(v * sp["opacity"])))
        canvas.paste(pim, (sp["left"], sp["top"]), pim)

    # Dialogue backdrop starts flush at y=243, cleanly clipping portrait lower body.
    dlg_bg = Image.open(SRC / "common/dialogue_bg.jpg").convert("RGB")
    canvas.paste(dlg_bg, (0, 243))
    draw = ImageDraw.Draw(canvas)
    draw.text((22, 249), frame["speaker"], fill="#167eae", font=fnt(23))

    lh = 40 if font_size == 28 else 38
    lines = wrap_dialogue(frame["text"], font_size)
    y = 289
    for line in lines[:4]:
        draw.text((24, y), line, fill="#173f5b", font=fnt(font_size))
        y += lh

    draw.text((42, 468), "上一句", fill="#185979", font=fnt(20))
    draw.text((196, 468), "菜单", fill="#185979", font=fnt(20))
    draw.text((334, 468), "下一句", fill="#185979", font=fnt(20))
    canvas.save(OUT / out_name, optimize=True)


def render_portrait() -> None:
    target = None
    fallback = None
    atri_long = None
    for p in sorted((SRC / "common/story").rglob("*.txt")):
        frames = json.loads(p.read_text("utf-8"))
        for f in frames:
            sps = f["art"]["sprites"]
            if not target and len(sps) >= 2 and f.get("speaker") and f.get("text"):
                target = (p.parent.name, f)
            if not fallback and len(sps) == 1 and f.get("speaker") and f.get("text"):
                fallback = (p.parent.name, f)
            if not atri_long and len(sps) == 1 and f.get("speaker") == "亚托莉" and len(f.get("text", "")) >= 30:
                atri_long = (p.parent.name, f)
        if target and atri_long:
            break
    chap, frame = target or fallback
    _render_scene_frame(chap, frame, "screen-portrait.png")
    if atri_long:
        _render_scene_frame(atri_long[0], atri_long[1], "screen-portrait-long.png")


def render_cg() -> None:
    gallery = json.loads((SRC / "common/gallery.txt").read_text("utf-8"))
    group = gallery[0]
    cg = Image.open(SRC / group["variants"][0].lstrip("/")).convert("RGB")
    canvas = Image.new("RGB", (432, 514), "#edf7fc")
    canvas.paste(cg, (0, (432 - cg.height) // 2))
    draw = ImageDraw.Draw(canvas)
    label = f"{group['label']} · 1 / {len(group['variants'])} · 点击切换"
    draw.text((90, 436), label, fill="#176690", font=fnt(18))
    draw.text((18, 474), "‹ 上一组", fill="#2075a4", font=fnt(20))
    draw.text((176, 474), "返回列表", fill="#2075a4", font=fnt(20))
    draw.text((342, 474), "下一组 ›", fill="#2075a4", font=fnt(20))
    canvas.save(OUT / "screen-cg.png", optimize=True)


def render_extra() -> None:
    canvas = Image.new("RGB", (432, 514), "#edf7fc")
    draw = ImageDraw.Draw(canvas)
    draw.text((32, 24), "EXTRA", fill="#176690", font=fnt(28))
    items = [
        ("CG 鉴赏", "#dfedf6", "#176690"),
        ("OP 动画", "#dfedf6", "#176690"),
        ("系统设置", "#dfedf6", "#176690"),
        ("返回标题", "#dfedf6", "#6d91aa"),
    ]
    y = 74
    for label, bg, fg in items:
        draw.rounded_rectangle((32, y, 400, y + 50), radius=8, fill=bg)
        draw.text((48, y + 12), label, fill=fg, font=fnt(22))
        y += 58
    canvas.save(OUT / "screen-extra.png", optimize=True)


def render_config() -> None:
    canvas = Image.new("RGB", (432, 514), "#edf7fc")
    draw = ImageDraw.Draw(canvas)
    draw.text((32, 24), "系统设置", fill="#176690", font=fnt(28))
    items = [
        ("标题与 OP 声音：开启", "#dfedf6", "#176690"),
        ("字号：标准", "#dfedf6", "#176690"),
        ("显示速度：即时", "#dfedf6", "#176690"),
        ("自动速度：标准", "#dfedf6", "#176690"),
        ("返回", "#dfedf6", "#6d91aa"),
    ]
    y = 74
    for label, bg, fg in items:
        draw.rounded_rectangle((32, y, 400, y + 50), radius=8, fill=bg)
        draw.text((48, y + 12), label, fill=fg, font=fnt(22))
        y += 58
    canvas.save(OUT / "screen-config.png", optimize=True)


def render_op() -> None:
    timeline = json.loads((ROOT / "converted/opening/timeline.json").read_text("utf-8"))
    # Pick keyframe closest to sourceFrame=220 (credit text frame)
    best = min(timeline["frames"], key=lambda fr: abs(fr["sourceFrame"] - 220))
    op_img = Image.open(SRC / best["src"].lstrip("/")).convert("RGB")
    canvas = Image.new("RGB", (432, 514), "#000000")
    canvas.paste(op_img, (0, (514 - op_img.height) // 2))
    canvas.save(OUT / "screen-op.png", optimize=True)


def main() -> None:
    render_title_variant("title_bg.jpg", "screen-title.png", show_true=False)
    render_title_variant("title_bg_clear.jpg", "screen-title-clear.png", show_true=True)
    render_portrait()
    render_extra()
    render_config()
    render_cg()
    render_op()
    print("SCREENSHOTS_OK")


if __name__ == "__main__":
    main()
