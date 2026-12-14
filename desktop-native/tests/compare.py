"""Compare content captures at the same logical scale. Requires Pillow."""

from pathlib import Path
import argparse

from PIL import Image, ImageDraw, ImageFont

source = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("qa", type=Path, help="Directory with Windows/ and Linux/ captures")
parser.add_argument("--mac", type=Path, default=source.parent / "website/assets")
args = parser.parse_args()

title = ImageFont.truetype(str(source / "assets/Interface600.ttf"), 16)
subtitle = ImageFont.truetype(str(source / "assets/Interface500.ttf"), 13)
dimensions = {"Mono": (440, 296), "Classic": (440, 371), "Settings": (440, 544)}
columns = [
    ("macOS", "SwiftUI reference", args.mac),
    ("Windows 11", "Qt Widgets", args.qa / "Windows"),
    ("Linux", "Qt Widgets", args.qa / "Linux"),
]


def board(screens, output):
    height = 83 + sum(dimensions[n][1] + 24 for n in screens)
    panel = Image.new("RGB", (1416, height), "#09090a")
    draw = ImageDraw.Draw(panel)
    for col, (name, toolkit, directory) in enumerate(columns):
        x, y = 24 + col * 464, 83
        draw.text((x, 22), name, font=title, fill="#f4f4f4")
        for screen in screens:
            if screen == "Settings":
                stem = "Settings" if col == 0 else "Light"
            else:
                stem = screen + ("0" if col == 0 else "")
            file = directory / (stem + ".png")
            with Image.open(file) as capture:
                w, h = dimensions[screen]
                scale = capture.width / w
                if scale <= 0 or capture.height != round(h * scale):
                    raise ValueError(f"Unexpected geometry for {file} at {scale:g}x")
                if y == 83:
                    draw.text(
                        (x, 46),
                        f"{toolkit}  ·  {scale:g}×",
                        font=subtitle,
                        fill="#9d9da3",
                    )
                im = capture.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
                panel.paste(im, (x, y), im)
                y += h + 24
    panel.save(args.qa / output)


board(["Mono", "Classic"], "Comparison.png")
board(["Settings"], "Settings-comparison.png")
