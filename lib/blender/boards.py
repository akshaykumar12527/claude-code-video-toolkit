"""A board is something a set declares, not something only the lecture hall has (plain Python: no Blender).

A board is a flat rectangle of a set that shows a picture the size of the video frame (a Remotion still or the
live board: chalk on slate, slides on a screen, a projected film), with a camera that stands square on to it and
frames it edge to edge. A set that has one says so in DECLARED: where the board's middle is, how big it is, which
way it faces, how far out its camera stands, where the door and the light switch are, what there is to carry, and
whether the room can start dark. Everything that works by the board reads it from here: the compiler's checks
(`"cam": "board"`, `{"board": [u, v]}` places, `{"hall": [x, out, z]}` points, door and switch walks, lights
"off"), the set's own builder, the camera solver's landing check, and outside Blender `tools/lecture.py`.

    stage = boards.stage("lecture_hall", spec_set, scale, door_fit)   # raises SpecError for a set with no board
    stage.board.floor(1600, 1.0)      # a spot on the floor in front of board pixel column 1600, 1 m out
    stage.board.camera()              # (cam, aim) of the board camera at the board's own lens
    boards.names()                    # "lecture_hall": for an error that says where a board is

Measures: a declaration is in the set's own measure, metres for a presenter of its "stature". A set sized by its
presenter (a fitted character's height over that stature is `scale`) has a board, a camera distance and places
`scale` times as big, so the same numbers stage any body. Board pixels are the frame's: PX, 1920 by 1080, and a
board's size has that aspect.

Facing is in degrees as a cast member's is: 0 faces -Y, positive turns to the board's own left (anticlockwise
from above). A board at any angle works by the same numbers; the hall's faces -Y on the wall at y = 2.95.
"""
from __future__ import annotations

import math

from timeline import SpecError

PX = (1920, 1080)  # board pixels: the video frame, which the board camera fills with the board
SENSOR = 36.0      # mm, across the frame's width
FACE = 0.03        # a board's face stands this far off the plane behind it (m)
HAND = 0.05        # a point or a look at the board lands this far off that plane: a hand's breadth

# What each set with a board declares. "centre" is the middle of the board on the plane it hangs on or stands in
# (x, y on the floor plan, z up), "size" its width and height, "camera" how far out the board camera stands (the
# lens follows: it frames the board edge to edge). "door" and "switch" are places along the same plane here, in
# the declaration's own words below; a set whose door is in another wall gives that wall. "props" is what there
# is to carry and put down, "dark" whether the set can start with its lights off, "seated" whether its lights
# can be pressed from the chair (a switch on a table beside it, with no door), "sized" whether a fitted
# presenter's height scales it. "look" is the board's own colours when no picture is on it: a set's palette
# ("board", "trim") overrides them, so a brand's colours reach the board the same way in any room.
DECLARED = {
    "lecture_hall": {
        "stature": 1.75,
        "centre": (-0.3, 2.95, 1.675),
        "size": (4.0, 2.25),
        "facing": 0.0,
        "camera": {"distance": 12.0},
        "wall": {"far": (0.0, 3.05)},  # (the wall is 0.1 thick about y = 3: its far face, where a corridor starts)
        # the door: in the board's wall, beside the board and clear of its frame, never nearer the middle than
        # "least"; the switch: on the same wall beside the door, on the side away from its hinge, a little over
        # the handle; whoever presses it stands "along" metres from it toward the door
        "door": {"beside": 0.3, "least": 2.6},
        "switch": {"jamb": 0.07, "half": 0.09, "over_handle": 0.2, "along": 0.25},
        "props": ("cup", "chalk"),
        "dark": True,
        "sized": True,
        "look": {"board": "#2F4A3C", "trim": "#5B3F2A"},
    },
    # A sitting room with a fire: a blackboard on a stand of its own, out from the back wall, so its "wall" is the
    # board's own plane (y = 0, and the room is laid out from it: its floor plan grows from the origin with the
    # presenter). Smaller than the hall's, so the presenter is bigger against it and its camera is nearer. The
    # door is in a side wall, not the board's: "wall" gives that wall (a point of it, the way it faces, how thick
    # it is), "s" where the door's middle is along it, "hinge" which way along it the hinges are (the switch is on
    # the other side of the door).
    "fireside": {
        "stature": 1.75,
        "centre": (0.9, 0.0, 1.5),
        "size": (2.8, 1.575),
        "facing": 0.0,
        "camera": {"distance": 5.5},
        # (how much of the board a presenter may hide: more than the hall's tenth, because a board this size
        # shows them from the hips up and a third of its width across, which is the point of a small room)
        "cover": 0.2,
        "door": {"wall": {"at": (4.0, 0.0), "facing": -90.0, "thick": 0.1}, "s": 2.2, "hinge": 1},
        "switch": {"jamb": 0.07, "half": 0.09, "over_handle": 0.2, "along": 0.25},
        "props": ("cup", "chalk"),
        "dark": True,
        "seated": True,  # (a switch by the chair: lights pressed by someone seated from the start, no door)
        "sized": "all",
        "look": {"board": "#2F4A3C", "trim": "#5B3F2A"},
    },
    # A drawing room with a projector: the board is a screen on a tripod, out from the bookshelves, and nothing
    # is written on it (no chalk to carry, no tray). No door: whoever presents is in the room from the start,
    # and its lights are pressed from the chair. The projector stands on a stool under the board camera's view.
    "drawing_room": {
        "stature": 1.75,
        "centre": (-1.75, 0.68, 2.16),
        "size": (1.6, 0.9),
        "facing": 0.0,
        "camera": {"distance": 2.4},
        "cover": 0.25,
        "switch": {"jamb": 0.07, "half": 0.09, "over_handle": 0.2, "along": 0.25},
        "props": ("remote",),
        "dark": True,
        "seated": True,
        "sized": "all",
        "screen": True,  # (a picture is thrown on it: a lecture draws slides, not chalk)
        "look": {"board": "#E9E6DE", "trim": "#121316"},
    },
}
KINDS = tuple(DECLARED)


def names(having: str | None = None, joiner: str = "or") -> str:
    """The set kinds that have a board (or, with `having`, a board and that too: "door", "switch", "dark",
    "props"), as an error names them: "lecture_hall", "lecture_hall or fireside"."""
    have = [k for k, d in DECLARED.items() if having is None or d.get(having)]
    return have[0] if len(have) == 1 else f" {joiner} ".join([", ".join(have[:-1]), have[-1]]) if have else "no set yet"


def has(kind: str, what: str | None = None) -> bool:
    """Whether a set kind has a board (and, with `what`, a "door", a "switch", "props", or can start "dark")."""
    return kind in DECLARED and (what is None or bool(DECLARED[kind].get(what)))


def props(kind: str) -> tuple:
    return tuple(DECLARED.get(kind, {}).get("props", ()))


def need(kind: str, what: str) -> None:
    """Raise a SpecError that says a set kind has no board, what was asked of it, and where a board is."""
    if kind not in DECLARED:
        raise SpecError(f'{what} needs a set with a board, and a {kind} has none (a board is in {names()})')


def _unit(deg: float) -> tuple:
    """(right, normal) of a plane facing `deg`: exact for the quarter turns, so a board on a wall along an axis
    is placed without rounding."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    c, s = (0.0 if abs(c) < 1e-12 else c), (0.0 if abs(s) < 1e-12 else s)
    return (c, s), (s, -c)


class Wall:
    """An upright plane of a set, by a point of it on the floor plan and the way it faces: a place on it is `s`
    metres along (to the right, seen from the room) and `d` out into the room."""

    def __init__(self, at=(0.0, 0.0), facing: float = 0.0, far=None):
        self.at, self.facing = (float(at[0]), float(at[1])), float(facing)
        self.right, self.normal = _unit(self.facing)
        self.far = (float(far[0]), float(far[1])) if far is not None else None  # (a point of its far face)

    def _from(self, o, s, d) -> list:
        (rx, ry), (nx, ny) = self.right, self.normal
        return [o[0] + rx * s + nx * d, o[1] + ry * s + ny * d]

    def spot(self, s: float, d: float = 0.0) -> list:
        """The floor point `s` along the wall and `d` out from it."""
        return self._from(self.at, s, d)

    def behind(self, s: float, d: float) -> list:
        """The floor point `s` along and `d` (negative) out, measured from the wall's far face: in the corridor."""
        if self.far is None:
            raise SpecError("this wall has nothing behind it to stand in")
        return self._from(self.far, s, d)

    def along(self, p) -> float:
        return (p[0] - self.at[0]) * self.right[0] + (p[1] - self.at[1]) * self.right[1]

    def out(self, p) -> float:
        """How far in front of the wall a point is (negative: behind it)."""
        return (p[0] - self.at[0]) * self.normal[0] + (p[1] - self.at[1]) * self.normal[1]


class Board:
    """A board, placed: its wall (the plane behind it), the rectangle of that plane it covers (`s0` to `s1`
    along, `z0` to `z1` up), the lens of its camera, and the set's `scale`. Board pixel (u, v) is a pixel of the
    frame when the board fills it, (0, 0) at the top left as the room sees it."""

    def __init__(self, wall: Wall, s0, s1, z0, z1, lens: float = 108.0, scale: float = 1.0):
        self.wall, self.s0, self.s1, self.z0, self.z1 = wall, s0, s1, z0, z1
        self.lens, self.scale = float(lens), scale

    # (the hall has always reported its board as x0, x1, z0, z1: for a board facing -Y, s is x)
    @property
    def rect(self) -> dict:
        return {"x0": self.s0, "x1": self.s1, "z0": self.z0, "z1": self.z1}

    @property
    def width(self) -> float:
        return self.s1 - self.s0

    @property
    def height(self) -> float:
        return self.z1 - self.z0

    @property
    def mid(self) -> tuple:
        """(s, z) of the board's middle."""
        return (self.s0 + self.s1) / 2, (self.z0 + self.z1) / 2

    @property
    def normal(self) -> tuple:
        return (self.wall.normal[0], self.wall.normal[1], 0.0)

    def at(self, s: float, z: float, d: float = FACE) -> list:
        """The point `s` along the wall, `z` up and `d` out from it (the face itself unless `d` says)."""
        return self.wall.spot(s, d) + [z]

    def centre(self) -> list:
        """The middle of the board's face."""
        return self.at(*self.mid)

    def s_of(self, u: float) -> float:
        return self.s0 + u / PX[0] * (self.s1 - self.s0)

    def z_of(self, v: float) -> float:
        return self.z1 - v / PX[1] * (self.z1 - self.z0)

    def point(self, u: float, v: float, d: float = HAND) -> list:
        """The point of the board at pixel (u, v), a hand's breadth off it (where a point or a look goes)."""
        return self.at(self.s_of(u), self.z_of(v), d)

    def floor(self, u: float, out: float) -> list:
        """A spot on the floor in front of board column u, `out` metres from the wall in the set's measure (so
        the same number puts any presenter as far off the board, against their size)."""
        return self.wall.spot(self.s_of(u), out * self.scale)

    def out_line(self, s: float, out: float) -> list:
        """A spot on the floor `s` metres along the wall and `out` metres (the set's measure) from it."""
        return self.wall.spot(s, out * self.scale)

    def measure(self, x: float, out: float, z: float) -> list:
        """A point named in the set's own measure: x from the board's middle, `out` from its wall, z up."""
        return self.wall.spot(self.mid[0] + x * self.scale, out * self.scale) + [z * self.scale]

    def distance(self, lens: float | None = None) -> float:
        """How far from the face a camera with this lens stands to frame the board edge to edge."""
        return (self.s1 - self.s0) / 2 * (self.lens if lens is None else lens) / (SENSOR / 2)

    def camera(self, lens: float | None = None) -> tuple:
        """A camera square on to the board that frames it edge to edge: (cam, aim)."""
        s, z = self.mid
        d = self.distance(lens)
        (fx, fy), (nx, ny) = self.wall.spot(s, FACE), self.wall.normal
        return [fx + nx * d, fy + ny * d, z], [fx, fy, z]

    def px(self, point) -> tuple:
        """Where a point of the board's face is, in board pixels (the inverse of `point`)."""
        return ((self.wall.along(point) - self.s0) / (self.s1 - self.s0) * PX[0],
                (self.z1 - point[2]) / (self.z1 - self.z0) * PX[1])

    def out(self, point) -> float:
        """How far in front of the board's wall a point is (m)."""
        return self.wall.out(point)

    def marks(self, inset: float = 0.2, d: float = 0.04) -> list:
        """The middle and four points near the corners, just off the face: what a camera has to see of it."""
        return [self.centre()] + [self.at(s, z, d) for s in (self.s0 + inset, self.s1 - inset)
                                  for z in (self.z0 + inset, self.z1 - inset)]


class Stage:
    """What a set with a board is, placed for one film: the board, the set's scale, and where the door and the
    light switch are (None when the set, or this spec, has none)."""

    def __init__(self, kind: str, board: Board, scale: float, door: dict | None = None, door_wall: Wall | None = None,
                 switch: dict | None = None):
        self.kind, self.board, self.scale = kind, board, scale
        self.door, self.door_wall, self.switch = door, door_wall, switch
        self.declared = DECLARED[kind]

    def door_floor(self, out: float) -> list:
        """A spot on the door's line, `out` metres into the room (the set's measure), behind it when negative."""
        if not self.door:
            raise SpecError(f'this {self.kind} has no door: give the set "door": {{}}')
        w, s = self.door_wall, self.door["x"]
        return w.spot(s, out * self.scale) if out >= 0 else w.behind(s, out * self.scale)

    def switch_floor(self, out: float, along: float = 0.0) -> list:
        """A spot on the floor in front of the switch, `out` metres into the room and `along` metres from it
        toward the door (both the set's measure), worked out from the declaration (the hall asks its built plate)."""
        if not self.switch:
            raise SpecError(f'this {self.kind} has no light switch: a set with a "door" and "lights": "off" has one')
        toward = 1 if self.door["x"] > self.switch["x"] else -1
        return self.door_wall.spot(self.switch["x"] + toward * along * self.scale, out * self.scale)

    def switch_point(self, off: float = 0.028) -> list:
        """Where a fingertip presses the switch: on the rocker's face, `off` the wall."""
        return self.door_wall.spot(self.switch["x"], off) + [self.switch["z"]]

    def in_room(self, point) -> bool:
        """Whether someone is in the room yet and not still behind its door: 0.3 m or more in front of the wall
        the door is in (the board's, in a set whose spec has no door)."""
        return (self.door_wall or self.board.wall).out(point) > 0.3


def stage(kind: str, st: dict | None = None, scale: float = 1.0, door: dict | None = None) -> Stage:
    """The stage a set of this kind declares, for a spec's "set" (`st`: its "board" may give the rectangle in
    metres), a presenter `scale` times the declared stature, and the door their body needs (`door`: width,
    height, handle, from the character, with what the spec says) or None for no door."""
    need(kind, f'a {kind}')
    d, k = DECLARED[kind], scale
    (cx, cy, cz), (w, h) = d["centre"], d["size"]
    wall = Wall((0.0, cy), d.get("facing", 0.0), (d.get("wall") or {}).get("far"))
    s_mid = wall.along((cx, cy))
    rect = {"x0": (s_mid - w / 2) * k, "x1": (s_mid + w / 2) * k, "z0": (cz - h / 2) * k, "z1": (cz + h / 2) * k}
    given = (st or {}).get("board") or {}
    rect.update({key: given[key] for key in rect if key in given})  # (as given, in metres, whatever the scale)
    lens = d["camera"]["distance"] * (SENSOR / 2) / (w / 2)
    board = Board(wall, rect["x0"], rect["x1"], rect["z0"], rect["z1"], lens, k)
    sw = None
    dd = d.get("door") or {}
    if door is not None and dd.get("wall"):
        # (a door in a wall of its own: the wall is placed with the room, which grows from the origin with its
        # presenter; the door's "x" is how far along that wall its middle is, and the switch is beside it on the
        # side away from the hinges)
        dw = dd["wall"]
        at, n_ = (dw["at"][0] * k, dw["at"][1] * k), _unit(dw["facing"])[1]
        own = Wall(at, dw["facing"], (at[0] - n_[0] * dw["thick"], at[1] - n_[1] * dw["thick"]))
        if "x" not in door:
            door = {**door, "x": dd["s"] * k}
        door = {**door, "hinge": int(door.get("hinge", dd.get("hinge", 1)))}
        ds = d.get("switch")
        if ds and "handle" in door:
            sw = {"x": door["x"] - door["hinge"] * (door["width"] / 2 + ds["jamb"] + ds["half"] * k),
                  "z": door["handle"] + ds["over_handle"] * k, "along": ds["along"]}
        return Stage(kind, board, k, door, own, sw)
    if door is not None:
        if not dd:
            raise SpecError(f'a {kind} has no door (a board and a door are in {names("door")})')
        if "x" not in door:  # (beside the board, clear of its frame)
            door = {**door, "x": max(dd["least"], rect["x1"] + dd["beside"] + door["width"] / 2)}
        ds = d.get("switch")
        if ds and "handle" in door:
            side = 1 if door["x"] > 0 else -1  # (the hinge is on the side nearer the corner; the switch on the other)
            sw = {"x": door["x"] - side * (door["width"] / 2 + ds["jamb"] + ds["half"] * k),
                  "z": door["handle"] + ds["over_handle"] * k, "along": ds["along"]}
    return Stage(kind, board, k, door, wall if door is not None else None, sw)


def lecture(kind: str = "lecture_hall") -> dict:
    """What a lecture needs of a set's board before anything is built: the frame in board pixels, the board
    camera's lens, the board's size and its camera's distance in the set's measure."""
    need(kind, "a lecture")
    d = DECLARED[kind]
    w, h = d["size"]
    return {"kind": kind, "px": list(PX), "size_m": [w, h], "aspect": round(w / h, 4),
            "lens": d["camera"]["distance"] * (SENSOR / 2) / (w / 2), "distance_m": d["camera"]["distance"],
            "stature_m": d["stature"]}
