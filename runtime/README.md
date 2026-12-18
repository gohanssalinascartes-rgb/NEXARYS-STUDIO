# Entorno Linux NVIDIA
Requisitos: Python 3.10+, Node 24+, Git, FFmpeg, Ollama activo, CUDA/PyTorch compatible, GPU y almacenamiento. KupkaProd recomienda 12GB VRAM y 32GB RAM; Castcut completo 24GB VRAM y ~100GB disco. No hay GPU provisionada.
1. bash runtime/setup.sh
2. Instalar pesos y probar workflows según README upstream de KupkaProd y Castcut. No se descargan automáticamente pesos no verificados.
3. bash runtime/start-comfy.sh
4. bash runtime/start-cinema.sh y bash runtime/start-castcut.sh en terminales separadas. Configurar ambos para ComfyUI local y Ollama. Acceder por túnel privado autenticado; no exponer servicios directamente.
5. python3 runtime/check.py
6. .venv/bin/python director.py prompts/temporada-01/episodio-01.txt
7. Importar el guion/prompt en KupkaProd web y revisar tomas. Castcut comparte ComfyUI, pero no intercambia proyectos automáticamente. MovieAgent permanece descargable, aislado: su código requiere adaptar proveedor GPT y modelos; no ejecutarlo con claves de pago.
GitHub Actions solo planifica en runner privado etiquetado nexarys; no registrar runners persistentes en repositorios públicos sin aislarlos. No se ha probado la instalación ni el render. 
