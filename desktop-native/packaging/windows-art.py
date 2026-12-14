"""Rebuild the checked-in NSIS wizard panel from Realm's Mac icon and Summit art."""
from pathlib import Path
from PIL import Image, ImageFilter

src = Path(__file__).resolve().parent
base = Image.open(src / '../../macOS/Packaging/RealmPersonal/Summit.png').convert('RGB')
panel = Image.new('RGB', (492, 942), '#09143c')
land = base.crop((26, 304, 518, 742))
for y in range(44):
    for x in range(492):
        if land.getpixel((x,y))[0] > 179:
            land.putpixel((x,y), base.getpixel((116+x%16,304+y)))
panel.paste(land, (0,367))
sky = base.crop((8, 0, 24, 294)).resize((492,367)).filter(ImageFilter.GaussianBlur(5))
panel.paste(sky)
for i in range(10):
    src_y = 357 + i
    row = panel.crop((0,src_y,492,src_y+1))
    panel.paste(Image.blend(row,panel.crop((0,367,492,368)),i/10),(0,src_y))
panel.paste(panel.crop((0,797,492,805)).resize((492,137)).filter(ImageFilter.GaussianBlur(2)), (0,805))
icon = Image.open(src / '../assets/realm.png').convert('RGBA')
tile = icon.crop(icon.getbbox()).resize((200,200),Image.Resampling.LANCZOS)
panel.paste(tile, (146,99), tile)
panel.resize((328,628),Image.Resampling.LANCZOS).save(src / 'summit.bmp')
icon.save(src / 'realm.ico',sizes=[(x,x) for x in (16,24,32,48,64,128,256)])
