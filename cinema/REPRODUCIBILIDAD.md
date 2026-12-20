# Fase 1: inventario local y puertas de publicación

Este trabajo no instala dependencias, descarga pesos ni modifica setup, servidores o requirements. No hay entorno reproducible certificado todavía. Los rangos y paquetes sin pin de los requirements existentes, CUDA/ABI y los identificadores de modelos de las pipelines **no son pins verificados**. Tampoco se han certificado hashes, revisiones ni versiones de artefactos. Este documento no añade una licencia raíz al proyecto.

## Separar preparación e inferencia

1. **Prepare/setup**, acción explícita y separada: seleccionar backend, modelo, uso permitido y plataforma; revisar licencias y consentimientos; fijar versiones/revisiones después de verificarlas, registrar procedencia y digest real del artefacto; preparar un entorno aislado y almacenamiento privado. Resolver requisitos y presupuesto antes de autorizar descargas o instalaciones. Los scripts históricos pueden acceder a red: no se ejecutan desde el preflight.
2. **Preflight local**: inventario stdlib sin imports del proyecto, `torch`, ni otros paquetes de inferencia. Consulta metadatos de distribuciones con `importlib.metadata`, PATH con `shutil.which` y presencia de rutas locales. No ejecuta FFmpeg/Blender, no carga modelos, no abre puertos, no escribe archivos ni accede a red. Un filesystem montado en red puede efectuar E/S al consultar una ruta: usar rutas locales si se requiere aislamiento físico.
3. **Inferencia**, acción posterior explícita: ejecutar solo cuando pesos completos, memoria, compatibilidad y entradas hayan sido comprobados. Algunas pipelines actuales usan `from_pretrained` y pueden descargar durante su ejecución: el preflight no las vuelve offline ni altera su comportamiento. La presencia de un paquete o archivo no demuestra que funcione.
4. **Release**, puerta independiente: revisar código, pesos, datos y build exactos, obligaciones de redistribución, avisos y consentimiento. La salida del preflight no autoriza publicación ni uso comercial.

## Uso desde la raíz del repositorio

```sh
python -B runtime/preflight.py --help
python -B runtime/preflight.py --profile cpu
python -B runtime/preflight.py --profile video
python -B runtime/preflight.py --profile voice
python -B runtime/preflight.py --profile animation
python -B runtime/preflight.py --profile cpu --manifest cinema/licenses.json
python -B cinema/test_preflight.py
```

Python mínimo comprobado por el inventario: 3.10. Los tests usan solo stdlib, mocks y archivos temporales; no descargan ni cargan pesos. `-B` evita bytecode al ejecutar. El reporte JSON se escribe únicamente a stdout: redirigirlo a un archivo sería una acción explícita del operador, no del preflight.

| Perfil | Ejecutables requeridos | Distribuciones (metadatos, no imports) | Modelo local requerido |
| --- | --- | --- | --- |
| cpu | ffmpeg, ffprobe | llama-cpp-python | NEXARYS_GGUF |
| video | ffmpeg, ffprobe | llama-cpp-python, torch, diffusers, transformers, accelerate, imageio | NEXARYS_GGUF, NEXARYS_VIDEO_MODEL_DIR |
| voice | ffmpeg, ffprobe | qwen-tts, torch, torchaudio, soundfile | NEXARYS_QWEN_TTS_DIR |
| animation | ffmpeg, ffprobe, blender | llama-cpp-python | NEXARYS_GGUF |

Estos conjuntos son comprobaciones mínimas orientativas, no resolución completa de dependencias transitivas ni certificación de todas las variantes del proyecto. El perfil voice describe Qwen3-TTS, **no Chatterbox/V21**; animation describe Blender más planificación CPU, no garantiza que exista una pipeline de animación completa.

Se informan siempre Python, las tres rutas de ejecutables y las tres variables de modelo. `NEXARYS_GGUF` ya es consumida por la planificación. `NEXARYS_VIDEO_MODEL_DIR` y `NEXARYS_QWEN_TTS_DIR` son **entradas de inventario de este preflight**: no hacen que las pipelines existentes lean esas carpetas. No se expanden referencias remotas ni se consulta Hugging Face. GGUF debe ser archivo local no vacío con extensión `.gguf`; para directorios se exige al menos un archivo inmediato. No se valida formato interno, lista completa de shards ni autenticidad. Un archivo arbitrario podría superar presencia: nunca equivale a modelo utilizable.

### Salida y códigos

- `checks_passed`: pasan únicamente las comprobaciones locales seleccionadas. Sin `--manifest`, exit **0** si pasan; **1** si faltan bins, metadatos, modelo o Python compatible.
- `inference_ready` y `release_ready`: siempre **false** en esta fase. No se han ejecutado importaciones, kernels, render o síntesis ni revisión legal completa. Versiones observadas no significan versiones aprobadas.
- `--manifest RUTA`: valida formato y política del registro local; reporta `manifest.valid`, errores y bloqueos. Registro inválido o release no certificado produce **1**, incluso si el entorno está presente. El registro inicial es válido pero bloqueado por diseño. El chequeo offline no certifica URLs, declaraciones ni evidencias externas, incluso si alguien rellena campos `verified`.
- Argumentos inválidos: exit **2**, ayuda en stderr. `--help`: **0**. No se acepta descarga, reparación o instalación automática.

## Registro de licencias v1

`licenses.json` es un objeto con `schema_version: 1` entero y lista no vacía `components`. Cada componente tiene:

- `id` único, `name`, `kind` (`code`, `weights`, `binary`, `artifact`), `upstream`, `license_url` HTTPS y `notes`.
- `license`, `status`, `free_profile` y `verified`. Combinaciones permitidas: `Apache-2.0`/`declared`/true; `GPL-2.0-or-later`/`declared`/true; `noncommercial`/`restricted`/false; `build-dependent`/`conditional`/false; `unknown`/`unknown`/false. `free_profile` expresa elegibilidad declarada, no licencia del proyecto ni autorización de release.
- `version`, `revision`, `sha256`: null mientras no se verifiquen. Si se aportan, deben ser strings no vacíos y el digest 64 caracteres hexadecimales. `verified: true` exige los tres campos, pero el validador solo comprueba formato, no su veracidad.

Qwen3-TTS se declara Apache-2.0 con enlace upstream, pendiente de verificación del snapshot y cada model card. Blender se declara GPL y exige cumplir obligaciones del build distribuido. FFmpeg/ffprobe son **build-dependent**: documentar configuración y dependencias enlazadas antes de decidir LGPL/GPL/nonfree. Wav2Lip no comercial y pesos MusicGen no comerciales están **excluidos del perfil libre**; no confundir licencias de código y pesos. Los demás upstream aún no revisados están `unknown` y bloqueados para release: no deducir su licencia por popularidad o por la de un runtime. El inventario inicial no es una SBOM exhaustiva: cualquier dependencia adicional también necesita revisión antes de publicación. El formato no prueba que todas las dependencias hayan sido inventariadas.

## Privacidad y contexto Docker

No versionar ni empaquetar entornos, caches, checkpoints, modelos, `production_data`, `.env`, secretos o referencias privadas. Usar `voice_refs/`, `voice_references/`, `voices/private/` o `voices/references/` para estas últimas, no carpetas de código/ejemplos. Los ignores mantienen visibles scripts, `licenses.json` y ejemplos de manifest; no se excluye globalmente JSON. Audios/datos previamente rastreados no desaparecen por añadir ignores: revisar el índice y el contexto antes de publicar.

`cinema/.dockerignore` reduce filtraciones por el `COPY . .` del Dockerfile existente cuando el contexto es **cinema/**. No protege otro contexto (por ejemplo la raíz con `-f cinema/Dockerfile`), archivos ya copiados en capas antiguas ni secretos con nombres arbitrarios. No construir/publicar sin revisar el contexto; no montar referencias privadas en un Space público ni incrustar credenciales en la imagen. Los reportes muestran rutas locales: revisarlos antes de compartir. No añadir voces personales ni transcripciones a ejemplos de manifest. Consentimiento explícito y finalidad autorizada siguen siendo requisitos independientes de la licencia de los pesos.
