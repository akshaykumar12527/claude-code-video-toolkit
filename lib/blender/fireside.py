"""A sitting room with a fire, for a presenter at a blackboard (runs inside Blender).

Fireside: a second room for the lecture format, small, warm and close where the hall is big and bright. A
blackboard on a stand of its own beside a fireplace, a window on a winter night, an armchair, a rug, a door in the
side wall with a light switch by it. What the room says of its board, door and switch is the "fireside" entry of
boards.py, and it answers by the methods any set with a board has (see hall.py), so the chalk, the board camera,
the opening and the closer shots work as they do in the hall.

`"dress": "christmas"` dresses it: a tree in the corner with fairy lights and a star, presents, stockings and a
garland on the mantel, a wreath, snow past the window (the props are festive.py's). Without it the room is the
same room on a plain winter evening.

`"lights": "off"` starts it lit by the fire and the night in the window. A `lights` beat then brings the fairy
lights on string by string up the tree, the star after them, then the room's lamps and the presenter's own
lights. Events: "switch", "light_ripple" for each string, "star_on", "lamp_on".

The palette is fireside_look.py's: a warm default, or a brand's four colours spread over the room
(`"palette": {"brand": {"field", "field2", "accent", "accent2"}}`), and any key of its own after that.

The room is laid out from the board (its plane is y = 0, the room in front of it at -y) in metres for a presenter
of 1.75 m, under one empty that is scaled by the presenter's height, so any body stands in the same room.

What changes on every frame on purpose (the flames and the light they throw near the hearth, the fairy lights and
what they shine on, the snow) is listed in `not_read`: boxes of the room the render's flicker check leaves out,
so that everything else is still read.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

import boards
import fireside_look as look
from hall import LectureHall, boxes, hang_board
from kit import R, Lamps, area_light, box, color, cyl, empty, key, link, mat, media, n, quad, sphere

D = bpy.data
DECLARED = boards.DECLARED["fireside"]
STATURE = DECLARED["stature"]
DRESSES = (None, "plain", "christmas")

# The room, in its own measure (metres for a presenter of 1.75 m), from the board's plane at y = 0.
XL, XR = -5.2, DECLARED["door"]["wall"]["at"][0]  # the side walls (the door is in the right one)
YB, YF = 0.85, -6.3                               # the back wall behind the board, and the front one
HIGH = 3.0
WIN = {"x": -4.05, "w": 1.3, "z0": 0.95, "z1": 2.45}        # the window, in the back wall
FIRE = {"x": -1.9, "breast": 1.9, "deep": 0.37, "open": (0.9, 0.8), "mantel": 1.27}
TREE = (3.2, -0.1)
STRINGS = 4      # strings of fairy lights on the tree: one bank each, then the star, then the lamps
FIRE_REACH = 0.8  # how far from the flames their light is strong enough to read as a jump (m, room measure)


class Fireside(LectureHall):
    SET_KEYS = ("dress", "kindle", "fire")                          # what else of a spec's "set" the room takes
    SWITCH_ALONG = DECLARED["switch"]["along"]

    def __init__(self, palette: dict | None = None, walls: bool = True, door: dict | None = None,
                 board: dict | None = None, image=None, strength: float = 1.0, table: dict | None = None,
                 scale: float = 1.0, hall: dict | None = None, lights: str = "on", chair: dict | None = None,
                 stage: boards.Stage | None = None, dress: str | None = None,
                 kindle: float | None = None, fire: dict | None = None):
        if dress not in DRESSES:
            raise ValueError(f'a fireside "dress" is "christmas" or "plain" (not {dress!r})')
        self.stage = stage = stage or boards.stage("fireside", {"board": board}, scale, door)
        door = stage.door
        self.door_cfg, self.door, self.handle = door, None, None
        self.chair_cfg, self.seat, self.chair_back = chair, None, None
        self.dark = lights == "off"
        self.dress = dress if dress != "plain" else None
        self.kindle = float(kindle or 0)
        self.fire_cfg = fire or {}
        self.lamps = Lamps()
        self.switch, self.hall = None, None
        self.chair, self.desk_y, self.desk_z, self.chair_z = None, 0.0, 0.0, 0.0
        self.p = p = look.palette(palette)
        self.events: list[dict] = []
        self.walls = walls
        self.glow = strength
        self.scale = k = scale
        self.board = stage.board.rect
        self.not_read: list[dict] = []
        self.room_lights: list = []
        self.root = empty("fireside", None, (0, 0, 0))
        self.root.scale = (k, k, k)
        t = {"at": {"board": [1850, 1.25]}, "size": (0.4, 0.4), "height": 0.8, **(table or {})} if table is not False else None
        if t is not None:
            given = table or {}
            if isinstance(t["at"], dict):  # (in front of a board column, in the room's measure, as a presenter is)
                spot = lambda r: tuple(stage.board.floor(*r["board"]))  # noqa: E731
                t["at"] = spot(t["at"])
                t["size"] = tuple(x * k for x in t["size"])
                t["height"] = t["height"] * k
                for prop in ("cup", "chalk"):
                    if isinstance(t.get(prop), dict):
                        t[prop] = spot(t[prop])
            elif "size" not in given:
                t["size"], t["height"] = tuple(x * k for x in t["size"]), t["height"] * k
        self.table = t or {"at": tuple(stage.board.floor(1850, 1.25)), "size": (0.4 * k, 0.4 * k), "height": 0.8 * k}
        self.m = M = {
            "wood": mat("wood", p["wood"], 0.5), "metal": mat("metal", (0.2, 0.2, 0.22), 0.35, 0.8),
            "floor": mat("floor", p["floor"], 0.55), "wall": mat("wall", p["wall"], 0.92),
            "wall2": mat("wall2", p["wall2"], 0.92), "trim": mat("board_trim", p["trim"], 0.5),
            "board": mat("board", p["board"], 0.85), "cup": mat("cup", (0.92, 0.9, 0.84), 0.45),
            "lid": mat("cup_lid", (0.07, 0.06, 0.06), 0.45), "sleeve": mat("cup_sleeve", (0.42, 0.24, 0.12), 0.8),
            "chalk": mat("chalk", (0.95, 0.95, 0.92), 0.9), "paint": mat("paint", p["paint"], 0.55),
            "ceiling": mat("ceiling", p["ceiling"], 0.95), "rug": mat("rug", p["rug"], 1.0),
            "rug2": mat("rug_border", p["rug2"], 1.0), "chair": mat("armchair", p["chair"], 0.95),
            "cushion": mat("cushion", p["cushion"], 0.95), "curtain": mat("curtain", p["curtain"], 0.97),
            "brick": mat("brick", p["brick"], 0.95), "stone": mat("stone", p["stone"], 0.8),
            "brass": mat("brass", p["brass"], 0.35, 0.9),
        }
        self.frame = None
        if door:  # (the door's own frame of reference: along its wall, out behind it, up)
            w = stage.door_wall
            self.frame = empty("door_at", None, (*w.at, 0), (0, 0, R(w.facing)))
        if walls:
            self._shell(M)
            self._hearth(M)
            self._window(M)
            self._furniture(M)
            self._board(image, strength)
            self._stand(M)
            if self.dress == "christmas":
                self._christmas()
            else:
                self._plain(M)
        if door:
            self._door(M)
            if not walls:  # (there to be taken hold of in a stretch that is built and not rendered)
                for ob in D.objects:
                    if ob.name.split(".")[0].startswith(("wall_", "hall_", "door_", "handle_")):
                        ob.hide_render = True
        self.table_top = None
        if table is not False:
            self._table()
        if chair:
            self._chair()
        self._props()
        if table is False:
            for ob in (self.cup_table, self.chalk_table, *self.cup_table.children):
                ob.scale, ob.hide_render = (0, 0, 0), True
        self._lights()
        if walls:
            self._link()

    # ------------------------------------------------------------ helpers
    def _w(self, p) -> tuple:
        """A point of the room's own measure, in the scene."""
        return tuple(x * self.scale for x in p)

    def _lamp(self, name, kind, at, watts, c, size=0.1, aim=None, shadow=True):
        """A light at a point of the room's measure, as bright against the room for any presenter."""
        k = self.scale
        light = D.lights.new(name, kind)
        light.energy, light.color = watts * k * k, color(c)
        if kind == "AREA":
            light.size = size * k
        else:
            light.shadow_soft_size = size * k
        light.use_shadow = shadow
        o = link(D.objects.new(name, light))
        o.location = self._w(at)
        if aim is not None:
            o.constraints.new("TRACK_TO").target = empty(name + "_aim", None, self._w(aim))
        return o

    def _box_world(self, lo, hi, grow=0.0) -> dict:
        k = self.scale
        return {"lo": [round((a - grow) * k, 3) for a in lo], "hi": [round((b + grow) * k, 3) for b in hi]}

    # ------------------------------------------------------------ the room
    def _shell(self, M):
        r = self.root
        cx, cy = (XL + XR) / 2, (YB + YF) / 2
        box("floor", (XR - XL + 0.4, YB - YF + 0.4, 0.02), M["floor"], r, (cx, cy, -0.01))
        box("ceiling", (XR - XL + 0.4, YB - YF + 0.4, 0.06), M["ceiling"], r, (cx, cy, HIGH + 0.03))
        # the back wall, round the window
        w0, w1 = WIN["x"] - WIN["w"] / 2, WIN["x"] + WIN["w"] / 2
        yb = YB + 0.05
        boxes("wall_back", [((w0 - XL + 0.1, 0.1, HIGH), ((XL - 0.1 + w0) / 2, yb, HIGH / 2)),
                            ((XR + 0.1 - w1, 0.1, HIGH), ((w1 + XR + 0.1) / 2, yb, HIGH / 2)),
                            ((WIN["w"], 0.1, WIN["z0"]), (WIN["x"], yb, WIN["z0"] / 2)),
                            ((WIN["w"], 0.1, HIGH - WIN["z1"]), (WIN["x"], yb, (HIGH + WIN["z1"]) / 2))], M["wall"]).parent = r
        box("wall_left", (0.1, YB - YF, HIGH), M["wall2"], r, (XL - 0.05, cy, HIGH / 2))
        box("wall_front", (XR - XL + 0.2, 0.1, HIGH), M["wall2"], r, (cx, YF - 0.05, HIGH / 2))
        if not self.door_cfg:
            box("wall_right", (0.1, YB - YF, HIGH), M["wall2"], r, (XR + 0.05, cy, HIGH / 2))
        # skirting and a picture rail on the walls that are whole (the door's wall keeps its own pieces)
        fl, fr = FIRE["x"] - FIRE["breast"] / 2, FIRE["x"] + FIRE["breast"] / 2
        for name, z, h, d in (("skirting", 0.07, 0.14, 0.018), ("picture_rail", 2.6, 0.045, 0.022)):
            parts = [((d, YB - YF - 0.02, h), (XL + d / 2, cy, z)), ((XR - XL - 0.02, d, h), (cx, YF + d / 2, z)),
                     ((XR - fr, d, h), ((XR + fr) / 2, YB - d / 2, z))]
            if z < 1:   # (under the window; the rail stops at the curtains)
                parts.append(((fl - XL, d, h), ((XL + fl) / 2, YB - d / 2, z)))
            boxes(name, parts, M["paint"]).parent = r
        # a rug with a border, in front of the fire and the board
        box("rug", (4.4, 2.9, 0.012), M["rug2"], r, (-0.9, -2.3, 0.006), bevel=0.004)
        box("rug_field", (4.0, 2.5, 0.006), M["rug"], r, (-0.9, -2.3, 0.0145))

    def _hearth(self, M):
        """A chimney breast on the back wall with a fireplace in it: a stone surround and a mantel shelf, a
        firebox of dark brick, a hearth slab on the floor in front."""
        r, fx, bw, deep = self.root, FIRE["x"], FIRE["breast"], FIRE["deep"]
        ow, oh = FIRE["open"]
        y0, y1 = YB - deep, YB + 0.02  # (the breast ends inside the wall: no face of one lies in a face of the other)
        ym = (y0 + y1) / 2
        pier = (bw - ow) / 2
        boxes("chimney_breast", [((pier, y1 - y0, HIGH), (fx - ow / 2 - pier / 2, ym, HIGH / 2)),
                                 ((pier, y1 - y0, HIGH), (fx + ow / 2 + pier / 2, ym, HIGH / 2)),
                                 ((ow, y1 - y0, HIGH - oh), (fx, ym, (HIGH + oh) / 2))], M["wall"]).parent = r
        # the firebox: a back and two cheeks of dark brick, inside the breast
        boxes("firebox", [((ow + 0.04, 0.03, oh + 0.04), (fx, YB - 0.03, oh / 2)),
                          ((0.03, deep - 0.05, oh + 0.02), (fx - ow / 2 + 0.014, ym - 0.02, oh / 2)),
                          ((0.03, deep - 0.05, oh + 0.02), (fx + ow / 2 - 0.014, ym - 0.02, oh / 2)),
                          ((ow - 0.03, deep - 0.05, 0.03), (fx, ym - 0.02, oh + 0.004))], M["brick"]).parent = r
        box("hearth", (ow + 0.9, deep + 0.5, 0.05), M["stone"], r, (fx, YB - (deep + 0.5) / 2 - 0.02, 0.025), bevel=0.008)
        # the surround: two stone jambs and a lintel, proud of the breast, and the shelf on corbels
        sw, sd = 0.2, 0.05
        for s in (-1, 1):
            box("surround", (sw, sd, oh + 0.02), M["stone"], r, (fx + s * (ow / 2 + sw / 2 - 0.012), y0 - sd / 2 + 0.01, (oh + 0.02) / 2 + 0.05),
                bevel=0.008)
            box("corbel", (0.12, 0.16, 0.14), M["stone"], r, (fx + s * (ow / 2 + sw / 2), y0 - 0.07, FIRE["mantel"] - 0.105), bevel=0.02)
        box("lintel", (ow + 2 * sw, sd, 0.3), M["stone"], r, (fx, y0 - sd / 2 + 0.01, oh + 0.05 + 0.02 + 0.15), bevel=0.008)
        self.mantel = box("mantel", (ow + 2 * sw + 0.3, 0.3, 0.07), M["paint"], r, (fx, y0 - 0.13, FIRE["mantel"]), bevel=0.012)
        self.fire_at = (fx, ym - 0.03, 0.05)
        # two wall lamps on the breast, either side over the mantel: part of the lamps bank
        shade = mat("sconce_shade", (0.93, 0.85, 0.7), 0.7, emit=2.2 * self.glow, emit_color=color(self.p["lamp"]))
        for s in (-1, 1):
            x = fx + s * (bw / 2 - 0.26)
            cyl("sconce_arm", 0.012, 0.12, M["brass"], r, (x, y0 - 0.06, 1.9), (R(90), 0, 0))
            cyl("sconce_cup", 0.05, 0.02, M["brass"], r, (x, y0 - 0.12, 1.9), seg=20)
            cyl("sconce_shade", 0.085, 0.17, shade, r, (x, y0 - 0.12, 2.0), seg=28, smooth=True)
            self.lamps.add(0, self._lamp("sconce", "POINT", (x, y0 - 0.3, 2.05), 26, self.p["lamp"], 0.1, shadow=False))
        self.lamps.add(0, shade)

    def _window(self, M):
        """A sash window in the back wall on a winter night: a white frame with glazing bars, a sill, heavy
        curtains drawn back. What is past the glass is the dressing's (snow) or a plain night."""
        r = self.root
        x, w, z0, z1 = WIN["x"], WIN["w"], WIN["z0"], WIN["z1"]
        t, d, y = 0.07, 0.07, YB + 0.02  # (proud of the wall: no face of the frame lies in the wall's)
        parts = [((w + 2 * t, d, t), (x, y, z1 + t / 2 - 0.01)), ((w + 2 * t, d, t), (x, y, z0 - t / 2 + 0.01)),
                 ((t, d, z1 - z0), (x - w / 2 - t / 2 + 0.01, y, (z0 + z1) / 2)),
                 ((t, d, z1 - z0), (x + w / 2 + t / 2 - 0.01, y, (z0 + z1) / 2)),
                 ((w, 0.04, 0.045), (x, y + 0.01, (z0 + z1) / 2)),                 # the meeting rail
                 ((0.03, 0.03, z1 - z0), (x, y + 0.01, (z0 + z1) / 2))]            # a glazing bar
        boxes("window_frame", parts, M["paint"], 0.004).parent = r
        box("window_sill", (w + 0.3, 0.2, 0.04), M["paint"], r, (x, YB - 0.07, z0 - 0.02), bevel=0.01)
        for s in (-1, 1):  # curtains drawn back, in folds, on a pole
            folds = [((0.085, 0.07 + 0.02 * (i % 2), z1 - 0.12), (x + s * (w / 2 + 0.1 + 0.075 * i), YB - 0.1 - 0.012 * (i % 2), (z1 + 0.25) / 2))
                     for i in range(5)]
            boxes("curtain", folds, M["curtain"], 0.03).parent = r
        cyl("curtain_pole", 0.018, w + 1.25, M["brass"], r, (x, YB - 0.1, z1 + 0.18), (0, R(90), 0))
        for s in (-1, 1):
            sphere("curtain_finial", 0.035, M["brass"], r, (x + s * (w + 1.25) / 2, YB - 0.1, z1 + 0.18), seg=16)
        self.window_at = (x, YB + 0.1 + 0.03, (z0 + z1) / 2)  # (the middle of the opening, just past the wall)

    def _furniture(self, M):
        """An armchair by the fire with a table and a mug, a standard lamp behind it, a low bookcase on the left
        wall, pictures."""
        r, p = self.root, self.p
        # the armchair: turned toward the fire and the board
        ch = empty("armchair", r, (-3.5, -2.0, 0), (0, 0, R(-128)))
        seat_z = 0.44
        box("armchair_base", (0.82, 0.8, 0.3), M["chair"], ch, (0, 0, 0.27), bevel=0.05)
        box("armchair_seat", (0.6, 0.62, 0.14), M["chair"], ch, (0, -0.06, seat_z), bevel=0.05)
        box("armchair_back", (0.74, 0.2, 0.82), M["chair"], ch, (0, 0.33, 0.83), (R(-9), 0, 0), bevel=0.07)
        for s in (-1, 1):
            box("armchair_arm", (0.17, 0.74, 0.34), M["chair"], ch, (s * 0.41, -0.02, 0.56), bevel=0.07)
            box("armchair_wing", (0.1, 0.24, 0.44), M["chair"], ch, (s * 0.38, 0.24, 1.0), (R(-9), 0, R(-12 * s)), bevel=0.045)
            for y in (-0.3, 0.32):
                cyl("armchair_foot", 0.028, 0.12, M["wood"], ch, (s * 0.33, y, 0.06), seg=12)
        box("armchair_cushion", (0.4, 0.13, 0.38), M["cushion"], ch, (0.04, 0.16, 0.72), (R(-16), R(6), R(8)), bevel=0.055)
        # a round table beside it, with a mug and two books
        tx, ty = -4.25, -2.75
        cyl("side_top", 0.26, 0.03, M["wood"], r, (tx, ty, 0.57), seg=40)
        cyl("side_leg", 0.022, 0.55, M["wood"], r, (tx, ty, 0.28))
        cyl("side_foot", 0.16, 0.02, M["wood"], r, (tx, ty, 0.01), seg=32)
        cyl("side_mug", 0.042, 0.095, M["cup"], r, (tx - 0.06, ty - 0.05, 0.6325), seg=28, smooth=True)
        books = p["book"]
        box("side_book", (0.2, 0.14, 0.025), mat("book0", books[0], 0.7), r, (tx + 0.07, ty + 0.06, 0.5975), (0, 0, R(14)))
        box("side_book", (0.18, 0.13, 0.02), mat("book1", books[1 % len(books)], 0.7), r, (tx + 0.075, ty + 0.055, 0.62), (0, 0, R(-6)))
        # a standard lamp behind the chair: part of the lamps bank
        lx, ly = -4.6, -1.15
        cyl("lamp_foot", 0.15, 0.025, M["brass"], r, (lx, ly, 0.0125), seg=32)
        cyl("lamp_pole", 0.013, 1.5, M["brass"], r, (lx, ly, 0.775))
        shade = mat("lamp_shade", (0.93, 0.85, 0.7), 0.7, emit=1.8 * self.glow, emit_color=color(p["lamp"]))
        cyl("lamp_shade", 0.21, 0.28, shade, r, (lx, ly, 1.64), seg=40, smooth=True)
        self.lamps.add(0, shade)
        self.lamps.add(0, self._lamp("lamp", "POINT", (lx, ly, 1.55), 80, p["lamp"], 0.18, shadow=False))
        # a low bookcase on the left wall, with rows of books and a plant on it
        bx, by, bw_, bh, bd = XL + 0.17, -4.0, 1.7, 0.95, 0.32
        boxes("bookcase", [((bd, bw_, 0.03), (bx, by, bh)), ((bd, bw_, 0.03), (bx, by, 0.05)), ((bd, bw_, 0.025), (bx, by, 0.5)),
                           ((bd, 0.03, bh), (bx, by - bw_ / 2, bh / 2)), ((bd, 0.03, bh), (bx, by + bw_ / 2, bh / 2)),
                           ((0.012, bw_, bh), (XL + 0.012, by, bh / 2))], M["wood"], 0.004).parent = r
        import random
        rng = random.Random(4)
        rows = {i: [] for i in range(len(books))}
        for shelf_z in (0.065, 0.5125):
            y = by - bw_ / 2 + 0.05
            while y < by + bw_ / 2 - 0.09:
                wd, ht = rng.uniform(0.03, 0.06), rng.uniform(0.26, 0.36)
                if rng.random() < 0.12:  # (a gap on the shelf)
                    y += 0.08
                    continue
                rows[rng.randrange(len(books))].append(((0.2, wd, ht), (bx + 0.03, y + wd / 2, shelf_z + ht / 2)))
                y += wd + 0.004
        for i, parts in rows.items():
            if parts:
                boxes("books", parts, mat(f"books{i}", books[i], 0.75), 0.003).parent = r
        cyl("plant_pot", 0.1, 0.16, mat("plant_pot", p["pot"], 0.6), r, (bx, by + 0.5, bh + 0.095), seg=24)
        leaf = mat("plant_leaf", p["garland"], 0.6)
        for i, (dx, dy, dz, rad) in enumerate(((0, 0, 0.3, 0.13), (0.05, 0.06, 0.42, 0.1), (-0.04, -0.06, 0.4, 0.1), (0, 0.02, 0.54, 0.07))):
            sphere("plant_leaf", rad, leaf, r, (bx + dx, by + 0.5 + dy, bh + dz), scale=(1, 1, 1.2), seg=14)
        # pictures on the left wall over the bookcase, and one on the right of the board
        frame, paper = mat("picture_frame", (0.1, 0.08, 0.06), 0.5), mat("picture_mount", (0.9, 0.87, 0.8), 0.8)
        for i, (y, w, h, art) in enumerate(((by - 0.5, 0.5, 0.65, books[0]), (by + 0.15, 0.42, 0.42, books[2 % len(books)]),
                                            (by + 0.75, 0.5, 0.65, books[3 % len(books)]))):
            z = 1.72 + (0.08 if i == 1 else 0)
            box("picture", (0.03, w, h), frame, r, (XL + 0.015, y, z), bevel=0.006)
            box("picture_mount", (0.006, w - 0.06, h - 0.06), paper, r, (XL + 0.032, y, z))
            box("picture_art", (0.004, w - 0.2, h - 0.24), mat(f"picture_art{i}", art, 0.8), r, (XL + 0.037, y, z))

    def _board(self, image, strength):
        """The blackboard: the picture on a panel in the board's plane, a wooden frame round it and a chalk tray
        under it (hall.hang_board, which builds from the stage at any size)."""
        hang_board(self, self.stage.board, media("board_picture", image, strength) if image else self.m["board"],
                   self.m["trim"])

    def _stand(self, M):
        """What the board stands on: two uprights outside its frame from the floor to over its top, each on a
        foot that runs front to back, a rail under the board and a stretcher near the floor, a back leg to each.
        All of it outside the board's rectangle, so the board camera sees the board alone."""
        b, k = self.stage.board, self.scale
        y0 = b.wall.at[1]  # (the board's plane)
        up = 0.07 * k
        top = b.z1 + 0.16 * k
        parts = []
        for x in (b.s0 - 0.06 - up / 2 - 0.012, b.s1 + 0.06 + up / 2 + 0.012):
            parts += [((up, up, top), (x, y0 + 0.045 * k, top / 2)),                       # the upright
                      ((up * 1.15, 0.95 * k, 0.06 * k), (x, y0 + 0.12 * k, 0.03 * k)),      # its foot
                      ((up * 0.8, 0.05 * k, 0.9 * k), (x, y0 + 0.36 * k, 0.42 * k))]        # the back leg, upright too
        mid = (b.s0 + b.s1) / 2
        parts += [((b.width + 0.3 * k, 0.05 * k, 0.06 * k), (mid, y0 + 0.05 * k, b.z0 - 0.13 * k)),
                  ((b.width + 0.3 * k, 0.04 * k, 0.07 * k), (mid, y0 + 0.36 * k, 0.5 * k)),
                  ((b.width + 0.3 * k, 0.05 * k, 0.05 * k), (mid, y0 + 0.05 * k, top - 0.03 * k))]
        self.stand = boxes("board_stand", parts, M["trim"], 0.006 * k)
        # (something solid behind the board, for the check: a walk that passes behind it goes through this)
        self.behind = box("board_behind", (b.width, 0.3 * k, b.z1), M["trim"], loc=(mid, y0 + 0.2 * k, b.z1 / 2))
        self.behind.hide_render = True

    # ------------------------------------------------------------ the dressing
    def _plain(self, M):
        """No dressing: the fire, a plain night in the window, a clock and candlesticks on the mantel, a picture
        over it."""
        r, p = self.root, self.p
        self._fire()
        x, y, z = self.window_at
        quad("night", -WIN["w"] / 2 - 0.1, WIN["w"] / 2 + 0.1, WIN["z0"] - 0.1, WIN["z1"] + 0.1,
             mat("night", (0, 0, 0), 0.9, emit=0.35 * self.glow, emit_color=color(p["night"])),
             empty("night_at", r, (x, y + 0.3, 0), (0, 0, R(180))))
        fx, my, mz = FIRE["x"], YB - FIRE["deep"] - 0.13, FIRE["mantel"] + 0.035
        for s in (-1, 1):
            cyl("candlestick", 0.035, 0.02, M["brass"], r, (fx + s * 0.55, my, mz + 0.01), seg=20)
            cyl("candlestick", 0.012, 0.16, M["brass"], r, (fx + s * 0.55, my, mz + 0.1), seg=12)
            cyl("candle", 0.014, 0.16, M["paint"], r, (fx + s * 0.55, my, mz + 0.26), seg=12)
        box("mantel_clock", (0.24, 0.1, 0.2), M["wood"], r, (fx, my, mz + 0.1), bevel=0.03)
        cyl("mantel_clock_face", 0.07, 0.012, M["paint"], r, (fx, my - 0.05, mz + 0.11), (R(90), 0, 0), seg=28)
        box("over_mantel", (0.9, 0.03, 0.62), mat("picture_frame2", (0.1, 0.08, 0.06), 0.5), r,
            (fx, YB - FIRE["deep"] - 0.015, 2.0), bevel=0.006)
        box("over_mantel_art", (0.76, 0.006, 0.48), mat("over_mantel_art", p["chair"], 0.8), r, (fx, YB - FIRE["deep"] - 0.034, 2.0))

    def _fire(self):
        """The fire in the hearth (festive.py's: logs, flames, the light that wanders), and the box round it
        that the flicker check does not read."""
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
                              **self._box_world((fx - FIRE_REACH, fy - FIRE_REACH, -0.1), (fx + FIRE_REACH, YB + 0.2, FIRE["mantel"] + 0.6))})

    def _own(self, prop):
        """A prop's lights are the room's: as bright against the room for any presenter, and on the room alone."""
        import festive
        for light in prop.lights:
            festive.scale_light(light, self.scale ** 2)
            self.room_lights.append(light)

    def _place(self, prop, at):
        """Move a prop so the middle of its own box of changing things is at a point of the room (festive.py's
        props say where they change, not where their origin is)."""
        lo, hi = prop.region
        mid = [(a + b) / 2 for a, b in zip(lo, hi)]
        prop.root.location = tuple(a - m for a, m in zip(at, mid))

    def _region(self, name, prop, grow=0.0):
        lo, hi = prop.region
        at = prop.root.location
        self.not_read.append({"name": name, **self._box_world([a + c for a, c in zip(lo, at)], [b + c for b, c in zip(hi, at)], grow)})

    def _christmas(self):
        """Christmas: a tree in the corner by the board with fairy lights in strings and a star, presents under
        it, stockings and a garland on the mantel, a wreath over it, snow past the window."""
        import festive
        r, fp = self.root, look.festive(self.p)
        self._fire()
        t = self.tree = festive.tree(r, (TREE[0], TREE[1], 0), height=2.65, palette=fp, strings=STRINGS)
        self._own(t)
        names = sorted((kname for kname in t.emitters if kname.startswith("string")), key=lambda s: int(s[6:]))
        for i, kname in enumerate(names):
            for thing in t.emitters[kname]:
                self.lamps.add(1 + i, thing)
        for thing in t.emitters.get("star", []):
            self.lamps.add(1 + STRINGS, thing)
        self._region("the tree and its fairy lights", t, 0.15)
        festive.presents(r, (TREE[0] - 0.5, TREE[1] - 0.5, 0), count=4, palette=fp, spread=0.35)
        fx, y0 = FIRE["x"], YB - FIRE["deep"]
        mw = FIRE["open"][0] + 0.7
        for side in (-1, 1):  # (a pair over each jamb, so the fire shows between them)
            festive.stockings(r, (fx + side * (FIRE["open"][0] / 2 + 0.14), y0 - 0.285, FIRE["mantel"] - 0.04), width=0.3,
                              count=2, palette=fp)
        g = festive.garland(r, (fx - mw / 2, y0 - 0.26, FIRE["mantel"] + 0.06), (fx + mw / 2, y0 - 0.26, FIRE["mantel"] + 0.06),
                            sag=0.1, palette=fp, lights=True)
        self._own(g)
        for thing in g.emitters.get("garland", []):
            self.lamps.add(1, thing)  # (with the first string)
        festive.wreath(r, (fx, y0 - 0.03, 2.0), radius=0.3, palette=fp)
        s = self.snow = festive.snow(r, (0, 0, 0), size=(WIN["w"] + 0.1, WIN["z1"] - WIN["z0"] + 0.1), depth=0.7, palette=fp)
        lo, hi = s.region
        x, y, z = self.window_at
        s.root.location = (x - (lo[0] + hi[0]) / 2, y - lo[1], z - (lo[2] + hi[2]) / 2)
        self._own(s)
        self._region("the snow past the window", s, 0.12)
        # snow lying on the sill outside and in the corners of the panes
        white = mat("lying_snow", self.p["snow"], 0.9, emit=0.12 * self.glow, emit_color=color(self.p["snow"]))
        box("lying_snow", (WIN["w"], 0.1, 0.07), white, r, (x, YB + 0.12, WIN["z0"] + 0.03), bevel=0.03)
        for sx in (-1, 1):
            for zc in (WIN["z0"] + 0.05, (WIN["z0"] + WIN["z1"]) / 2 + 0.06):
                sphere("lying_snow", 0.11, white, r, (x + sx * (WIN["w"] / 2 - 0.03), YB + 0.1, zc), scale=(1, 0.3, 0.7), seg=12)

    # ------------------------------------------------------------ the door, in the side wall
    def _door(self, M):
        """A doorway in the side wall, sized for the presenter (the spec's door, from their body), a leaf that
        swings into the room on the hinge side the stage gives, and a warm corridor behind it. Built in the door
        wall's own frame (x along the wall, y out behind it, z up), which is the frame the desk room's door is
        built in, so the handles, the swing and the latch are the same."""
        d, k, f = self.door_cfg, self.scale, self.frame
        x, w, h, hz, side = d["x"], d["width"], d["height"], d["handle"], d["hinge"]
        left, right = x - w / 2, x + w / 2
        e, top = 0.02, HIGH * k
        s0, s1 = -YB * k - 0.1, -YF * k + 0.1  # (the wall's ends, along it: the back of the room to its front)
        box("wall_right", (left - e - s0, 0.1, top), M["wall2"], f, ((left - e + s0) / 2, 0.05, top / 2))
        box("wall_right_r", (s1 - right - e, 0.1, top), M["wall2"], f, ((right + e + s1) / 2, 0.05, top / 2))
        box("wall_right_top", (w + 2 * e, 0.1, top - h - e), M["wall2"], f, (x, 0.05, (top + h + e) / 2))
        hall = mat("hall", color(self.p["wall"]), 0.9)
        box("hall_floor", (3, 2.3, 0.02), M["floor"], f, (x, 1.25, -0.011))
        for size, at in (((3, 0.1, 4), (x, 2.3, 2)), ((0.1, 2.2, 4), (x - 1.5, 1.2, 2)), ((0.1, 2.2, 4), (x + 1.5, 1.2, 2)),
                         ((3, 2.2, 0.1), (x, 1.2, max(4.0, h + 0.4)))):
            box("hall_wall", size, hall, f, at)
        light = D.lights.new("hall_light", "AREA")
        light.energy, light.size, light.color = 60 * (6.0 if self.dark else 1.0), 1.2, (1, 0.8, 0.58)
        lo = link(D.objects.new("hall_light", light))
        lo.parent, lo.location = f, (x, 1.3, min(3.6, max(4.0, h + 0.4) - 0.3))
        lo.constraints.new("TRACK_TO").target = empty("hall_aim", f, (x, 1.1, 0))
        trim = mat("door_trim", self.p["paint"], 0.5)
        for size, at in (((0.07, 0.14, h), (left - 0.035, 0.05, h / 2)), ((0.07, 0.14, h), (right + 0.035, 0.05, h / 2)),
                         ((w + 0.14, 0.14, 0.07), (x, 0.05, h + 0.035))):
            box("door_frame", size, trim, f, at)
        self.door = empty("door", f, (x + side * (w / 2 - 0.01), -0.025, 0))
        leaf = mat("door_leaf", d.get("color", self.p["paint"]), 0.55)
        self.leaf = box("door_leaf", (w - 0.02, 0.05, h - 0.02), leaf, self.door, (-side * (w / 2 - 0.01), 0.025, h / 2),
                        bevel=0.008)
        for zz, hh in ((h * 0.72, h * 0.36), (h * 0.27, h * 0.36)):  # two sunk panels, each side
            for yy in (-0.001, 0.051):
                box("door_panel", (w * 0.62, 0.006, hh), trim, self.door, (-side * (w / 2 - 0.01), yy, zz), bevel=0.002)
        off = d.get("handle_off", 0.07)
        self.handle = empty("handle", self.door, (-side * (w - 0.13), -off, hz))
        cyl("handle_stem", 0.012, off, M["metal"], self.handle, (0, off / 2, 0), (R(90), 0, 0))
        box("handle_bar", (0.13, 0.022, 0.022), M["metal"], self.handle, (side * 0.05, 0, 0), bevel=0.006)
        self.handle_out = empty("handle_out", self.door, (-side * (w - 0.13), 0.05 + off, hz))
        cyl("handle_stem", 0.012, off, M["metal"], self.handle_out, (0, -off / 2, 0), (R(90), 0, 0))
        box("handle_bar", (0.13, 0.022, 0.022), M["metal"], self.handle_out, (side * 0.05, 0, 0), bevel=0.006)
        self.door_side = side
        # skirting on the door's wall, either side of the door
        for a, b in ((s0 + 0.1, left - 0.07), (right + 0.07, s1 - 0.1)):
            box("wall_right_skirting", (b - a, 0.018, 0.14 * k), M["paint"], f, ((a + b) / 2, -0.009, 0.07 * k))
        # two pictures on the door's wall, toward the front of the room
        frame, paper = mat("door_wall_frame", (0.1, 0.08, 0.06), 0.5), mat("door_wall_mount", (0.9, 0.87, 0.8), 0.8)
        books = self.p["book"]
        for i, (at, pw, ph) in enumerate(((right + 1.0 * k, 0.6, 0.8), (right + 1.85 * k, 0.5, 0.5))):
            z = 1.7 * k
            box("wall_right_picture", (pw * k, 0.03, ph * k), frame, f, (at, -0.015, z), bevel=0.006)
            box("wall_right_mount", ((pw - 0.07) * k, 0.006, (ph - 0.07) * k), paper, f, (at, -0.032, z))
            box("wall_right_art", ((pw - 0.24) * k, 0.004, (ph - 0.28) * k), mat(f"door_wall_art{i}", books[(i + 1) % len(books)], 0.8),
                f, (at, -0.037, z))
        if self.dark:
            self._switch()
            self._spill()

    def _switch(self):
        """A switch plate on the door's wall, beside the door on the side away from its hinges, a little over
        the handle's height. Named door_* so a room that is not drawn keeps it to be reached and does not draw it."""
        k, sw = self.scale, self.stage.switch
        plate = mat("switch_plate", "#ECE8DE", 0.4)
        self.switch = empty("door_switch", self.frame, (sw["x"], 0, sw["z"]))
        box("door_switch_plate", (0.085 * k, 0.012, 0.12 * k), plate, self.switch, (0, -0.006, 0), bevel=0.003)
        self.rocker = empty("door_switch_pivot", self.switch, (0, -0.013, 0))
        box("door_switch_rocker", (0.03 * k, 0.012, 0.05 * k), plate, self.rocker, (0, -0.004, 0), bevel=0.002)
        self.rocker.rotation_euler = (R(-9), 0, 0)

    def _chair(self):
        """The lecture's chair, as an armchair: for someone who sits by the fire and talks (a lecture's "chair",
        with a `sit_down` beat). Placed as the hall's wooden chair is (its seat a thigh's length behind the spot,
        at the sitter's own knee height), with arms wide of the hips and a back that clears the spine. With no
        door, a dark room gets its switch here instead: a fairy-light switch on a small table at the sitter's
        right hand, which a "lights" beat with "by" presses from the chair."""
        c, M = self.chair_cfg, self.m
        yaw = R(float(c.get("facing", 0)))
        back = float(c.get("thigh", 0.45))
        x = c["at"][0] - math.sin(yaw) * back
        y = c["at"][1] + math.cos(yaw) * back
        ch = self.chair = empty("chair", None, (x, y, 0))
        ch.rotation_euler = (0, 0, yaw)
        seat_z = 0.5 + float(c.get("fit", 0.0))
        box("chair_base", (0.86, 0.78, seat_z - 0.14), M["chair"], ch, (0, 0.06, (seat_z - 0.14) / 2 + 0.1), bevel=0.05)
        self.seat = box("seat", (0.6, 0.6, 0.12), M["chair"], ch, (0, 0.04, seat_z - 0.06), bevel=0.05)
        self.chair_back = box("chair_back", (0.8, 0.2, 0.9), M["chair"], ch, (0, 0.5, seat_z + 0.36), (R(-9), 0, 0),
                              bevel=0.07)
        for sx in (-1, 1):
            box("chair_arm", (0.15, 0.72, seat_z * 0.62), M["chair"], ch, (sx * 0.4, 0.08, seat_z * 0.31 + 0.1 + seat_z * 0.25),
                bevel=0.06)
            for fy in (-0.26, 0.4):
                cyl("chair_foot", 0.026, 0.1, M["wood"], ch, (sx * 0.34, fy, 0.05), seg=12)
        box("chair_cushion", (0.42, 0.12, 0.36), M["cushion"], ch, (0.06, 0.36, seat_z + 0.3), (R(-14), R(5), R(6)),
            bevel=0.05)
        if self.switch is None and self.dark:
            # (the sitter faces -y of the chair: their right hand is on its -x side)
            tx, tz = -0.68, seat_z + 0.16
            cyl("chair_table_top", 0.2, 0.03, M["wood"], ch, (tx, -0.02, tz), seg=36)
            cyl("chair_table_leg", 0.02, tz, M["wood"], ch, (tx, -0.02, tz / 2))
            cyl("chair_table_foot", 0.13, 0.02, M["wood"], ch, (tx, -0.02, 0.01), seg=28)
            body = mat("switch_plate", "#ECE8DE", 0.4)
            # (on the table's chair side and toward the knee: 0.62 out was 4 cm past Orla's reach from the chair)
            self.switch = empty("chair_switch", ch, (tx + 0.13, -0.1, tz + 0.015))
            box("chair_switch_box", (0.07, 0.1, 0.035), body, self.switch, (0, 0, 0.0175), bevel=0.008)
            self.rocker = empty("chair_switch_pivot", self.switch, (0, 0, 0.036))
            box("chair_switch_rocker", (0.04, 0.05, 0.012), mat("switch_rocker", "#C8402F", 0.5), self.rocker,
                (0, 0, 0.003), bevel=0.004)
            self.rocker.rotation_euler = (R(-9), 0, 0)
            # (the flex to the tree, along the floor: a dark line, not a thing to read)
            self.side_switch = self.switch

    def switch_floor(self, out: float, along: float = 0.0) -> list:
        return self.stage.switch_floor(out, along)

    def switch_point(self) -> Vector:
        if self.switch is None:
            raise ValueError('this room has no light switch: a fireside with a "door" and "lights": "off" has one, '
                             'and so has one with a "chair" and no door (on a table by it)')
        if getattr(self, "side_switch", None) is not None:
            bpy.context.view_layer.update()
            return self.rocker.matrix_world @ Vector((0, 0, 0.012))
        return Vector(self.stage.switch_point())

    def _spill(self):
        """The corridor's light through the open doorway (see hall.py): off while the door is shut, up as it opens."""
        d, k = self.door_cfg, self.scale
        # A lamp over the doorway that throws the doorway down across the floor, not a glowing sheet standing in
        # it: a sheet lit the whole room up as the door opened and went out in one frame as the presenter stepped
        # in front of it. From above their head, they stand in the pool and shade only their own shadow.
        light = D.lights.new("door_spill", "SPOT")
        light.spot_size, light.spot_blend, light.shadow_soft_size = math.radians(62), 0.5, 0.04 * k  # (a small lamp: a soft one speckles the floor)
        light.energy, light.color = 900.0 * k * k, (1, 0.8, 0.58)
        self.spill = link(D.objects.new("door_spill", light))
        self.spill.parent, self.spill.location = self.frame, (d["x"], 0.3 * k, d["height"] * 0.96)
        self.spill.constraints.new("TRACK_TO").target = empty("door_spill_aim", self.frame, (d["x"], -1.5 * k, 0.0))
        self.spill_full = light.energy
        light.energy = 0.0
        if not self.walls:
            self.spill.hide_render = True

    # ------------------------------------------------------------ light
    def _lights(self):
        """The presenter's own lights (a key, a fill, a light from behind: the lamps' bank, so they come on with
        the room), and two that never go out and are the same in a clip with no room: the fire's steady glow and
        the night from the window, which are all that shows the presenter while the room is dark. The room's own
        light (the lamps' fill off the ceiling) reaches only the room."""
        k, p = self.scale, self.p
        stand = self.stage.board.floor(1600, 0.9)
        aim = (stand[0] / k, stand[1] / k, 1.3)
        key_l = self._lamp("key", "AREA", (aim[0] - 2.3, aim[1] - 2.9, 2.75), 230, (1, 0.9, 0.8), 2.4, aim)
        fill = self._lamp("fill", "AREA", (aim[0] + 2.0, aim[1] - 2.4, 1.9), 60, (1, 0.9, 0.82), 3.0, aim)
        top = self._lamp("top", "AREA", (aim[0] + 0.9, aim[1] + 0.75, 2.85), 80, (1, 0.93, 0.85), 1.6, aim)
        self.own_lights = [key_l, fill, top]
        ceiling = D.objects.get("ceiling")
        if ceiling is not None:  # (close under the ceiling, the presenter's lights would paint a hard bright shape on it)
            skip = D.collections.new("own_lights_skip")
            skip.objects.link(ceiling)
            for o in self.own_lights:
                o.light_linking.receiver_collection = skip
            self.sky_skip = skip
            for c in skip.collection_objects:
                c.light_linking.link_state = "EXCLUDE"
        fx, fy, _ = getattr(self, "fire_at", (FIRE["x"], YB - 0.2, 0.05))
        self.glow_l = self._lamp("fire_glow", "POINT", (fx, fy - 0.55, 0.42), 55, p["fire"], 0.16)
        self.night_l = self._lamp("night_glow", "AREA", (WIN["x"], YB - 0.25, (WIN["z0"] + WIN["z1"]) / 2), 130, p["moon"], 1.1,
                                  (WIN["x"] + 2.2, -3.0, 0.0))
        if getattr(self, "sky_skip", None) is not None:  # (nor does the night: a lilac ceiling was the brightest
            self.night_l.light_linking.receiver_collection = self.sky_skip  # thing in a dark room)
        if self.walls:
            self.ceiling_l = self._lamp("room_fill", "AREA", (-0.6, -2.6, HIGH - 0.25), 300, p["lamp"], 5.0, (-0.6, -2.6, 0))
            self.room_lights = list(self.room_lights) + [self.ceiling_l]
            self.lamps.add(0, self.ceiling_l)
        if self.dark:
            for o in self.own_lights:
                self.lamps.add(0, o)
            face = getattr(self, "board_face", None)
            if face is not None and face.active_material and face.active_material.name.startswith("board_picture"):
                self.lamps.add(0, face.active_material, dark=0.06)
            while len(self.lamps.banks) < STRINGS + 2:  # (the same banks in a clip with no room: the same frames)
                self.lamps.banks.append([])
            self.lamps.off(1)
            ee = bpy.context.scene.eevee
            if self.walls and hasattr(ee, "shadow_pool_size") and int(ee.shadow_pool_size) < 1024:
                ee.shadow_pool_size = "1024"
            if self.kindle:
                self._kindle(self.kindle)

    def _kindle(self, seconds: float):
        """The film opens on black and the fire glows up: the picture's exposure comes up over `seconds` from
        twelve stops under. The flames are far the brightest thing in a dark room, so they are seen first, then
        what they light, then the night in the window, as eyes find a dark room. A smooth change on every still
        surface, so the flicker check reads it as it reads the rest."""
        view = bpy.context.scene.view_settings
        full, f1 = view.exposure, 1 + n(seconds * 24)
        for f, stops in ((1, -12.0), (1 + (f1 - 1) * 0.5, -4.5), (f1, 0.0)):
            view.exposure = full + stops
            view.keyframe_insert("exposure", frame=int(round(f)))
        view.exposure = full

    def _link(self):
        """The room's own lights reach the room and not the presenter, who is lit the same in a clip with no room."""
        recv = D.collections.new("fireside_lit")
        seen = set()
        stack = [self.root] + ([self.frame] if self.frame else [])
        while stack:
            o = stack.pop()
            stack.extend(o.children)
            if o.type == "MESH" and o.name not in seen:
                seen.add(o.name)
                recv.objects.link(o)
        for o in D.objects:
            if o.type == "MESH" and o.name.split(".")[0] in ("board_back", "board_frame", "chalk_tray", "board_stand") \
                    and o.name not in seen:
                recv.objects.link(o)
        for light in self.room_lights:
            light.light_linking.receiver_collection = recv

    def lights(self, f: int, banks: int = 3, stutter: bool = True, gap: float = 11, pressed: bool = True) -> int:
        """The lights come on: the switch clicks on frame f, the fairy lights come on string by string up the
        tree, `gap` frames (at 24 fps) apart, the star after them, then the room's lamps with the presenter's own
        lights. `banks` and `stutter` are the hall's and mean nothing here (no tubes to start). Events: "switch",
        "light_ripple" for each string ("bank" of "of"), "star_on", "lamp_on". Returns the frame the lamps hold from."""
        if not self.dark:
            raise ValueError('the lights are on already: give the set "lights": "off" for a room that starts dark')
        if pressed and self.switch is not None:
            key(self.rocker, "rotation_euler", f - 1, (R(-9), 0, 0))
            key(self.rocker, "rotation_euler", f, (R(9), 0, 0))
            self.events.append({"frame": f, "kind": "switch"})
        dressed = self.dress == "christmas"
        at = f + n(5)
        if dressed:
            for g in range(STRINGS):
                self._bank_on(1 + g, at)
                self.events.append({"frame": at, "kind": "light_ripple", "bank": g, "of": STRINGS})
                at += n(gap)
            at += n(gap * 0.6)
            self._bank_on(1 + STRINGS, at)
            self.events.append({"frame": at, "kind": "star_on"})
            at += n(gap * 2.2)
        held = self._bank_on(0, at, soft=n(5))
        self.events.append({"frame": at, "kind": "lamp_on"})
        return held

    def dim(self, f: int, share: float, over: int = 24) -> int:
        """The lamps go down to `share` of full (0 is off), or back up, from frame f over `over` frames, as a
        dimmer is turned: a few even steps, since a bank's keys hold. The tree, the star and the fire stay as
        they are. Event: "lamp_dim". Returns the frame the lamps hold from."""
        if not self.dark or not self.lamps.banks:
            raise ValueError('lamps that dim are a dark room\'s: give the set "lights": "off" and a "lights" beat first')
        was = getattr(self, "lamp_share", 1.0)
        steps = max(1, min(8, over // 2))
        for i in range(1, steps + 1):
            self.lamps.level(0, f + round(over * i / steps), was + (share - was) * i / steps)
        self.lamps.changes.append([f, f + over])
        self.lamp_share = share
        self.events.append({"frame": f, "kind": "lamp_dim", "to": share})
        return f + over

    def _bank_on(self, bank: int, f: int, soft: int = 0) -> int:
        """A bank comes on at frame f: at once, or with `soft`, through a half step that many frames long (a lamp
        with a warm filament, not a tube)."""
        if bank >= len(self.lamps.banks):
            return f
        last = f
        if soft:
            self.lamps.level(bank, f, 0.45)
            last = f + soft
        self.lamps.level(bank, last, 1.0)
        self.lamps.changes.append([f, last])
        return last

    # ------------------------------------------------------------ what the compiler and the cameras ask of a set
    def out_y(self, d: float) -> float:
        return self.stage.board.wall.at[1] - d * self.scale

    def solids(self) -> list:
        behind = [(self.behind, 0.0)] if getattr(self, "behind", None) is not None else []
        return super().solids() + behind
