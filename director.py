import os,sys,json
from pathlib import Path
from openai import OpenAI
provider=os.getenv("NEXARYS_PROVIDER","ollama")
if provider=="openai":
    client=OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    model=os.environ["OPENAI_MODEL"]
elif provider=="ollama":
    client=OpenAI(base_url=os.getenv("OLLAMA_URL","http://127.0.0.1:11434/v1"),api_key="ollama")
    model=os.getenv("OLLAMA_MODEL","gemma4:e4b")
else: raise ValueError("Proveedor desconocido")
script=Path(sys.argv[1]).read_text(encoding="utf-8")
response=client.chat.completions.create(model=model,messages=[{"role":"system","content":"Director de NEXARYS. Devuelve exclusivamente JSON con scenes: lista de objetos id, duration_seconds, visual_prompt, dialogue, sound, continuity. Anime cinematográfico original, movimiento real, sin subtítulos ni diapositivas. Conserva los personajes y no inventes hechos que contradigan el guion. Divide en clips cortos."},{"role":"user","content":script}])
raw=response.choices[0].message.content.strip()
if raw.startswith("```"): raw=raw.split("\n",1)[1].rsplit("```",1)[0]
plan=json.loads(raw)
if not isinstance(plan.get("scenes"),list): raise ValueError("Plan inválido")
Path("plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
