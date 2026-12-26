"""Opt-in hair replacement for a fitted, painted ClayPerson. Run inside Blender after keying the action."""

from __future__ import annotations

import bpy
import numpy as np

from hair_beard import _prepare, _finish
from hair_drape import hem
from hair_guides import Scalp, crop, edges, curls, side_part
from hair_lengths import down, tied
from hair_motion import cloud, sway
from hair_wrap import wrapped

CUTS = (
    "short",
    "long",
    "curly",
    "coils",
    "buzz",
    "bob",
    "fringe",
    "ponytail",
    "bun",
    "braid",
    "covered",
    "none",
)
FACIAL = ("beard", "stubble", "moustache")
STYLES = (*CUTS, *FACIAL, "brows")


def fit(
    person,
    style,
    *,
    first=None,
    last=None,
    fine=False,
    facial=None,
    bold=False,
    seed=27,
    colour=None,
    soften=False,
    loop=False,
):
    """Replace fused hair on a fresh fitted person in the current scene.

    Work on a copy. This changes mesh data, materials, weights and keys in memory.
    Supply a finished action and inclusive frame range for a turn. Omitting both
    frames gives a still at the current frame. The input garment must belong to
    the fitted body mesh with the original vertex order. Discard the copy on
    failure. Rebuild after changing the timing or clothing. Set soften=True
    to smooth the neck weights around the collar before measuring the turn.

    Use loop=True for a repeating action. Supply at least two frames and
    omit the repeated first pose. The hair gets a key on each side of the
    range. The body and camera must already loop.

    The colour override is an sRGB triple in [0,1]. Facial styles alone use a
    bare head. Add facial hair to a cut with facial= or request heavier brows
    with bold=True. Fine mode adds more strands and uses curved brow cards.

    The result lists objects with secondary motion in loose and the estimated
    tip displacement per frame in swing (metres). Inspect the whole motion.
    Collisions with cloth, props and other hair still need a separate check.
    """
    if style not in STYLES:
        raise ValueError(f"Unknown hairstyle {style!r}")
    if facial is not None and (facial not in FACIAL or style in FACIAL):
        raise ValueError("Choose one facial hair option")
    if style in FACIAL:
        style, facial = "none", style
    if style == "brows":
        style, bold = "none", True
    scene = bpy.context.scene
    current, sub = scene.frame_current, scene.frame_subframe
    if first is None and last is None:
        frames = [None]
    else:
        bound = scene.bl_rna.functions["frame_set"].parameters["frame"]
        if (
            type(first) is not int
            or type(last) is not int
            or not bound.hard_min <= first <= last <= bound.hard_max
        ):
            raise ValueError("Use ordered integer frame numbers in Blender's range")
        frames = range(first, last + 1)
    if type(loop) is not bool:
        raise ValueError("Set loop to a boolean")
    if loop and (len(frames) < 2 or first <= bound.hard_min or last >= bound.hard_max):
        raise ValueError("A loop needs two or more frames and room for one key on either side")
    if soften:
        from collar_turn import adjust
    try:
        if first is not None:
            scene.frame_set(first)
        g = _prepare(person, facial, colour, seed)
        s = Scalp(g, seed=seed, fine=fine)
        g.reshape()
        g.softened = 0
        g.draped = []
        g.loose = []
        if soften:
            # Protect the face in eye spacings about the bridge. Only the
            # later clearance sweep uses skull half widths about the crown.
            x, y, z = g.v.T
            protected = g.mask | ((z > -0.95) & (y < 0.85) & (np.abs(x) < 1.02) & (g.w > 0.99))
            g.softened = adjust(person, protected=protected)
            bpy.context.view_layer.update()
        if style == "buzz":
            s.stain(shade=0.89, amount=0.94, inset_pale=True)
            crop(s)
        elif style in ("curly", "coils"):
            s.stain()
            collar = hem(np.vstack(cloud(g, frames)))
            curls(s, style == "coils", collar)
            edges(s)
        elif style == "short":
            s.stain(inset_pale=True)
            side_part(s)
            edges(s)
        elif style in ("ponytail", "bun", "braid"):
            tied(s, style)
        elif style in ("long", "bob", "fringe"):
            down(s, style, cloud(g, frames))
        elif style == "covered":
            wrapped(s)
        _finish(s, facial, bold, fine)
        g.swing = sway(g, first, last, loop=loop) if len(frames) > 1 else []
        return g
    finally:
        scene.frame_set(current, subframe=sub)
