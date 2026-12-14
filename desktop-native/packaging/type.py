from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from pathlib import Path
import sys

base = Path(__file__).resolve().parents[1] / "assets"
for weight in (400, 500, 600):
    font = TTFont(sys.argv[1])
    instantiateVariableFont(font, {"wght": weight, "opsz": 14}, inplace=True)
    family = "Realm Interface " + str(weight)
    for n in font["name"].names:
        if n.nameID in (1, 4, 16, 6):
            n.string = (family.replace(" ", "") if n.nameID == 6 else family).encode(
                n.getEncoding()
            )
        elif n.nameID in (2, 17):
            n.string = "Regular".encode(n.getEncoding())
    font.save(base / ("Interface%d.ttf" % weight))
