"""Frame the swept bounds of each shot. Tool shots pair an overview with a close-up."""
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector

WIDTH, HEIGHT = 960, 540
OVERVIEW, DETAIL = 356, 600  # a 4 px divider separates the two shots
PADDING = .06

def basis(direction, up):
    forward = Vector(direction).normalized()
    right = Vector(up).cross(forward).normalized()
    vertical = forward.cross(right)
    return Matrix((right, vertical, forward)).transposed()

def projected_bounds(subjects, corners, rotation):
    axes = np.asarray(rotation)[:, :2]
    low, high = np.full(2,np.inf), np.full(2,-np.inf)
    for obj in subjects:
        if obj.hide_render:
            continue
        world = Matrix.LocRotScale(obj.location,obj.rotation_euler,obj.scale)
        projected = corners[obj] @ (np.asarray(world).T[:, :3] @ axes)
        low = np.minimum(low,projected.min(axis=0))
        high = np.maximum(high,projected.max(axis=0))
    if not np.isfinite(low).all():
        raise ValueError("Shot has no visible subjects")
    return np.array([low,high])

def render_sequence(scene, camera, parts, pose, shot, view, detail, length, fps, directory, samples):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    bpy.context.view_layer.update()
    corners = {obj: np.array([(*point,1.) for point in obj.bound_box]) for obj in parts}
    limits = {}

    def panels(name,t):
        close = detail(name)
        yield 'main',OVERVIEW if close else WIDTH,basis(*view(name,t)),parts
        if close:
            direction,up,subjects = close
            yield 'detail',DETAIL,basis(direction,up),subjects

    # Accumulate envelopes before the first render. Keep a stable composition until
    # the next editorial cut, including when a long screw or the pliers enter late.
    for frame in range(length):
        t = frame/fps
        pose(t)
        name = shot(t)
        for panel,_,rotation,subjects in panels(name,t):
            bounds = projected_bounds(subjects,corners,rotation)
            key = (name,panel)
            if key not in limits:
                limits[key] = bounds
            else:
                limits[key][0] = np.minimum(limits[key][0],bounds[0])
                limits[key][1] = np.maximum(limits[key][1],bounds[1])

    for frame in samples or range(length):
        t = frame/fps
        pose(t)
        name = shot(t)
        for panel,width,rotation,_ in panels(name,t):
            low,high = limits[name,panel]
            center = (low+high)/2
            extent = high-low
            camera.location = rotation @ Vector((*center,300))
            camera.rotation_euler = rotation.to_euler()
            camera.data.ortho_scale = max(extent[0],extent[1]*width/HEIGHT)/(1-2*PADDING)
            scene.render.resolution_x,scene.render.resolution_y = width,HEIGHT
            scene.render.filepath=str(directory/f'{frame:04}-{panel}.png')
            bpy.ops.render.render(write_still=True)
