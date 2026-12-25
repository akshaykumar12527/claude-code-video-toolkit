"""Christmas props (lib/blender/festive.py): the palette and the sums in plain Python, the contract in Blender."""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'lib' / 'blender'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_render
import festive
import festive_preview

PROPS = ('tree', 'presents', 'stockings', 'garland', 'wreath', 'fire', 'snow')


def blender_binary():
    binary = blender_render.installed_blender()
    return binary if binary and blender_render.blender_version(binary)[0] >= blender_render.MIN_VERSION else None


class PaletteTests(unittest.TestCase):
    def test_the_default_palette_has_every_colour_the_props_read(self):
        self.assertEqual(set(festive.PALETTE), {'tree', 'trunk', 'pot', 'lights', 'star', 'bauble', 'paper', 'ribbon', 'stocking',
                                                'cuff', 'garland', 'fire', 'ember', 'log', 'snow', 'night'})
        self.assertEqual(festive.merged(), festive.PALETTE)
        self.assertEqual(festive.merged({}), festive.PALETTE)

    def test_a_given_colour_replaces_one_and_leaves_the_rest_and_the_default(self):
        before = json.dumps(festive.PALETTE)
        P = festive.merged({'tree': '#000000', 'lights': ['#3771E0', '#F06859']})
        self.assertEqual(P['tree'], '#000000')
        self.assertEqual(P['lights'], ['#3771E0', '#F06859'])
        self.assertEqual(P['pot'], festive.PALETTE['pot'])
        self.assertEqual(json.dumps(festive.PALETTE), before)

    def test_one_colour_given_where_a_list_is_read_becomes_a_list(self):
        self.assertEqual(festive.merged({'lights': '#FFFFFF'})['lights'], ['#FFFFFF'])
        self.assertEqual(festive.merged({'bauble': []})['bauble'], festive.PALETTE['bauble'])

    def test_mix(self):
        self.assertEqual(festive.mix('#000000', '#FFFFFF', 0.0), '#000000')
        self.assertEqual(festive.mix('#000000', '#FFFFFF', 1.0), '#FFFFFF')
        self.assertEqual(festive.mix('#FF0000', '#0000FF', 0.5), '#800080')


class ShapeTests(unittest.TestCase):
    def test_a_prop_starts_empty(self):
        p = festive.Prop('root')
        self.assertEqual((p.root, p.objects, p.emitters, p.lights, p.region, p.notes), ('root', [], {}, [], None, []))

    def test_the_tree_narrows_to_its_top_and_scales_with_its_height(self):
        for h in (1.6, 2.2, 3.0):
            S = festive.tree_shape(h)
            radii = [r for r, _, _ in S['tiers']]
            self.assertEqual(radii, sorted(radii, reverse=True))
            self.assertAlmostEqual(S['tiers'][-1][1] + S['tiers'][-1][2], S['top'])
            self.assertLess(S['top'], h)
            self.assertAlmostEqual(festive.surface_r(S, S['z0']), S['r0'])
            self.assertEqual(festive.surface_r(S, h + 1), 0.0)
            self.assertAlmostEqual(S['r0'] / h, 0.29)

    def test_strings_run_bottom_to_top_with_every_bulb_on_the_tree(self):
        S = festive.tree_shape(2.2)
        for count in (1, 3, 4, 6):
            strings = festive.string_points(S, count)
            self.assertEqual(len(strings), count)
            self.assertTrue(all(strings))
            tops = [max(p[2] for p in s) for s in strings]
            self.assertEqual(tops, sorted(tops))
            for a, b in zip(strings, strings[1:]):
                self.assertLessEqual(max(p[2] for p in a), min(p[2] for p in b))
            for p in (p for s in strings for p in s):
                self.assertLessEqual(math.hypot(p[0], p[1]), S['r0'] + 0.02)
                self.assertTrue(S['z0'] <= p[2] <= S['top'])
        self.assertGreater(sum(len(s) for s in festive.string_points(S, 4)), 60)

    def test_a_swag_starts_and_ends_on_its_pins_and_hangs_between(self):
        a, b = (-0.8, 0.1, 1.2), (0.8, 0.1, 1.2)
        pts = festive.swag_points(a, b, 0.12)
        self.assertEqual(pts[0], a)
        for got, want in zip(pts[-1], b):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(min(p[2] for p in pts), 1.2 - 0.12, places=3)
        two = festive.swag_points(a, b, 0.12, swags=2)
        mid = min(two, key=lambda p: abs(p[0]))
        self.assertAlmostEqual(mid[2], 1.2, places=6)                       # pinned again in the middle
        self.assertAlmostEqual(min(p[2] for p in two), 1.2 - 0.12, places=2)

    def test_the_fire_wanders_slowly_and_comes_home(self):
        for seed in range(12):
            for first, last in ((1, 48), (1, 240), (100, 5000)):
                keys = festive.wander(seed, first, last)
                frames, values = [f for f, _ in keys], [v for _, v in keys]
                self.assertEqual(frames[0], first)
                self.assertGreaterEqual(frames[-1], min(last, first + 480))
                self.assertEqual(values[0], values[-1])                     # so the curve can repeat
                for f0, f1 in zip(frames, frames[1:]):
                    self.assertTrue(4 <= f1 - f0 <= 7, (f0, f1))
                for v0, v1 in zip(values, values[1:]):
                    self.assertLessEqual(abs(v1 - v0), festive.FIRE_STEP + 1e-9)
                self.assertTrue(all(abs(v - 1) <= festive.FIRE_WANDER + 1e-9 for v in values))
        self.assertEqual(festive.wander(5, 1, 240), festive.wander(5, 1, 240))
        self.assertNotEqual(festive.wander(5, 1, 240), festive.wander(6, 1, 240))

    def test_snow_layers_lie_between_the_pane_and_the_night(self):
        for count, layers in ((220, 4), (30, 3), (2, 4), (100, 1)):
            L = festive.snow_layers((1.4, 1.5), 0.6, count, layers)
            self.assertLessEqual(sum(x['count'] for x in L), max(count, len(L)))
            self.assertEqual(len({x['loop'] for x in L}), len(L))            # no two fall at one speed
            for x in L:
                self.assertTrue(0.05 * 0.6 + x['r'] < x['y'] < 0.6 - 0.05 * 0.6 - x['r'] - 0.01, x)
                self.assertLess(x['r'], 0.025)

    def test_a_spike_is_a_frame_out_of_line_with_both_neighbours(self):
        self.assertEqual(festive_preview.spikes([10, 10, 16, 11, 11]), 5)
        self.assertEqual(festive_preview.spikes([10, 12, 14, 16, 18]), 0)
        self.assertEqual(festive_preview.spikes([10, 4, 9]), 5)


BUILD = r'''
import json, sys
sys.path.insert(0, sys.argv[sys.argv.index("--") + 1])
import bpy
from mathutils import Vector
import kit, festive

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 48
room = kit.empty("room", None, (3, -2, 0.5), (0, 0, 0.7))
room.scale = (1.2, 1.2, 1.2)    # a taller presenter's room, turned: nothing may lean on world space
made = {
    "tree": festive.tree(room, (1, 2, 0)),
    "presents": festive.presents(room, (0, 0, 0)),
    "stockings": festive.stockings(room, (0, 1, 1.1)),
    "garland": festive.garland(room, (-0.8, 1, 1.2), (0.8, 1, 1.2)),
    "wreath": festive.wreath(room, (0, 1, 1.8)),
    "fire": festive.fire(room, (0, 1, 0)),
    "snow": festive.snow(room, (-2, 2, 1.5)),
    "tree_plain": festive.tree(room, (4, 2, 0), strings=2, twinkle=False, palette={"lights": "#FFFFFF"}),
    "garland_plain": festive.garland(room, (-0.8, 3, 1.2), (0.8, 3, 1.5), lights=False),
}
keyed_before = {name: sorted({fc.data_path for thing in sum(p.emitters.values(), []) if not isinstance(thing, bpy.types.Object)
                              for fc in kit.fcurves(thing.node_tree)}) for name, p in made.items()}
lamps = kit.Lamps()
bank = 0
for name in ("tree", "garland"):
    for things in made[name].emitters.values():
        for thing in things:
            lamps.add(bank, thing)
        bank += 1
lamps.off(1)
for b in range(bank):
    lamps.on(b, 5 + 3 * b)

def kind(thing):
    return "light" if isinstance(thing, bpy.types.Object) and thing.type == "LIGHT" else \
        "material" if isinstance(thing, bpy.types.Material) else type(thing).__name__

def under(ob, root):
    while ob is not None:
        if ob == root:
            return True
        ob = ob.parent
    return False

out = {}
moving = {name: [o for o in p.objects if o.animation_data and o.animation_data.action] for name, p in made.items()}
boxes = {name: [] for name in made}
for f in (1, 9, 17, 30, 48):
    sc.frame_set(f)
    for name, p in made.items():
        inv = p.root.matrix_world.inverted()
        for o in moving[name]:
            pts = [inv @ (o.matrix_world @ Vector(c)) for c in o.bound_box]
            boxes[name].append([o.name, [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]])
for name, p in made.items():
    out[name] = {
        "root": [p.root.type, p.root.parent.name if p.root.parent else None, list(p.root.location)],
        "objects": [[o.name, o.type, under(o, p.root)] for o in p.objects],
        "emitters": {k: [kind(t) for t in v] for k, v in p.emitters.items()},
        "lights": [[o.name, o.type, o.data.use_shadow, under(o, p.root), o.data.energy] for o in p.lights],
        "region": p.region, "notes": p.notes, "tris": p.tris(), "moving": boxes[name],
        "materials": sorted({m.name for o in p.objects for m in o.data.materials}),
        "keyed_before_lamps": keyed_before[name],
        "bulb_curves": sorted({kp.interpolation for o in p.objects if o.name.startswith("festive_bulb")
                               for fc in kit.fcurves(o) for kp in fc.keyframe_points}),
        "light_curves": sorted({kp.interpolation for o in p.lights for fc in kit.fcurves(o.data) for kp in fc.keyframe_points}),
    }
fire = made["fire"].lights[0]
sc.frame_set(1)
e1 = fire.data.energy
festive.scale_light(fire, 2.0)
series = []
for f in range(1, 49):
    sc.frame_set(f)
    series.append(fire.data.energy)
out["fire"]["energy"] = [e1, series]
print("FESTIVE " + json.dumps(out))
'''


@unittest.skipUnless(blender_binary(), 'Blender required')
class BlenderContractTests(unittest.TestCase):
    """Every prop built once in one Blender, under a parent that is moved, turned and scaled."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / 'build.py'
            script.write_text(BUILD, encoding='utf-8')
            run = subprocess.run([blender_binary(), '-b', '--factory-startup', '--python-exit-code', '1', '--python', str(script),
                                  '--', str(ROOT / 'lib' / 'blender')], capture_output=True, text=True, timeout=180)
        line = next((ln for ln in run.stdout.splitlines() if ln.startswith('FESTIVE ')), None)
        if line is None:
            raise AssertionError(f'Blender did not build the props:\n{run.stdout[-1500:]}\n{run.stderr[-3000:]}')
        cls.made = json.loads(line[len('FESTIVE '):])

    def test_every_prop_keeps_the_contract(self):
        for name in PROPS:
            p = self.made[name]
            self.assertEqual(p['root'][:2], ['EMPTY', 'room'], name)
            self.assertTrue(p['objects'], name)
            for ob_name, kind, hangs in p['objects']:
                self.assertEqual(kind, 'MESH', ob_name)
                self.assertTrue(ob_name.startswith('festive_'), ob_name)
                self.assertTrue(hangs, f'{ob_name} does not hang from the root of {name}')
            for light_name, kind, shadow, hangs, energy in p['lights']:
                self.assertEqual(kind, 'LIGHT')
                self.assertTrue(light_name.startswith('festive_'), light_name)
                self.assertFalse(shadow, f'{light_name} casts a shadow from inside its prop')
                self.assertTrue(hangs and energy > 0)
            self.assertTrue(all(m.startswith('festive_') for m in p['materials']), p['materials'])
            self.assertTrue(p['notes'] and all(isinstance(n, str) for n in p['notes']), name)
            for kinds in p['emitters'].values():
                self.assertTrue(set(kinds) <= {'material', 'light'}, kinds)
        self.assertEqual(self.made['tree']['root'][2], [1, 2, 0])
        for got, want in zip(self.made['garland']['root'][2], (-0.8, 1, 1.2)):  # a garland's root is its first pin
            self.assertAlmostEqual(got, want, places=5)

    def test_the_tree_s_emitters_are_its_strings_from_the_bottom_then_the_star(self):
        self.assertEqual(list(self.made['tree']['emitters']), ['string0', 'string1', 'string2', 'string3', 'star'])
        self.assertEqual(list(self.made['tree_plain']['emitters']), ['string0', 'string1', 'star'])
        for kinds in self.made['tree']['emitters'].values():
            self.assertIn('material', kinds)
            self.assertLessEqual(kinds.count('light'), 1)
        self.assertEqual(len(self.made['tree']['lights']), 5)
        self.assertEqual(list(self.made['garland']['emitters']), ['garland'])
        self.assertEqual(self.made['garland_plain']['emitters'], {})
        for name in ('presents', 'stockings', 'wreath', 'snow'):
            self.assertEqual(self.made[name]['emitters'], {}, name)

    def test_what_a_bank_switches_is_left_for_the_bank_to_key(self):
        """kit.Lamps keys a material's emission strength and a light's energy, in steps: no prop keys either on
        anything it hands over, and the twinkle (on the bulb objects) stays eased after the banks are keyed."""
        for name in ('tree', 'garland', 'tree_plain'):
            self.assertEqual(self.made[name]['keyed_before_lamps'], [], name)
        self.assertEqual(self.made['tree']['bulb_curves'], ['BEZIER'])
        self.assertEqual(self.made['garland']['bulb_curves'], ['BEZIER'])
        self.assertEqual(self.made['tree_plain']['bulb_curves'], [])            # twinkle off: nothing keyed
        self.assertEqual(self.made['tree']['light_curves'], ['CONSTANT'])       # the bank's own keys
        self.assertEqual(self.made['fire']['light_curves'], ['BEZIER'])

    def test_regions_enclose_what_moves(self):
        for name in ('tree', 'garland', 'fire', 'snow'):
            p = self.made[name]
            lo, hi = p['region']
            self.assertTrue(p['moving'], name)
            for ob_name, a, b in p['moving']:
                axes = (0, 1) if name == 'snow' else (0, 1, 2)    # (snow is hidden above and below the pane by its material)
                for i in axes:
                    self.assertGreaterEqual(a[i], lo[i] - 1e-4, (name, ob_name, 'xyz'[i], a, lo))
                    self.assertLessEqual(b[i], hi[i] + 1e-4, (name, ob_name, 'xyz'[i], b, hi))
                if name == 'snow':                                 # and always covers the pane, top to bottom
                    self.assertLessEqual(a[2], lo[2] + 0.06)
                    self.assertGreaterEqual(b[2], hi[2] - 0.06)
        for name in ('presents', 'stockings', 'wreath', 'tree_plain', 'garland_plain'):
            self.assertIsNone(self.made[name]['region'], name)
            self.assertEqual(self.made[name]['moving'], [], name)
        self.assertEqual(self.made['snow']['region'], [[-0.7, 0.0, -0.75], [0.7, 0.6, 0.75]])

    def test_the_fire_s_light_wanders_smoothly_and_scales_with_its_keys(self):
        before, series = self.made['fire']['energy']
        self.assertAlmostEqual(before, 90.0, places=3)
        self.assertAlmostEqual(series[0], 180.0, places=3)
        mean = 180.0
        self.assertGreater(max(series) - min(series), 0.03 * mean)                # it does move
        self.assertTrue(all(abs(v - mean) <= festive.FIRE_WANDER * mean * 1.02 for v in series))
        self.assertLess(festive_preview.spikes(series), 0.01 * mean)              # and never by a spike
        self.assertLess(max(abs(b - a) for a, b in zip(series, series[1:])), 0.04 * mean)

    def test_the_kit_is_light(self):
        total = sum(self.made[name]['tris'] for name in PROPS)
        self.assertLess(total, 150_000)
        self.assertLess(self.made['tree']['tris'], 40_000)


if __name__ == '__main__':
    unittest.main()
