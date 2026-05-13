"""Build the full 3D F1-track scene in Blender from a traced centerline.

This file is meant to be sent to `mcp__blender__execute_blender_code` as a
single payload. It wipes the scene, reads /tmp/track_centerline.json, and
constructs: asphalt + kerbs, tire walls + concrete barriers, forest of
~1800 trees, 6 F1 cars, Hosek-Wilkie sky + sun, hero camera.

Feature flags at the top let you turn elements off without editing logic.
"""

# === FEATURE FLAGS ===
BUILD_FOREST     = True
BUILD_TIRE_WALLS = True
BUILD_CONCRETE   = True
BUILD_F1_CARS    = True
BUILD_SKY        = True
FOREST_TREE_COUNT = 1800
F1_CAR_COUNT      = 6

# === SCALE / GEOMETRY ===
WORLD_WIDTH = 100.0      # meters across the input image's width
# Track width is derived from the trace, but can be overridden:
TRACK_WIDTH_OVERRIDE = None    # meters, or None to derive

import bpy
import bmesh
import json
import math
import random
from math import pi, cos, sin, atan2, radians, sqrt
from mathutils import Vector

random.seed(2024)

# ---------- helpers ----------

def hex_to_lin(s):
    s = s.lstrip('#')
    r, g, b = (int(s[i:i+2], 16) / 255 for i in (0, 2, 4))
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (lin(r), lin(g), lin(b), 1.0)


def wipe_scene():
    """Remove everything except cameras and lights, then clear orphan data."""
    for obj in list(bpy.data.objects):
        if obj.type in ('MESH', 'CURVE', 'EMPTY', 'FONT'):
            bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        if coll.name in ('Forest', 'Tires'):
            bpy.data.collections.remove(coll)
    for c in list(bpy.data.curves):
        if c.users == 0:
            bpy.data.curves.remove(c)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)


def load_centerline():
    with open("/tmp/track_centerline.json") as f:
        data = json.load(f)
    W, H = data["image_size"]
    scale = WORLD_WIDTH / W
    def to_world(px, py):
        return Vector(((px - W / 2) * scale, -(py - H / 2) * scale, 0))
    pts = [to_world(x, y) for x, y in data["points_px"]]
    track_width = TRACK_WIDTH_OVERRIDE
    if track_width is None and "track_pixels" in data and "skel_pixels" in data:
        track_width = (data["track_pixels"] / data["skel_pixels"]) * scale
    if track_width is None:
        track_width = 3.7
    return pts, scale, track_width


# ---------- materials ----------

def make_principled(name, color, rough=0.7, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metallic
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def make_asphalt():
    m = bpy.data.materials.get('M_Asphalt') or bpy.data.materials.new('M_Asphalt')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 250.0
    n1.inputs['Detail'].default_value = 6.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.018, 0.018, 0.020, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.055, 0.052, 0.050, 1)
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 500.0
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.4
    bump.inputs['Distance'].default_value = 0.01
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    nt.links.new(n1.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(vor.outputs['Distance'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    bsdf.inputs['Roughness'].default_value = 0.75
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def make_grass():
    m = bpy.data.materials.get('M_Grass') or bpy.data.materials.new('M_Grass')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 18.0
    n2 = nt.nodes.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value = 200.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.3
    ramp.color_ramp.elements[0].color = (0.045, 0.10, 0.025, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.16, 0.27, 0.07, 1)
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.3
    nt.links.new(tc.outputs['Object'], n1.inputs['Vector'])
    nt.links.new(tc.outputs['Object'], n2.inputs['Vector'])
    nt.links.new(n1.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(n2.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    bsdf.inputs['Roughness'].default_value = 0.95
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def make_kerb():
    m = bpy.data.materials.get('M_Kerb') or bpy.data.materials.new('M_Kerb')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    wave = nt.nodes.new('ShaderNodeTexWave')
    wave.wave_profile = 'SAW'
    wave.inputs['Scale'].default_value = 180.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].color = (0.72, 0.72, 0.72, 1)
    ramp.color_ramp.elements[1].position = 0.5
    ramp.color_ramp.elements[1].color = (0.55, 0.025, 0.03, 1)
    nt.links.new(tc.outputs['Generated'], wave.inputs['Vector'])
    nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.55
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def make_concrete():
    m = bpy.data.materials.get('M_Concrete') or bpy.data.materials.new('M_Concrete')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noi = nt.nodes.new('ShaderNodeTexNoise')
    noi.inputs['Scale'].default_value = 25.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.42, 0.41, 0.39, 1)
    ramp.color_ramp.elements[1].color = (0.62, 0.61, 0.58, 1)
    nt.links.new(tc.outputs['Object'], noi.inputs['Vector'])
    nt.links.new(noi.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.7
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def make_foliage(name, base):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noi = nt.nodes.new('ShaderNodeTexNoise')
    noi.inputs['Scale'].default_value = 12.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (base[0] * 0.5, base[1] * 0.5, base[2] * 0.5, 1)
    ramp.color_ramp.elements[1].color = (base[0] * 1.2, base[1] * 1.2, base[2] * 1.2, 1)
    nt.links.new(tc.outputs['Object'], noi.inputs['Vector'])
    nt.links.new(noi.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.9
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


def make_car_paint(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Roughness'].default_value = 0.18
    bsdf.inputs['Metallic'].default_value = 0.2
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.85
        bsdf.inputs['Coat Roughness'].default_value = 0.08
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m


# ---------- centerline geometry helpers ----------

def make_geom_helpers(pts):
    n = len(pts)
    def tangent(i):
        a, b = pts[(i - 1) % n], pts[(i + 1) % n]
        t = b - a
        return t.normalized() if t.length > 1e-6 else Vector((1, 0, 0))
    def normal_xy(i):
        t = tangent(i)
        return Vector((-t.y, t.x, 0))
    def signed_area():
        s = 0.0
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            s += a.x * b.y - b.x * a.y
        return s / 2
    outer_sign = -1 if signed_area() > 0 else 1
    cx = sum(p.x for p in pts) / n
    cy = sum(p.y for p in pts) / n
    def is_outer_perimeter(i):
        nrm = normal_xy(i) * outer_sign
        p = pts[i]
        v = Vector((p.x - cx, p.y - cy, 0))
        return nrm.dot(v) > 0
    return tangent, normal_xy, outer_sign, is_outer_perimeter


# ---------- track + kerbs ----------

def build_track(pts, track_width):
    curve_data = bpy.data.curves.new('TrackCurve', type='CURVE')
    curve_data.dimensions = '2D'
    curve_data.resolution_u = 16
    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = p
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'
    spline.use_cyclic_u = True

    # Bevel: flat ribbon
    bev = bpy.data.curves.new('TrackBevel', type='CURVE')
    bev.dimensions = '2D'
    bs = bev.splines.new('POLY')
    bs.points.add(1)
    bs.points[0].co = (-track_width / 2, 0, 0, 1)
    bs.points[1].co = (track_width / 2, 0, 0, 1)
    bev_obj = bpy.data.objects.new('TrackBevel', bev)
    bpy.context.collection.objects.link(bev_obj)
    bev_obj.hide_set(True)
    bev_obj.hide_render = True
    curve_data.bevel_mode = 'OBJECT'
    curve_data.bevel_object = bev_obj

    obj = bpy.data.objects.new('TrackCurve', curve_data)
    bpy.context.collection.objects.link(obj)
    obj.location.z = 0.02
    obj.data.materials.append(make_asphalt())

    # Convert to mesh and solidify
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    s = obj.modifiers.new('Solidify', 'SOLIDIFY')
    s.thickness = 0.20
    s.offset = -1
    s.use_even_offset = True
    bpy.ops.object.modifier_apply(modifier='Solidify')
    return obj


def build_kerbs(pts, track_width):
    KERB_W = 0.45
    KERB_H = 0.08
    kerb_mat = make_kerb()
    objs = []
    for sign, name in ((+1, 'KerbOuter'), (-1, 'KerbInner')):
        # Build bezier curve identical to track
        cd = bpy.data.curves.new(name + '_curve', 'CURVE')
        cd.dimensions = '2D'
        cd.resolution_u = 16
        sp = cd.splines.new('BEZIER')
        sp.bezier_points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            bp = sp.bezier_points[i]
            bp.co = p
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'
        sp.use_cyclic_u = True
        # Bevel strip on the chosen side
        bev = bpy.data.curves.new(name + '_bev', 'CURVE')
        bev.dimensions = '2D'
        bs = bev.splines.new('POLY')
        bs.points.add(1)
        off = sign * (track_width / 2 + KERB_W / 2)
        bs.points[0].co = (off - KERB_W / 2, 0, 0, 1)
        bs.points[1].co = (off + KERB_W / 2, 0, 0, 1)
        bev_o = bpy.data.objects.new(name + '_bev', bev)
        bpy.context.collection.objects.link(bev_o)
        bev_o.hide_set(True)
        bev_o.hide_render = True
        cd.bevel_mode = 'OBJECT'
        cd.bevel_object = bev_o
        o = bpy.data.objects.new(name, cd)
        bpy.context.collection.objects.link(o)
        o.location.z = 0.02 + KERB_H / 2
        bpy.ops.object.select_all(action='DESELECT')
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.convert(target='MESH')
        sm = o.modifiers.new('Solidify', 'SOLIDIFY')
        sm.thickness = KERB_H
        sm.offset = 1
        bpy.ops.object.modifier_apply(modifier='Solidify')
        o.data.materials.append(kerb_mat)
        objs.append(o)
    return objs


def build_ground():
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -0.05))
    g = bpy.context.active_object
    g.name = 'Ground'
    g.data.materials.append(make_grass())
    return g


# ---------- tire walls + concrete ----------

def build_tire_walls(pts, track_width, outer_sign, is_outer_perimeter, tangent, normal_xy):
    TIRE_OFFSET = track_width / 2 + 0.95
    tire_mat = make_principled('M_TireRubber', (0.018, 0.018, 0.020, 1), rough=0.85)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.34, minor_radius=0.11,
        location=(1000, 1000, 0), major_segments=18, minor_segments=8)
    template = bpy.context.active_object
    template.name = 'Tire_TPL'
    template.data.materials.append(tire_mat)
    template.hide_set(True)
    template.hide_render = True
    coll = bpy.data.collections.new('Tires')
    bpy.context.scene.collection.children.link(coll)
    n = len(pts)
    count = 0
    for i in range(0, n, 2):
        if not is_outer_perimeter(i):
            continue
        nrm = normal_xy(i) * outer_sign
        tan = tangent(i)
        for row in (0, 1):
            side = (row - 0.5) * 0.7
            pos = pts[i] + nrm * TIRE_OFFSET + tan * side
            for layer in range(2):
                obj = bpy.data.objects.new(f'Tire.{count:04d}', template.data)
                obj.location = (pos.x, pos.y, 0.13 + 0.22 * layer)
                coll.objects.link(obj)
                count += 1
    return count


def build_concrete_walls(pts, track_width, outer_sign, is_outer_perimeter, normal_xy):
    CONC_OFFSET = track_width / 2 + 1.55
    WALL_H = 0.9
    WALL_T = 0.20
    conc_mat = make_concrete()
    n = len(pts)
    outer_idx = [i for i in range(n) if is_outer_perimeter(i)]
    if not outer_idx:
        return 0
    # find contiguous spans
    s = set(outer_idx)
    spans, visited = [], set()
    for start in outer_idx:
        if start in visited:
            continue
        seq = [start]; visited.add(start)
        j = (start + 1) % n
        while j in s and j not in visited:
            seq.append(j); visited.add(j); j = (j + 1) % n
        j = (start - 1) % n
        prep = []
        while j in s and j not in visited:
            prep.append(j); visited.add(j); j = (j - 1) % n
        spans.append(list(reversed(prep)) + seq)
    spans.sort(key=len, reverse=True)
    built = 0
    for k, sp in enumerate(spans[:4]):
        if len(sp) < 8:
            continue
        bm = bmesh.new()
        prev = None
        for idx in sp:
            p = pts[idx]
            nrm = normal_xy(idx) * outer_sign
            c_in = p + nrm * CONC_OFFSET
            c_out = p + nrm * (CONC_OFFSET + WALL_T)
            v_ib = bm.verts.new((c_in.x, c_in.y, 0))
            v_ob = bm.verts.new((c_out.x, c_out.y, 0))
            v_it = bm.verts.new((c_in.x, c_in.y, WALL_H))
            v_ot = bm.verts.new((c_out.x, c_out.y, WALL_H))
            if prev:
                pib, pob, pit, pot = prev
                bm.faces.new((pob, v_ob, v_ot, pot))
                bm.faces.new((v_ib, pib, pit, v_it))
                bm.faces.new((pit, pot, v_ot, v_it))
            prev = (v_ib, v_ob, v_it, v_ot)
        me = bpy.data.meshes.new(f'CW{k}')
        bm.to_mesh(me); bm.free()
        obj = bpy.data.objects.new(f'ConcreteWall.{k}', me)
        obj.data.materials.append(conc_mat)
        bpy.context.scene.collection.objects.link(obj)
        built += 1
    return built


# ---------- forest ----------

def build_tree_templates():
    bark = make_principled('M_Bark', (0.045, 0.030, 0.022, 1), rough=0.95)
    fo_pine = make_foliage('M_FolPine', (0.04, 0.13, 0.045, 1))
    fo_oak  = make_foliage('M_FolOak',  (0.06, 0.16, 0.04, 1))
    fo_dk   = make_foliage('M_FolDark', (0.025, 0.08, 0.03, 1))

    def join_active(objs):
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        return bpy.context.active_object

    def pine(name, h=6.0):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=h * 0.4,
            location=(0, 0, h * 0.2), vertices=8)
        trunk = bpy.context.active_object
        trunk.data.materials.append(bark)
        objs = [trunk]
        layers = 5
        for i in range(layers):
            z = h * 0.4 + (h * 0.6) * i / layers
            r = 1.6 * (1.0 - i / layers) ** 1.1
            ch = h * 0.65 / layers + 0.25
            bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=0, depth=ch,
                location=(0, 0, z + ch * 0.4), vertices=10)
            cone = bpy.context.active_object
            cone.data.materials.clear()
            cone.data.materials.append(fo_pine)
            objs.append(cone)
        t = join_active(objs)
        t.name = name
        return t

    def oak(name, h=5.5):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=h * 0.55,
            location=(0, 0, h * 0.275), vertices=8)
        trunk = bpy.context.active_object
        trunk.data.materials.append(bark)
        objs = [trunk]
        centers = [(0, 0, h * 0.85, 1.6), (0.6, 0.2, h * 0.78, 1.2),
                   (-0.5, 0.4, h * 0.80, 1.3), (0.1, -0.5, h * 0.95, 1.0),
                   (0, 0, h * 1.05, 1.0)]
        for x, y, z, r in centers:
            bpy.ops.mesh.primitive_ico_sphere_add(radius=r, location=(x, y, z), subdivisions=2)
            s = bpy.context.active_object
            s.data.materials.clear()
            s.data.materials.append(fo_oak)
            objs.append(s)
        t = join_active(objs)
        t.name = name
        return t

    def slender(name, h=8.0):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=h * 0.5,
            location=(0, 0, h * 0.25), vertices=8)
        trunk = bpy.context.active_object
        trunk.data.materials.append(bark)
        objs = [trunk]
        bpy.ops.mesh.primitive_cone_add(radius1=0.9, radius2=0, depth=h * 0.85,
            location=(0, 0, h * 0.5 + h * 0.425), vertices=10)
        cone = bpy.context.active_object
        cone.data.materials.clear()
        cone.data.materials.append(fo_dk)
        objs.append(cone)
        t = join_active(objs)
        t.name = name
        return t

    tps = [pine('Tree_Pine'), oak('Tree_Oak'), slender('Tree_Slender')]
    for o in tps:
        o.location = (1000, 1000, 0)
        o.hide_set(True)
        o.hide_render = True
    return tps


def scatter_forest(pts, target_count):
    tps = build_tree_templates()
    coll = bpy.data.collections.new('Forest')
    bpy.context.scene.collection.children.link(coll)

    CELL = 8.0
    grid = {}
    for c in pts:
        k = (int(math.floor(c.x / CELL)), int(math.floor(c.y / CELL)))
        grid.setdefault(k, []).append(c)

    def min_dist(p):
        gx, gy = int(math.floor(p.x / CELL)), int(math.floor(p.y / CELL))
        best = 1e18
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                for c in grid.get((gx + dx, gy + dy), ()):
                    d = (p - c).length_squared
                    if d < best:
                        best = d
        return sqrt(best) if best < 1e17 else 1e9

    variants = [
        (tps[0].data, 0.85, 1.4),
        (tps[1].data, 0.85, 1.3),
        (tps[2].data, 0.85, 1.5),
        (tps[0].data, 1.0,  1.6),
        (tps[1].data, 0.9,  1.5),
    ]
    BX, BY = 180.0, 110.0
    MIN_D = 9.0
    count = 0
    attempts = 0
    while count < target_count and attempts < target_count * 5:
        attempts += 1
        x = random.uniform(-BX, BX)
        y = random.uniform(-BY, BY)
        pos = Vector((x, y, 0))
        if min_dist(pos) < MIN_D:
            continue
        mesh, smin, smax = random.choice(variants)
        s = random.uniform(smin, smax)
        o = bpy.data.objects.new(f'Tree.{count:04d}', mesh)
        o.location = (x, y, 0)
        o.rotation_euler = (0, 0, random.uniform(0, 2 * pi))
        o.scale = (s, s, s * random.uniform(0.85, 1.15))
        coll.objects.link(o)
        count += 1
    return count


# ---------- F1 cars ----------

def build_f1_body_mesh():
    bm = bmesh.new()
    def box(cx, cy, cz, sx, sy, sz):
        v = []
        for dz in (-sz, sz):
            for dy in (-sy, sy):
                for dx in (-sx, sx):
                    v.append(bm.verts.new((cx + dx, cy + dy, cz + dz)))
        bm.faces.new((v[0], v[1], v[3], v[2]))
        bm.faces.new((v[4], v[6], v[7], v[5]))
        bm.faces.new((v[2], v[3], v[7], v[6]))
        bm.faces.new((v[0], v[4], v[5], v[1]))
        bm.faces.new((v[0], v[2], v[6], v[4]))
        bm.faces.new((v[1], v[5], v[7], v[3]))

    box(0,    0, 0.30, 2.0,  0.55, 0.18)   # monocoque
    box(2.4,  0, 0.22, 0.5,  0.20, 0.07)   # nose
    box(2.9,  0, 0.10, 0.15, 0.95, 0.04)   # front wing
    box(2.9,  0, 0.06, 0.10, 0.95, 0.02)
    box(-2.0, 0, 0.95, 0.10, 0.90, 0.03)   # rear wing top
    box(-1.95, 0, 0.82, 0.10, 0.90, 0.04)
    box(-0.7, 0, 0.65, 0.9,  0.30, 0.16)   # engine cover
    box(0.4,  0, 0.55, 0.4,  0.30, 0.07)   # cockpit/halo
    box(-0.2, 0.55, 0.42, 1.1, 0.20, 0.16) # sidepods
    box(-0.2, -0.55, 0.42, 1.1, 0.20, 0.16)
    box(-2.0, 0.85, 0.85, 0.13, 0.04, 0.30)  # rear endplates
    box(-2.0, -0.85, 0.85, 0.13, 0.04, 0.30)
    box(2.9, 0.95, 0.10, 0.18, 0.04, 0.13)   # front endplates
    box(2.9, -0.95, 0.10, 0.18, 0.04, 0.13)
    me = bpy.data.meshes.new('F1Body_mesh')
    bm.to_mesh(me); bm.free()
    return me


def place_f1_cars(pts, count, tangent):
    body_mesh = build_f1_body_mesh()
    # shared wheel
    bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=0.36,
        location=(1000, 1000, 0), vertices=18)
    wheel_tpl = bpy.context.active_object
    wheel_tpl.rotation_euler = (pi / 2, 0, 0)
    bpy.ops.object.transform_apply(rotation=True)
    wheel_tpl.data.materials.append(
        make_principled('M_TireRubber', (0.018, 0.018, 0.020, 1), rough=0.85))
    wheel_tpl.hide_set(True); wheel_tpl.hide_render = True

    liveries = [
        make_car_paint('M_F1_Red',    (0.45, 0.02, 0.025, 1)),
        make_car_paint('M_F1_Blue',   (0.02, 0.05, 0.30, 1)),
        make_car_paint('M_F1_Orange', (0.55, 0.18, 0.02, 1)),
        make_car_paint('M_F1_Silver', (0.55, 0.56, 0.58, 1)),
        make_car_paint('M_F1_Black',  (0.018, 0.018, 0.020, 1)),
        make_car_paint('M_F1_White',  (0.78, 0.78, 0.80, 1)),
    ]

    # Spread cars evenly along the loop
    n = len(pts)
    indices = [int(i * n / count) for i in range(count)]
    helmet_mat = liveries[5]
    visor_mat = liveries[4]
    for i, idx in enumerate(indices):
        p = pts[idx]
        t = tangent(idx)
        heading = atan2(t.y, t.x)
        body = bpy.data.objects.new(f'F1Car_{i}_body', body_mesh)
        body.location = (p.x, p.y, 0.03)
        body.rotation_euler = (0, 0, heading)
        body.active_material = liveries[i % len(liveries)]
        bpy.context.scene.collection.objects.link(body)
        for ox, oy in ((1.6, 0.85), (1.6, -0.85), (-1.55, 0.85), (-1.55, -0.85)):
            wx = p.x + ox * cos(heading) - oy * sin(heading)
            wy = p.y + ox * sin(heading) + oy * cos(heading)
            w = bpy.data.objects.new(f'F1Car_{i}_w', wheel_tpl.data)
            w.location = (wx, wy, 0.33)
            w.rotation_euler = (0, 0, heading)
            bpy.context.scene.collection.objects.link(w)
        # Helmet
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.18,
            location=(p.x + 0.55 * cos(heading), p.y + 0.55 * sin(heading), 0.70),
            segments=14, ring_count=8)
        h = bpy.context.active_object
        h.data.materials.clear(); h.data.materials.append(helmet_mat)
        bpy.ops.mesh.primitive_cube_add(size=1,
            location=(p.x + 0.65 * cos(heading), p.y + 0.65 * sin(heading), 0.71))
        v = bpy.context.active_object
        v.scale = (0.10, 0.16, 0.05)
        v.rotation_euler = (0, 0, heading)
        bpy.ops.object.transform_apply(scale=True, rotation=True)
        v.data.materials.clear(); v.data.materials.append(visor_mat)
    return len(indices)


# ---------- sky + sun + camera ----------

def build_sky_and_sun():
    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new('World')
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    for n in list(wnt.nodes):
        wnt.nodes.remove(n)
    out = wnt.nodes.new('ShaderNodeOutputWorld')
    bg = wnt.nodes.new('ShaderNodeBackground')
    sky = wnt.nodes.new('ShaderNodeTexSky')
    # Prefer NISHITA if available, else HOSEK_WILKIE
    try:
        sky.sky_type = 'NISHITA'
        sky.sun_elevation = radians(38)
        sky.sun_rotation = radians(125)
        sky.altitude = 200.0
        sky.air_density = 1.0
        sky.dust_density = 1.5
    except Exception:
        sky.sky_type = 'HOSEK_WILKIE'
        sky.turbidity = 3.0
        sky.ground_albedo = 0.2
        elev = radians(38); az = radians(125)
        sky.sun_direction = (cos(elev) * sin(az), cos(elev) * cos(az), sin(elev))
    wnt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    wnt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    bg.inputs['Strength'].default_value = 1.4

    # Sun
    sun = bpy.data.objects.get('Light')
    if sun is None or sun.data.type != 'SUN':
        if sun:
            bpy.data.objects.remove(sun, do_unlink=True)
        sd = bpy.data.lights.new('Sun', 'SUN')
        sun = bpy.data.objects.new('Light', sd)
        scene.collection.objects.link(sun)
    sun.data.energy = 5.0
    sun.data.angle = radians(0.6)
    sun.data.color = (1.0, 0.96, 0.90)
    elev = radians(38); az = radians(125)
    sx = cos(elev) * sin(az)
    sy = cos(elev) * cos(az)
    sz = sin(elev)
    sun.rotation_euler = (atan2(sqrt(sx * sx + sy * sy), sz), 0, atan2(sx, sy))


def setup_camera():
    scene = bpy.context.scene
    cam = bpy.data.objects.get('Camera')
    if cam is None:
        cd = bpy.data.cameras.new('Camera')
        cam = bpy.data.objects.new('Camera', cd)
        scene.collection.objects.link(cam)
    cam.location = (-30, -65, 30)
    target = Vector((-3, 2, 1))
    cam.rotation_euler = (target - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 28
    cam.data.clip_end = 4000
    scene.camera = cam


def setup_render():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.max_bounces = 4
    scene.cycles.volume_bounces = 0
    try:
        scene.cycles.device = 'GPU'
    except Exception:
        pass
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.look = 'Medium High Contrast'
    scene.view_settings.exposure = -0.2


# ---------- main ----------

def main():
    wipe_scene()
    pts, scale, track_width = load_centerline()
    print(f"Track: {len(pts)} pts, width={track_width:.2f}m, scale={scale:.4f} m/px")

    tangent, normal_xy, outer_sign, is_outer_perimeter = make_geom_helpers(pts)

    build_ground()
    build_track(pts, track_width)
    build_kerbs(pts, track_width)
    print("Track + kerbs built")

    if BUILD_TIRE_WALLS:
        n_tires = build_tire_walls(pts, track_width, outer_sign,
                                   is_outer_perimeter, tangent, normal_xy)
        print(f"Tire walls: {n_tires} tires")
    if BUILD_CONCRETE:
        n_walls = build_concrete_walls(pts, track_width, outer_sign,
                                       is_outer_perimeter, normal_xy)
        print(f"Concrete walls: {n_walls}")
    if BUILD_FOREST:
        n_trees = scatter_forest(pts, FOREST_TREE_COUNT)
        print(f"Forest: {n_trees} trees")
    if BUILD_F1_CARS:
        n_cars = place_f1_cars(pts, F1_CAR_COUNT, tangent)
        print(f"F1 cars: {n_cars}")
    if BUILD_SKY:
        build_sky_and_sun()

    setup_camera()
    setup_render()
    print("Scene build complete.")


main()
