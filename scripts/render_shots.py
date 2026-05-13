"""Render helpers for the track-3d scene.

These are kept as separate, single-shot snippets because bundling multiple
`bpy.ops.render.render()` calls into a single MCP execute_blender_code
payload causes the socket to time out with "No data received".

Use by copy-pasting ONE of the helpers below into a single
`mcp__blender__execute_blender_code` call per shot.

Output files:
  /tmp/track_aerial.png
  /tmp/track_corner.png
  /tmp/track_topdown.png
"""

AERIAL = r"""
import bpy
from mathutils import Vector
scene = bpy.context.scene
cam = bpy.data.objects['Camera']
cam.location = (-30, -65, 30)
target = Vector((-3, 2, 1))
cam.rotation_euler = (target - Vector(cam.location)).to_track_quat('-Z','Y').to_euler()
cam.data.lens = 28
scene.cycles.samples = 64
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.filepath = '/tmp/track_aerial.png'
bpy.ops.render.render(write_still=True)
print('aerial done')
"""

CORNER = r"""
import bpy
from mathutils import Vector
scene = bpy.context.scene
cam = bpy.data.objects['Camera']
# Position trackside at a corner; tweak (cx,cy,cz) and target if your layout
# differs significantly. These defaults work for ~50x35m layouts.
cam.location = (28, -7, 4.5)
target = Vector((10, 4, 1.0))
cam.rotation_euler = (target - Vector(cam.location)).to_track_quat('-Z','Y').to_euler()
cam.data.lens = 35
scene.cycles.samples = 64
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.filepath = '/tmp/track_corner.png'
bpy.ops.render.render(write_still=True)
print('corner done')
"""

TOPDOWN = r"""
import bpy
scene = bpy.context.scene
cam = bpy.data.objects['Camera']
cam.location = (0, 0, 120)
cam.rotation_euler = (0, 0, 0)
cam.data.lens = 50
scene.cycles.samples = 64
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.filepath = '/tmp/track_topdown.png'
bpy.ops.render.render(write_still=True)
print('topdown done')
"""

SAVE_BLEND = r"""
import bpy
bpy.ops.wm.save_as_mainfile(filepath='/home/kronbii/Downloads/track_3d.blend')
print('saved')
"""

if __name__ == '__main__':
    print("This file is a collection of snippets, not a runnable script.")
    print("Send each constant (AERIAL, CORNER, TOPDOWN, SAVE_BLEND) to Blender")
    print("via mcp__blender__execute_blender_code as its own call.")
