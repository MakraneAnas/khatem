"""A picture of a .glb file from Khatem, as glazed tiles set by hand on a wall in daylight.

    blender -b --factory-startup -P tools/render.py -- pattern.glb picture.png [--view front|close] [--size 1600x1000] [--samples 160]

Needs Blender 4.2 or later. It uses the graphics card when Cycles can, and the processor otherwise.
"""
import argparse
import math
import random
import sys

import bpy
from mathutils import Euler, Matrix, Vector


def options():
    p = argparse.ArgumentParser(prog="render.py")
    p.add_argument("file"); p.add_argument("picture")
    p.add_argument("--view", choices=("front", "close"), default="front")
    p.add_argument("--size", default="1600x1000"); p.add_argument("--samples", type=int, default=160); p.add_argument("--seed", type=int, default=1)
    return p.parse_args(sys.argv[sys.argv.index("--") + 1:])


class Nodes:
    """A material's nodes, made and joined in one line each."""
    def __init__(self, material):
        material.use_nodes = True
        self.tree = material.node_tree; self.bsdf = self.tree.nodes["Principled BSDF"]

    def add(self, kind, out=0, op=None, **given):
        n = self.tree.nodes.new("ShaderNode" + kind)
        if op: n.operation = op
        for name, v in given.items():
            socket = n.inputs[int(name[1:])] if name[1:].isdigit() else n.inputs[name.replace("_", " ")]
            self.set(socket, v)
        return n.outputs[out]

    def set(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket): self.tree.links.new(v, socket)
        else: socket.default_value = v

    def noise(self, scale, detail=3.0):   # by place on the wall, so that two copies of a tile differ
        return self.add("TexNoise", out=0, Vector=self.add("NewGeometry", out="Position"), Scale=scale, Detail=detail)

    def bump(self, height, distance, strength):
        self.set(self.bsdf.inputs["Normal"], self.add("Bump", Height=height, Distance=distance, Strength=strength))


def glaze(material, tile):
    """Glass over clay: no two tiles of quite the same shade, pooled darker in places, a surface that isn't flat. `tile` is a tile's size."""
    k = Nodes(material); colour = tuple(k.bsdf.inputs["Base Color"].default_value)
    mine = k.add("ObjectInfo", out="Random")
    shade = k.add("Math", op="MULTIPLY_ADD", _0=mine, _1=.62, _2=.58)                                     # one tile to the next
    pooled = k.add("Math", op="MULTIPLY_ADD", _0=k.noise(1.6 / tile), _1=1.3, _2=.35)                       # inside a tile
    k.set(k.bsdf.inputs["Base Color"], k.add("HueSaturation", Hue=k.add("Math", op="MULTIPLY_ADD", _0=mine, _1=.024, _2=.488),
          Value=k.add("Math", op="MULTIPLY", _0=shade, _1=pooled), Color=colour))
    k.set(k.bsdf.inputs["Roughness"], k.add("Math", op="MULTIPLY_ADD", _0=k.noise(3 / tile), _1=.3, _2=.12))
    k.set(k.bsdf.inputs["Coat Weight"], 1.0); k.set(k.bsdf.inputs["Coat Roughness"], .05)
    k.bump(k.add("Math", op="MULTIPLY_ADD", _0=k.noise(2.2 / tile, 1.0), _1=1.0, _2=k.add("Math", op="MULTIPLY", _0=k.noise(24 / tile), _1=.012)), .09 * tile, .5)


def mortar(material, tile):
    k = Nodes(material); r, g, b, _ = k.bsdf.inputs["Base Color"].default_value
    k.set(k.bsdf.inputs["Base Color"], k.add("HueSaturation", Value=k.add("Math", op="MULTIPLY_ADD", _0=k.noise(6 / tile), _1=.5, _2=.65), Color=(r, g, b, 1)))
    k.set(k.bsdf.inputs["Roughness"], .95); k.bump(k.noise(40 / tile), .03 * tile, .6)


def look(at, aim, up):
    """The turn of a camera or a lamp at `at` that looks at `aim`, with `up` upwards."""
    z = (Vector(at) - Vector(aim)).normalized(); x = Vector(up).cross(z).normalized()
    return Matrix((x, z.cross(x), z)).transposed().to_euler()


def lamp(name, kind, power, aim, at, **more):
    data = bpy.data.lights.new(name, kind); data.energy = power
    for k, v in more.items(): setattr(data, k, v)
    ob = bpy.data.objects.new(name, data); bpy.context.collection.objects.link(ob)
    ob.location = at; ob.rotation_euler = look(at, aim, (0, 1, 0))


def main():
    o = options(); rng = random.Random(o.seed); wide, high = (int(v) for v in o.size.split("x"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=o.file)
    scene = bpy.context.scene; bpy.context.view_layer.update()
    root = next(ob for ob in scene.objects if ob.parent is None)
    bed = next(ob for ob in scene.objects if ob.type == "MESH" and ob.name.startswith("Bed"))
    tiles = [ob for ob in scene.objects if ob.type == "MESH" and ob is not bed]
    root.scale = [1 / max(bed.dimensions)] * 3; bpy.context.view_layer.update()   # the longer side becomes 1
    corners = [bed.matrix_world @ Vector(c) for c in bed.bound_box]
    x0, x1, y0, y1 = (f(c[i] for c in corners) for i in (0, 1) for f in (min, max)); w, h, mid = x1 - x0, y1 - y0, Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    top = max((ob.matrix_world @ Vector(c)).z for ob in tiles[:50] for c in ob.bound_box)
    tile = sorted(max(ob.dimensions) for ob in tiles)[len(tiles) // 2] * root.scale[0] if tiles else .05

    for ob in tiles:   # set by hand: each a little higher, lower or tilted, less for a long tile
        lean = math.radians(1.5) * min(1, tile / max(max(ob.dimensions) * root.scale[0], 1e-6))
        ob.rotation_mode = "XYZ"; ob.rotation_euler = Euler((rng.gauss(0, lean), rng.gauss(0, lean), 0))
        ob.location.z += rng.uniform(-.012, .012) * tile / root.scale[0]
    for m in {s.material for ob in tiles for s in ob.material_slots}: glaze(m, tile)
    for s in bed.material_slots: mortar(s.material, tile)

    cam = bpy.data.cameras.new("Camera"); eye = bpy.data.objects.new("Camera", cam); scene.collection.objects.link(eye); scene.camera = eye
    cam.clip_start, cam.clip_end = .001, 50; cam.sensor_width = 36
    if o.view == "front":   # nearly square on, and only the wall in the picture
        cam.lens = 70; long = max(wide, high) / 36; far = min(w / (wide / long), h / (high / long)) * 70 * .86
        aim, at = mid, mid + Vector((.10 * far, -.13 * far, far))
    else:   # near one side, looking across
        cam.lens = 60; aim, at = mid + Vector((-.02 * w, -.04 * h, 0)), mid + Vector((.10 * w, -.50, .46))
        cam.dof.use_dof = True; cam.dof.focus_distance = (aim - at).length; cam.dof.aperture_fstop = 2.4
    eye.location = at; eye.rotation_euler = look(at, aim + Vector((0, 0, top)), (0, 1, 0) if o.view == "front" else (0, 0, 1))

    # Late morning. The sun comes from the upper left. The glaze mirrors a window that stands where the eye's ray goes after
    # the wall, and covers part of it only: a tile set a degree off catches it or misses it.
    lamp("Sun", "SUN", 3.4, (0, 0, 0), (-1.0, .8, 1.1), angle=math.radians(1.0), color=(1, .91, .78))
    ray = (at - mid).normalized(); mirrored = Vector((-ray.x, -ray.y, ray.z)); shift = Vector((-.75, .75, 0)) if o.view == "front" else Vector((-.6, .5, 0))
    lamp("Window", "AREA", 7, mid, mid + mirrored * 2.6 + shift, shape="RECTANGLE", size=.8, size_y=1.2, color=(.90, .95, 1))
    world = bpy.data.worlds.new("Sky"); scene.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .68, .92, 1); world.node_tree.nodes["Background"].inputs[1].default_value = .32

    r = scene.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = wide, high; r.filepath = o.picture
    r.image_settings.file_format = "PNG" if o.picture.lower().endswith(".png") else "JPEG"; r.image_settings.quality = 92
    c = scene.cycles; c.samples = o.samples; c.use_denoising = True
    scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "AgX - Medium High Contrast"; scene.view_settings.exposure = .1
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try: prefs.compute_device_type = kind
        except TypeError: continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices: d.use = d.type == kind
            c.device = "GPU"; break
    bpy.ops.render.render(write_still=True)
    print(f"{o.picture}: {len(tiles)} tiles, {root.name}")


main()
