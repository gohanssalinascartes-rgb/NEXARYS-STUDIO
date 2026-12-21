import bpy
import os
import json
import math
import sys

from mathutils import Vector

args = sys.argv[sys.argv.index("--")+1]
root = os.path.abspath(args[0])

bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene
scene.render.fps = 24
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = 50
scene.render.threads_mode = 'FIXED'
scene.render.threads = 2

armature = bpy.data.armatures.new("Elytra_2D_Skeleton")
rig = bpy.data.objects.new("Elytra_Rig2D", armature)
scene.objects.link(rig)
scene.objects.active = rig
rig.select = True
rig.show_x_ray = True

bpy.ops.object.mode_set(mode='EDIT')

def bone(name, head, tail, parent=None, deform=True):
    b = armature.edit_bones.new(name)
    b.head = head
    b.tail = tail
    b.use_deform = deform

    if parent:
        b.parent = armature.edit_bones[parent]

    return b

bone("root",(0,0,0),(0,0,.2),deform=False)
bone("pelvis",(0,0,.92),(0,0,1.05),"root")
bone("spine",(0,0,1.05),(0,0,1.28),"pelvis")
bone("chest",(0,0,1.28),(0,0,1.48),"spine")
bone("neck",(0,0,1.48),(0,0,1.60),"chest")
bone("head",(0,0,1.60),(0,0,1.86),"neck")
bone("jaw",(0,0,1.67),(0,0,1.61),"head")
bone("hair_back",(0,0,1.85),(0,0,1.38),"head")
bone("hair_back_tip",(0,0,1.38),(0,0,.95),"hair_back")
bone("skirt_front",(0,0,.92),(0,0,.56),"pelvis")
bone("skirt_back",(0,0,.92),(0,0,.56),"pelvis")

for side, s in [("L",1),("R",-1)]:

    bone("shoulder_"+side,
         (0,0,1.47),(s*.20,0,1.43),"chest")

    bone("upper_arm_"+side,
         (s*.20,0,1.43),(s*.29,0,1.18),
         "shoulder_"+side)

    bone("forearm_"+side,
         (s*.29,0,1.18),(s*.33,0,.95),
         "upper_arm_"+side)

    bone("hand_"+side,
         (s*.33,0,.95),(s*.35,0,.82),
         "forearm_"+side)

    bone("thigh_"+side,
         (s*.10,0,.92),(s*.12,0,.48),"pelvis")

    bone("shin_"+side,
         (s*.12,0,.48),(s*.12,0,.10),
         "thigh_"+side)

    bone("foot_"+side,
         (s*.12,0,.10),(s*.20,0,.035),
         "shin_"+side)

    bone("toe_"+side,
         (s*.20,0,.035),(s*.26,0,.035),
         "foot_"+side)

    bone("hair_"+side,
         (s*.12,0,1.80),(s*.20,0,1.35),"head")

    bone("hair_tip_"+side,
         (s*.20,0,1.35),(s*.22,0,.94),
         "hair_"+side)

    bone("eye_"+side,
         (s*.055,0,1.76),(s*.055,0,1.79),
         "head")

    bone("IK_hand_"+side,
         (s*.33,0,.95),(s*.33,0,1.08),
         "root",False)

    bone("IK_foot_"+side,
         (s*.12,0,.10),(s*.12,0,.23),
         "root",False)

    bone("pole_arm_"+side,
         (s*.65,0,1.18),(s*.65,0,1.28),
         "root",False)

    bone("pole_leg_"+side,
         (s*.55,0,.48),(s*.55,0,.58),
         "root",False)

bpy.ops.object.mode_set(mode='POSE')

print("[5/10] CINEMATICA Y RESTRICCIONES")

constraints = []

for side in ["L","R"]:

    for name,target,pole in [
        ("forearm_"+side,"IK_hand_"+side,"pole_arm_"+side),
        ("shin_"+side,"IK_foot_"+side,"pole_leg_"+side)
    ]:
        pb = rig.pose.bones[name]
        c = pb.constraints.new("IK")
        c.target = rig
        c.subtarget = target
        c.pole_target = rig
        c.pole_subtarget = pole
        c.chain_count = 2
        c.use_stretch = False

        # FK activo inicialmente; IK configurable.
        c.influence = 0.0

        constraints.append({
            "bone": name,
            "type": "IK",
            "target": target,
            "influence": c.influence
        })

for pb in rig.pose.bones:
    pb.rotation_mode = 'XYZ'

    if pb.bone.use_deform:
        pb.lock_scale = (True,True,True)

bpy.ops.object.mode_set(mode='OBJECT')

print("[6/10] MALLAS Y VINCULACION")

manifest_path = os.path.join(
    root,"characters","Elytra","manifest.json"
)

with open(manifest_path,encoding="utf-8") as f:
    manifest = json.load(f)

imported = []
pending = []

def import_part(entry):

    name = entry["name"]
    bone_name = entry["bone"]

    path = os.path.join(
        root,"characters","Elytra",entry["file"]
    )

    if not os.path.isfile(path):
        pending.append(name)
        return

    if bone_name not in rig.pose.bones:
        pending.append(name)
        return

    image = bpy.data.images.load(path)
    image.pack()

    b = armature.bones[bone_name]

    center = (b.head_local+b.tail_local)*.5
    length = max(b.length,.05)

    # Escala inicial orientativa.
    height = length*1.4
    width = height*float(image.size[0])/max(image.size[1],1)

    verts = []
    faces = []
    divisions = 8

    depth = -.002*(len(imported)+1)

    for y in range(divisions+1):
        for x in range(divisions+1):
            verts.append((
                center.x+(x/float(divisions)-.5)*width,
                depth,
                center.z+(y/float(divisions)-.5)*height
            ))

    for y in range(divisions):
        for x in range(divisions):
            a = y*(divisions+1)+x
            faces.append((
                a,a+1,a+divisions+2,a+divisions+1
            ))

    mesh = bpy.data.meshes.new(name+"_Mesh")
    mesh.from_pydata(verts,[],faces)
    mesh.update()

    obj = bpy.data.objects.new(name,mesh)
    scene.objects.link(obj)

    mesh.uv_textures.new(name="UVMap"); uv = mesh.uv_layers.active

    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            x = vi%(divisions+1)
            y = vi//(divisions+1)
            uv.data[li].uv = (
                x/float(divisions),
                y/float(divisions)
            )

    material = bpy.data.materials.new(name+"_Material")
    material.use_shadeless = True
    material.use_transparency = True
    material.alpha = 0.0
    material.transparency_method = 'Z_TRANSPARENCY'

    texture = bpy.data.textures.new(name+"_Texture",type='IMAGE')
    texture.image = image
    texture.use_alpha = True

    slot = material.texture_slots.add()
    slot.texture = texture
    slot.texture_coords = 'UV'
    slot.use_map_color_diffuse = True
    slot.use_map_alpha = True

    obj.data.materials.append(material)

    group = obj.vertex_groups.new(name=bone_name)
    group.add(list(range(len(verts))),1.0,'REPLACE')

    modifier = obj.modifiers.new("SkeletalDeformation",'ARMATURE')
    modifier.object = rig
    modifier.use_vertex_groups = True

    obj.parent = rig

    imported.append({
        "name": name,
        "bone": bone_name,
        "vertices": len(verts),
        "weighting": "single_bone_initial"
    })

for entry in manifest:
    import_part(entry)

print("[7/10] CONTROLES FACIALES")

for prop,value in [
    ("blink_L",0.0),
    ("blink_R",0.0),
    ("mouth_open",0.0),
    ("smile",0.0),
    ("anger",0.0),
    ("surprise",0.0)
]:
    rig[prop] = value

# Control inicial de apertura de mandibula.
jaw = rig.pose.bones["jaw"]

driver = jaw.driver_add("rotation_euler",1).driver
driver.type = 'SCRIPTED'

var = driver.variables.new()
var.name = "opening"
var.type = 'SINGLE_PROP'
var.targets[0].id = rig
var.targets[0].data_path = '["mouth_open"]'

driver.expression = "opening*0.30"

print("[8/10] CABELLO Y VESTUARIO")

secondary = []

for name in [
    "hair_L","hair_R",
    "hair_tip_L","hair_tip_R",
    "hair_back","hair_back_tip",
    "skirt_front","skirt_back"
]:
    pb = rig.pose.bones[name]

    c = pb.constraints.new("LIMIT_ROTATION")
    c.owner_space = 'LOCAL'
    c.use_limit_y = True
    c.min_y = -.65
    c.max_y = .65

    secondary.append(name)

print("[9/10] ESCENA DE PRODUCCION BLENDER")

camera_data = bpy.data.cameras.new("AnimeCamera")
camera = bpy.data.objects.new("AnimeCamera",camera_data)

scene.objects.link(camera)
camera.location = (0,-6,.95)

direction = Vector((0,0,.95))-camera.location
camera.rotation_euler = direction.to_track_quat('-Z','Y').to_euler()

camera_data.type = 'ORTHO'
camera_data.ortho_scale = 2.2
scene.camera = camera

scene.frame_start = 1
scene.frame_end = 48

scene.objects.active = rig

for obj in scene.objects:
    obj.select = False

rig.select = True

print("[10/10] VALIDACION TECNICA")

scene.update()

test_bone = rig.pose.bones["forearm_L"]
before = test_bone.matrix.copy()

test_bone.rotation_euler[1] = .3
scene.update()

after = test_bone.matrix.copy()

movement = sum(
    abs(after[r][c]-before[r][c])
    for r in range(4)
    for c in range(4)
)

test_bone.rotation_euler[1] = 0
scene.update()

report = {
    "engine": "Blender",
    "version": bpy.app.version_string,
    "bones": len(armature.bones),
    "ik_constraints": constraints,
    "imported_parts": imported,
    "missing_parts": pending,
    "secondary_controls": secondary,
    "bone_motion_test": movement > 0.0001,
    "facial_controls_created": True,
    "facial_artwork_validated": False,
    "smooth_weighting_validated": False,
    "visual_alignment_validated": False,
    "synfig_export_validated": False,
    "video_generated": False,
    "production_ready": False
}

destination = os.path.join(
    root,"exports","blender","Elytra_Rig2D.blend"
)

bpy.ops.wm.save_as_mainfile(filepath=destination)

with open(
    os.path.join(root,"reports","blender_stage1.json"),
    "w",encoding="utf-8"
) as f:
    json.dump(report,f,indent=2)

print(json.dumps(report,indent=2))
print("NEXARYS RIG2D STAGE 1 COMPLETED")

