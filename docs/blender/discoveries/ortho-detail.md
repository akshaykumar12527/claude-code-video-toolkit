# Inspect a detail in the original orthographic frame

If a small feature changes between takes, sample it again at a higher resolution. Keep the camera transform and the existing shift. Moving an oblique camera along a world axis can change both framing and depth.

Use [ortho_detail](../../../lib/blender/detail.py) from a Blender script with the toolkit root on the Python path. In a 1920 × 1080 still the following window starts 680 pixels from the left and 175 from the top. It produces a 960 × 720 detail.

```python
import bpy
from lib.blender.detail import ortho_detail

scene = bpy.context.scene
with ortho_detail(scene, (680, 175, 320, 240), scale=3):
    bpy.ops.render.render()
    bpy.data.images["Render Result"].save_render("/tmp/detail.png", scene=scene)
```

The box uses pixel edges. A point at (700, 190) now lands at (60, 45). A negative origin reveals space beyond the original frame. With the default automatic sensor fit Blender measures the orthographic span across the longer frame dimension. A tall window can switch that axis. The helper uses horizontal fit inside the window and converts both shifts to units of the new width.

Use a static, editable orthographic camera at the current frame with square pixels, 100% resolution and no render border. The helper temporarily changes the camera data, including any shared users, and the scene resolution. It restores these settings if the render fails. Avoid animated or driven framing properties. The render replaces Render Result. Screen-space effects, denoising and sampling can vary with resolution. Check the full shot before choosing a take.

The [Blender test](../../../tests/python/test_blender_detail.py) checks projected positions for all three sensor fits, shifted cameras, odd frame sizes and windows beyond the frame. It also checks restoration after an exception.
