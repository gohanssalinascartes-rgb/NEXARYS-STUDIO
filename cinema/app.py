import gradio as gr
import tempfile, os, gc, threading
from agent import Nova, plan
lock=threading.Lock()
def clone(audio,transcript,text,consent):
    if not consent or not audio or not transcript.strip() or not text.strip(): raise gr.Error('Se requiere autorización, audio y transcripción.')
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    if not torch.cuda.is_available(): raise gr.Error('GPU no disponible.')
    with lock:
        model=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base',device_map='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa')
        try:
            wavs,sr=model.generate_voice_clone(text=text,language='Spanish',ref_audio=audio,ref_text=transcript)
            path=tempfile.mktemp(suffix='.wav'); sf.write(path,wavs[0],sr); return path
        finally:
            del model; gc.collect(); torch.cuda.empty_cache()
def anime(prompt,seed):
    if not prompt.strip(): raise gr.Error('Escribe una escena.')
    import torch
    from diffusers import WanPipeline, AutoencoderKLWan
    from diffusers.utils import export_to_video
    if not torch.cuda.is_available(): raise gr.Error('GPU no disponible.')
    with lock:
        model_id='Wan-AI/Wan2.1-T2V-1.3B-Diffusers'
        vae=AutoencoderKLWan.from_pretrained(model_id,subfolder='vae',torch_dtype=torch.float32)
        pipe=WanPipeline.from_pretrained(model_id,vae=vae,torch_dtype=torch.bfloat16)
        pipe.enable_model_cpu_offload()
        try:
            frames=pipe(prompt='Original cinematic Japanese 2D anime, fluid animation, '+prompt,negative_prompt='static slideshow, text, watermark, distorted anatomy',height=480,width=832,num_frames=81,num_inference_steps=30,generator=torch.Generator('cpu').manual_seed(int(seed))).frames[0]
            path=tempfile.mktemp(suffix='.mp4'); export_to_video(frames,path,fps=16); return path
        finally:
            del pipe,vae; gc.collect(); torch.cuda.empty_cache()
def direction(command):
    return '\n'.join(f'{i+1}. {s}' for i,s in enumerate(plan(command)))
with gr.Blocks(title='ARES MAXIMUM CINEMA') as app:
    gr.Markdown('# ARES MAXIMUM CINEMA — NEXARYS\nAutor: jj.ohan1. Inferencia experimental, requiere GPU. No hay garantía de cuota gratuita.')
    with gr.Tab('ARES / NOVA'):
        command=gr.Textbox(label='Instrucciones')
        gr.Button('Dividir tareas').click(direction,command,gr.Textbox(label='Plan'))
    with gr.Tab('Clonación vocal'):
        audio=gr.Audio(type='filepath',label='Referencia autorizada')
        transcript=gr.Textbox(label='Transcripción exacta')
        text=gr.Textbox(label='Nuevo diálogo')
        consent=gr.Checkbox(label='Tengo autorización para clonar esta voz')
        gr.Button('Generar voz').click(clone,[audio,transcript,text,consent],gr.Audio())
    with gr.Tab('Anime'):
        prompt=gr.Textbox(label='Escena y referencias descriptivas')
        seed=gr.Number(value=42,precision=0,label='Semilla')
        gr.Button('Generar clip de 5 segundos').click(anime,[prompt,seed],gr.Video())
if __name__=='__main__': app.queue(default_concurrency_limit=1).launch()
