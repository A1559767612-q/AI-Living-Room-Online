import base64
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import build_online
import preview_arena
from lobby.http_ui import ASSETS


class IconAtlas(unittest.TestCase):
    def test_route_and_packages(self):
        path, mime = ASSETS['/mdh/ui.png']
        self.assertEqual(mime, 'image/png')
        atlas = (preview_arena.WEB / path).read_bytes()
        self.assertEqual(atlas[:8], b'\x89PNG\r\n\x1a\n')
        self.assertEqual(struct.unpack('>IIBB', atlas[16:26]), (144, 24, 8, 6))
        with tempfile.TemporaryDirectory() as tmp:
            build_online.build(Path(tmp))
            for role in ('Client', 'Server'):
                name = 'AI-Living-Room-' + role
                with ZipFile(Path(tmp) / (name + '.zip')) as package:
                    self.assertEqual(package.read(name + '/lobby/web/' + path), atlas)

    def test_offline_arena_embeds_atlas(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(preview_arena, 'ROOT', Path(tmp)):
            preview_arena.build()
            html = (Path(tmp) / 'dist/arena-alpha/battle.html').read_text()
            atlas = (preview_arena.WEB / 'mdh/ui.png').read_bytes()
            self.assertIn('data:image/png;base64,' + base64.b64encode(atlas).decode(), html)
            self.assertNotIn('/mdh/ui.png', html)

    def test_item_art_matches_catalog_routes_packages_and_preview(self):
        import json
        from lobby.http_ui import ITEM_CODES
        from lobby.mdh.items import CARDS
        catalog=json.loads((preview_arena.WEB.parent/'mdh/cards.json').read_text())
        self.assertEqual(set(ITEM_CODES),set(catalog))
        self.assertEqual(len(ITEM_CODES),48)
        self.assertNotIn('/mdh/items/../ui.png',ASSETS)
        images={}
        for code in ITEM_CODES:
            self.assertEqual(CARDS[code]['name'],catalog[code][0])
            name,mime=ASSETS[f'/mdh/items/{code}.png']
            self.assertEqual(mime,'image/png')
            img=(preview_arena.WEB/name).read_bytes()
            self.assertEqual(img,(build_online.ROOT/'docs/million-humans/ART-ITEMS/Gemini-48/icons'/f'{code}.png').read_bytes())
            self.assertEqual(struct.unpack('>IIBB',img[16:26]),(320,320,8,6))
            images[name]=img
        self.assertEqual(len(set(images.values())),48)
        with tempfile.TemporaryDirectory() as tmp, patch.object(preview_arena,'ROOT',Path(tmp)):
            build_online.build(Path(tmp))
            for role in ('Client','Server'):
                prefix='AI-Living-Room-'+role
                with ZipFile(Path(tmp)/(prefix+'.zip')) as archive:
                    for name,img in images.items():
                        self.assertEqual(archive.read(prefix+'/lobby/web/'+name),img)
            preview_arena.build()
            html=(Path(tmp)/'dist/arena-alpha/battle.html').read_text()
            for img in images.values():
                self.assertIn(base64.b64encode(img).decode(),html)
            side=preview_arena.fixture(2,'items')['battle']['home']
            self.assertEqual([i['code'] for i in side['effects']],['G06','P01','P02','E06'])

    def test_effect_assets_and_preview(self):
        from lobby.http_ui import ART_FILES
        self.assertEqual(len(ART_FILES),8)
        expected={}
        for name in ART_FILES:
            path,mime=ASSETS['/mdh/'+name]
            self.assertEqual(mime,'image/jpeg')
            data=(preview_arena.WEB/path).read_bytes()
            self.assertTrue(data.startswith(b'\xff\xd8'))
            expected[path]=data
        self.assertEqual(len(set(expected.values())),8)
        expected['mdh-fx.js']=(preview_arena.WEB/'mdh-fx.js').read_bytes()
        self.assertEqual(ASSETS['/mdh-fx.js'],('mdh-fx.js','text/javascript'))
        with tempfile.TemporaryDirectory() as tmp, patch.object(preview_arena,'ROOT',Path(tmp)):
            build_online.build(Path(tmp))
            for role in ('Client','Server'):
                prefix='AI-Living-Room-'+role
                with ZipFile(Path(tmp)/(prefix+'.zip')) as archive:
                    for path,data in expected.items():
                        self.assertEqual(archive.read(prefix+'/lobby/web/'+path),data)
            preview_arena.build()
            html=(Path(tmp)/'dist/arena-alpha/battle.html').read_text()
            for name in ART_FILES:
                self.assertNotIn('/mdh/'+name,html)
                self.assertIn(base64.b64encode(expected['mdh/'+name]).decode(),html)
