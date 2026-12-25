"""The colours of the fireside room: a warm default, and a brand's (plain Python: no Blender).

    look.palette(None)                                   # the warm room
    look.palette({"brand": {"field": "#3c486d", "field2": "#444f74", "accent": "#3771e0", "accent2": "#F06859"}})
    look.palette({"brand": {...}, "sofa": "#223"})       # a brand's room with one colour of your own

A set's "palette" is a dict of any of PALETTE's keys. Its "brand" key is four colours (a field, a second field a
step from it, an accent, a second accent) that are spread over the room: the fields on the walls and the board,
the accents on what a room dresses in (the chair, the stockings, the ribbons, the baubles, the fairy lights), the
neutrals (floor, wood, white paint) kept, darker or lighter to sit with the field. A fire stays the colour of
fire and a tree stays green unless the palette says: they are things, not branding. `festive()` gives the part of
the palette the props in festive.py take, under their own keys.
"""
from __future__ import annotations

# The warm room. "board" and "trim" are the board's own two colours (a set's declaration in boards.py has the
# same pair as its "look"); the rest is the room.
PALETTE = {
    "wall": "#7C3F36", "wall2": "#6E372F", "ceiling": "#E9DEC9", "floor": "#6A4A33", "paint": "#EDE6D8",
    "wood": "#5B3F2A", "rug": "#5A2424", "rug2": "#B9A27C", "chair": "#2F5548", "cushion": "#D9B45A",
    "curtain": "#3E5A4C", "brick": "#3A2A26", "stone": "#B9AD9A", "brass": "#B08A45", "lamp": "#FFC486",
    "book": ["#8C3B3B", "#2F4A6B", "#3E6B66", "#D9B45A", "#E3D7C2"],
    "board": "#2F4A3C", "trim": "#5B3F2A",
    # (the dressing: festive.py's keys)
    "tree": "#1F4D36", "trunk": "#5B3F2A", "pot": "#8C3B3B",
    "lights": ["#FFD27A", "#FF6B5A", "#6FB7FF", "#7BE08A"], "star": "#FFD86B",
    "bauble": ["#B5332E", "#D9B45A", "#E8E1D2"], "paper": ["#B5332E", "#2F6B4A", "#E8E1D2", "#D9B45A"],
    "ribbon": "#D9B45A", "stocking": "#B5332E", "cuff": "#F2EEE6", "garland": "#2A5A3E",
    "fire": "#FF8A2A", "ember": "#FF4A12", "log": "#3A2618", "snow": "#F4F7FB", "night": "#16233F",
    "moon": "#9FBBFF",
}
FESTIVE = ("tree", "trunk", "pot", "lights", "star", "bauble", "paper", "ribbon", "stocking", "cuff", "garland",
           "fire", "ember", "log", "snow", "night")
BRAND = ("field", "field2", "accent", "accent2")


def _rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(c) -> str:
    return "#" + "".join(f"{max(0, min(255, round(v))):02X}" for v in c)


def mix(a: str, b: str, t: float) -> str:
    """A colour `t` of the way from a to b (sRGB hex)."""
    return _hex(tuple(x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b))))


def brand(colours: dict) -> dict:
    """A brand's four colours spread over the room."""
    missing = [k for k in BRAND[:3] if k not in colours]
    if missing:
        raise ValueError(f'a "brand" palette gives {", ".join(BRAND)} as hex colours ("accent2" may be left out): '
                         f'{", ".join(missing)} missing')
    f, f2, a = colours["field"], colours["field2"], colours["accent"]
    a2 = colours.get("accent2", a)
    white, black = "#F2F4F8", "#0C0F18"
    return {
        "wall": f, "wall2": mix(f, black, 0.12), "ceiling": mix(f, white, 0.86), "paint": mix(f, white, 0.9),
        "floor": mix(f, "#5A4636", 0.72), "wood": mix(f, "#3A2C24", 0.7), "rug": f2, "rug2": mix(f2, white, 0.55),
        "chair": a, "cushion": a2, "curtain": mix(f, black, 0.35), "brick": mix(f, black, 0.6),
        "stone": mix(f, white, 0.62), "brass": mix(f2, white, 0.5), "book": [a, a2, f2, mix(f, white, 0.7), mix(a, black, 0.4)],
        "board": f, "trim": mix(f, "#3A2C24", 0.7),
        "pot": f2, "lights": [white, a, a2, mix(a, white, 0.5)], "star": white, "bauble": [a, a2, white],
        "paper": [a, a2, white, f2], "ribbon": white, "stocking": a2, "cuff": white,
        "night": mix(f, black, 0.55), "moon": mix(a, white, 0.55),
    }


# Another room built on the fireside starts from the warm room with these over it. The drawing room: ink blue
# panelling, an oxblood chair, oak, brass, and a screen where the fireside has a blackboard ("board" is the
# screen with no picture on it, "trim" the border round it).
ROOMS = {
    "drawing_room": {
        "wall": "#27384C", "wall2": "#223244", "ceiling": "#E6DCC8", "floor": "#5E4230", "paint": "#EFE8DA",
        "wood": "#4E3524", "rug": "#6B2A26", "rug2": "#C4A56E", "chair": "#7A2B2A", "cushion": "#D9B45A",
        "curtain": "#7A2B2A", "brick": "#33241F", "stone": "#CFC6B6", "brass": "#B8924A", "pot": "#B08A45",
        "book": ["#7A2B2A", "#2F4A3C", "#B08A45", "#3B4F6B", "#E3D7C2"], "board": "#E9E6DE", "trim": "#121316",
    },
}


def palette(given: dict | None = None, room: str | None = None) -> dict:
    """The room's colours for a set's "palette": the warm room (and, for `room`, that room's own over it), a
    brand's colours over that, the caller's own keys last."""
    given = dict(given or {})
    if room:
        given = {**ROOMS[room], **given} if "brand" not in given else {**given}
    b = given.pop("brand", None)
    unknown = sorted(set(given) - set(PALETTE))
    if unknown:
        raise ValueError(f'a fireside palette takes "brand" and {", ".join(PALETTE)} (not {", ".join(unknown)})')
    return {**PALETTE, **(brand(b) if b else {}), **given}


def festive(p: dict) -> dict:
    """The part of a room palette the festive props take."""
    return {k: p[k] for k in FESTIVE}
