"""A sitting animal made to look alive (runs inside Blender).

A generated or scanned model of a pet is one still mesh. This gives it the few movements a resting animal makes,
without a walking rig: it breathes, blinks, turns its head, flicks an ear and moves the end of its tail. The
model is not remade: a handful of bones and two shape keys are fitted to points the spec names on it.

The points ("marks") are in the model's own space as the file gives it once imported, in units of its height,
measured from the middle of its footprint on the floor (so z runs from 0 to 1):

    {"neck": [x, y, z],            where the head turns: the middle of the neck
     "head": [x, y, z],            the middle of the skull
     "eyes": [[x, y, z], [..]],    the middle of each eye, on its surface
     "eye": 0.026,                 an eye's radius
     "ears": [[base, tip], [..]],  each ear: the middle of its root and its tip
     "chest": [x, y, z],           the middle of the ribs
     "tail": [base, tip]}          where the tail leaves the body and where it ends

Every part is optional: a model with no tail in view has none, and nothing is made for it. The idle movement is
keyed as short loops of different lengths (a breath, a blink, an ear, the tail, a glance), each repeated for the
whole film, so no two parts come round together and the animal never visibly restarts. `looks` are the turns of
the head a film asks for, in seconds.
"""
from __future__ import annotations

import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from kit import fcurves, n

D = bpy.data
MARKS = ("neck", "head", "eyes", "eye", "ears", "chest", "tail")
BREATH = 0.012        # how far the ribs move, in heights of the animal
MAX_TURN = 80.0       # degrees a head goes round from where the model holds it
MAX_NOD = 18.0        # and up or down


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _cycle(owner, paths: tuple[str, ...]):
    """Every curve of `owner` whose path holds one of `paths` repeats for ever."""
    for fc in fcurves(owner):
        if any(p in fc.data_path for p in paths) and not any(m.type == "CYCLES" for m in fc.modifiers):
            fc.modifiers.new("CYCLES")


def _frames(seconds: float) -> int:
    return n(seconds * 24)


class Creature:
    def __init__(self, mesh, marks: dict, seed: int = 0, unit: float = 1.0):
        """`mesh` is the imported model's mesh object, `marks` the points above already in the mesh's own space,
        `unit` the animal's height there."""
        self.unit = float(unit)
        unknown = set(marks) - set(MARKS)
        if unknown:
            raise ValueError(f'a living model\'s points are {", ".join(MARKS)} (not {", ".join(sorted(unknown))})')
        self.mesh, self.marks, self.seed = mesh, marks, int(seed)
        me = mesh.data
        self.P = np.array([v.co for v in me.vertices], dtype=float)
        self.N = np.array([v.normal for v in me.vertices], dtype=float)
        self.up = np.array((mesh.matrix_world.inverted().to_3x3() @ Vector((0, 0, 1))).normalized())
        self.weights: dict[str, np.ndarray] = {}
        self.bones: dict[str, tuple] = {}     # name -> (head, tail, parent)
        self._fit()
        self._rig()
        self._keys()

    # ------------------------------------------------------------ fitting
    def _fit(self):
        P, m = self.P, self.marks
        low = P[np.argmin(P @ self.up)]
        self.bones["body"] = (low, low + self.up * 0.2, None)
        if m.get("neck") is not None and m.get("head") is not None:
            neck, head = np.array(m["neck"], float), np.array(m["head"], float)
            axis = head - neck
            length = float(np.linalg.norm(axis))
            axis /= length
            t = (P - neck) @ axis
            w = _smooth(t / (0.5 * length) + 0.5)                        # (the neck bends over half its length)
            w *= 1 - _smooth((np.linalg.norm(P - head, axis=1) - 1.5 * length) / (0.4 * length))
            self.weights["head"] = w
            self.bones["look"] = (neck, neck + axis * length * 0.5, "body")
            self.bones["head"] = (neck, head, "look")
            for i, (base, tip) in enumerate(m.get("ears") or []):
                base, tip = np.array(base, float), np.array(tip, float)
                along = tip - base
                tall = float(np.linalg.norm(along))
                along /= tall
                s = (P - base) @ along
                side = np.linalg.norm((P - base) - np.outer(s, along), axis=1)
                we = _smooth(s / tall) * (1 - _smooth((side - 0.7 * tall) / (0.3 * tall))) * (s < 1.3 * tall)
                self.weights[f"ear{i}"] = we
                self.bones[f"ear{i}"] = (base, tip, "head")
        if m.get("tail"):
            base, tip = (np.array(p, float) for p in m["tail"])
            along = tip - base
            length = float(np.linalg.norm(along))
            along /= length
            s = (P - base) @ along / length
            side = np.linalg.norm((P - base) - np.outer(s * length, along), axis=1)
            near = (1 - _smooth((side - 0.28 * length) / (0.12 * length))) * (s > -0.1)
            for i in range(3):   # (three bones; each takes over from the one before across a third of the tail)
                w = _smooth((s - i / 3) / (1 / 3)) * near
                self.weights[f"tail{i}"] = w
                self.bones[f"tail{i}"] = (base + along * length * i / 3, base + along * length * (i + 1) / 3,
                                          "body" if i == 0 else f"tail{i - 1}")
            for i in range(2):   # (a bone's weight is what the next one along has not taken)
                self.weights[f"tail{i}"] = self.weights[f"tail{i}"] - self.weights[f"tail{i + 1}"]
        ears = sum((self.weights[k] for k in self.weights if k.startswith("ear")), np.zeros(len(P)))
        if "head" in self.weights:
            self.weights["head"] = np.clip(self.weights["head"] - ears, 0, 1)
        self.weights["body"] = np.clip(np.ones(len(P)) - sum(self.weights.values(), np.zeros(len(P))), 0, 1)

    def _rig(self):
        mesh = self.mesh
        arm = D.objects.new(mesh.name + "_rig", D.armatures.new(mesh.name + "_rig"))
        for c in mesh.users_collection:
            c.objects.link(arm)
        arm.parent, arm.matrix_local = mesh.parent, mesh.matrix_local.copy()
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        made = {}
        for name, (head, tail, parent) in self.bones.items():
            b = arm.data.edit_bones.new(name)
            b.head, b.tail = Vector(head), Vector(tail)
            b.parent = made.get(parent)
            b.use_deform = name != "look"
            made[name] = b
        bpy.ops.object.mode_set(mode="OBJECT")
        for name, w in self.weights.items():
            g = mesh.vertex_groups.new(name=name)
            for i in np.nonzero(w > 1e-4)[0]:
                g.add([int(i)], float(w[i]), "REPLACE")
        mesh.modifiers.new("rig", "ARMATURE").object = arm
        arm.hide_render = True
        self.arm = arm
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        self._shapes()

    def _shapes(self):
        mesh, P, m = self.mesh, self.P, self.marks
        if not (m.get("chest") is not None or m.get("eyes")):
            return
        mesh.shape_key_add(name="Basis")
        if m.get("chest") is not None:
            c = np.array(m["chest"], float)
            reach = 0.5 * float(np.linalg.norm(np.array(m["head"], float) - c)) if m.get("head") is not None else 0.2 * self.unit
            away = P - c
            away -= np.outer(away @ self.up, self.up) * 0.7           # (ribs open sideways more than they rise)
            dist = np.linalg.norm(P - c, axis=1)
            push = np.exp(-(dist / reach) ** 2)[:, None] * away / np.maximum(np.linalg.norm(away, axis=1), 1e-6)[:, None]
            self._shape("breath", P + push * BREATH * self.unit)
        if m.get("eyes"):
            r = float(m.get("eye", 0.026))
            out = P.copy()
            for eye in m["eyes"]:
                e = np.array(eye, float)
                near = np.linalg.norm(P - e, axis=1) < 3.2 * r
                face = self.N[np.linalg.norm(P - e, axis=1) < 1.2 * r].mean(0)
                face /= np.linalg.norm(face)
                up = self.up - face * (self.up @ face)
                up /= np.linalg.norm(up)
                across = np.cross(up, face)
                v, u = (P - e) @ up, np.abs((P - e) @ across)
                h, top, shut = 0.95 * r, 2.6 * r, 0.06
                # (the upper lid comes down to the lower one: the opening closes to a line at its lower edge and
                # the fur above it follows, less and less up to the brow)
                lid = -h + 2 * h * shut
                closed = np.where(v < -h, v, np.where(v <= h, -h + (v + h) * shut, lid + (v - h) * (top - lid) / (top - h)))
                closed = np.where(v > top, v, closed)
                f = (1 - _smooth((u - 1.25 * r) / (0.9 * r))) * near
                out += np.outer((closed - v) * f, up)
            self._shape("blink", out)

    def _shape(self, name, to):
        k = self.mesh.shape_key_add(name=name)
        k.data.foreach_set("co", to.ravel())
        k.value = 0.0

    # ------------------------------------------------------------ movement
    def _axis(self, bone: str, v) -> Vector:
        """A direction of the model's own space, as the pose bone sees it."""
        return (self.arm.data.bones[bone].matrix_local.to_3x3().inverted() @ Vector(v)).normalized()

    def _turn(self, bone: str, frame: int, *turns):
        """Key `bone` at `frame`, turned by each (axis in the model's space, degrees) in order."""
        q = Quaternion()
        for axis, deg in turns:
            q = Quaternion(self._axis(bone, axis), math.radians(deg)) @ q
        pb = self.arm.pose.bones[bone]
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame)

    def _keys(self):
        """The idle loops. Lengths are in seconds and share no factor, so the whole only repeats after hours."""
        import random
        rng = random.Random(self.seed)
        up = Vector(self.up)
        keys = self.mesh.data.shape_keys
        if keys and "breath" in keys.key_blocks:
            kb, period = keys.key_blocks["breath"], 2.6 + rng.uniform(-0.2, 0.2)
            for t, v in ((0, 0.0), (period * 0.45, 1.0), (period, 0.0)):   # (in a little quicker than out)
                kb.value = v
                kb.keyframe_insert("value", frame=1 + _frames(t))
            kb.value = 0.0
        if keys and "blink" in keys.key_blocks:
            kb = keys.key_blocks["blink"]
            t0, t1 = 2.2 + rng.uniform(0, 1.5), 7.9 + rng.uniform(0, 1.5)
            # (a quick blink, then the long slow one a contented cat gives)
            for t, v in ((0, 0), (t0, 0), (t0 + 0.09, 1), (t0 + 0.14, 1), (t0 + 0.3, 0),
                         (t1, 0), (t1 + 0.35, 0.92), (t1 + 0.9, 0.92), (t1 + 1.4, 0), (12.7, 0)):
                kb.value = v
                kb.keyframe_insert("value", frame=1 + _frames(t))
            kb.value = 0.0
        if keys:
            _cycle(keys, ("breath", "blink"))
        if "head" in self.bones:
            side = Vector(np.cross(self.up, np.array(self.bones["head"][1]) - np.array(self.bones["head"][0])))
            side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
            a = 4 + rng.uniform(0, 3)
            for t, yaw, nod in ((0, 0, 0), (3.1, 0, 0), (3.9, a, -1.5), (6.4, a * 0.8, -1), (7.3, -2, 1),
                                (11.2, -3, 0.5), (12.4, 0, 0), (14.9, 0, 0)):
                self._turn("head", 1 + _frames(t), (up, yaw), (side, nod))
            for i in (0, 1):
                if f"ear{i}" not in self.bones:
                    continue
                base, tip, _ = self.bones[f"ear{i}"]
                hinge = Vector(np.cross(np.array(tip) - np.array(base), self.up))
                hinge = hinge.normalized() if hinge.length > 1e-6 else side
                t0, period = 1.8 + rng.uniform(0, 4) + i * 3.3, (9.7, 13.3)[i]
                for t, deg in ((0, 0), (t0, 0), (t0 + 0.07, 16), (t0 + 0.15, -4), (t0 + 0.24, 10), (t0 + 0.36, 0), (period, 0)):
                    self._turn(f"ear{i}", 1 + _frames(t), (up, deg))
        if "tail2" in self.bones:
            for t, deg in ((0, 0), (1.2, 7), (2.6, -6), (3.9, 5), (5.0, 0), (6.6, 0), (6.82, 20), (7.1, -8), (7.5, 0), (8.9, 0)):
                self._turn("tail2", 1 + _frames(t), (up, deg))
                self._turn("tail1", 1 + _frames(t + 0.12), (up, deg * 0.45))
            self._turn("tail1", 1, (up, 0.0))
        for fc in fcurves(self.arm):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
        _cycle(self.arm, ('"head"', '"ear', '"tail'))

    def look(self, at_world, f0: int, f1: int | None = None, take: float = 0.55):
        """Turn the head to a point of the scene from frame f0, and back to where the model holds it from f1.
        The turn is the shortest one, no further than a head goes; the idle movement carries on over it."""
        if "look" not in self.bones:
            raise ValueError('a living model needs "neck" and "head" points before it can look at anything')
        bpy.context.view_layer.update()
        world = self.arm.matrix_world
        neck, head = (Vector(self.bones["head"][i]) for i in (0, 1))
        eyes = [Vector(e) for e in self.marks.get("eyes") or []]
        face = (sum(eyes, Vector()) / len(eyes) - head) if eyes else Vector(np.cross(np.cross(self.up, head - neck), self.up))
        face = face.normalized()
        want = (world.inverted() @ Vector(at_world) - head).normalized()
        # (round the upright first, then up or down: the shortest turn would roll the head onto its side)
        up = Vector(self.up)
        flat_f, flat_w = (face - up * face.dot(up)).normalized(), (want - up * want.dot(up)).normalized()
        yaw = math.atan2(flat_f.cross(flat_w).dot(up), flat_f.dot(flat_w))
        yaw = max(-math.radians(MAX_TURN), min(math.radians(MAX_TURN), yaw))
        rise = math.asin(max(-1, min(1, want.dot(up)))) - math.asin(max(-1, min(1, face.dot(up))))
        rise = max(-math.radians(MAX_NOD), min(math.radians(MAX_NOD), rise))
        turned = Quaternion(up, yaw)
        q = Quaternion(up.cross(turned @ flat_f), -rise) @ turned
        rest = self.arm.data.bones["look"].matrix_local.to_3x3()
        basis = (rest.inverted() @ q.to_matrix() @ rest).to_quaternion()
        pb = self.arm.pose.bones["look"]
        d = _frames(take)
        for f, v in ((f0, Quaternion()), (f0 + d, basis)) + (((f1, basis), (f1 + d, Quaternion())) if f1 is not None else ()):
            pb.rotation_quaternion = v
            pb.keyframe_insert("rotation_quaternion", frame=f)
        pb.rotation_quaternion = Quaternion()


def alive(mesh, marks: dict, to_mesh: Matrix, seed: int = 0) -> Creature:
    """Make an imported model's mesh a living, sitting animal. `marks` are in the model's space (see the top of
    this file) and `to_mesh` takes that space to the mesh's own."""
    def conv(v):
        if isinstance(v, (int, float)):
            return float(v) * to_mesh.to_scale()[0]
        if isinstance(v[0], (int, float)):
            return tuple(to_mesh @ Vector(v))
        return [conv(x) for x in v]
    return Creature(mesh, {k: conv(v) for k, v in marks.items()}, seed, to_mesh.to_scale()[0])
