"""Sequential pre-trained image, video, voice and mux pipeline."""
import argparse, pathlib, subprocess, gc, os
def clear():
 import torch
 gc.collect()
 if torch.cuda.is_available(): torch.cuda.empty_cache()
def image(prompt,out):
 import torch
 from diffusers import StableDiffusionXLPipeline
 p=StableDiffusionXLPipeline.from_pretrained("cagliostrolab/animagine-xl-4.0",torch_dtype=torch.float16,use_safetensors=True)
 p.enable_model_cpu_offload()
 p.enable_vae_tiling()
 p(prompt=prompt,width=768,height=448,num_inference_steps=20,guidance_scale=5).images[0].save(out)
 del p
 clear()
def video(prompt,ref,out,seed):
 import torch
 from diffusers import LTXImageToVideoPipeline
 from diffusers.utils import load_image,export_to_video
 p=LTXImageToVideoPipeline.from_pretrained("Lightricks/LTX-Video-0.9.1",torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16)
 p.enable_model_cpu_offload()
 p.vae.enable_tiling()
 frames=p(image=load_image(str(ref)),prompt=prompt,width=512,height=288,num_frames=49,num_inference_steps=20,guidance_scale=3,generator=torch.Generator("cpu").manual_seed(seed)).frames[0]
 export_to_video(frames,str(out),fps=16)
 del frames,p
 clear()
def voice(text,reference,out):
 import torch,torchaudio
 from chatterbox.mtl_tts import ChatterboxMultilingualTTS
 p=ChatterboxMultilingualTTS.from_pretrained(device="cuda" if torch.cuda.is_available() else "cpu")
 kw={"audio_prompt_path":str(reference)} if reference else {}
 wav=p.generate(text,language_id="es",**kw)
 torchaudio.save(str(out),wav.cpu(),p.sr)
 del p,wav
 clear()
def run(a):
 root=pathlib.Path(a.output).resolve();root.mkdir(parents=True,exist_ok=True)
 ref=pathlib.Path(a.image) if a.image else root/"reference.png"
 if not ref.exists():
  if a.image: raise FileNotFoundError(ref)
  image(a.prompt,ref)
 parts=[]
 for i in range(10):
  out=root/f"clip-{i:02d}.mp4"
  if not out.exists():
   print(f"Video {i+1}/10",flush=True)
   video(a.prompt,ref,out,42+i)
  parts.append(out)
  ref=root/f"last-{i:02d}.png"
  subprocess.run(["ffmpeg","-y","-v","error","-sseof","-0.1","-i",str(out),"-frames:v","1","-update","1",str(ref)],check=True)
 manifest=root/"concat.txt"
 manifest.write_text("".join("file '"+p.name+"'\n" for p in parts))
 wav=root/"voice.wav"
 voice(a.dialogue,a.voice,wav)
 subprocess.run(["ffmpeg","-y","-f","concat","-safe","1","-i",str(manifest),"-i",str(wav),"-map","0:v","-map","1:a","-af","apad","-t","30","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(root/"preview.mp4")],check=True)
if __name__=="__main__":
 p=argparse.ArgumentParser()
 p.add_argument("--prompt",required=True);p.add_argument("--dialogue",required=True);p.add_argument("--image");p.add_argument("--voice");p.add_argument("--output",default="production_data/v21")
 run(p.parse_args())
