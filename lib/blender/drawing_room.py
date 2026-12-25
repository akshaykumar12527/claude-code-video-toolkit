"""A drawing room at Christmas with a projector screen, where the room's own things show the talk (runs inside
Blender).

DrawingRoom: a third room with a board, and the first whose board is a screen. Panelled walls, a fireplace in a
chimney breast, a window on the night in the alcove to its left and bookshelves in the one to its right, a bay
window with the tree standing in it, a sofa, a sideboard, a tall clock. A projection screen on a tripod stands
out from the bookshelves and a projector on a stool throws a beam at it. What the room says of its screen is the
"drawing_room" entry of boards.py, and it answers as the fireside does (it is built on it), so the board camera,
the seated opening, the lights and the closer shots work as they do there.

Four things in the room can carry what a talk would otherwise put on the screen. Each is a key of the spec's
"set", and each takes "at": seconds into the clip that it starts (left out: there from the first frame;
false: not there yet):

    "cards":  {"items": [{"image" or "video": file, "title": "Cloud GPUs"}], "at": [1.0, 4.2, ...], "hold": 3}
              up to five cards on the mantel; each opens on its own second and its picture plays inside
    "faces":  {"people": [{"image": file, "label": "name"}], "last": "you?", "at": 2.0, "step": 0.18, "rows": [3, 4, 5]}
              a bauble on the tree for each face, lit a row at a time, and one more of gold with no face
    "chart":  {"data": [["Jan", 80], ...], "accent": ["Mar"], "at": 1.0, "step": 0.12}
              a stack of presents for each value, in a row on the rug, growing in turn; an accent's are gold
              and carry their number on a tag
    "frost":  {"lines": ["Show and tell", "github.com/..."], "font": file, "at": 1.0, "size": 0.085, "forms": 1.2,
               "melts": 9.0, "melt": 2.0}
              words in the frost on the alcove window, a line at a time; "forms" is the seconds the frost
              takes to form before the first line (unsaid, the window is frosted from the start); "melts" is
              the second it starts to go, over "melt" seconds (unsaid, it stays)

Events: "card_open", "bauble_row", "present_drop", "frost_line", with the fireside's own.

The room is laid out from the screen (its plane is y = 0, the room in front of it at -y) in metres for a
presenter of 1.75 m, under one empty that is scaled by the presenter's height.
"""
from __future__ import annotations

import math
import random

import bmesh
import bpy

import boards
import fireside_look as look
from fireside import STRINGS, Fireside
from hall import boxes, cone, hang_board
from mathutils import Vector

from kit import R, box, color, cyl, empty, key, mat, media, mesh_obj, n, quad, sphere, text

D = bpy.data
DECLARED = boards.DECLARED["drawing_room"]

XL, XR = -4.7, 3.0
YB, YF = 1.1, -3.5          # the back wall, and the front one (the sofa stands against it)
HIGH = 2.95
BREAST = {"x": -1.75, "w": 2.2, "deep": 0.42}                 # the chimney breast on the back wall
FIRE = {"open": (1.0, 0.85), "mantel": 1.32}
WIN = {"x": -3.75, "w": 1.0, "z0": 0.9, "z1": 2.5}            # the window in the left alcove
BAY = {"x0": 0.85, "x1": 2.75, "deep": 0.85, "w": 1.45, "z0": 0.75, "z1": 2.55}
TREE = (1.8, YB + 0.05)
CARD = (0.30, 0.21)          # a card on the mantel, width and height
CHART = {"x0": -3.75, "y": -2.75, "pitch": 0.34, "box": 0.24, "high": 1.05}
FACE_R = 0.088               # a bauble with a face in it


def _blend(m, shadow=False):
    """A material whose alpha is drawn smooth, not as a pattern of dots (which would boil from frame to frame)."""
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    else:
        m.blend_method = "BLEND"
    if not shadow and hasattr(m, "use_transparent_shadow"):
        m.use_transparent_shadow = True
    return m


def _frame_of(seconds) -> int:
    return 1 + n(float(seconds) * 24)


def stack_heights(data, high: float = CHART["high"], unit: float = CHART["box"] * 0.8) -> list[list[float]]:
    """The boxes of each stack of a chart of presents, as heights from the floor up: whole boxes of `unit`,
    and a last one cut to what is left, so a stack's height is its value's share of `high` (the tallest).
    Never under a third of a box, so the smallest value is still a present."""
    top = max(v for _, v in data) or 1
    out = []
    for _, v in data:
        h = max(unit / 3, high * v / top)
        whole, rest = int(h // unit), h % unit
        parts = [unit] * whole
        if rest > unit / 3 or not parts:
            parts.append(max(rest, unit / 3))
        else:
            parts[-1] += rest
        out.append(parts)
    return out


def face_rows(count: int) -> list[int]:
    """How many baubles hang in each row of the tree, top row first: fewer where the tree is narrow, and no
    more rows than the faces need."""
    rows, shape = [], [3, 4, 4, 5]
    left = count
    while left > 0:
        room = shape[len(rows)] if len(rows) < len(shape) else shape[-1] + 1 + len(rows) - len(shape)
        rows.append(min(room, left))
        left -= rows[-1]
    return rows


class DrawingRoom(Fireside):
    SET_KEYS = ("dress", "kindle", "fire", "cards", "faces", "chart", "frost", "open", "pictures", "finish", "ornaments", "armchairs")
    FILE_KEYS = {"cards": "items", "faces": "people"}   # (lists of things with an "image" or a "video" in them)

    def __init__(self, palette: dict | None = None, walls: bool = True, door: dict | None = None,
                 board: dict | None = None, image=None, strength: float = 1.0, table: dict | None = None,
                 scale: float = 1.0, hall: dict | None = None, lights: str = "on", chair: dict | None = None,
                 stage: boards.Stage | None = None, dress: str | None = "christmas",
                 kindle: float | None = None, fire: dict | None = None, cards: dict | None = None,
                 faces: dict | None = None, chart: dict | None = None, frost: dict | None = None, open: bool = False,
                 pictures: list | None = None, finish: str = "rich", ornaments: list | None = None,
                 armchairs: bool = True):
        self.armchairs = bool(armchairs)
        if finish not in ("rich", "flat"):
            raise ValueError(f'a drawing_room "finish" is "rich" or "flat" (not {finish!r})')
        self.rich = finish == "rich"   # (surfaces with a grain, lamps that cast shadows; "flat" is the room as first built)
        self.ornaments = list(ornaments or [])
        if door:
            raise ValueError("a drawing_room has no door to come in by: start seated, or standing in the room")
        self.pictures = list(pictures or [])   # (up to three of the sitter's own, framed over the sofa, tinsel on them)
        self.open = bool(open)   # (no front wall: for a camera that stands behind the sofa)
        self.cards_cfg, self.faces_cfg, self.chart_cfg, self.frost_cfg = cards, faces, chart, frost
        stage = stage or boards.stage("drawing_room", {"board": board}, scale, None)
        super().__init__(look.palette(palette, "drawing_room"), walls, None, board, image, strength,
                         table if table is not None else False, scale, hall, lights, chair, stage, dress, kindle, fire)
        if self.ornaments and walls:
            self._ornaments()
        if self.rich:
            self._finish()

    # ------------------------------------------------------------ the finish
    # In the rich finish the lamps a viewer can see are what light the room: each casts shadows and is brighter,
    # and the lights that have no lamp to come from (the sitter's three, the fill off the ceiling) are turned
    # down. A light's share is set as it is made, because a dark room keys every light's energy from that number.
    LIGHT_SHARE = {"key": 0.85, "fill": 0.9, "top": 0.7, "room_fill": 1.0, "lamp": 2.2, "table_lamp": 2.0,
                   "sconce": 1.25, "fire_glow": 1.4}
    CASTS = ("lamp", "table_lamp", "sconce")

    def _lamp(self, name, kind, at, watts, c, size=0.1, aim=None, shadow=True):
        if getattr(self, "rich", False):
            watts, shadow = watts * self.LIGHT_SHARE.get(name, 1.0), shadow or name in self.CASTS
        # (no shadow jitter: it more than doubled a frame's time, 8.0 s against 3.5, for a picture that looked the same)
        return super()._lamp(name, kind, at, watts, c, size, aim, shadow)

    PLACES = ("mantel", "sideboard", "table", "rug", "sofa", "armchair")

    def _ornaments(self):
        """What the spec stands on the mantel, the sideboard or the low table: `{"clock": true}` or `{"clock":
        {"face": image}}`, `{"photo": image, "height": 0.18, "frame": "silver"}`, `{"model": file, "height": 0.3}`, `{"pint": 0.5}` (how
        full), `{"laptop": true}` or `{"laptop": {"screen": image or video, "logo": image, "open": 108}}`,
        each with "on" (a place, the mantel unless said), "x" (metres along it from its middle) and "turn"."""
        import ornaments
        fx, my, mz = self.mantel_at
        spots = {"mantel": ((fx, my - 0.03, mz), (1, 0), 0.0),              # (middle of the top, the way x runs, the facing)
                 "sideboard": ((XR - 0.27, -1.5, 0.88), (0, -1), -90.0),
                 "table": (self.table_at, (1, 0), 180.0),
                 "rug": ((fx + 0.55, -0.55, 0.022), (1, 0), 180.0)}       # (on the rug by the hearth, looking at the fire)
        for name, (at, facing) in getattr(self, "seat_spots", {}).items():  # (on a seat of the sofa or the far armchair)
            spots[name] = (at, (math.cos(R(facing)), math.sin(R(facing))), facing)
        for i, it in enumerate(self.ornaments):
            on = it.get("on", "mantel")
            if on not in spots:
                raise ValueError(f'an ornament stands "on" one of {", ".join(spots)} (not {on!r})')
            (x0, y0, z0), (ax, ay), facing = spots[on]
            x = float(it.get("x", 0.0))
            loc = (x0 + ax * x, y0 + ay * x + float(it.get("y", 0.0)), z0)
            turn = facing + float(it.get("turn", 0.0))
            if it.get("clock"):
                cfg = it["clock"] if isinstance(it["clock"], dict) else {}
                ornaments.clock(self.root, loc, cfg.get("face"), tuple(cfg.get("hands", (10, 9))), float(it.get("height", 0.13)), turn)
            elif it.get("photo"):
                ornaments.photo(self.root, loc, it["photo"], float(it.get("height", 0.18)), it.get("frame", "silver"), turn)
            elif it.get("model"):
                live = it.get("alive")
                made = ornaments.model(self.root, loc, it["model"], float(it.get("height", 0.3)), turn, it.get("rough"), live)
                for lk in (live or {}).get("looks") or []:
                    f0 = _frame_of(lk["at"])
                    f1 = None if lk.get("for") is None else f0 + n(float(lk["for"]) * 24)
                    ornaments.creatures[made.name].look(self._look_at(lk.get("to", "sitter")), f0, f1)
            elif it.get("pint") is not None and it.get("pint") is not False:
                ornaments.pint(self.root, loc, 0.5 if it["pint"] is True else float(it["pint"]), float(it.get("height", 0.16)))
            elif it.get("laptop"):
                cfg = it["laptop"] if isinstance(it["laptop"], dict) else {}
                # (on the low table it is turned to whoever sits on the sofa, not to the room as a photo is: the sofa
                # looks down its own -y, so the keyboard, which a laptop has to its -y, wants half a turn more)
                mine = float(it.get("turn", 0.0)) + (math.degrees(self.chair.rotation_euler[2]) + 180.0 if on == "table" else facing)
                ornaments.laptop(self.root, loc, cfg.get("screen"), float(cfg.get("open", 108)), mine, 1.6 * self.glow, cfg.get("logo"))
            else:
                raise ValueError(f'ornament {i} is a "clock", a "photo", a "model", a "pint" or a "laptop"')

    def _look_at(self, to):
        """Where a living ornament looks: "sitter" (the face of whoever is on the sofa), "fire", or a point of
        the room in its metres."""
        if to == "sitter":
            return Vector((self.chair.location.x, self.chair.location.y, self.seat_top + 0.7))
        if to == "fire":
            fx, my, _ = self.mantel_at
            return self.root.matrix_world @ Vector((fx, my, 0.35))
        if isinstance(to, (list, tuple)) and len(to) == 3:
            return self.root.matrix_world @ Vector(to)
        raise ValueError(f'a look is "to" the "sitter", the "fire" or a point [x, y, z] of the room (not {to!r})')

    def _finish(self):
        """What each thing in the room is made of (surfaces.py), and a render that lets light bounce and gather
        in corners. Called last, when every material exists."""
        import surfaces
        surfaces.dress({
            "leather": ["leather", "leather_dark"],
            "wood": [("wood", {"along": "y"}), ("sideboard_door", {"along": "z"})],
            "planks": ["floor"],
            "cloth": ["curtain", "cushion", "cushion_red", "blanket", "festive_stocking", "lamp_shade",
                      "table_lamp_shade", "sconce_shade"],
            "pile": ["rug", "rug_border"],
            "plaster": ["wall", "wall2", "panel", "panel_rail", "ceiling", "paint"],
            "stone": ["stone"], "brick": ["brick"], "metal": ["brass"]})
        ee = bpy.context.scene.eevee
        for a, v in (("use_shadows", True), ("shadow_ray_count", 2), ("shadow_step_count", 6), ("fast_gi_quality", 0.5),
                     ("fast_gi_ray_count", 3), ("fast_gi_step_count", 12)):
            if hasattr(ee, a):
                setattr(ee, a, v)
        fire = D.objects.get("festive_fire_light")
        if fire is not None:   # (the fire's own light, which wanders: brighter, and it throws the room's shadows)
            fire.data.use_shadow = True

    # ------------------------------------------------------------ the room
    def _panels_x(self, x0, x1, y, z0, z1, m, wide=0.62, gap=0.1):
        """Raised panels on a wall that faces the room (-y), from x0 to x1."""
        count = max(1, int((x1 - x0 - gap) // (wide + gap)))
        w = (x1 - x0 - gap * (count + 1)) / count
        return [((w, 0.02, z1 - z0), (x0 + gap + w / 2 + i * (w + gap), y - 0.008, (z0 + z1) / 2)) for i in range(count)], m

    def _panels_y(self, y0, y1, x, z0, z1, wide=0.62, gap=0.1):
        count = max(1, int((y1 - y0 - gap) // (wide + gap)))
        w = (y1 - y0 - gap * (count + 1)) / count
        return [((0.02, w, z1 - z0), (x, y0 + gap + w / 2 + i * (w + gap), (z0 + z1) / 2)) for i in range(count)]

    def _shell(self, M):
        r, p = self.root, self.p
        cx, cy = (XL + XR) / 2, (YB + YF) / 2
        box("floor", (XR - XL + 0.4, YB - YF + 2.4, 0.02), M["floor"], r, (cx, cy + 0.9, -0.01))
        box("ceiling", (XR - XL + 0.4, YB - YF + 2.4, 0.06), M["ceiling"], r, (cx, cy + 0.9, HIGH + 0.03))
        w0, w1 = WIN["x"] - WIN["w"] / 2, WIN["x"] + WIN["w"] / 2
        yb = YB + 0.05
        b0, b1, bd = BAY["x0"], BAY["x1"], BAY["deep"]
        g0, g1 = (b0 + b1) / 2 - BAY["w"] / 2, (b0 + b1) / 2 + BAY["w"] / 2
        boxes("wall_back", [((w0 - XL + 0.1, 0.1, HIGH), ((XL - 0.1 + w0) / 2, yb, HIGH / 2)),
                            ((b0 - w1, 0.1, HIGH), ((w1 + b0) / 2, yb, HIGH / 2)),
                            ((XR + 0.1 - b1, 0.1, HIGH), ((b1 + XR + 0.1) / 2, yb, HIGH / 2)),
                            ((WIN["w"], 0.1, WIN["z0"]), (WIN["x"], yb, WIN["z0"] / 2)),
                            ((WIN["w"], 0.1, HIGH - WIN["z1"]), (WIN["x"], yb, (HIGH + WIN["z1"]) / 2)),
                            # the bay: two cheeks, and a back wall round its window
                            ((0.1, bd, HIGH), (b0 - 0.05, YB + bd / 2 + 0.1, HIGH / 2)),
                            ((0.1, bd, HIGH), (b1 + 0.05, YB + bd / 2 + 0.1, HIGH / 2)),
                            ((g0 - b0, 0.1, HIGH), ((b0 + g0) / 2, YB + bd + 0.05, HIGH / 2)),
                            ((b1 - g1, 0.1, HIGH), ((g1 + b1) / 2, YB + bd + 0.05, HIGH / 2)),
                            ((BAY["w"], 0.1, BAY["z0"]), ((g0 + g1) / 2, YB + bd + 0.05, BAY["z0"] / 2)),
                            ((BAY["w"], 0.1, HIGH - BAY["z1"]), ((g0 + g1) / 2, YB + bd + 0.05, (HIGH + BAY["z1"]) / 2))],
              M["wall"]).parent = r
        box("wall_left", (0.1, YB - YF, HIGH), M["wall2"], r, (XL - 0.05, cy, HIGH / 2))
        box("wall_right", (0.1, YB - YF, HIGH), M["wall2"], r, (XR + 0.05, cy, HIGH / 2))
        if not self.open:
            box("wall_front", (XR - XL + 0.2, 0.1, HIGH), M["wall2"], r, (cx, YF - 0.05, HIGH / 2))
        # panelling: a dado of raised panels and tall ones over it, a rail between, a cornice under the ceiling
        panel = mat("panel", look.mix(p["wall"], "#FFFFFF", 0.07), 0.8)
        trim = mat("panel_rail", look.mix(p["wall"], "#000000", 0.18), 0.6)
        fl, fr = BREAST["x"] - BREAST["w"] / 2, BREAST["x"] + BREAST["w"] / 2
        parts = []
        for z0, z1 in ((0.2, 0.92), (1.12, 2.62)):
            parts += self._panels_y(YF, YB, XL + 0.004, z0, z1) + self._panels_y(YF, YB, XR - 0.004, z0, z1)
            if not self.open:
                parts += self._panels_x(XL, XR, YF + 0.012, z0, z1, None)[0]
            if z0 < 1:  # (under the window)
                parts += self._panels_x(XL, fl, YB, z0, min(z1, WIN["z0"] - 0.08), None)[0]
        boxes("panels", parts, panel, 0.008).parent = r
        rails = []
        for z, h, d in ((0.08, 0.16, 0.02), (1.02, 0.06, 0.03), (2.74, 0.05, 0.025), (HIGH - 0.07, 0.14, 0.07)):
            rails += [((d, YB - YF, h), (XL + d / 2, cy, z)), ((d, YB - YF, h), (XR - d / 2, cy, z))]
            if not self.open:
                rails.append(((XR - XL, d, h), (cx, YF + d / 2, z)))
            if z < 1.1:
                rails.append(((fl - XL, d, h), ((XL + fl) / 2, YB - d / 2, z)))
            if z > 2.7:
                rails += [((fl - XL, d, h), ((XL + fl) / 2, YB - d / 2, z)), ((b0 - fr, d, h), ((fr + b0) / 2, YB - d / 2, z)),
                          ((XR - b1, d, h), ((b1 + XR) / 2, YB - d / 2, z))]
        boxes("rails", rails, trim, 0.006).parent = r
        # beams across the ceiling, front to back
        boxes("beams", [((0.16, YB - YF - 0.06, 0.14), (x, cy, HIGH - 0.075)) for x in (XL + (i + 0.5) * (XR - XL) / 4 for i in range(4))], M["wood"], 0.01).parent = r
        # a rug with a border and a medallion
        box("rug", (4.4, 2.3, 0.012), M["rug2"], r, (-1.75, -1.25, 0.006), bevel=0.004)
        box("rug_field", (4.1, 2.0, 0.006), M["rug"], r, (-1.75, -1.25, 0.0145))
        box("rug_inner", (3.5, 1.4, 0.004), M["rug2"], r, (-1.75, -1.25, 0.018))
        box("rug_centre", (3.38, 1.28, 0.004), M["rug"], r, (-1.75, -1.25, 0.021))

    def _hearth(self, M):
        r, fx, bw, deep = self.root, BREAST["x"], BREAST["w"], BREAST["deep"]
        ow, oh = FIRE["open"]
        y0, y1 = YB - deep, YB + 0.02
        ym = (y0 + y1) / 2
        pier = (bw - ow) / 2
        boxes("chimney_breast", [((pier, y1 - y0, HIGH), (fx - ow / 2 - pier / 2, ym, HIGH / 2)),
                                 ((pier, y1 - y0, HIGH), (fx + ow / 2 + pier / 2, ym, HIGH / 2)),
                                 ((ow, y1 - y0, HIGH - oh), (fx, ym, (HIGH + oh) / 2))], M["wall"]).parent = r
        boxes("firebox", [((ow + 0.04, 0.03, oh + 0.04), (fx, YB - 0.03, oh / 2)),
                          ((0.03, deep - 0.05, oh + 0.02), (fx - ow / 2 + 0.014, ym - 0.02, oh / 2)),
                          ((0.03, deep - 0.05, oh + 0.02), (fx + ow / 2 - 0.014, ym - 0.02, oh / 2)),
                          ((ow - 0.03, deep - 0.05, 0.03), (fx, ym - 0.02, oh + 0.004))], M["brick"]).parent = r
        box("hearth", (ow + 1.0, deep + 0.55, 0.05), M["stone"], r, (fx, YB - (deep + 0.55) / 2 - 0.02, 0.025), bevel=0.008)
        sw, sd = 0.24, 0.06
        for s in (-1, 1):
            box("surround", (sw, sd, oh + 0.02), M["stone"], r, (fx + s * (ow / 2 + sw / 2 - 0.012), y0 - sd / 2 + 0.01, (oh + 0.02) / 2 + 0.05),
                bevel=0.01)
            box("corbel", (0.14, 0.18, 0.16), M["stone"], r, (fx + s * (ow / 2 + sw / 2), y0 - 0.08, FIRE["mantel"] - 0.115), bevel=0.025)
        box("lintel", (ow + 2 * sw, sd, 0.32), M["stone"], r, (fx, y0 - sd / 2 + 0.01, oh + 0.05 + 0.02 + 0.16), bevel=0.01)
        self.mantel_w = bw - 0.12
        self.mantel = box("mantel", (self.mantel_w, 0.32, 0.07), M["paint"], r, (fx, y0 - 0.14, FIRE["mantel"]), bevel=0.012)
        self.mantel_at = (fx, y0 - 0.14, FIRE["mantel"] + 0.035)
        self.fire_at = (fx, ym - 0.03, 0.05)
        shade = mat("sconce_shade", (0.93, 0.85, 0.7), 0.7, emit=2.2 * self.glow, emit_color=color(self.p["lamp"]))
        for s in (-1, 1):
            x = fx + s * (bw / 2 - 0.1)
            cyl("sconce_arm", 0.012, 0.12, M["brass"], r, (x, y0 - 0.06, 1.95), (R(90), 0, 0))
            cyl("sconce_cup", 0.05, 0.02, M["brass"], r, (x, y0 - 0.12, 1.95), seg=20)
            cyl("sconce_shade", 0.08, 0.16, shade, r, (x, y0 - 0.12, 2.05), seg=28, smooth=True)
            self.lamps.add(0, self._lamp("sconce", "POINT", (x, y0 - 0.3, 2.1), 22, self.p["lamp"], 0.1, shadow=False))
        self.lamps.add(0, shade)

    def _sash(self, name, x, w, z0, z1, y, M, curtains=True, bars=True):
        r = self.root
        t, d = 0.07, 0.07
        parts = [((w + 2 * t, d, t), (x, y, z1 + t / 2 - 0.01)), ((w + 2 * t, d, t), (x, y, z0 - t / 2 + 0.01)),
                 ((t, d, z1 - z0), (x - w / 2 - t / 2 + 0.01, y, (z0 + z1) / 2)),
                 ((t, d, z1 - z0), (x + w / 2 + t / 2 - 0.01, y, (z0 + z1) / 2))]
        if bars:
            parts.append(((w, 0.04, 0.045), (x, y + 0.01, (z0 + z1) / 2)))
            parts += [((0.03, 0.03, z1 - z0), (x + dx, y + 0.01, (z0 + z1) / 2)) for dx in ((0,) if w < 1.4 else (-w / 6, w / 6))]
        boxes(name + "_frame", parts, M["paint"], 0.004).parent = r
        box(name + "_sill", (w + 0.3, 0.22, 0.04), M["paint"], r, (x, y - 0.1, z0 - 0.02), bevel=0.01)
        if curtains:
            for s in (-1, 1):
                folds = [((0.085, 0.07 + 0.02 * (i % 2), z1 + 0.1), (x + s * (w / 2 + 0.1 + 0.075 * i), y - 0.13 - 0.012 * (i % 2), (z1 + 0.1) / 2 + 0.03))
                         for i in range(5)]
                boxes(name + "_curtain", folds, M["curtain"], 0.03).parent = r
            cyl(name + "_pole", 0.018, w + 1.25, M["brass"], r, (x, y - 0.13, z1 + 0.2), (0, R(90), 0))

    def _window(self, M):
        """Two windows on the night: a sash in the alcove left of the fire (the one that frosts), and a wider one
        at the back of the bay, behind the tree."""
        # (one pane when words are to be drawn in its frost: a glazing bar went through the middle of every line)
        self._sash("window", WIN["x"], WIN["w"], WIN["z0"], WIN["z1"], YB + 0.02, M, bars=not (self.frost_cfg or {}).get("lines"))
        self.window_at = (WIN["x"], YB + 0.13, (WIN["z0"] + WIN["z1"]) / 2)
        bx = (BAY["x0"] + BAY["x1"]) / 2
        self._sash("bay", bx, BAY["w"], BAY["z0"], BAY["z1"], YB + BAY["deep"] + 0.02, M, curtains=False)
        self.bay_at = (bx, YB + BAY["deep"] + 0.13, (BAY["z0"] + BAY["z1"]) / 2)
        for s, x in ((-1, BAY["x0"] - 0.14), (1, BAY["x1"] + 0.14)):  # (the bay's curtains hang on the room's wall, either side)
            folds = [((0.085, 0.07 + 0.02 * (i % 2), 2.75), (x - s * 0.075 * i * 0, YB - 0.06 - 0.012 * (i % 2), 1.4)) for i in range(1)]
            folds = [((0.085, 0.08 + 0.02 * (i % 2), 2.75), (x + s * 0.08 * i, YB - 0.07 - 0.012 * (i % 2), 1.4)) for i in range(4)]
            boxes("bay_curtain", folds, M["curtain"], 0.03).parent = self.root
        cyl("bay_pole", 0.02, BAY["x1"] - BAY["x0"] + 1.0, M["brass"], self.root, (bx, YB - 0.07, 2.82), (0, R(90), 0))

    def _books(self, name, x0, x1, y, shelves, depth=0.2, seed=4):
        """Rows of books on shelves at the given heights, their spines to the room."""
        rng, books = random.Random(seed), self.p["book"]
        rows = {i: [] for i in range(len(books))}
        for z, room in shelves:
            x = x0 + 0.03
            while x < x1 - 0.08:
                wd, ht = rng.uniform(0.03, 0.065), rng.uniform(0.55, 0.92) * room
                if rng.random() < 0.08:
                    x += 0.1
                    continue
                rows[rng.randrange(len(books))].append(((wd, depth, ht), (x + wd / 2, y, z + ht / 2)))
                x += wd + 0.004
        for i, parts in rows.items():
            if parts:
                boxes(name, parts, mat(f"{name}{i}", books[i], 0.75), 0.003).parent = self.root

    def _furniture(self, M):
        """Bookshelves in the alcove right of the fire, a sofa and a tall clock on the left wall, a sideboard with
        a lamp on the right one, a standard lamp, pictures."""
        r, p = self.root, self.p
        # the bookshelves, floor to over head height, behind where the screen stands
        x0, x1 = BREAST["x"] + BREAST["w"] / 2 + 0.04, BAY["x0"] - 0.16
        bd, bh, yc = 0.34, 2.45, YB - 0.17
        levels = [0.12, 0.62, 1.06, 1.5, 1.94]
        parts = [((0.04, bd, bh), (x0 + 0.02, yc, bh / 2)), ((0.04, bd, bh), (x1 - 0.02, yc, bh / 2)),
                 ((0.04, bd, bh), ((x0 + x1) / 2, yc, bh / 2)), ((x1 - x0, bd + 0.04, 0.06), ((x0 + x1) / 2, yc, bh + 0.03)),
                 ((x1 - x0, bd, 0.12), ((x0 + x1) / 2, yc, 0.06))]
        parts += [((x1 - x0, bd, 0.03), ((x0 + x1) / 2, yc, z - 0.015)) for z in levels[1:]]
        boxes("bookcase", parts, M["wood"], 0.004).parent = r
        mid = (x0 + x1) / 2
        rooms = [(z, (levels[i + 1] if i + 1 < len(levels) else bh) - z - 0.04) for i, z in enumerate(levels)]
        self._books("books_l", x0 + 0.04, mid - 0.02, yc - 0.04, rooms, seed=4)
        self._books("books_r", mid + 0.02, x1 - 0.04, yc - 0.04, rooms, seed=11)
        # a low table on the rug between the sofa and the fire, with a mug and a plate
        if self.rich:   # (a coffee table a room this size would have: a thick top, a shelf under it, square legs)
            tw, td, tz = 1.5, 0.8, 0.43
            box("low_table", (tw, td, 0.05), M["wood"], r, (-1.95, -1.3, tz - 0.025), bevel=0.012)
            box("low_table_shelf", (tw - 0.16, td - 0.16, 0.025), M["wood"], r, (-1.95, -1.3, 0.14), bevel=0.006)
            for dx in (-tw / 2 + 0.06, tw / 2 - 0.06):
                for dy in (-td / 2 + 0.06, td / 2 - 0.06):
                    box("low_table_leg", (0.07, 0.07, tz - 0.05), M["wood"], r, (-1.95 + dx, -1.3 + dy, (tz - 0.05) / 2), bevel=0.008)
            self.table_at = (-1.95, -1.3, tz)
            cyl("mug", 0.04, 0.09, M["paint"], r, (-2.5, -1.45, tz + 0.045), seg=32, smooth=True)
            for i, (bw, bd, bh, c) in enumerate(((0.3, 0.22, 0.035, 0), (0.27, 0.2, 0.028, 3), (0.24, 0.17, 0.03, 1))):  # (books on the shelf)
                box("low_table_book", (bw, bd, bh), mat(f"low_table_book{i}", p["book"][c], 0.7), r,
                    (-2.35, -1.28, 0.1525 + sum(x[2] for x in ((0.3, 0.22, 0.035), (0.27, 0.2, 0.028), (0.24, 0.17, 0.03))[:i]) + bh / 2),
                    (0, 0, R(7 * i - 5)), bevel=0.003)
        else:
            box("low_table", (1.05, 0.52, 0.04), M["wood"], r, (-1.95, -1.3, 0.4), bevel=0.01)
            for dx in (-0.46, 0.46):
                for dy in (-0.2, 0.2):
                    box("low_table_leg", (0.04, 0.04, 0.38), M["wood"], r, (-1.95 + dx, -1.3 + dy, 0.19))
            self.table_at = (-1.95, -1.3, 0.42)
            cyl("mug", 0.04, 0.09, M["paint"], r, (-1.7, -1.25, 0.465), seg=20)
            cyl("plate", 0.1, 0.012, M["paint"], r, (-2.15, -1.35, 0.426), seg=28)
        # a tall clock on the left wall, nearer the fire
        cx, cy = XL + 0.2, -0.9
        box("clock_case", (0.3, 0.42, 1.25), M["wood"], r, (cx, cy, 0.7), bevel=0.012)
        box("clock_hood", (0.34, 0.5, 0.52), M["wood"], r, (cx, cy, 1.6), bevel=0.02)
        box("clock_foot", (0.36, 0.5, 0.1), M["wood"], r, (cx, cy, 0.05), bevel=0.01)
        cyl("clock_face", 0.17, 0.012, M["paint"], r, (cx + 0.175, cy, 1.62), (0, R(90), 0), seg=32)
        cyl("clock_boss", 0.02, 0.02, M["brass"], r, (cx + 0.185, cy, 1.62), (0, R(90), 0), seg=12)
        for a, ln in ((35, 0.12), (-80, 0.085)):
            box("clock_hand", (0.004, 0.012, ln), M["metal"], r, (cx + 0.19, cy - math.sin(R(a)) * ln / 2, 1.62 + math.cos(R(a)) * ln / 2),
                (R(a), 0, 0))
        cyl("clock_bob", 0.06, 0.012, M["brass"], r, (cx + 0.155, cy, 0.62), (0, R(90), 0), seg=20)
        # a sideboard on the right wall with a table lamp, candles and a bowl
        sx, sy = XR - 0.27, -1.5
        box("sideboard", (0.46, 1.8, 0.82), M["wood"], r, (sx, sy, 0.47), bevel=0.012)
        for dy in (-0.45, 0.45):
            box("sideboard_door", (0.012, 0.78, 0.6), mat("sideboard_door", look.mix(p["wood"], "#FFFFFF", 0.06), 0.5), r,
                (sx - 0.233, sy + dy, 0.47), bevel=0.006)
            sphere("sideboard_knob", 0.016, M["brass"], r, (sx - 0.25, sy + dy * 0.12, 0.5), seg=10)
        for dy in (-0.8, 0.8):
            for dx in (-0.17, 0.17):
                cyl("sideboard_foot", 0.025, 0.06, M["wood"], r, (sx + dx, sy + dy, 0.03), seg=10)
        shade = mat("table_lamp_shade", (0.93, 0.85, 0.7), 0.7, emit=1.8 * self.glow, emit_color=color(p["lamp"]))
        cone("table_lamp_base", 0.07, 0.03, 0.26, M["brass"], r, (sx, sy - 0.55, 1.01))
        cone("table_lamp_shade", 0.17, 0.1, 0.22, shade, r, (sx, sy - 0.55, 1.26))
        self.lamps.add(0, shade)
        self.lamps.add(0, self._lamp("table_lamp", "POINT", (sx - 0.1, sy - 0.55, 1.3), 45, p["lamp"], 0.14, shadow=False))
        # a standard lamp by the sofa
        lx, ly = XR - 0.45, YF + 0.45
        cyl("lamp_foot", 0.15, 0.025, M["brass"], r, (lx, ly, 0.0125), seg=32)
        cyl("lamp_pole", 0.013, 1.5, M["brass"], r, (lx, ly, 0.775))
        shade2 = mat("lamp_shade", (0.93, 0.85, 0.7), 0.7, emit=1.0 * self.glow, emit_color=color(p["lamp"]))
        cyl("lamp_shade", 0.21, 0.28, shade2, r, (lx, ly, 1.64), seg=40, smooth=True)
        self.lamps.add(0, shade2)
        self.lamps.add(0, self._lamp("lamp", "POINT", (lx, ly, 1.55), 70, p["lamp"], 0.18, shadow=False))
        # pictures in gilt frames on the side walls
        books = p["book"]
        paper = mat("picture_mount", (0.9, 0.87, 0.8), 0.8)
        for i, (wall_x, s, y, w, h) in enumerate(((XL, 1, -2.75, 0.6, 0.75), (XR, -1, -1.5, 0.8, 1.0))):
            z = 1.95
            src = self.pictures[3 + i] if 3 + i < len(self.pictures) else None
            if src:   # (the fourth and fifth of the room's own pictures: as high as the frame was, as wide as they are)
                import ornaments
                img = D.images.load(str(src), check_existing=True)
                w = h * img.size[0] / max(1, img.size[1]) + 0.1
            box("picture", (0.035, w, h), M["brass"], r, (wall_x + s * 0.018, y, z), bevel=0.008)
            if src:
                at = empty("wall_picture_at", r, (wall_x + s * 0.038, y, z - (h - 0.1) / 2), (0, 0, R(90 * s)))
                ornaments._sheet("wall_picture", w - 0.1, h - 0.1, ornaments.picture_mat(f"wall_picture{i}", src, 0.45), at)
                continue
            box("picture_mount", (0.006, w - 0.07, h - 0.07), paper, r, (wall_x + s * 0.037, y, z))
            box("picture_art", (0.004, w - 0.2, h - 0.22), mat(f"picture_art{i}", books[i % len(books)], 0.8), r, (wall_x + s * 0.042, y, z))
        if not self.open:   # (three over the sofa, on the wall it stands against: the middle one the widest)
            rng = random.Random(3)
            tinsel = [mat("tinsel_gold", "#E8C75A", 0.18, 1.0), mat("tinsel_silver", "#D9DEE6", 0.15, 1.0),
                      mat("tinsel_red", p["stocking"], 0.25, 0.8)]
            for i, (x, high) in enumerate(((-2.85, 0.74), (-1.75, 0.66), (-0.7, 0.74))):
                src = self.pictures[i] if i < len(self.pictures) else None
                shape = 0.8
                if src:
                    img = D.images.load(str(src), check_existing=True)
                    shape = img.size[0] / max(1, img.size[1])
                w, h, z = high * shape, high, 1.9
                box("picture", (w + 0.12, 0.035, h + 0.12), M["brass"], r, (x, YF + 0.018, z), bevel=0.008)
                if src:
                    m = media(f"own_picture{i}", src, 0.55 * self.glow)
                    if self.dark:
                        self.lamps.add(0, m, 0.1)
                    at = empty("own_picture_at", r, (x, YF + 0.04, 0))
                    at.scale = (-1, 1, 1)       # (a panel made to be turned to face -y: mirrored, it reads the right way facing +y)
                    quad("own_picture", -w / 2, w / 2, z - h / 2, z + h / 2, m, at)
                else:
                    box("picture_mount", (w + 0.05, 0.006, h + 0.05), paper, r, (x, YF + 0.037, z))
                    box("picture_art", (w - 0.1, 0.004, h - 0.12), mat(f"picture_art_f{i}", books[(i + 2) % len(books)], 0.8), r, (x, YF + 0.042, z))
                # tinsel: over the top of the frame and a little way down each side, sagging in the middle
                bits = {0: [], 1: [], 2: []}
                half, top = w / 2 + 0.08, z + h / 2 + 0.07
                count = int((2 * half + 0.5) / 0.022)
                for j in range(count):
                    t = j / (count - 1)
                    d = t * (2 * half + 0.5)                 # (along the swag: down one side, across, down the other)
                    if d < 0.25:
                        px, pz = x - half, top - 0.25 + d
                    elif d > 2 * half + 0.25:
                        px, pz = x + half, top - (d - 2 * half - 0.25)
                    else:
                        u = (d - 0.25) / (2 * half)
                        px, pz = x - half + u * 2 * half, top - 0.07 * math.sin(u * math.pi)
                    for _ in range(3):
                        bits[(i + j) % 2 if rng.random() < 0.85 else 2].append(
                            ((0.006, 0.006, rng.uniform(0.05, 0.085)), (px + rng.uniform(-0.01, 0.01), YF + 0.07 + rng.uniform(0, 0.02), pz),
                             (rng.uniform(-1.4, 1.4), rng.uniform(-1.4, 1.4), 0)))
                from mathutils import Euler
                for kk, parts in bits.items():
                    bm = bmesh.new()
                    for size, loc, rot in parts:
                        made = bmesh.ops.create_cube(bm, size=1.0)["verts"]
                        bmesh.ops.scale(bm, vec=size, verts=made)
                        bmesh.ops.rotate(bm, verts=made, cent=(0, 0, 0), matrix=Euler(rot).to_matrix())
                        bmesh.ops.translate(bm, vec=loc, verts=made)
                    if parts:
                        mesh_obj("tinsel", bm, tinsel[kk], r, smooth=False).visible_shadow = False

    def _board(self, image, strength):
        """The screen: the picture on a panel in the screen's plane with a black border round it (hall.hang_board
        with no tray)."""
        blank = mat("screen", self.p["board"], 0.9, emit=0.25 * self.glow, emit_color=color(self.p["board"]))
        hang_board(self, self.stage.board, media("board_picture", image, strength) if image else blank, self.m["trim"],
                   tray=False)

    def _stand(self, M):
        """The screen hangs on the chimney breast over the mantel: nothing to stand it on. A cool light in front
        of it, so what it shows falls a little on the room."""
        b, k = self.stage.board, self.scale
        self.stand = self.behind = None
        if self.walls:
            mid = (b.s0 + b.s1) / 2
            self.screen_l = self._lamp("screen_glow", "AREA", (mid / k, b.wall.at[1] / k - 0.12, (b.z0 + b.z1) / 2 / k), 55,
                                       (0.8, 0.88, 1.0), 1.4, (mid / k, b.wall.at[1] / k - 3.0, 1.0), shadow=False)

    def _chair(self):
        """A brown leather sofa of three seats where the fireside has its armchair: the sitter has one end seat
        (the same seat and back as that chair, so they fit it as they fit that one) and the other two run to
        their right, with a cushion and a folded blanket on them. No switch table: the lights come on by a
        `lights` beat with no "by" (a remote in the hand, not a switch)."""
        c, M = self.chair_cfg, self.m
        yaw = R(float(c.get("facing", 0)))
        back = float(c.get("thigh", 0.45))
        ch = self.chair = empty("chair", None, (c["at"][0] - math.sin(yaw) * back, c["at"][1] + math.cos(yaw) * back, 0))
        ch.rotation_euler = (0, 0, yaw)
        seat_z = 0.5 + float(c.get("fit", 0.0))
        self.seat_top = seat_z
        tone = self.p.get("leather", "#5A2E1C")
        hide, dark = mat("leather", tone, 0.42), mat("leather_dark", look.mix(tone, "#000000", 0.22), 0.5)
        if self.rich:
            return self._soft_seats(ch, seat_z, hide, dark)
        mid, wide = 0.0, 2.0         # (the sitter has the middle seat)
        box("chair_base", (wide + 0.1, 0.84, seat_z - 0.14), hide, ch, (mid, 0.08, (seat_z - 0.14) / 2 + 0.1), bevel=0.06)
        self.seat = box("seat", (0.6, 0.6, 0.12), dark, ch, (0, 0.04, seat_z - 0.06), bevel=0.05)
        for i in (-1, 1):
            box("sofa_seat", (0.62, 0.6, 0.12), dark, ch, (0.66 * i, 0.04, seat_z - 0.06), bevel=0.05)
        self.chair_back = box("chair_back", (wide + 0.06, 0.22, 0.86), hide, ch, (mid, 0.51, seat_z + 0.33), (R(-9), 0, 0), bevel=0.09)
        for i in (-1, 1):   # (none behind the sitter: the back they were fitted to is the plain one)
            box("sofa_back_pad", (0.6, 0.1, 0.5), dark, ch, (0.66 * i, 0.42, seat_z + 0.36), (R(-9), 0, 0), bevel=0.045)
        for sx in (-1, 1):
            x = mid + sx * (wide / 2 + 0.1)
            box("chair_arm", (0.2, 0.84, seat_z * 0.62), hide, ch, (x, 0.08, seat_z * 0.56 + 0.1), bevel=0.06)
            cyl("chair_arm_roll", 0.1, 0.8, hide, ch, (x, 0.08, seat_z * 0.87 + 0.14), (R(90), 0, 0), seg=20, smooth=True)
            cyl("chair_arm_end", 0.103, 0.012, dark, ch, (x, -0.325, seat_z * 0.87 + 0.14), (R(90), 0, 0), seg=20)
            for fy in (-0.28, 0.44):
                cyl("chair_foot", 0.03, 0.1, M["wood"], ch, (x, fy, 0.05), seg=12)
        box("sofa_cushion", (0.42, 0.13, 0.4), M["cushion"], ch, (-0.78, 0.3, seat_z + 0.22), (R(-16), 0, R(-10)), bevel=0.055)
        box("sofa_cushion", (0.4, 0.13, 0.38), mat("cushion_red", self.p["stocking"], 0.8), ch, (0.8, 0.31, seat_z + 0.21), (R(-14), 0, R(9)), bevel=0.055)
        box("sofa_blanket", (0.5, 0.36, 0.07), mat("blanket", "#C9BFA8", 0.9), ch, (0.68, -0.02, seat_z + 0.03), (0, 0, R(6)), bevel=0.03)

    ARMCHAIRS = (((-4.05, -2.0), 118.0), ((1.54, -1.54), -122.0))   # (where, in the room's metres, and the way each faces)

    def _soft_seats(self, ch, seat_z, hide, dark):
        """The rich finish's sofa: three wide places of cushions with piping, deep arms, scatter cushions and a
        throw over one arm; and an armchair each side of the rug, turned to the fire (left out with "armchairs":
        false, and the left one when a chart of presents stands there)."""
        import surfaces
        import upholstery
        M, k = self.m, self.scale
        made = upholstery.seating(ch, 3, seat_z, hide, dark, M["wood"], u=k, sitter=1)
        self.seat, self.chair_back = made["seat"], made["back"]
        sw = made["sw"]
        red = mat("cushion_red", self.p["stocking"], 0.8)
        soft = dict(power=3.2, crown=(0.05 * k, 0.05 * k), thin="y")
        upholstery.cushion("sofa_cushion", (0.4 * k, 0.13 * k, 0.4 * k), M["cushion"], ch, (-sw - 0.12 * k, 0.24, seat_z + 0.23 * k),
                           (R(-20), R(8), R(-12)), piping=M["cushion"], **soft)
        upholstery.cushion("sofa_cushion", (0.38 * k, 0.12 * k, 0.38 * k), red, ch, (sw + 0.14 * k, 0.25, seat_z + 0.22 * k),
                           (R(-18), R(-6), R(10)), piping=red, **soft)
        throw = surfaces.cloth(mat("blanket", "#C9BFA8", 0.9), weave=1.6)
        ax = made["x1"] - 0.14 * k
        # (a blanket folded on the far arm: two layers, the upper one a little askew)
        upholstery.cushion("sofa_blanket", (0.25 * k, 0.44 * k, 0.03), throw, ch, (ax, 0.0, made["arm"] + 0.008), (0, 0, R(3)), power=5.0, cuts=6)
        upholstery.cushion("sofa_blanket", (0.24 * k, 0.4 * k, 0.03), throw, ch, (ax - 0.005, 0.01, made["arm"] + 0.036), (0, 0, R(-4)), power=5.0, cuts=6)
        # (places a thing can be put: the middle of the sofa's free seat to the sitter's left, in the room's metres)
        yaw = ch.rotation_euler[2]

        def spot(origin, turn, x, y):
            return ((origin[0] + x * math.cos(turn) - y * math.sin(turn)) / k, (origin[1] + x * math.sin(turn) + y * math.cos(turn)) / k, seat_z / k)
        self.seat_spots = {"sofa": (spot(ch.location, yaw, sw, 0.0), math.degrees(yaw))}
        if not getattr(self, "armchairs", True):
            return
        for i, ((x, y), facing) in enumerate(self.ARMCHAIRS):
            if i == 0 and self.chart_cfg:
                continue
            at = empty("armchair", None, (x * k, y * k, 0), (0, 0, R(facing)))
            upholstery.seating(at, 1, seat_z, hide, dark, M["wood"], u=k, name="armchair")
            if i == 1:
                self.seat_spots["armchair"] = (spot((x * k, y * k), R(facing), 0.0, -0.02), facing)
            c = red if i == 0 else M["cushion"]
            upholstery.cushion("armchair_cushion", (0.36 * k, 0.12 * k, 0.36 * k), c, at, (0.06, 0.26, seat_z + 0.21 * k), (R(-18), R(5), R(7)),
                               piping=c, **soft)

    def solids(self) -> list:
        """What a body must not be in, and by how much it may be. The rich finish's seat and back are cushions,
        which give more under a sitter than a chair's seat does (as lounge.py's sofa)."""
        out = super().solids()
        if self.rich and self.seat is not None:
            out = [(ob, 0.06 if ob in (self.seat, self.chair_back) else give) for ob, give in out]
        return out

    def prop(self, name: str):
        """The room's one thing to hold: a remote control (`{"do": "hold", "prop": "remote"}`), which a `point`
        then aims at the tree or the screen. It is in the hand from the beat; there is none on a table."""
        if name != "remote":
            raise ValueError(f'this set has a "remote", not {name!r}')
        if getattr(self, "remote", None) is None:
            body = mat("remote", "#17191D", 0.45)
            ob = self.remote = box("remote_hand", (0.046, 0.018, 0.19), body, loc=(0, 0, 0), bevel=0.006)
            for v in ob.data.vertices:      # (its far end a little past the fingertip, the rest back along the palm)
                v.co.z -= 0.06
            keys = mat("remote_keys", "#8C9199", 0.6)
            for i in range(4):
                box("remote_key", (0.028, 0.004, 0.013), keys, ob, (0, -0.0105, -0.11 + i * 0.026))
            self.remote_power = mat("remote_power", "#C8402F", 0.5, emit=6.0, emit_color=color("#FF5A3C"))
            box("remote_power", (0.016, 0.005, 0.016), self.remote_power, ob, (0, -0.0105, 0.012))
            ob.scale = (0, 0, 0)
            self.remote_table = empty("remote_table", None, (0, 0, -5))
        return self.remote, self.remote_table, (0.0, 0.0, 0.0)

    def clicked(self, f: int):
        """A thumb pressed the remote on frame f (a `click` beat): its red button flashes. Event: "remote_click"."""
        m = getattr(self, "remote_power", None)
        if m is not None:
            sock = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
            for at, v in ((f - 1, 6.0), (f, 40.0), (f + n(4), 40.0), (f + n(7), 6.0)):
                sock.default_value = v
                sock.keyframe_insert("default_value", frame=at)
            sock.default_value = 6.0
        self._event(f, "remote_click")

    # ------------------------------------------------------------ the dressing
    def _fire(self):
        import festive
        v = self.fire_cfg.get("video")
        ow, oh = FIRE["open"]
        f = festive.fire(self.root, self.fire_at, width=ow * 0.66, palette=look.festive(self.p), video=v,
                         video_size=(ow * 0.96, min(oh * 0.98, ow * 0.96)) if v else None,
                         brightness=float(self.fire_cfg.get("brightness", 1.0)))
        self.fire = f
        self._own(f)
        fx, fy, _ = self.fire_at
        self.not_read.append({"name": "the fire and what it lights beside it",
                              **self._box_world((fx - 0.9, fy - 0.9, -0.1), (fx + 0.9, YB + 0.2, FIRE["mantel"] + 0.2))})

    def _snow(self, name, at, w, h, seed):
        import festive
        s = festive.snow(self.root, (0, 0, 0), size=(w + 0.1, h + 0.1), depth=0.7, palette=look.festive(self.p), seed=seed)
        lo, hi = s.region
        x, y, z = at
        s.root.location = (x - (lo[0] + hi[0]) / 2, y - lo[1], z - (lo[2] + hi[2]) / 2)
        self._own(s)
        self._region(f"the snow past the {name}", s, 0.12)
        white = mat("lying_snow_" + name, self.p["snow"], 0.9, emit=0.12 * self.glow, emit_color=color(self.p["snow"]))
        box("lying_snow", (w, 0.1, 0.07), white, self.root, (x, y - 0.01, z - h / 2 + 0.03), bevel=0.03)
        return s

    def _plain(self, M):
        self._christmas()   # (the room is a Christmas one; "plain" is the fireside's)

    def _christmas(self):
        """The tree in the bay with fairy lights and a star, presents under it, a garland under the mantel shelf
        and stockings over the jambs, a wreath on the left wall, candles in the alcove window, snow past both
        windows. Then what the talk asked for: cards, faces, a chart, frost."""
        import festive
        r, fp = self.root, look.festive(self.p)
        self._fire()
        t = self.tree = festive.tree(r, (TREE[0], TREE[1], 0), height=2.75, palette=fp, strings=STRINGS)
        self.tree_shape = festive.tree_shape(2.75)
        self._own(t)
        names = sorted((kname for kname in t.emitters if kname.startswith("string")), key=lambda s: int(s[6:]))
        for i, kname in enumerate(names):
            for thing in t.emitters[kname]:
                self.lamps.add(1 + i, thing)
        for thing in t.emitters.get("star", []):
            self.lamps.add(1 + STRINGS, thing)
        self._region("the tree and its fairy lights", t, 0.15)
        festive.presents(r, (TREE[0] - 0.75, TREE[1] - 0.75, 0), count=5, palette=fp, spread=0.4)
        fx, y0 = BREAST["x"], YB - BREAST["deep"]
        ow = FIRE["open"][0]
        for side in (-1, 1):
            festive.stockings(r, (fx + side * (ow / 2 + 0.2), y0 - 0.31, FIRE["mantel"] - 0.05), width=0.3, count=2, palette=fp)
        mw = self.mantel_w
        g = festive.garland(r, (fx - mw / 2, y0 - 0.31, FIRE["mantel"] - 0.02), (fx + mw / 2, y0 - 0.31, FIRE["mantel"] - 0.02),
                            sag=0.16, palette=fp, lights=True, swags=3)
        self._own(g)
        for thing in g.emitters.get("garland", []):
            self.lamps.add(1, thing)
        festive.wreath(r, (XL + 0.06, -1.9, 2.0), radius=0.3, palette=fp).root.rotation_euler = (0, 0, R(-90))
        self._snow("window", self.window_at, WIN["w"], WIN["z1"] - WIN["z0"], 9)
        self._snow("bay window", self.bay_at, BAY["w"], BAY["z1"] - BAY["z0"], 21)
        self._candles()
        if self.cards_cfg:
            self._cards(self.cards_cfg)
        if self.faces_cfg:
            self._faces(self.faces_cfg)
        if self.chart_cfg:
            self._chart(self.chart_cfg)
        if self.frost_cfg:
            self._frost(self.frost_cfg)

    def _candles(self):
        """Three candles on the alcove window's sill and two on the sideboard: a still flame each (a flame that
        moved would be one more thing for the flicker check to leave out)."""
        r, M = self.root, self.m
        flame = mat("candle_flame", (0, 0, 0), 0.5, emit=14 * self.glow, emit_color=(1.0, 0.72, 0.3))
        wax = mat("candle_wax", "#F1E8D2", 0.6)
        spots = [(WIN["x"] + dx, YB - 0.1, WIN["z0"], h) for dx, h in ((-0.4, 0.2), (0.0, 0.27), (0.4, 0.16))]
        spots += [(XR - 0.27, -1.5 + dy, 0.88, h) for dy, h in ((0.2, 0.24), (0.42, 0.17))]
        for x, y, z, h in spots:
            cyl("candle_dish", 0.05, 0.012, M["brass"], r, (x, y, z + 0.006), seg=16)
            cyl("candle", 0.022, h, wax, r, (x, y, z + 0.012 + h / 2), seg=14)
            sphere("candle_flame", 0.014, flame, r, (x, y, z + 0.012 + h + 0.03), scale=(1, 1, 2.1), seg=10)
        self.lamps.add(0, self._lamp("candles", "POINT", (WIN["x"], YB - 0.25, WIN["z0"] + 0.4), 9, (1.0, 0.72, 0.4), 0.2, shadow=False))

    # ------------------------------------------------------------ what the talk puts in the room
    def _event(self, f, kind, **more):
        self.events.append({"frame": int(f), "kind": kind, **more})

    def _cards(self, cfg):
        """Christmas cards standing along the mantel, each a folded card with a cover that swings open on its own
        second, its picture or clip playing on the page inside."""
        items = list(cfg.get("items") or [])[:5]
        if not items:
            return
        r, fp = self.root, self.p
        w, h = CARD
        fx, my, mz = self.mantel_at
        pitch = min(0.42, (self.mantel_w - w - 0.1) / max(1, len(items) - 1)) if len(items) > 1 else 0
        at = cfg.get("at")
        hold = cfg.get("hold")
        papers, cream = fp["paper"], mat("card_paper", "#F3EDE0", 0.75)
        ink = mat("card_ink", "#2A2622", 0.8)
        self.cards = []
        for i, item in enumerate(items):
            x = fx + (i - (len(items) - 1) / 2) * pitch
            base = empty("card", r, (x, my - 0.02, mz), (R(-7), 0, 0))   # (leaning back a little, as a card stands)
            src = item.get("video") or item.get("image")
            start = None if at in (None, False) else _frame_of(at[i] if isinstance(at, (list, tuple)) else at)
            page_m = media(f"card_picture{i}", src, 0.95 * self.glow, frame_start=start or 1) if src else cream
            box("card_back", (w, 0.002, h), cream, base, (0, 0.002, h / 2))
            ph = w * 0.92 * 9 / 16
            quad("card_page", -w * 0.46, w * 0.46, h / 2 - ph / 2, h / 2 + ph / 2, page_m, empty("card_page_at", base, (0, 0.0, 0), (0, 0, R(180))))
            # (the fold is along the top: a cover that swung sideways lay over the card beside it)
            hinge = empty("card_hinge", base, (0, 0.0, h))
            cover = mat(f"card_cover{i}", papers[i % len(papers)], 0.7)
            # (open, it lies 3 mm clear of the back; a hair narrower and lower than the back, so that no face of one
            # is in a face of the other on the frame it swings past upright)
            box("card_cover", (w - 0.004, 0.004, h - 0.003), cover, hinge, (0, -0.008, -h / 2 - 0.0035))
            box("card_cover_band", (w * 0.7, 0.002, h * 0.34), cream, hinge, (0, -0.0112, -h / 2))
            if item.get("title"):
                text("card_title", str(item["title"]), min(0.03, w * 0.62 / max(4, len(str(item["title"]))) * 1.7), ink, hinge,
                     (0, -0.0125, -h / 2), (R(90), 0, 0))
            shut, wide = (R(14), 0, 0), (R(-176), 0, 0)
            if at is False:
                hinge.rotation_euler = shut
            elif start is None:
                hinge.rotation_euler = wide
            else:
                key(hinge, "rotation_euler", max(1, start - n(9)), shut)
                key(hinge, "rotation_euler", start, wide)
                self._event(start - n(9), "card_open", card=i, of=len(items))
                if hold:
                    f1 = start + n(float(hold) * 24)
                    key(hinge, "rotation_euler", f1, wide)
                    key(hinge, "rotation_euler", f1 + n(9), shut)
            self.cards.append(base)
        self.card_points = [tuple(c.location) for c in self.cards]

    def _disc(self, name, radius, m, parent, loc):
        """A round picture facing -y (the room), its image upright and unmirrored."""
        bm = bmesh.new()
        made = bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=True, segments=40, radius=radius)
        bmesh.ops.rotate(bm, verts=made["verts"], cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(R(90), 3, "X"))
        bm.normal_update()
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            if f.normal.y > 0:
                f.normal_flip()
            for loop in f.loops:
                co = loop.vert.co
                loop[uv].uv = (0.5 + co.x / (2 * radius), 0.5 + co.z / (2 * radius))
        return mesh_obj(name, bm, m, parent, loc, smooth=False)

    def _faces(self, cfg):
        """A bauble for each face, in rows on the side of the tree the room sees, a name on a tag under each;
        then one more in gold with a question mark. Each row lights `step` seconds after the one above."""
        people = list(cfg.get("people") or [])
        last = cfg.get("last")
        total = len(people) + (1 if last else 0)
        if not total:
            return
        r, S = self.root, self.tree_shape
        rows = [int(c) for c in cfg.get("rows") or face_rows(total)]
        if min(rows) < 1 or sum(rows) != total:
            raise ValueError(f'"faces" has {total} baubles, and "rows" is {rows}: at least one in each row, and {total} in all')
        at = cfg.get("at")
        step = float(cfg.get("step", 0.5))
        z_top, z_low = S["top"] - 0.62, S["z0"] + 0.42
        gold = mat("face_gold", self.p["star"], 0.3, 0.7)
        # (the tags glow a little: in the bay, away from the lamps, a plain cream tag was too dark to read a name on)
        tag_m, ink = mat("face_tag", "#F3EDE0", 0.8, emit=0.5 * self.glow, emit_color=color("#F3EDE0")), mat("face_ink", "#2A2622", 0.8)
        if self.dark:
            self.lamps.add(1 + STRINGS, tag_m, 0.05)
        self.face_rows, self.face_points, i = [], [], 0
        for ri, count in enumerate(rows):
            z = z_top + (z_low - z_top) * ri / max(1, len(rows) - 1)
            # (as far out as the tree reaches anywhere near this height: a tier's hem below hid the lower rows)
            reach = festive_r = max(__import__("festive").surface_r(S, z + dz) for dz in (-0.3, -0.2, -0.1, 0.0, 0.1))
            span = min(reach * 1.85, (count - 1) * 0.27)   # (a row is as wide as its baubles need, or the tree there)
            row = []
            room = min(0.3, span / max(1, count - 1) - 0.012) if count > 1 else 0.3   # (a tag stops short of the next one)
            for ci in range(count):
                dx = (ci - (count - 1) / 2) * (span / max(1, count - 1)) if count > 1 else 0.0
                dy = -math.sqrt(max(0.0, festive_r ** 2 - dx ** 2)) - 0.08
                at_p = (TREE[0] + dx, TREE[1] + dy, z)
                who = people[i] if i < len(people) else None
                root = empty("face", r, at_p)
                ring = cyl("face_ring", FACE_R + 0.012, 0.016, gold, root, (0, 0.012, 0), (R(90), 0, 0), seg=40, smooth=True)
                cyl("face_cap", 0.018, 0.03, gold, root, (0, 0.012, FACE_R + 0.02), seg=12)
                if who and who.get("image"):
                    m = media(f"face_picture{i}", who["image"], 0.9 * self.glow)
                else:
                    m = mat(f"face_blank{i}", self.p["star"], 0.4, emit=1.2 * self.glow, emit_color=color(self.p["star"]))
                    text("face_q", "?", 0.12, ink, root, (0, -0.004, 0), (R(90), 0, 0))
                self._disc("face_picture", FACE_R, m, root, (0, 0.0, 0))
                label = (who or {}).get("label") or (str(last) if who is None else "")
                if label:
                    size = max(0.005, min(0.03, (room - 0.03) / (len(label) * 0.62)))
                    box("face_tag", (min(room, len(label) * size * 0.62 + 0.04), 0.004, size * 1.7), tag_m, root, (0, -0.002, -FACE_R - 0.05))
                    text("face_label", label, size, ink, root, (0, -0.0045, -FACE_R - 0.05), (R(90), 0, 0))
                row.append((root, m))
                if self.dark and who and who.get("image"):
                    self.lamps.add(1 + STRINGS, m, 0.06)
                self.face_points.append(at_p)
                i += 1
                ring.visible_shadow = False
            self.face_rows.append(row)
        for ri, row in enumerate(self.face_rows):
            if at is None:
                continue
            f = None if at is False else _frame_of(float(at) + ri * step)
            for root, m in row:
                if f is None:
                    root.scale = (0, 0, 0)
                    continue
                key(root, "scale", f - 1, (0, 0, 0))
                key(root, "scale", f + n(3), (1.12, 1.12, 1.12))
                key(root, "scale", f + n(6), (1, 1, 1))
            if f is not None:
                self._event(f, "bauble_row", row=ri, of=len(self.face_rows))

    def _present(self, name, size, at, paper, ribbon, parent):
        w, d, h = size
        root = empty(name, parent, at)
        box(name + "_box", (w, d, h), paper, root, (0, 0, h / 2), bevel=0.01)
        box(name + "_ribbon", (w * 0.16, d + 0.004, h + 0.004), ribbon, root, (0, 0, h / 2))
        box(name + "_ribbon", (w + 0.004, d * 0.16, h + 0.004), ribbon, root, (0, 0, h / 2))
        return root

    def _chart(self, cfg):
        """A row of stacks of presents on the rug, one for each value, as tall as the value's share of the
        tallest. Each stack is built from the floor up, a box at a time, the stacks `step` seconds apart; an
        accent's boxes are gold and its number stands on a tag on top; each has its name on a card at its foot."""
        data = [(str(a), float(b)) for a, b in (cfg.get("data") or [])]
        if not data:
            return
        r, p = self.root, self.p
        accent = set(cfg.get("accent") or [])
        at, step = cfg.get("at"), float(cfg.get("step", 0.12))
        papers = [mat(f"chart_paper{i}", c, 0.55) for i, c in enumerate(c for c in p["paper"] if c != p["ribbon"])]
        gold, ribbon = mat("chart_gold", p["star"], 0.35, 0.6), mat("chart_ribbon", p["ribbon"], 0.5)
        red = mat("chart_ribbon_accent", p["stocking"], 0.5)
        tag_m, ink = mat("chart_tag", "#F3EDE0", 0.8), mat("chart_ink", "#2A2622", 0.8)
        rng = random.Random(8)
        b = CHART["box"]
        self.chart_points = []
        f = None if at in (None, False) else _frame_of(at)
        for i, ((name, value), parts) in enumerate(zip(data, stack_heights(data))):
            x, y, z = CHART["x0"] + i * CHART["pitch"], CHART["y"], 0.02
            hot = name in accent
            roots = []
            for j, h in enumerate(parts):
                w = b * (1 - 0.07 * j) * rng.uniform(0.94, 1.0)
                root = self._present(f"chart{i}_{j}", (w, w, h), (x + rng.uniform(-0.012, 0.012), y + rng.uniform(-0.012, 0.012), z),
                                     gold if hot else papers[(i + j) % len(papers)], red if hot else ribbon, r)
                root.rotation_euler = (0, 0, R(rng.uniform(-9, 9)))
                roots.append(root)
                z += h
            if hot:
                tag = empty(f"chart{i}_tag", r, (x, y - 0.02, z + 0.02), (R(-12), 0, 0))
                box("chart_number_tag", (0.26, 0.006, 0.12), tag_m, tag, (0, 0, 0.06))
                text("chart_number", f"{value:g}", 0.085, ink, tag, (0, -0.004, 0.06), (R(90), 0, 0))
                roots.append(tag)
            foot = empty(f"chart{i}_name", r, (x, y - b / 2 - 0.09, 0.02), (R(-52), 0, 0))
            box("chart_name_tag", (0.2, 0.004, 0.09), tag_m, foot, (0, 0, 0.045))
            text("chart_name", name, 0.06, mat("chart_ink_hot", p["stocking"], 0.8) if hot else ink, foot, (0, -0.003, 0.045), (R(90), 0, 0))
            self.chart_points.append((x, y, z))
            if at is False:
                for root in roots + [foot]:
                    root.scale = (0, 0, 0)
            elif f is not None:
                f0 = f + n(i * step * 24)
                for root in [foot] + roots:
                    key(root, "scale", f0 - 1, (0, 0, 0))
                    key(root, "scale", f0 + n(3), (1.1, 1.1, 1.1))
                    key(root, "scale", f0 + n(5), (1, 1, 1))
                    f0 += n(2)
                self._event(f + n(i * step * 24), "present_drop", stack=i, of=len(data), accent=hot)

    def _frost(self, cfg):
        """Frost on the alcove window's panes with words drawn in it: a pale haze over the glass, and each line
        of words the clear dark of the night where a finger went. A line appears `step` seconds after the last."""
        lines = [str(s) for s in (cfg.get("lines") or [])]
        r = self.root
        x, y, z = WIN["x"], YB + 0.05, (WIN["z0"] + WIN["z1"]) / 2
        w, h = WIN["w"], WIN["z1"] - WIN["z0"]
        haze = _blend(mat("frost", (0.86, 0.92, 1.0), 0.9, emit=0.5 * self.glow, emit_color=(0.8, 0.88, 1.0)))
        nt = haze.node_tree
        noise, ramp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeMapRange")
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 3.2, 6.0
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.35, 0.75
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 0.45, 0.88
        nt.links.new(noise.outputs[0], ramp.inputs["Value"])
        # ("forms": seconds the frost takes to form, ending as the first line is drawn; unsaid, it is there from the
        #  start. "melts": the second it starts to go, over "melt" seconds (2): the words go half way through)
        timed = cfg.get("at") not in (None, False)
        forms = cfg.get("forms") if timed else None
        melts = cfg.get("melts")
        if forms or melts is not None:
            grow = nt.nodes.new("ShaderNodeMath")
            grow.operation = "MULTIPLY"
            nt.links.new(ramp.outputs[0], grow.inputs[0])
            nt.links.new(grow.outputs[0], nt.nodes["Principled BSDF"].inputs["Alpha"])
            keys = []
            if forms:
                f1 = _frame_of(float(cfg["at"]))
                keys += [(max(1, f1 - n(float(forms) * 24)), 0.0), (f1, 1.0)]
            if melts is not None:
                m0 = _frame_of(float(melts))
                keys += [(m0, 1.0), (m0 + n(float(cfg.get("melt", 2.0)) * 24), 0.0)]
            for f, v in keys:
                grow.inputs[1].default_value = v
                grow.inputs[1].keyframe_insert("default_value", frame=f)
        else:
            nt.links.new(ramp.outputs[0], nt.nodes["Principled BSDF"].inputs["Alpha"])
        at_e = empty("frost_at", r, (x, y, 0), (0, 0, R(180)))
        pane = quad("frost_pane", -w / 2, w / 2, WIN["z0"], WIN["z1"], haze, at_e)
        pane.visible_shadow = False
        if not lines:
            return
        clear = mat("frost_words", (0, 0, 0), 0.9, emit=1.6 * self.glow, emit_color=color(look.mix(self.p["night"], "#000000", 0.25)))
        font = None
        if cfg.get("font"):
            font = D.fonts.load(str(cfg["font"]), check_existing=True)
        size = float(cfg.get("size", 0.11))
        at, step = cfg.get("at"), float(cfg.get("step", 0.8))
        top = z + (len(lines) - 1) * size * 0.8
        self.frost_point = (x, y, z)
        for i, body in enumerate(lines):
            sz = min(size, (w - 0.16) / max(1, len(body)) * 1.95)
            ob = text("frost_line", body, sz, clear, r, (x, y - 0.012, top - i * size * 1.6), (R(90), 0, 0), extrude=0.0)
            if font is not None:
                ob.data.font = font
            ob.data.offset = sz * 0.035      # (a finger's width, not a pen's)
            if at is False:
                ob.scale = (0, 0, 0)
            elif at is not None:
                f = _frame_of(float(at) + i * step)
                key(ob, "scale", f - 1, (0, 0, 0))
                key(ob, "scale", f, (1, 1, 1))
                self._event(f, "frost_line", line=i, of=len(lines))
            if melts is not None:
                gone = _frame_of(float(melts)) + n(float(cfg.get("melt", 2.0)) * 12)
                key(ob, "scale", gone - 1, (1, 1, 1))
                key(ob, "scale", gone, (0, 0, 0))

    # ------------------------------------------------------------ light
    def _lights(self):
        """The fireside's lights at this room's places: the presenter's own three (the lamps' bank), the fire's
        steady glow and the night from the window, and a ceiling fill kept low, so the lamps, the fire and the
        tree are what light the room."""
        k, p = self.scale, self.p
        c = self.chair_cfg
        if c:
            yaw = R(float(c.get("facing", 0)))
            aim = (c["at"][0] / k, c["at"][1] / k, 1.3)
        else:
            yaw, stand = 0.0, self.stage.board.floor(350, 1.0)
            aim = (stand[0] / k, stand[1] / k, 1.3)

        def by(dx, dy, z):   # (a place given for a sitter who faces -y, turned to the way this one faces)
            return (aim[0] + dx * math.cos(yaw) - dy * math.sin(yaw), aim[1] + dx * math.sin(yaw) + dy * math.cos(yaw), z)
        key_l = self._lamp("key", "AREA", by(-1.9, -2.3, 2.3), 150, (1, 0.84, 0.7), 2.4, aim)
        fill = self._lamp("fill", "AREA", by(2.1, -2.0, 1.7), 35, (1, 0.9, 0.82), 3.0, aim)
        top = self._lamp("top", "AREA", by(0.9, 0.9, 2.8), 80, (1, 0.93, 0.85), 1.6, aim)
        self.own_lights = [key_l, fill, top]
        ceiling = D.objects.get("ceiling")
        if ceiling is not None:
            skip = D.collections.new("own_lights_skip")
            skip.objects.link(ceiling)
            for o in self.own_lights:
                o.light_linking.receiver_collection = skip
            self.sky_skip = skip
            for c in skip.collection_objects:
                c.light_linking.link_state = "EXCLUDE"
        fx, fy, _ = getattr(self, "fire_at", (BREAST["x"], YB - 0.2, 0.05))
        self.glow_l = self._lamp("fire_glow", "POINT", (fx, fy - 0.6, 0.42), 70, p["fire"], 0.16)
        self.night_l = self._lamp("night_glow", "AREA", (WIN["x"], YB - 0.25, (WIN["z0"] + WIN["z1"]) / 2), 110, p["moon"], 1.1,
                                  (WIN["x"] + 2.2, -3.0, 0.0))
        # (the fire on whoever sits facing it: without it a sitter 3 m off was a shape in the dark)
        self.hearth_l = self._lamp("hearth_fill", "AREA", (fx, fy - 0.5, 0.6), 160, p["fire"], 1.0, (aim[0], aim[1], 1.1), shadow=False)
        if getattr(self, "sky_skip", None) is not None:
            self.night_l.light_linking.receiver_collection = self.sky_skip
        if self.walls:
            self.ceiling_l = self._lamp("room_fill", "AREA", ((XL + XR) / 2, (YB + YF) / 2, HIGH - 0.25), 80, p["lamp"], 4.0, ((XL + XR) / 2, (YB + YF) / 2, 0))
            self.room_lights = list(self.room_lights) + [self.ceiling_l]
            self.lamps.add(0, self.ceiling_l)
        if self.dark:
            for o in self.own_lights:
                self.lamps.add(0, o)
            while len(self.lamps.banks) < STRINGS + 2:
                self.lamps.banks.append([])
            self.lamps.off(1)
            ee = bpy.context.scene.eevee
            if self.walls and hasattr(ee, "shadow_pool_size") and int(ee.shadow_pool_size) < 1024:
                ee.shadow_pool_size = "1024"
            if self.kindle:
                self._kindle(self.kindle)
