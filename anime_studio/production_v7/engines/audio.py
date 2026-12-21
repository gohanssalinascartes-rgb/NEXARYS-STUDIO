from graphics import ROOT,PROJECT,save_json
from pathlib import Path
import subprocess
import shutil
import json

def rhubarb_path():

    marker = PROJECT/"tools/rhubarb-path.txt"

    if marker.exists():

        path = Path(
            marker.read_text(
                encoding="utf-8-sig"
            ).strip()
        )

        if path.is_file():
            return path

    return next(
        (PROJECT/"tools").rglob("rhubarb.exe"),
        None
    )

def lipsync(audio,output):

    exe = rhubarb_path()

    if exe is None:
        raise RuntimeError("Rhubarb unavailable")

    output.parent.mkdir(
        parents=True,exist_ok=True
    )

    subprocess.run([
        str(exe),
        "-r","phonetic",
        "-f","json",
        "-o",str(output),
        str(audio)
    ],check=True)

    data = json.loads(
        output.read_text(encoding="utf-8")
    )

    timeline = []

    for cue in data.get("mouthCues",[]):

        timeline.append({
            "start_frame":round(cue["start"]*24)+1,
            "end_frame":round(cue["end"]*24),
            "viseme":cue["value"]
        })

    save_json(
        output.with_suffix(".frames.json"),
        timeline
    )

    return timeline

def mix_audio(tracks,output):

    ffmpeg = shutil.which("ffmpeg")

    if not ffmpeg:
        raise RuntimeError("FFmpeg unavailable")

    if not tracks:
        raise ValueError("No audio tracks")

    command = [ffmpeg,"-y"]

    filters = []
    labels = []

    for i,track in enumerate(tracks):

        command += [
            "-i",str(PROJECT/track["file"])
        ]

        delay = max(
            0,round(track.get("start",0)*1000)
        )

        gain = float(track.get("gain",1))

        filters.append(
            "[%d:a]volume=%s,adelay=%d:all=1[a%d]"
            %(i,gain,delay,i)
        )

        labels.append("[a%d]"%i)

    filters.append(
        "".join(labels)+
        "amix=inputs=%d:normalize=0,alimiter=limit=0.95[out]"
        %len(tracks)
    )

    output.parent.mkdir(
        parents=True,exist_ok=True
    )

    command += [
        "-filter_complex",";".join(filters),
        "-map","[out]",
        "-ar","48000",
        "-c:a","pcm_s16le",
        str(output)
    ]

    subprocess.run(command,check=True)

def timestamp(seconds):

    ms = max(0,round(seconds*1000))

    h,ms = divmod(ms,3600000)
    m,ms = divmod(ms,60000)
    s,ms = divmod(ms,1000)

    return "%02d:%02d:%02d,%03d"%(h,m,s,ms)

def subtitles(dialogue,output):

    blocks = []

    for i,line in enumerate(dialogue,1):

        blocks.append(
            str(i)+"\n"+
            timestamp(line["start"])+" --> "+
            timestamp(line["end"])+"\n"+
            line["text"]
        )

    output.parent.mkdir(
        parents=True,exist_ok=True
    )

    output.write_text(
        "\n\n".join(blocks)+"\n",
        encoding="utf-8"
    )
