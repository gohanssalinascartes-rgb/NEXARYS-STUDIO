import bpy
import os
import sys
import json
import traceback

from mathutils import Vector

root, studio = sys.argv[
    sys.argv.index("--") + 1:
][:2]

scene = bpy.context.scene

report = {
    "blender": bpy.app.version_string,
    "source": os.path.basename(bpy.data.filepath),
    "video_generated": False,
    "engines": {},
    "characters": [],
    "actions": [],
    "errors": [],
    "tests": {}
}

def save_report():
    path = os.path.join(
        studio, "review", "blender_report.json"
    )

    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

try:

    # Native Blender capabilities.

    capabilities = [
        "ARMATURE",
        "CLOTH",
        "COLLISION",
        "SOFT_BODY",
        "SUBSURF",
        "SHRINKWRAP",
        "DATA_TRANSFER",
        "SOLIDIFY"
    ]

    available = set(
        item.identifier
        for item in
        bpy.types.Modifier.bl_rna.properties[
            "type"
        ].enum_items
    )

    for name in capabilities:
        report["engines"][name] = (
            name in available
        )

    # Enable bundled Rigify if available.

    try:
        bpy.ops.wm.addon_enable(
            module="rigify"
        )
        report["engines"]["rigify"] = True
    except Exception:
        report["engines"]["rigify"] = False

    # Original Blender animation and physics.

    scene.render.fps = 24
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.use_sequencer = False

    scene.render.engine = "BLENDER_RENDER"
    scene.render.use_freestyle = True

    report["engines"]["freestyle"] = True
    report["engines"]["grease_pencil_legacy"] = (
        hasattr(bpy.data, "grease_pencil")
    )

    # Preserve all original animation actions.

    for action in bpy.data.actions:

        action.use_fake_user = True

        report["actions"].append({
            "name": action.name,
            "channels": len(action.fcurves),
            "range": list(action.frame_range)
        })

    # Inspect existing characters.

    rigs = [
        o for o in scene.objects
        if o.type == "ARMATURE"
    ]

    for rig in rigs:

        meshes = [
            o for o in scene.objects
            if o.type == "MESH"
            and o.find_armature() == rig
        ]

        character = {
            "rig": rig.name,
            "bones": len(rig.data.bones),
            "meshes": [],
            "facial_keys": [],
            "constraints": []
        }

        for bone in rig.pose.bones:
            for constraint in bone.constraints:
                character["constraints"].append({
                    "bone": bone.name,
                    "type": constraint.type
                })

        for obj in meshes:

            keys = obj.data.shape_keys

            names = [
                k.name for k in keys.key_blocks
            ] if keys else []

            character["meshes"].append({
                "name": obj.name,
                "vertices": len(obj.data.vertices),
                "uv_maps": [
                    uv.name for uv in obj.data.uv_layers
                ],
                "modifiers": [
                    m.type for m in obj.modifiers
                ],
                "shape_keys": names
            })

            if any(
                token in key.lower()
                for key in names
                for token in (
                    "mouth", "viseme", "blink",
                    "smile", "jaw", "brow"
                )
            ):
                character["facial_keys"].append({
                    "object": obj.name,
                    "keys": names
                })

        report["characters"].append(character)

    # Use the corrected walking action only.

    rig = bpy.data.objects.get(
        "Elytra_Esqueleto"
    )

    action = bpy.data.actions.get(
        "V12_Caminar_Corregido"
    )

    if rig and action:

        rig.animation_data_create()

        for track in rig.animation_data.nla_tracks:
            track.mute = True

        rig.animation_data.action = action

        scene.frame_start = int(
            action.frame_range[0]
        )

        scene.frame_end = int(
            action.frame_range[1]
        )

        scene.frame_set(scene.frame_start)

        report["tests"]["walk_selected"] = (
            action.name
        )

    # Check actual bone motion.

    if rig and action:

        scene.frame_set(scene.frame_start)

        first = {
            b.name: b.matrix.copy()
            for b in rig.pose.bones
        }

        scene.frame_set(
            (scene.frame_start +
             scene.frame_end) // 2
        )

        changed = []

        for bone in rig.pose.bones:

            before = first[bone.name]

            delta = max(
                abs(
                    bone.matrix[r][c] -
                    before[r][c]
                )
                for r in range(4)
                for c in range(4)
            )

            if delta > 0.00001:
                changed.append(bone.name)

        report["tests"]["moving_bones"] = changed

    # Missing original textures.

    report["missing_textures"] = []

    for img in bpy.data.images:

        if img.source == "FILE":
            if not img.packed_file:

                path = bpy.path.abspath(
                    img.filepath
                )

                if not os.path.isfile(path):
                    report[
                        "missing_textures"
                    ].append(img.name)

    # Save independent production copy.

    bpy.ops.wm.save_as_mainfile(
        filepath=os.path.join(
            studio, "characters",
            "Elytra_Production.blend"
        )
    )

    report["status"] = "inspection_completed"

except Exception:

    report["errors"].append(
        traceback.format_exc()
    )

    report["status"] = "failed"

finally:
    save_report()

if report["status"] == "failed":
    sys.exit(1)
