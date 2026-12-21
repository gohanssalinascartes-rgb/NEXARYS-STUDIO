import bpy
import json
import math
import os
import sys

root = sys.argv[sys.argv.index("--")+1]

scene = bpy.context.scene
rig = bpy.data.objects.get("Elytra_Rig2D")

if rig is None:
    raise RuntimeError("Rig not found")

rig.animation_data_create()

print("[16/20] CORRECCION DE CONTROLES")

jaw = rig.pose.bones.get("jaw")

if jaw:
    jaw.driver_remove("rotation_euler",1)

# Rotacion perpendicular al plano XZ.
# Se conserva FK durante las pruebas.
for pb in rig.pose.bones:
    pb.rotation_mode = "XYZ"

def reset_pose():
    for pb in rig.pose.bones:
        pb.rotation_euler = (0,0,0)
        pb.location = (0,0,0)
        pb.scale = (1,1,1)

print("[17/20] BIBLIOTECA DE MOVIMIENTO")

def rotate(name,angle,frame):
    pb = rig.pose.bones.get(name)

    if pb:
        pb.rotation_euler[0] = angle
        pb.keyframe_insert(
            data_path="rotation_euler",
            frame=frame,
            group=name
        )

def create_action(name,length,kind):

    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    rig.animation_data.action = action

    reset_pose()

    for frame in range(1,length+1,2):

        phase = (
            (frame-1)/float(length-1)
        )*2*math.pi

        wave = math.sin(phase)

        if kind in ["walk","run"]:

            strength = .30 if kind=="walk" else .55

            for side,sign in [("L",1),("R",-1)]:

                stride = wave*sign

                rotate(
                    "thigh_"+side,
                    stride*strength,frame
                )

                rotate(
                    "shin_"+side,
                    max(0,-stride)*strength,frame
                )

                rotate(
                    "upper_arm_"+side,
                    -stride*strength*.65,frame
                )

                rotate(
                    "forearm_"+side,
                    .10+max(0,stride)*.20,frame
                )

        elif kind=="idle":

            rotate("chest",wave*.025,frame)
            rotate("head",wave*.015,frame)

        elif kind=="jump":

            lift = max(0,math.sin(phase*.5))

            pelvis = rig.pose.bones["pelvis"]
            pelvis.location.y = lift*.18

            pelvis.keyframe_insert(
                data_path="location",frame=frame
            )

            for side in ["L","R"]:
                rotate("thigh_"+side,lift*.30,frame)
                rotate("shin_"+side,-lift*.40,frame)

        elif kind=="attack":

            rotate("upper_arm_R",wave*.85,frame)
            rotate("forearm_R",wave*.45,frame)
            rotate("chest",wave*.15,frame)

        elif kind=="talk":

            rotate("head",wave*.06,frame)
            rotate("jaw",abs(wave)*.15,frame)

        for side,sign in [("L",1),("R",-1)]:

            rotate(
                "hair_"+side,
                math.sin(phase-.4)*.07*sign,
                frame
            )

            rotate(
                "hair_tip_"+side,
                math.sin(phase-.8)*.10*sign,
                frame
            )

        rotate("skirt_front",wave*.045,frame)
        rotate("skirt_back",-wave*.045,frame)

    for fc in action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"

    return action

actions = []

for name,length,kind in [
    ("ELYTRA_2D_Idle",49,"idle"),
    ("ELYTRA_2D_Walk",17,"walk"),
    ("ELYTRA_2D_Run",13,"run"),
    ("ELYTRA_2D_Jump",25,"jump"),
    ("ELYTRA_2D_Attack",25,"attack"),
    ("ELYTRA_2D_Talk",49,"talk")
]:
    actions.append(
        create_action(name,length,kind)
    )

print("[18/20] EXPOSICIONES Y TRANSICIONES")

rig.animation_data.action = None
reset_pose()

track = rig.animation_data.nla_tracks.new()
track.name = "NEXARYS_2D_Preview"

cursor = 1

for action in actions[:3]:

    strip = track.strips.new(
        action.name,cursor,action
    )

    strip.blend_type = "REPLACE"
    strip.extrapolation = "NOTHING"

    cursor = int(strip.frame_end)+1

scene.frame_start = 1
scene.frame_end = cursor-1
scene.render.fps = 24
scene.frame_set(1)

print("[19/20] VALIDACION DE MOVIMIENTO")

meshes = [
    obj for obj in scene.objects
    if obj.type=="MESH"
]

tests = []

for action in actions:

    tests.append({
        "action": action.name,
        "channels": len(action.fcurves),
        "frame_range": list(action.frame_range),
        "keyframes": sum(
            len(fc.keyframe_points)
            for fc in action.fcurves
        ),
        "visual_validated": False
    })

report = {
    "bones": len(rig.data.bones),
    "meshes": len(meshes),
    "animations": tests,
    "fps": 24,
    "exposure": 2,
    "motion_type": "procedural skeletal prototype",
    "visual_alignment_validated": False,
    "lip_sync_validated": False,
    "smooth_deformation_validated": False,
    "synfig_export_validated": False,
    "opentoonz_export_validated": False,
    "qwen_planner_integrated": False,
    "production_ready": False,
    "video_generated": False
}

destination = os.path.join(
    root,"exports","blender",
    "Elytra_Rig2D_Stage2.blend"
)

bpy.ops.wm.save_as_mainfile(
    filepath=destination
)

with open(
    os.path.join(root,"reports","stage2.json"),
    "w",encoding="utf-8"
) as f:
    json.dump(report,f,indent=2)

print(json.dumps(report,indent=2))
