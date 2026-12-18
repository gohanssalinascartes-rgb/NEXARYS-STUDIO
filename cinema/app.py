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
        model=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-Base',device_map='cuda:0',dtype=(torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16),attn_implementation='sdpa')
        try:
            wavs,sr=model.generate_voice_clone(text=text,language='Spanish',ref_audio=audio,ref_text=transcript)
            path=tempfile.mktemp(suffix='.wav'); sf.write(path,wavs[0],sr); return path
        finally:
            del model; gc.collect(); torch.cuda.empty_cache()
def anime(prompt,seed,profile='Alto'):
    import external_engines as ext
    return ext.render(prompt,seed,profile,anime_native)
def anime_native(prompt,seed,profile='Alto'):
    if not prompt.strip(): raise gr.Error('Escribe una escena.')
    import torch
    from diffusers import WanPipeline, AutoencoderKLWan
    from diffusers.utils import export_to_video
    if not torch.cuda.is_available(): raise gr.Error('GPU no disponible.')
    from performance import settings
    height,width,steps=settings(profile)
    with lock:
        model_id='Wan-AI/Wan2.1-T2V-1.3B-Diffusers'
        vae=AutoencoderKLWan.from_pretrained(model_id,subfolder='vae',torch_dtype=torch.float32)
        pipe=WanPipeline.from_pretrained(model_id,vae=vae,torch_dtype=(torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16))
        pipe.enable_model_cpu_offload()
        try:
            frames=pipe(prompt='Original cinematic Japanese 2D anime, fluid animation, '+prompt,negative_prompt='static slideshow, text, watermark, distorted anatomy',height=height,width=width,num_frames=81,num_inference_steps=steps,generator=torch.Generator('cpu').manual_seed(int(seed))).frames[0]
            path=tempfile.mktemp(suffix='.mp4'); export_to_video(frames,path,fps=16); return path
        finally:
            del pipe,vae; gc.collect(); torch.cuda.empty_cache()
def direction(command):
    return '\n'.join(f'{i+1}. {s}' for i,s in enumerate(plan(command)))
def design(text,instruction):
    if not text.strip() or not instruction.strip(): raise gr.Error('Texto y diseño requeridos')
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    if not torch.cuda.is_available(): raise gr.Error('GPU no disponible')
    with lock:
        model=Qwen3TTSModel.from_pretrained('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign',device_map='cuda:0',dtype=(torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16),attn_implementation='sdpa')
        try:
            wavs,sr=model.generate_voice_design(text=text,language='Spanish',instruct=instruction)
            with tempfile.NamedTemporaryFile(suffix='.wav',delete=False) as file: path=file.name
            sf.write(path,wavs[0],sr)
            return path
        finally:
            del model; gc.collect(); torch.cuda.empty_cache()
import production as prod
with gr.Blocks(title='NEXARYS STUDIO') as app:
    gr.Markdown('# NEXARYS STUDIO\nAutor: jj.ohan1. Inferencia experimental, requiere GPU. No hay garantía de cuota gratuita.')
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
    with gr.Tab('Voz sintética original'):
        txt=gr.Textbox(label='Diálogo')
        ins=gr.Textbox(label='Diseño vocal y emoción')
        gr.Button('Generar voz original').click(design,[txt,ins],gr.Audio())
    with gr.Tab('Limpieza de referencia'):
        raw=gr.Audio(type='filepath')
        gr.Button('Limpiar audio').click(prod.clean,raw,gr.Audio())
    with gr.Tab('Personajes'):
        profile=gr.Textbox(label='Perfil JSON: id, name, portrait, references, wardrobe, personality, history, relationships, voice_id',lines=8)
        gr.Button('Guardar perfil').click(prod.profile,profile,gr.JSON())
    with gr.Tab('Producción segmentada'):
        title=gr.Textbox(label='Episodio')
        shots=gr.Textbox(label='Planos aprobados, uno por línea',lines=10)
        j=gr.Textbox(label='ID de trabajo persistente')
        report=gr.JSON()
        gr.Button('Crear trabajo').click(prod.create,[title,shots],j)
        gr.Button('Iniciar o reanudar').click(lambda x:prod.run(x,anime),j,report)
        gr.Button('Pausar').click(lambda x:prod.control(x,'paused'),j,report,queue=False)
        gr.Button('Cancelar').click(lambda x:prod.control(x,'cancelled'),j,report,queue=False)
        gr.Button('Consultar estado').click(prod.status,j,report,queue=False)
        n=gr.Number(label='Índice de plano a reintentar (desde 0)',precision=0)
        gr.Button('Reintentar plano').click(prod.retry,[j,n],report)
        gr.Button('Exportar video').click(prod.export,j,gr.Video())
    with gr.Tab('Prueba audiovisual y rendimiento'):
        gr.Markdown('Prueba de hasta 180 segundos. Render de planos reales; voz y video se generan por separado hasta conectar montaje.')
        test_prompt=gr.Textbox(value="Prueba NEXARYS: Maeryn narra junto al fuego «Escucha, Kaeryn. Todo comenzó antes de la luz». Libro antiguo animado, tinta y oro, Elythra surge del vacío violeta, siete primordiales tejen NEXARYS. Regreso al fuego: Kaeryn pregunta por el séptimo primordial. Mantener referencias visuales, movimiento real, voz autorizada de Maeryn y Kaeryn, respiraciones naturales, viento y fuego, sin música ni subtítulos. No revelar parentesco. Duración máxima 180 segundos.",label='Prompt maestro de prueba',lines=6)
        profile=gr.Dropdown(['Bajo','Medio','Alto','Automático'],value='Automático',label='Rendimiento')
        test_shots=gr.Textbox(label='Planos aprobados (uno por línea, máximo 35)',lines=8)
        test_id=gr.Textbox(label='ID de prueba')
        def test_create(master,shots):
            lines=[s.strip() for s in shots.splitlines() if s.strip()]
            if not 1<=len(lines)<=35: raise gr.Error('Se requieren 1–35 planos')
            return prod.create('Prueba audiovisual','\n'.join(master+' Plano: '+s for s in lines))
        gr.Button('Crear prueba').click(test_create,[test_prompt,test_shots],test_id)
        gr.Button('Renderizar prueba').click(lambda j,p:prod.run(j,lambda s,n:anime(s,n,p)),[test_id,profile],gr.JSON())
        gr.Button('Ver video de prueba').click(prod.export,test_id,gr.Video())
        mins=gr.Number(value=45,label='Duración objetivo (min)')
        measured=gr.Number(value=60,label='Segundos medidos por clip (60 es ejemplo, no medición)')
        from performance import estimate
        gr.Button('Estimar tiempo serial').click(estimate,[mins,measured],gr.JSON())
    import pipeline as pipe
    with gr.Tab('Dirección automática CPU'):
        master=gr.Textbox(label='Prompt único',lines=8)
        seconds=gr.Number(value=30,label='Duración segundos',precision=0)
        planned=gr.JSON(label='Plan de escenas y diálogos')
        episode=gr.Number(value=0,precision=0,label='Episodio 1–15 (0 prueba libre)')
        gr.Button('Interpretar prompt localmente').click(pipe.planner,[master,seconds,episode],planned)
        def plan_job(d):
            return prod.create('Episodio automático','\n'.join(s['visual'].replace('\n',' ') for s in d['shots']))
        gr.Button('Crear cola de video desde plan').click(plan_job,planned,j)
    with gr.Tab('Identidades vocales privadas'):
        vid=gr.Dropdown(['VOC-001','VOC-002','VOC-003'],label='Identidad')
        ref=gr.Audio(type='filepath')
        trans=gr.Textbox(label='Transcripción exacta')
        yes=gr.Checkbox(label='Autorización expresa')
        gr.Button('Registrar referencia privada').click(pipe.register_voice,[vid,ref,trans,yes],gr.Textbox())
        line=gr.Textbox(label='Diálogo nuevo')
        gr.Button('Generar diálogo por identidad').click(lambda v,t:pipe.speak(v,t,clone,design),[vid,line],gr.Audio())
    with gr.Tab('Montaje multipista'):
        source=gr.Video(label='Video original')
        track=gr.Audio(type='filepath',label='Importar pista')
        gr.Button('Guardar pista privada').click(pipe.import_track,track,gr.Textbox(label='Ruta para el editor'))
        tracks=gr.Textbox(value='[]',label='Pistas JSON: path, start, offset, duration, gain, muted, kind',lines=8)
        gr.Button('Mezclar pistas').click(pipe.mix,[source,tracks],gr.Video(label='Resultado combinado'))
        lipaudio=gr.Audio(type='filepath',label='Diálogo para sincronizar')
        gr.Button('Sincronizar labios (motor externo instalado)').click(pipe.lipsync,[source,lipaudio],gr.Video())
    import automatic as auto
    with gr.Tab('Producción audiovisual automática'):
        ep=gr.Dropdown(list(range(16)),value=0,label='Episodio (0 prueba)')
        mp=gr.Textbox(label='Prompt único o instrucciones adicionales',lines=6)
        sec=gr.Number(value=30,precision=0,label='Duración prueba, segundos')
        pf=gr.Dropdown(['Bajo','Medio','Alto','Automático'],value='Automático')
        aid=gr.Textbox(label='ID persistente')
        ast=gr.JSON()
        av=gr.Video(label='Resultado audiovisual')
        request_json=gr.Textbox(label='Solicitud JSON desde NEXARYS WEB',lines=4)
        def load_request(raw):
            import json
            d=json.loads(raw)
            return int(d['episode']),d['prompt'],int(d['seconds']),d['profile']
        gr.Button('Cargar solicitud web').click(load_request,request_json,[ep,mp,sec,pf])
        gr.Button('Crear producción').click(auto.create,[mp,sec,ep,pf],aid)
        def generate_now(prompt,seconds,episode,profile):
            j=auto.create(prompt,seconds,episode,profile)
            state,video=auto.render(j,pipe.planner,anime,clone,design)
            return j,state,video
        gr.Button('GENERAR VIDEO',variant='primary').click(generate_now,[mp,sec,ep,pf],[aid,ast,av])
        def generate_test(prompt,seconds,profile):
            if not 5<=int(seconds)<=180: raise gr.Error('Prueba de 5 a 180 segundos')
            return generate_now(prompt,seconds,0,profile)
        gr.Button('GENERAR VIDEO DE PRUEBA').click(generate_test,[mp,sec,pf],[aid,ast,av])
        gr.Button('Generar o reanudar').click(lambda j:auto.render(j,pipe.planner,anime,clone,design),aid,[ast,av])
        gr.Button('Estado').click(auto.status,aid,ast,queue=False)
        gr.Button('Pausar').click(auto.pause,aid,gr.Textbox(),queue=False)
        sn=gr.Textbox(label='Identidad sintética')
        st=gr.Textbox(label='Texto de referencia original')
        si=gr.Textbox(label='Diseño vocal')
        gr.Button('Crear identidad sintética persistente').click(lambda n,t,i:pipe.register_synthetic(n,t,i,design),[sn,st,si],gr.Textbox())
    with gr.Tab('Editor multipista visual'):
        import json
        from soundscape import generate
        ev=gr.Video(label='Video original')
        ea=gr.Audio(type='filepath',label='Pista de audio')
        kind=gr.Dropdown(['Voz','Narración','Música','Ambiente','Efectos'],value='Voz')
        start=gr.Slider(0,2700,value=0,step=.1,label='Posición segundos')
        offset=gr.Number(value=0,label='Recorte inicial')
        dur=gr.Number(value=5,label='Duración')
        gain=gr.Slider(0,2,value=1,step=.05,label='Volumen')
        mute=gr.Checkbox(label='Silenciar')
        table=gr.Dataframe(headers=['Tipo','Archivo','Inicio','Recorte','Duración','Volumen','Silencio'],datatype=['str','str','number','number','number','number','bool'],value=[],type='array',interactive=True)
        def add_track(rows,audio,k,s,o,d,g,m):
            return list(rows)+[[k,pipe.import_track(audio),s,o,d,g,m]]
        gr.Button('Añadir pista').click(add_track,[table,ea,kind,start,offset,dur,gain,mute],table)
        def mix_table(v,rows):
            return pipe.mix(v,[dict(kind=k,path=p,start=s,offset=o,duration=d,gain=g,muted=m) for k,p,s,o,d,g,m in rows if p])
        gr.Button('Previsualizar mezcla').click(mix_table,[ev,table],gr.Video())
        sk=gr.Dropdown(['wind','fire','magic','impact','music'],value='wind')
        sd=gr.Number(value=5,label='Duración efecto')
        gr.Button('Crear sonido original CPU').click(generate,[sk,sd],ea)
    with gr.Tab('Generación de audio independiente'):
        import audio_only as ao
        hw=gr.JSON(label='CPU/GPU real')
        gr.Button('Detectar GPU').click(ao.hardware,[],hw)
        ar=gr.Textbox(label='Solicitud JSON web',lines=4)
        ae=gr.Number(value=1,precision=0,label='Episodio')
        ap=gr.Textbox(label='Prompt de audio')
        ase=gr.Number(value=180,label='Segundos de planificación')
        asp=gr.Dropdown(['VOC-001','VOC-002','VOC-003'],value='VOC-003',label='Voz de prueba')
        at=gr.Textbox(value='Escucha, Kaeryn. Todo comenzó antes de la luz.',label='Diálogo')
        outaudio=gr.Audio(label='Resultado WAV')
        def audio_request(raw):
            import json
            d=json.loads(raw)
            return d.get('episode',0),d.get('prompt',''),d.get('seconds',180),d.get('speaker','VOC-003'),d.get('text','')
        gr.Button('Cargar solicitud web').click(audio_request,ar,[ae,ap,ase,asp,at])
        gr.Button('GENERAR AUDIO',variant='primary').click(lambda p,s,e:ao.full(p,s,e,clone,design),[ap,ase,ae],outaudio)
        gr.Button('GENERAR AUDIO DE PRUEBA').click(lambda s,t:ao.test(s,t,clone,design),[asp,at],outaudio)
    with gr.Tab('Motores externos'):
        import external_engines as ext
        gr.Markdown('WanGP integrado mediante CLI; otros motores: fuentes disponibles para instalación independiente. No implica ejecución validada.')
        ei=gr.JSON(label='Inventario real')
        en=gr.Dropdown(list(ext.REPOS),label='Motor')
        gr.Button('Consultar estado').click(ext.inventory,[],ei)
        gr.Button('Obtener código fuente').click(ext.fetch,en,ei)
    with gr.Tab('Conexión web'):
        import audio_only as ao
        def web_generate(raw):
            import json
            d=json.loads(raw)
            ao.require_gpu()
            mode=d.get('mode')
            if mode=='audio_test':
                return ao.test(d['speaker'],d['text'],clone,design)
            seconds=int(d['seconds']); episode=int(d['episode'])
            if not 0<=episode<=15 or not 5<=seconds<=(180 if episode==0 else 2700):
                raise gr.Error('Duración o episodio inválido')
            if mode=='audio':
                return ao.full(d['prompt'],seconds,episode,clone,design)
            if mode!='video': raise gr.Error('Modo inválido')
            job=auto.create(d['prompt'],seconds,episode,d['profile'])
            state,video=auto.render(job,pipe.planner,anime,clone,design)
            if not video: raise gr.Error('Producción incompleta: '+str(state))
            return video
        web_req=gr.Textbox(label='Solicitud')
        web_out=gr.File(label='Resultado')
        gr.Button('Procesar solicitud').click(web_generate,web_req,web_out,api_name='web_generate')
        gr.Button('Estado GPU').click(ao.hardware,[],gr.JSON(),api_name='gpu_status',queue=False)
if __name__=='__main__':
    user=os.environ.get('NEXARYS_USER')
    password=os.environ.get('NEXARYS_PASSWORD')
    host=os.environ.get('NEXARYS_HOST','127.0.0.1')
    if host!='127.0.0.1' and not (user and password): raise RuntimeError('Autenticación obligatoria')
    app.queue(default_concurrency_limit=1).launch(server_name=host,server_port=int(os.environ.get('PORT','7860')),auth=(user,password) if user and password else None,share=False)
