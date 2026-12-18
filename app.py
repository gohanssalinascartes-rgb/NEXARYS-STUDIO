import os, tempfile, subprocess, threading, wave
from pathlib import Path
import numpy as np
import torch
import gradio as gr
from PIL import Image
from diffusers import WanPipeline, WanImageToVideoPipeline, AutoencoderKLWan
from diffusers.utils import export_to_video
import imageio_ffmpeg

FF=imageio_ffmpeg.get_ffmpeg_exe()
STYLE="Original cinematic hand-painted semi-realistic anime, organic character acting, coherent anatomy and costumes, volumetric lighting, cinematic camera, no text, no subtitles, no logos. "
NEG="slideshow, static photograph, advertisement, watermark, text, subtitles, deformed anatomy, duplicate characters, flicker"
lock=threading.Lock()
pipe=None
mode=None
def load(kind):
    global pipe,mode
    if not torch.cuda.is_available(): raise RuntimeError("Se necesita GPU CUDA; no se ha iniciado ningún servicio de pago.")
    if mode==kind and pipe is not None: return pipe
    pipe=None
    import gc
    gc.collect(); torch.cuda.empty_cache()
    repo="Wan-AI/Wan2.1-T2V-1.3B-Diffusers" if kind=="text" else "Wan-AI/Wan2.1-I2V-14B-480P-Diffusers"
    vae=AutoencoderKLWan.from_pretrained(repo,subfolder="vae",torch_dtype=torch.float32)
    cls=WanPipeline if kind=="text" else WanImageToVideoPipeline
    pipe=cls.from_pretrained(repo,vae=vae,torch_dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    mode=kind
    return pipe

def audio(path,seconds):
    sr=24000
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr)
        for start in range(0,int(seconds*sr),sr):
            t=np.arange(start,min(start+sr,int(seconds*sr)))/sr
            env=np.minimum(1,np.minimum(t,seconds-t)/2).clip(0,1)
            y=env*(.09*np.sin(2*np.pi*55*t)+.04*np.sin(2*np.pi*82.5*t+np.sin(t*.3))+.025*np.sin(2*np.pi*110*t))
            w.writeframes((y*32767).astype("<i2").tobytes())

def generate(script,reference,seed,steps,ambience,progress=gr.Progress()):
    scenes=[x.strip() for x in script.splitlines() if x.strip()]
    if not scenes: raise gr.Error("Introduce una escena por línea.")
    if len(scenes)>60: raise gr.Error("Máximo 60 clips por lote.")
    folder=Path(tempfile.mkdtemp(prefix="nexarys-"))
    clips=[]
    image=Image.fromarray(reference).convert("RGB") if reference is not None else None
    with lock:
        for i,scene in enumerate(scenes):
            progress(i/len(scenes),desc=f"Generando escena {i+1}/{len(scenes)}")
            kind="image" if image is not None else "text"
            p=load(kind)
            args=dict(prompt=STYLE+scene,negative_prompt=NEG,height=480,width=832,num_frames=81,num_inference_steps=int(steps),guidance_scale=5.0,generator=torch.Generator(device="cpu").manual_seed(int(seed)+i))
            if image is not None: args["image"]=image.resize((832,480))
            frames=p(**args).frames[0]
            image=frames[-1] if isinstance(frames[-1],Image.Image) else Image.fromarray((np.asarray(frames[-1])*255).clip(0,255).astype("uint8"))
            clip=folder/f"clip{i:03}.mp4"
            export_to_video(frames,str(clip),fps=16)
            clips.append(clip)
        listing=folder/"list.txt"
        listing.write_text("".join(f"file '{c.name}'\n" for c in clips))
        joined=folder/"joined.mp4"
        subprocess.run([FF,"-y","-f","concat","-safe","0","-i",str(listing),"-c","copy",str(joined)],check=True,capture_output=True)
        final=folder/"NEXARYS.mp4"
        if ambience:
            sound=folder/"ambience.wav";audio(sound,len(clips)*81/16)
            subprocess.run([FF,"-y","-i",str(joined),"-i",str(sound),"-c:v","copy","-c:a","aac","-shortest",str(final)],check=True,capture_output=True)
        else: final=joined
    return str(final),str(final)

with gr.Blocks(title="NEXARYS Studio") as demo:
    gr.Markdown("# NEXARYS STUDIO 2.0\nGeneración real con GPU. Cada línea crea un clip de unos cinco segundos; se encadenan usando el último fotograma. Sin voz ni texto incrustado.")
    script=gr.Textbox(lines=8,label="Escenas",value="Elythra, abstract violet and gold cosmic energy, releases seven distinct luminous streams into the void.\nSeven primordial humanoids gradually emerge from the streams, robes ripple, cosmic particles flow, cinematic orbit.")
    ref=gr.Image(label="Referencia inicial opcional",type="numpy")
    seed=gr.Number(value=42,label="Semilla",precision=0)
    steps=gr.Slider(20,50,value=30,step=1,label="Pasos de inferencia")
    ambience=gr.Checkbox(value=True,label="Ambiente musical sintético original (no IA de sonido)")
    btn=gr.Button("Generar secuencia",variant="primary")
    video=gr.Video(label="Resultado")
    download=gr.File(label="Descargar MP4")
    btn.click(generate,[script,ref,seed,steps,ambience],[video,download])
if __name__=="__main__": demo.queue(default_concurrency_limit=1).launch(share=os.getenv("NEXARYS_SHARE")=="1")
