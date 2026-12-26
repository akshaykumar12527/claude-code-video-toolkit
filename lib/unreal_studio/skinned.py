"""Two fixes for a baked character or cloth clip in Sequencer. Pure Python, so it can be tested anywhere."""

# Bones bend the stored normals along with the mesh. In a deep fold the result can face away from the
# camera and render black. This custom node body takes the normal from the bent surface and keeps the
# smooth one only where the two agree. Inputs: W world position, V vertex normal, E camera vector.
# Set the material's tangent_space_normal to False.
SURFACE_NORMAL = """float3 d = normalize(cross(ddx(W), ddy(W)));
d *= dot(d, E) < 0 ? -1. : 1.;
float3 s = normalize(V);
return normalize(d + s * 2.5 * smoothstep(.35, .8, dot(s, d)));"""


def hold_rate(frames, margin=0.3):
    """The play rate that stops a clip of `frames` keys looping back to its start on the last frame.

    N keys span N - 1 frames, so a section N frames long reaches the end of the clip on its last frame
    and wraps. Running this much slower ends `margin` of a frame short. Pass it to `set_fixed_play_rate`.
    """
    if frames < 2 or not 0 < margin < 1:
        raise ValueError("Need two frames or more and a margin inside one frame")
    return (frames - 1 - margin) / (frames - 1)
