import bpy
import os
import sys
import json
import math
from mathutils import Vector

root = os.path.abspath(sys.argv[sys.argv.index("--")+1])
scene = bpy.context.scene
rig = bpy.data.objects.get("Elytra_Rig2D")

if rig is None:
    raise RuntimeError("Rig not found")

print("[1/10] RECUPERANDO ANIMACIONES")

actions = [
    a for a in bpy.data.actions
    if a.name.startswith("ELYTRA_2D_")
]

rig.animation_data_create()

for track in rig.animation_data.nla_tracks:
    track.mute = True

rig.animation_data.action = None

for pb in rig.pose.bones:
    pb.rotation_euler = (0,0,0)
    pb.location = (0,0,0)

scene.update()

print("[2/10] CARGANDO PIEZAS")

parts = os.path.join(
    root,"characters","Elytra","parts"
)

library = os.path.join(
    root,"characters","Elytra","library"
)

# Posicion, altura y profundidad iniciales.
# Coordenadas orientativas para montaje frontal.

specs = [
    ("hair_back","hair_back",0,1.45,.78,.08),
    ("skirt_back","skirt_back",0,.60,.83,.06),
    ("pelvis","pelvis",0,.91,.27,.02),
    ("torso","chest",0,1.29,.49,0),
    ("head","head",0,1.73,.29,-.03),
    ("hair_front","head",0,1.77,.36,-.06),
    ("skirt_front","skirt_front",0,.76,.43,-.04),
    ("hand_left","hand_L",.35,.88,.14,-.03),
    ("hand_right","hand_R",-.35,.88,.14,-.03),
    ("foot_left","foot_L",.13,.21,.34,-.02),
    ("foot_right","foot_R",-.13,.21,.34,-.02)
]

created = []
missing = []

print("[3/10] CONSTRUYENDO MALLAS UV")

def create_part(name,bone,x,z,height,depth,path,flip=False):

    if not os.path.isfile(path):
        missing.append(name)
        return

    if bone not in rig.data.bones:
        missing.append(name)
        return

    old = bpy.data.objects.get("ART_"+name)

    if old:
        bpy.data.objects.remove(old,do_unlink=True)

    image = bpy.data.images.load(path,check_existing=True)
    image.pack()

    width = height*float(image.size[0])/max(image.size[1],1)

    verts = []
    faces = []
    n = 8

    for j in range(n+1):
        for i in range(n+1):
            verts.append((
                x+(i/float(n)-.5)*width,
                depth,
                z+(j/float(n)-.5)*height
            ))

    for j in range(n):
        for i in range(n):
            a = j*(n+1)+i
            faces.append((a,a+1,a+n+2,a+n+1))

    mesh = bpy.data.meshes.new("ART_"+name+"_Mesh")
    mesh.from_pydata(verts,[],faces)
    mesh.update()

    obj = bpy.data.objects.new("ART_"+name,mesh)
    scene.objects.link(obj)

    mesh.uv_textures.new(name="UVMap"); uv = mesh.uv_layers.active

    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            u = (vi%(n+1))/float(n)
            v = (vi//(n+1))/float(n)

            if flip:
                u = 1-u

            uv.data[li].uv = (u,v)

    mat = bpy.data.materials.new("ART_"+name+"_Material")
    mat.use_shadeless = True
    mat.use_transparency = True
    mat.transparency_method = "Z_TRANSPARENCY"
    mat.alpha = 0.0

    tex = bpy.data.textures.new(
        "ART_"+name+"_Texture",type="IMAGE"
    )

    tex.image = image
    tex.use_alpha = True

    slot = mat.texture_slots.add()
    slot.texture = tex
    slot.texture_coords = "UV"
    slot.use_map_color_diffuse = True
    slot.use_map_alpha = True
    slot.alpha_factor = 1.0

    mesh.materials.append(mat)

    print("IMPORTADO:",name)

    group = obj.vertex_groups.new(name=bone)
    group.add(list(range(len(verts))),1.0,"REPLACE")

    mod = obj.modifiers.new("Rig2D","ARMATURE")
    mod.object = rig
    mod.use_vertex_groups = True

    obj.parent = rig

    created.append({
        "name":name,
        "bone":bone,
        "vertices":len(verts),
        "source":os.path.basename(path)
    })

print("[4/10] VINCULACION AL ESQUELETO")

for name,bone,x,z,h,d in specs:

    create_part(
        name,bone,x,z,h,d,
        os.path.join(parts,name+".png")
    )

print("[5/10] MANGAS Y PROTECTORES")

for side,sign in [("L",1),("R",-1)]:

    create_part(
        "sleeve_"+side,
        "upper_arm_"+side,
        sign*.245,1.31,.29,-.025,
        os.path.join(library,"sleeve_original.png"),
        flip=(side=="R")
    )

    create_part(
        "guard_"+side,
        "forearm_"+side,
        sign*.31,1.06,.24,-.025,
        os.path.join(library,"arm_guard.png"),
        flip=(side=="R")
    )

print("[6/10] CORRECCION DE EJES 2D")

corrected = []

# Los huesos se encuentran en XZ.
# Su eje local Z es perpendicular al plano.

for action in actions:

    for fc in list(action.fcurves):

        if not fc.data_path.endswith("rotation_euler"):
            continue

        if fc.array_index != 0:
            continue

        target = action.fcurves.find(
            fc.data_path,index=2
        )

        if target is None:
            target = action.fcurves.new(
                fc.data_path,index=2
            )

        while len(target.keyframe_points):
            target.keyframe_points.remove(
                target.keyframe_points[0]
            )

        for kp in fc.keyframe_points:

            new = target.keyframe_points.insert(
                kp.co.x,kp.co.y
            )

            new.interpolation = "CONSTANT"
            kp.co.y = 0.0

        target.update()
        fc.update()

    corrected.append(action.name)

print("[7/10] CONTROLES SECUNDARIOS")

for name in [
    "hair_back","hair_back_tip",
    "hair_L","hair_R",
    "hair_tip_L","hair_tip_R",
    "skirt_front","skirt_back"
]:

    pb = rig.pose.bones.get(name)

    if pb is None:
        continue

    for c in pb.constraints:

        if c.type == "LIMIT_ROTATION":
            c.use_limit_y = False
            c.use_limit_z = True
            c.min_z = -.65
            c.max_z = .65

print("[8/10] ACTIVANDO CAMINATA")

walk = bpy.data.actions.get("ELYTRA_2D_Walk")

if walk:
    rig.animation_data.action = walk
    scene.frame_start = 1
    scene.frame_end = 17

scene.render.fps = 24

print("[9/10] VALIDACION DE MALLAS")

scene.frame_set(1)
scene.update()

before = {}

for item in created:

    obj = bpy.data.objects["ART_"+item["name"]]

    evaluated = obj.to_mesh(scene,True,"PREVIEW")

    before[obj.name] = [
        v.co.copy() for v in evaluated.vertices
    ]

    bpy.data.meshes.remove(evaluated)

scene.frame_set(5)
scene.update()

moving = []

for name,positions in before.items():

    obj = bpy.data.objects[name]
    evaluated = obj.to_mesh(scene,True,"PREVIEW")

    displacement = max(
        [(v.co-p).length
         for v,p in zip(evaluated.vertices,positions)]
        or [0]
    )

    if displacement > .0001:
        moving.append(name)

    bpy.data.meshes.remove(evaluated)

scene.frame_set(1)

# Mostrar texturas en el visor de Blender.

for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            for space in area.spaces:
                if space.type == "VIEW_3D":
                    space.viewport_shade = "TEXTURED"
                    space.region_3d.view_perspective = "CAMERA"

print("[10/10] GUARDADO Y REPORTE")

report = {
    "bones":len(rig.data.bones),
    "meshes_created":len(created),
    "parts":created,
    "missing_files":missing,
    "moving_meshes":moving,
    "animations_preserved":corrected,
    "visual_validated":False,
    "anatomical_alignment_validated":False,
    "production_ready":False,
    "video_generated":False
}

destination = os.path.join(
    root,"exports","blender",
    "Elytra_Rig2D_V3.blend"
)

bpy.ops.wm.save_as_mainfile(filepath=destination)

with open(
    os.path.join(root,"reports","rig_v3.json"),
    "w",encoding="utf-8"
) as f:
    json.dump(report,f,indent=2)

print(json.dumps(report,indent=2))


