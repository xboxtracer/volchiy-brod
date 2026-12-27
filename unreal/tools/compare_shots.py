"""Собрать кадр «Godot | UE» для журнала переноса (этап 7).

Кадры одного и того же бенчмарка, но снятые в разные фазы сценария камеры
(сценарная камера колеблется синусоидами), поэтому сравнение качественное: важен
общий вид — цвет, свет, экспозиция, а не пиксельная идентичность.

Пример:
    python unreal/tools/compare_shots.py \
        --godot docs/evidence/3080/stage2/finalvariants-1080.png \
        --ue    docs/evidence/ue/ue-bench-1920x1080-high.png \
        --out   docs/evidence/ue/compare-1080-high.png \
        --title "1920x1080, high, 30 s: Godot vs UE 5.9"
"""

import argparse
import os

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\calibri.ttf",
]


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def scaled(path: str, width: int) -> Image.Image:
    im = Image.open(path).convert("RGB")
    return im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--godot", required=True)
    ap.add_argument("--ue", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--label-godot", default="Godot (gl_compatibility, эталон)")
    ap.add_argument("--label-ue", default="Unreal Engine 5.9 (Lumen/Nanite/VSM)")
    args = ap.parse_args()

    f_title = load_font(30)
    f_label = load_font(26)

    top = scaled(args.godot, args.width)
    bot = scaled(args.ue, args.width)

    pad = 10
    head = 44 if args.title else 0
    bar = 34
    W = args.width + 2 * pad
    H = head + bar + top.height + pad + bar + bot.height + 2 * pad
    sheet = Image.new("RGB", (W, H), (20, 20, 24))
    d = ImageDraw.Draw(sheet)

    y = pad
    if args.title:
        d.text((pad, y + 4), args.title, font=f_title, fill=(240, 240, 245))
        y += head

    def block(im: Image.Image, label: str, y: int) -> int:
        d.rectangle([pad, y, pad + args.width, y + bar - 4], fill=(38, 40, 48))
        d.text((pad + 8, y + 2), label, font=f_label, fill=(225, 228, 235))
        y += bar
        sheet.paste(im, (pad, y))
        return y + im.height + pad

    y = block(top, args.label_godot, y)
    y = block(bot, args.label_ue, y)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    sheet.save(args.out)
    print("sheet -> %s (%dx%d)" % (args.out, sheet.width, sheet.height))


if __name__ == "__main__":
    main()
