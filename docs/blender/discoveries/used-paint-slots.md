# Check which faces receive a paint layer

Changing the active material on a mesh with several material slots can
leave most of the picture unchanged. The active slot is a selection.
Each polygon carries its own material index. Even a connected paint node
in the active slot tells you little if only a few polygons use that slot.

## A three-panel check

Run this in a fresh Blender text block. Three quads use two materials.
A third slot is unused. The scene starts with paint on just the selected
slot. The test catches the two unpainted quads and checks the repair.
It leaves the spare material alone.

```python
import bpy
from collections import Counter

mesh = bpy.data.meshes.new("Panels")
mesh.from_pydata([(x, y, 0) for y in (0, 1) for x in range(4)],
                 [], [(i, i+1, i+5, i+4) for i in range(3)])
mesh.update()
obj = bpy.data.objects.new("Panels", mesh)
bpy.context.collection.objects.link(obj)
for name in ("Selected", "Second", "Spare"):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    mesh.materials.append(mat)
for poly, index in zip(mesh.polygons, [0, 1, 1]):
    poly.material_index = index
obj.active_material_index = 0

wash = mesh.color_attributes.new(name="Wash", type="FLOAT_COLOR", domain="POINT")
for item in wash.data:
    item.color = (0.32, 0.06, 0.02, 1)

def paint(mat):
    tree = mat.node_tree
    src = tree.nodes.new("ShaderNodeVertexColor")
    src.layer_name = wash.name
    src.location = (-460, 200)
    base = tree.nodes["Principled BSDF"].inputs["Base Color"]
    tree.links.new(src.outputs["Color"], base)

def painted(mat):
    base = mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    return any(link.from_node.type == "VERTEX_COLOR"
               and link.from_node.layer_name == wash.name for link in base.links)

def coverage():
    bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    assert ev.data.color_attributes.get(wash.name) is not None
    counts = Counter(p.material_index for p in ev.data.polygons)
    return sum(n for i, n in counts.items() if painted(ev.material_slots[i].material))

paint(obj.active_material)
assert coverage() == 1
used = {p.material_index for p in mesh.polygons}
for mat in {obj.material_slots[i].material for i in used}:
    if not painted(mat):
        paint(mat)
assert coverage() == 3
assert not painted(obj.material_slots[2].material)
```

The example owns its materials and connects the layer directly to a new
shader. In an existing scene, check for shared materials before editing.
Make a private copy if other objects must keep their old shading. Preserve
existing colour links when adding a wash. An object can override a mesh
slot, so resolve the slot on the object.

Use the evaluated mesh for coverage if modifiers can change assignments.
Edit the original data or the modifier that creates the faces. Handle
empty or missing slots explicitly. The short check above assumes the
default shader and a direct link. For a layered material, follow the path
from the active output and inspect the mix factors. A connected branch can
have zero weight. Polygon counts measure assignments, not visible screen
area. Compare renders with the layer enabled and disabled under one light.

See also [paint on a deforming surface](painted-mark.md).
