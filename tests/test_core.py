"""python -m unittest discover tests   (no Unreal or Godot needed)"""
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import compare as C  # noqa: E402
import glb as G  # noqa: E402
import ue2godot as U  # noqa: E402


def picture(colour, box=(100, 400)):
    mask = np.zeros((512, 512), bool)
    mask[box[0]:box[1], box[0]:box[1]] = True
    return C.on_grey(np.full((512, 512, 3), colour, np.float64), mask.astype(float)), mask


class Compare(unittest.TestCase):
    def test_known_colour_difference(self):
        # reference pair from Sharma, Wu, Dalal (2005)
        d = C.ciede2000(np.array([[50.0, 2.6772, -79.7751]]), np.array([[50.0, 0.0, -82.7485]]))
        self.assertAlmostEqual(float(d[0]), 2.0425, places=3)

    def test_same_picture_passes(self):
        p = picture((120, 90, 60))
        self.assertEqual(C.verdict([C.compare_view(p, p)])[0], 'pass')

    def test_wrong_colour_fails(self):
        self.assertEqual(C.verdict([C.compare_view(picture((120, 90, 60)), picture((0, 0, 0)))])[0], 'fail')

    def test_missing_part_fails(self):
        a, b = picture((120, 90, 60)), picture((120, 90, 60), (200, 400))
        self.assertEqual(C.verdict([C.compare_view(a, b)])[0], 'fail')

    def test_small_wrong_part_is_not_a_pass(self):
        a, b = picture((60, 120, 40)), picture((60, 120, 40))
        a[0][380:400, 240:260] = (110, 70, 40)          # a brown trunk that came out green
        self.assertNotEqual(C.verdict([C.compare_view(a, b)])[0], 'pass')

    def test_black_source(self):
        self.assertTrue(C.is_black([picture((0, 0, 0))]))
        self.assertFalse(C.is_black([picture((120, 90, 60))]))

    def test_nothing_to_compare(self):
        self.assertEqual(C.verdict([])[0], 'unchecked')


class Glb(unittest.TestCase):
    def test_empty_bake(self):
        g = {'materials': [{'name': 'Water', 'pbrMetallicRoughness': {'baseColorFactor': [0, 0, 0, 1]}},
                           {'name': 'Glow', 'emissiveFactor': [1, 1, 1], 'pbrMetallicRoughness': {'baseColorFactor': [0, 0, 0, 1]}},
                           {'name': 'Plain'}]}
        self.assertEqual(G.empty_bakes(g), ['Water'])

    def test_drop_occlusion_keeps_the_rest(self):
        parts = [b'AOAOAO', b'BASE!', b'VERTICES']          # image 0 = occlusion, image 1 = colour, then geometry
        views, data = [], b''
        for x in parts:
            data += b'\0' * (-len(data) % 4)
            views.append({'buffer': 0, 'byteOffset': len(data), 'byteLength': len(x)})
            data += x
        g = {'asset': {'version': '2.0'}, 'buffers': [{'byteLength': len(data)}], 'bufferViews': views,
             'images': [{'bufferView': 0}, {'bufferView': 1}], 'textures': [{'source': 0}, {'source': 1}],
             'materials': [{'occlusionTexture': {'index': 0}, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 1}}}],
             'accessors': [{'bufferView': 2}]}
        with tempfile.TemporaryDirectory() as d:
            G.write(d + '/a.glb', g, data)
            g, data, n = G.drop_occlusion(*G.read(d + '/a.glb'))
            G.write(d + '/a.glb', g, data)
            g, data = G.read(d + '/a.glb')

        def part(i):
            v = g['bufferViews'][i]
            return data[v['byteOffset']:v['byteOffset'] + v['byteLength']]
        tex = g['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
        self.assertEqual(n, 1)
        self.assertEqual(len(g['images']), 1)
        self.assertEqual(part(g['images'][g['textures'][tex]['source']]['bufferView']), b'BASE!')
        self.assertEqual(part(g['accessors'][0]['bufferView']), b'VERTICES')
        self.assertNotIn(b'AOAOAO', data)


class Tool(unittest.TestCase):
    def test_copy_does_not_replace_files(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + '/out/glb/Game')
            os.makedirs(d + '/game/ue2godot/Game')
            for name in ('old', 'new'):
                with open('%s/out/glb/Game/%s.glb' % (d, name), 'w') as f:
                    f.write('from unreal')
            mine = d + '/game/ue2godot/Game/old.glb'
            with open(mine, 'w') as f:
                f.write('my edit')
            a = argparse.Namespace(to=d + '/game', keep={'pass'}, overwrite=False)
            meshes = [{'id': 'Game/old', 'status': 'pass'}, {'id': 'Game/new', 'status': 'pass'}]
            for overwrite, want in ((False, 'my edit'), (True, 'from unreal')):
                a.overwrite = overwrite
                with contextlib.redirect_stdout(io.StringIO()):
                    U.copy_good(a, d + '/out', meshes)
                with open(mine) as f:
                    self.assertEqual(f.read(), want)
            self.assertTrue(os.path.exists(d + '/game/ue2godot/Game/new.glb'))

    def test_bad_numbers_are_refused(self):
        for bad in ('0', '-3'):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                U.settings(['--content', '/Game/A', '--limit', bad])

    def test_config_paths_start_at_the_config_file(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ('ed.exe', 'p.uproject'):
                open('%s/%s' % (d, name), 'w').close()
            with open(d + '/c.json', 'w', encoding='utf-8-sig') as f:
                json.dump({'unreal_editor': 'ed.exe', 'uproject': 'p.uproject', 'work_dir': 'out'}, f)
            a = U.settings(['--content', '/Game/A', '--no-compare', '--config', d + '/c.json'])
            self.assertEqual(a.work_dir, U.slash(d + '/out'))
            self.assertEqual(a.keep, {'unchecked'})


if __name__ == '__main__':
    unittest.main()
