"""Configure the Summit installer's native Finder layout.

Requires ds-store==1.3.3 and mac-alias==2.2.3.
"""
from pathlib import Path
import sys

from ds_store import DSStore
from mac_alias import Alias, Bookmark

volume = Path(sys.argv[1]).resolve()
background = volume / '.background' / 'Installer.tiff'
assert background.is_file()
with DSStore.open(str(volume / '.DS_Store'), 'w+') as store:
    store['.']['bwsp'] = {
        'ShowStatusBar': False, 'ShowToolbar': False, 'ShowTabView': False,
        'ContainerShowSidebar': False, 'ShowSidebar': False,
        # Includes Finder's compact 32 pt title bar above the 720 × 440 artwork.
        'WindowBounds': '{{220, 180}, {720, 472}}',
    }
    store['.']['icvp'] = {
        'backgroundType': 2,
        'backgroundColorRed': 0.04, 'backgroundColorGreen': 0.08, 'backgroundColorBlue': 0.23,
        'backgroundImageAlias': Alias.for_file(str(background)).to_bytes(),
        'iconSize': 104.0, 'textSize': 12.0, 'axTextSize': 12.0,
        'labelOnBottom': True, 'showItemInfo': False, 'showIconPreview': True,
        'viewOptionsVersion': 1, 'arrangeBy': 'none',
        'gridOffsetX': 0.0, 'gridOffsetY': 0.0, 'gridSpacing': 100.0,
    }
    store['.']['pBBk'] = Bookmark.for_file(str(background))
    store['.']['vSrn'] = ('long', 1)
    store['.']['vstl'] = ('type', b'icnv')
    store['Realm.app']['Iloc'] = (178, 289)
    store['Applications']['Iloc'] = (542, 289)
print('Configured Realm: 720 × 440 artwork, two native 104 pt icons.')
