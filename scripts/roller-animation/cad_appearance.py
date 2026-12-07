"""CAD-style feature edges, flange markings and the assembly illustration view."""
import math
import xml.etree.ElementTree as ET
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

# Parts use their STEP finish; reference screenshots use a pure white backdrop.
INK = (.009,.009,.009,1)
ETCH = (.33,.33,.33,1)

def cad_up(direction):
    forward=Vector(direction).normalized()
    axis=Vector((0,0,1))
    axial=(axis-forward*axis.dot(forward)).normalized()
    across=forward.cross(axial)
    angle=math.radians(42)
    return axial*math.sin(angle)+across*math.cos(angle)

def edge_drawing(obj, thickness):
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    curve=bpy.data.curves.new(obj.name+' • feature edges','CURVE')
    curve.dimensions='3D'
    curve.bevel_depth=thickness
    curve.resolution_u=1
    curve.bevel_resolution=0
    for face in bm.faces:
        face.smooth=True
    for edge in bm.edges:
        angle=edge.calc_face_angle(0.0)
        edge.smooth=angle<.52
        if angle<.60 or not edge.is_manifold:
            continue
        spline=curve.splines.new('POLY')
        spline.points.add(1)
        for point,vert in zip(spline.points,edge.verts):
            point.co=(*vert.co,1)
    bm.to_mesh(obj.data)
    bm.free()
    lines=bpy.data.objects.new(curve.name,curve)
    bpy.context.collection.objects.link(lines)
    lines.parent=obj
    lines.color=INK
    return lines

def rim_markings(obj, legend, logo_file):
    # Topology is fixed to the native flange. The letters follow the two rim arcs.
    direction=(.73,-.69,-.90)
    up=cad_up(direction)
    right=up.cross(Vector(direction)).normalized()
    radial=Vector((up.y,-up.x,0)).normalized()
    if radial.dot(right)<0: radial=-radial
    theta=math.atan2(radial.y,radial.x)
    radius=16.25
    verts,faces=[],[]
    polygons=ET.parse(Path(logo_file)).getroot().iter('{http://www.w3.org/2000/svg}polygon')
    for poly in polygons:
        xy=[float(n) for n in poly.attrib['points'].replace(',',' ').split()]
        start=len(verts)
        for x,y in zip(xy[::2],xy[1::2]):
            a=theta+(x-6.88)*.55/radius
            r=radius+(1.945-y)*.55
            verts.append((r*math.cos(a),r*math.sin(a),-.025))
        faces.append(tuple(reversed(range(start,len(verts)))))
    data=bpy.data.meshes.new('NICE engraving')
    data.from_pydata(verts,[],faces)
    logo=bpy.data.objects.new('NICE • flange',data)
    bpy.context.collection.objects.link(logo)
    logo.parent=obj
    logo.color=ETCH
    marks=[logo]
    for i,letter in enumerate(legend):
        a=theta+math.pi+(i-(len(legend)-1)/2)*1.42/radius
        data=bpy.data.curves.new('Flange designation','FONT')
        data.body=letter
        data.size=2.55
        data.align_x='CENTER'
        data.align_y='CENTER'
        mark=bpy.data.objects.new(legend+' • '+str(i),data)
        bpy.context.collection.objects.link(mark)
        mark.parent=obj
        mark.location=(radius*math.cos(a),radius*math.sin(a),-.029)
        mark.rotation_euler=(math.pi,0,a+math.pi/2)
        mark.color=ETCH
        marks.append(mark)
    return marks

def apply_finishes(parts, aluminium, polished, bearings, fasteners):
    """Workbench material shading preserves hard black anodize and polished races."""
    cache={}
    def finish(rgb,metal,rough):
        key=(tuple(rgb),metal,rough)
        if key not in cache:
            mat=bpy.data.materials.new('CAD finish')
            mat.diffuse_color=rgb
            mat.metallic=metal
            mat.roughness=rough
            cache[key]=mat
        return cache[key]
    for obj in parts:
        if not hasattr(obj.data,'materials'): continue
        is_steel=obj in polished or obj in fasteners or obj in bearings
        mat=finish(obj.color,.22 if is_steel else .10 if obj in aluminium else .12,
                   .23 if is_steel else .39 if obj in aluminium else .5)
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    for obj in bearings:
        # The STEP has separate race and shield surfaces in a single STL.
        obj.data.materials.append(finish((.49,.48,.46,1),.28,.32))
        obj.data.materials.append(finish((.18,.15,.08,1),.24,.32))
        for face in obj.data.polygons:
            x,y,z=face.center
            radius=math.hypot(y,z)
            if abs(x)>1.45 and 7.13<radius<8.175:
                face.material_index=2 if 7.91<radius<8.04 else 1
    # Active screw colour changes frame to frame. Give each a distinct material.
    for obj in fasteners:
        obj.data.materials[0]=obj.data.materials[0].copy()
