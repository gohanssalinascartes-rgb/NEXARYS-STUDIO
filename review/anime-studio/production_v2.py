import bpy
import os
import sys
import json
import re
import traceback

root, studio = sys.argv[sys.argv.index("--")+1:][:2]
scene = bpy.context.scene

report = {
    "status": "started",
    "video_generated": False,
    "textures_recovered": [],
    "textures_missing": [],
    "textures_ambiguous": [],
    "actions": [],
    "errors": []
}

def write_json(path, data):
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(temporary, path)

try:
    scene.render.fps = 24
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2

    # Recover original textures.

    index = {}

    for folder in ("assets", "tools"):
        for path, dirs, files in os.walk(
            os.path.join(root, folder)
        ):
            dirs[:] = [
                d for d in dirs
                if d not in (".git", "__pycache__")
            ]

            for name in files:
                if name.lower().endswith(
                    (".png", ".jpg", ".jpeg",
                     ".tga", ".dds", ".bmp")
                ):
                    index.setdefault(
                        name.lower(), []
                    ).append(os.path.join(path, name))

    for img in bpy.data.images:

        if img.source != "FILE" or img.packed_file:
            continue

        original = bpy.path.abspath(img.filepath)

        if os.path.isfile(original):
            continue

        names = [
            os.path.basename(original).lower(),
            img.name.lower(),
            re.sub(r"\.\d{3}$", "", img.name.lower())
        ]

        candidates = set()

        for name in names:
            candidates.update(index.get(name, []))

        if len(candidates) == 1:
            try:
                img.filepath = list(candidates)[0]
                img.reload()
                img.pack()
                report["textures_recovered"].append(img.name)
            except Exception:
                report["textures_missing"].append(img.name)

        elif len(candidates) > 1:
            report["textures_ambiguous"].append(img.name)

        else:
            report["textures_missing"].append(img.name)

    # Native articulated animation.

    rig = bpy.data.objects.get("Elytra_Esqueleto")

    if not rig:
        raise RuntimeError("Elytra rig missing")

    rig.animation_data_create()

    for track in rig.animation_data.nla_tracks:
        track.mute = True

    sources = [
        ("idle", "NEXARYS_Idle_relaxed"),
        ("walk", "V12_Caminar_Corregido"),
        ("run", "NEXARYS_Run_jog_forwards"),
        ("talk", "NEXARYS_Idle_talking"),
        ("jump", "NEXARYS_Jump_in_the_air"),
        ("attack", "NEXARYS_Sword_slash"),
        ("dodge", "NEXARYS_Dodge_roll"),
        ("block", "NEXARYS_Block_with_the_sword")
    ]

    library = {}
    xsheets = {}
    poses = {}

    for label, name in sources:

        source = bpy.data.actions.get(name)

        if not source:
            report["actions"].append({
                "name": label,
                "status": "missing"
            })
            continue

        source.use_fake_user = True
        rig.animation_data.action = source

        start = int(source.frame_range[0])
        end = int(source.frame_range[1])

        keyframes = sorted(set(
            int(round(k.co.x))
            for curve in source.fcurves
            for k in curve.keyframe_points
        ))

        poses[label] = []

        for frame in keyframes:

            scene.frame_set(frame)

            poses[label].append({
                "frame": frame,
                "bones": {
                    b.name: {
                        "location": list(b.location),
                        "rotation": list(
                            b.matrix_basis.to_quaternion()
                        ),
                        "scale": list(b.scale)
                    }
                    for b in rig.pose.bones
                }
            })

        xsheets[label] = {}

        for exposure in (1, 2, 3):

            action = bpy.data.actions.new(
                "ANIME_" + label + "_" + str(exposure)
            )

            action.use_fake_user = True

            for curve in source.fcurves:

                target = action.fcurves.new(
                    data_path=curve.data_path,
                    index=curve.array_index
                )

                for frame in range(start, end + 1):

                    sample = start + (
                        (frame-start)//exposure
                    ) * exposure

                    key = target.keyframe_points.insert(
                        frame, curve.evaluate(sample),
                        options={"FAST"}
                    )

                    key.interpolation = "CONSTANT"

                target.update()

            xsheets[label][str(exposure)] = [
                {
                    "frame": f,
                    "pose": start + (
                        (f-start)//exposure
                    ) * exposure
                }
                for f in range(start, end+1)
            ]

            if exposure == 2:
                library[label] = action

            report["actions"].append({
                "name": action.name,
                "source": name,
                "exposure": exposure,
                "channels": len(action.fcurves),
                "frames": end-start+1,
                "status": "created"
            })

    # Native NLA sequence with transitions.

    rig.animation_data.action = None

    sequence = [
        ("idle", 48),
        ("walk", 48),
        ("idle", 48),
        ("talk", 48)
    ]

    cursor = 1
    sequence_report = []

    for label, duration in sequence:

        action = library.get(label)

        if not action:
            continue

        track = rig.animation_data.nla_tracks.new()
        track.name = "Direction_" + label

        strip = track.strips.new(
            label, cursor, action
        )

        length = max(
            1.0,
            action.frame_range[1] -
            action.frame_range[0]
        )

        strip.repeat = max(1.0, duration / length)
        strip.frame_end = cursor + duration
        strip.blend_type = "REPLACE"
        strip.extrapolation = "NOTHING"
        strip.blend_in = 6
        strip.blend_out = 6

        sequence_report.append({
            "action": action.name,
            "start": cursor,
            "end": cursor + duration
        })

        cursor += duration - 6

    if not sequence_report:
        raise RuntimeError("No compatible actions found")

    scene.frame_start = 1
    scene.frame_end = int(sequence_report[-1]["end"])
    scene.frame_set(1)

    # Inventory facial controls without inventing them.

    report["facial_controls"] = []

    for obj in scene.objects:

        if obj.type != "MESH":
            continue

        if not obj.data.shape_keys:
            continue

        keys = [
            k.name
            for k in obj.data.shape_keys.key_blocks
        ]

        report["facial_controls"].append({
            "object": obj.name,
            "shape_keys": keys
        })

    report["bones"] = len(rig.pose.bones)
    report["sequence"] = sequence_report

    write_json(
        os.path.join(
            studio, "storyboard", "xsheet",
            "exposure.json"
        ), xsheets
    )

    write_json(
        os.path.join(
            studio, "review", "key_poses.json"
        ), poses
    )

    destination = os.path.join(
        studio, "characters",
        "Elytra_Animation_V2.blend"
    )

    bpy.ops.wm.save_as_mainfile(
        filepath=destination
    )

    report["status"] = "completed"

except Exception:
    report["status"] = "failed"
    report["errors"].append(traceback.format_exc())

finally:
    write_json(
        os.path.join(
            studio, "review", "animation_v2.json"
        ), report
    )

    print("NEXARYS:", report["status"])

if report["status"] != "completed":
    sys.exit(1)
