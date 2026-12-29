"""Zeichnet das App-Icon nach assets/scan-ninja.ico und assets/scan-ninja.png. Aufruf: python -B icon.py

Motiv: Ninja-Kopf mit Stirnband auf einem Drehteller. Gezeichnet wird in vierfacher Größe und dann verkleinert.
"""
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 1024
# Farben aus dem Taureon-Farbschema wie in der App.
NIGHT, DEEP, GOLD, SHINE = "#07090b", "#18262b", "#c8a15a", "#f0d088"
HEAD, SKIN, WHITE = "#080b0f", "#f2d3b3", "#ffffff"


def draw():
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    pen.rounded_rectangle((16, 16, SIZE - 16, SIZE - 16), radius=210, fill=DEEP)
    pen.rounded_rectangle((16, 16, SIZE - 16, SIZE - 16), radius=210, outline=GOLD, width=22)

    # Drehteller: Sockel, Rand und Oberseite mit Rastermarken.
    pen.ellipse((262, 800, 762, 930), fill=NIGHT)
    pen.rectangle((262, 790, 762, 865), fill=NIGHT)
    pen.ellipse((132, 700, 892, 900), fill="#747d84")
    pen.rectangle((132, 760, 892, 800), fill="#747d84")
    pen.ellipse((132, 660, 892, 860), fill="#dde1e3")
    pen.ellipse((212, 682, 812, 838), outline="#a7adb2", width=12)

    # Bänder des Stirnbands, die hinter dem Kopf wehen.
    pen.polygon(((720, 380), (950, 300), (930, 390), (740, 450)), fill=GOLD)
    pen.polygon(((720, 420), (960, 470), (910, 540), (730, 480)), fill="#a87534")

    # Kopf, Stirnband und Sehschlitz mit Augen.
    pen.ellipse((232, 150, 792, 710), fill=HEAD)
    pen.chord((232, 150, 792, 710), start=198, end=342, fill=GOLD)
    pen.rectangle((250, 330, 774, 372), fill=GOLD)
    pen.rounded_rectangle((286, 392, 738, 530), radius=66, fill=SKIN)
    pen.polygon(((286, 392), (512, 430), (738, 392), (738, 400), (512, 470), (286, 400)), fill=HEAD)
    for center in (408, 616):
        pen.ellipse((center - 44, 440, center + 44, 520), fill=HEAD)
        pen.ellipse((center + 2, 452, center + 28, 478), fill=WHITE)
    pen.ellipse((300, 220, 420, 300), fill=SHINE)   # Glanzlicht auf dem Stirnband
    return image


def main():
    assets = Path(__file__).resolve().parent / "assets"
    assets.mkdir(exist_ok=True)
    image = draw()
    image.resize((256, 256), Image.LANCZOS).save(assets / "scan-ninja.png")
    image.save(assets / "scan-ninja.ico", sizes=[(size, size) for size in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    main()
