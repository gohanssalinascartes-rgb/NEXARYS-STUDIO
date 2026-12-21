import bpy
import os
import sys
import json

from mathutils import Vector

args = sys.argv[
    sys.argv.index("--") + 1:
]

manifest_path, destination = args[:2]

with open(manifest_path, encoding="utf-8") as f:
    manifest = json.load(f)

base = os.path.dirname(manifest_path)

parts = manifest["parts"]
bones = manifest["bones"]

if not parts or not bones:
    raise RuntimeError(
        "Real character artwork is required"
    )

# Validate all original assets before import.

for part in parts:

    path = os.path.join(base, part["image"])

    if not os.path.isfile(path):
        raise RuntimeError(
            "Missing original artwork: " + path
        )

    if part["bone"] not in bones:
        raise RuntimeError(
            "Unknown bone: " + part["bone"]
        )

bpy.ops.wm.read_factory_settings(
    use_empty=True
)

scene = bpy.context.scene

armature = bpy.data.armatures.new(
    "Anime2D_Skeleton"
)

rig = bpy.data.objects.new(
    "Anime2D_Rig", armature
)

scene.objects.link(rig)

scene.objects.active = rig
rig.select = True

bpy.ops.object.mode_set(mode="EDIT")

for name, data in bones.items():

    bone = armature.edit_bones.new(name)

    bone.head = Vector(data["head"])
    bone.tail = Vector(data["tail"])

for name, data in bones.items():

    parent = data.get("parent")

    if parent:
        armature.edit_bones[name].parent = (
            armature.edit_bones[parent]
        )

bpy.ops.object.mode_set(mode="OBJECT")

for part in parts:

    path = os.path.join(base, part["image"])

    image = bpy.data.images.load(
        path, check_existing=True
    )

    width = float(part["width"])
    height = float(part["height"])

    x, y, z = part["position"]

    vertices = [
        (-width/2, 0, -height/2),
        ( width/2, 0, -height/2),
        ( width/2, 0,  height/2),
        (-width/2, 0,  height/2)
    ]

    mesh = bpy.data.meshes.new(
        part["name"]
    )

    mesh.from_pydata(
        vertices, [], [(0,1,2,3)]
    )

    mesh.update()

    obj = bpy.data.objects.new(
        part["name"], mesh
    )

    scene.objects.link(obj)

    obj.location = (x,y,z)

    uv = mesh.uv_layers.new(
        name="ArtworkUV"
    )

    coords = [
        (0,0),(1,0),(1,1),(0,1)
    ]

    for i, coord in enumerate(coords):
        uv.data[i].uv = coord

    material = bpy.data.materials.new(
        part["name"] + "_Material"
    )

    material.use_shadeless = True
    material.use_transparency = True
    material.alpha = 0
    material.transparency_method = "Z_TRANSPARENCY"

    texture = bpy.data.textures.new(
        part["name"] + "_Texture",
        type="IMAGE"
    )

    texture.image = image
    texture.use_alpha = True

    slot = material.texture_slots.add()
    slot.texture = texture
    slot.texture_coords = "UV"
    slot.use_map_color_diffuse = True
    slot.use_map_alpha = True

    mesh.materials.append(material)

    group = obj.vertex_groups.new(
        name=part["bone"]
    )

    group.add(
        [0,1,2,3], 1.0, "REPLACE"
    )

    modifier = obj.modifiers.new(
        "NativeArmature", "ARMATURE"
    )

    modifier.object = rig

    image.pack()

scene.render.engine = "BLENDER_RENDER"
scene.render.fps = 24

camera_data = bpy.data.cameras.new(
    "Anime2D_Camera"
)

camera = bpy.data.objects.new(
    "Anime2D_Camera", camera_data
)

scene.objects.link(camera)

camera.location = (0,-10,1)

camera.rotation_euler = (
    Vector((0,0,1)) - camera.location
).to_track_quat("-Z","Y").to_euler()

camera_data.type = "ORTHO"
camera_data.ortho_scale = float(
    manifest.get("camera_scale", 3)
)

scene.camera = camera

scene.render.resolution_x = 1280
scene.render.resolution_y = 720

bpy.ops.wm.save_as_mainfile(
    filepath=destination
)
