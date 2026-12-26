# A small painted mark on a changing surface

A separate dot of geometry can cast a shadow, stick out in profile or sink
into the surface after a sculpt edit. When the mark belongs to the paint,
give the control mesh two local coordinates for it. Subdivide the mesh and
let the shader take the length of the interpolated vector. A colour ramp
then controls the core and the falloff.

**The order matters.** Consider a quad with a dot smaller than the quad,
centred between its corners. At all four corners the distance is outside
the dot. Interpolating four distances loses the dot. Interpolating the
signed offsets first gives a zero vector in the middle.

Try this in an empty Blender scene. It adds a swatch in the XY plane. View
from above in material preview and move the Bend shape key from 0 to 1.
The dark oval travels with the cloth. The only geometry is the cloth.

```python
import bpy

mesh = bpy.data.meshes.new("Swatch")
points = [(x, y, 0) for y in range(-2, 3) for x in range(-2, 3)]
quads = [(i, i+1, i+6, i+5) for i in range(20) if i % 5 != 4]
mesh.from_pydata(points, [], quads)
mesh.update()
obj = bpy.data.objects.new("Swatch", mesh)
bpy.context.collection.objects.link(obj)
offset = mesh.attributes.new("Ink", "FLOAT_VECTOR", "POINT")
for item, (x, y, _) in zip(offset.data, points):
    item.vector = ((x - 0.5) / 0.36, (y - 0.5) / 0.23, 0)

obj.shape_key_add(name="Basis")
bend = obj.shape_key_add(name="Bend")
for p in bend.data:
    p.co.x += 0.4 * p.co.y
    p.co.z += 0.15 * p.co.y ** 2
sub = obj.modifiers.new("Smooth", "SUBSURF")
sub.levels = sub.render_levels = 2

mat = bpy.data.materials.new("Ink on linen")
if mat.node_tree is None:
    mat.use_nodes = True
mesh.materials.append(mat)
nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
source = nodes.new("ShaderNodeAttribute")
source.attribute_name = offset.name
source.location = (-960, 100)
radius = nodes.new("ShaderNodeVectorMath")
radius.operation = "LENGTH"
radius.location = (-740, 100)
ramp = nodes.new("ShaderNodeValToRGB")
ramp.location = (-490, 100)
core, edge = ramp.color_ramp.elements
core.position = 0.7
core.color = (0.03, 0.012, 0.008, 1)
edge.color = (0.7, 0.48, 0.25, 1)
link(source.outputs["Vector"], radius.inputs[0])
link(radius.outputs["Value"], ramp.inputs["Fac"])
link(ramp.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
```

On a curved mesh use coordinates that vary continuously over the patch.
A folded surface can cross the same pair of coordinates twice. Mask the
other patch or supply a third offset for depth. Check the result after
subdivision, near creases and at the extremes of the pose. The mark can
stretch with the mesh. Remeshing can discard or change the attribute.

See also [brush strokes over a whole surface](../painted-world.md).
