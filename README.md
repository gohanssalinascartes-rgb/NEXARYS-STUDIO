# NEXARYS Studio 3
Tres proyectos upstream fijados por commit. Ejecutar python install_engines.py para descargar sus fuentes completas con historial y licencias. No constituyen todavía un único motor integrado.
KupkaProd es el director principal (Ollama + ComfyUI + LTX); Castcut es el editor y continuidad; MovieAgent es experimental. Seguir los README originales para instalar dependencias, modelos y configurar GPU. No se han probado conjuntamente.
Razonamiento independiente: pip install -r requirements.txt; python director.py episodio.txt. Por defecto Ollama local; OpenAI opcional con OPENAI_API_KEY, OPENAI_MODEL y NEXARYS_PROVIDER=openai. La API comercial cobra por uso. El plan generado se guarda en plan.json; no se envía automáticamente a los motores.
