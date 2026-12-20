from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    candidates = [Path("C:/Windows/Fonts") / name, Path("/usr/share/fonts/truetype/dejavu") / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default(size=size)


def make_frame(stage: int) -> Image.Image:
    width, height = 1050, 590
    image = Image.new("RGB", (width, height), "#0e1116")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((20, 20, width - 20, height - 20), radius=20, fill="#151a22", outline="#293240", width=2)
    draw.ellipse((720, -210, 1160, 225), fill="#162332")
    draw.text((54, 47), "PROMPTGUARD", font=font(18, True), fill="#7ba8ff")
    draw.text((54, 82), "Prompt regression report", font=font(31, True), fill="#ecf2fa")
    draw.text((54, 127), "Starter suite · deterministic mock provider", font=font(15), fill="#96a3b3")
    draw.rounded_rectangle((786, 52, 978, 91), radius=19, fill="#15362d", outline="#2b5a48")
    draw.ellipse((802, 66, 814, 78), fill="#44d19d")
    draw.text((824, 63), "ALL CHECKS PASS", font=font(13, True), fill="#73e0b5")

    cards = [("PASS RATE", "100%"), ("CASES", "2"), ("SAMPLES", "2"), ("PROVIDERS", "1")]
    for index, (label, value) in enumerate(cards):
        x = 54 + index * 232
        draw.rounded_rectangle((x, 169, x + 214, 254), radius=12, fill="#1b222d", outline="#303a49")
        draw.text((x + 15, 184), label, font=font(11, True), fill="#96a3b3")
        draw.text((x + 15, 204), value, font=font(27, True), fill="#e7edf5")

    draw.rounded_rectangle((54, 277, 535, 526), radius=12, fill="#11161d", outline="#2c3542")
    draw.text((74, 294), "CASES BY PROVIDER", font=font(12, True), fill="#c9d4e3")
    draw.text((74, 329), "CASE", font=font(10, True), fill="#8e9bac")
    draw.text((333, 329), "LOCAL-MOCK", font=font(10, True), fill="#8e9bac")
    names = ["greeting-name", "output-contract"]
    for row, name in enumerate(names):
        y = 359 + row * 55
        draw.text((74, y + 6), name, font=font(14), fill="#d7e0eb")
        fill = "#16352c" if stage >= row else "#382e17"
        text_color = "#44d19d" if stage >= row else "#f4c96b"
        draw.rounded_rectangle((323, y, 486, y + 38), radius=7, fill=fill, outline="#2b4b40")
        draw.text((375, y + 8), "100%", font=font(14, True), fill=text_color)

    draw.rounded_rectangle((557, 277, 978, 526), radius=12, fill="#11161d", outline="#2c3542")
    draw.text((578, 294), "ASSERTION DETAIL", font=font(12, True), fill="#c9d4e3")
    if stage < 2:
        draw.text((578, 338), "contains", font=font(13, True), fill="#7ba8ff")
        draw.text((578, 363), "expected: Ada", font=font(13), fill="#96a3b3")
        draw.rounded_rectangle((578, 404, 951, 449), radius=8, fill="#16352c")
        draw.text((594, 416), "PASS  ·  Output contains 'Ada'.", font=font(13), fill="#72d9b0")
        draw.text((578, 472), "Click a heatmap cell to inspect the output.", font=font(11), fill="#8f9bab")
    else:
        draw.text((578, 338), "baseline output", font=font(11, True), fill="#8f9bab")
        draw.text((578, 361), "Hello, Ada!", font=font(14), fill="#cbd5e1")
        draw.text((578, 397), "current output", font=font(11, True), fill="#8f9bab")
        draw.rounded_rectangle((578, 419, 951, 459), radius=7, fill="#16352c")
        draw.text((592, 429), "Hello, Ada!", font=font(14, True), fill="#73e0b5")
        draw.text((578, 480), "Example values · local mock provider", font=font(11), fill="#8f9bab")
    draw.text((54, 544), "PROMPTGUARD  /  REGRESSION TESTING FOR PROMPTS", font=font(10, True), fill="#718197")
    return image


def main() -> int:
    parser = argparse.ArgumentParser(description="Render an illustrative PromptGuard report animation.")
    parser.add_argument("output", type=Path, nargs="?", default=Path("docs/assets/promptguard-demo.gif"))
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    frames = [make_frame(stage) for stage in range(3)]
    frames[0].save(args.output, save_all=True, append_images=frames[1:], duration=[700, 800, 900], loop=0, optimize=True, disposal=2)
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes). The values are illustrative demo output.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
