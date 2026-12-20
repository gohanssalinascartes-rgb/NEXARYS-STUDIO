# Plataformas: límites y privacidad

- **Colab gratuito**: notebook interactivo, no servidor permanente, hosting de API ni servicio 24/7. No usar túneles ni servidores públicos como sustituto de hosting. Las sesiones pueden interrumpirse y el almacenamiento del runtime es efímero. GPU, memoria, duración y cuotas dependen del proveedor; gratis no implica capacidad o disponibilidad garantizada. Usar Drive privado solo con autorización y revisar permisos antes de guardar pesos, audios y resultados.
- **Kaggle**: notebook interactivo con cuotas y almacenamiento efímero; conservar datasets, notebooks y resultados privados y restaurar únicamente datos autorizados entre sesiones. No hay garantía de GPU, velocidad ni persistencia.
- **Hugging Face**: plantilla Docker opcional; un Space compute puede requerir pago. No se ha creado Space ni certificado su build. No incluir secretos, referencias de voz o datos privados en imágenes o repositorios públicos.
- **GitHub Pages**: abre cuadernos y el servidor HTTPS configurado por el usuario; no es API remota ni balanceador.

No hay conmutación automática ni transferencia de datos entre proveedores. Revisar términos vigentes, cuotas, costes, permisos y retención antes de cada ejecución. Una URL accesible o una GPU asignada no significan que pesos, dependencias, licencias o consentimientos estén verificados. No subir datos personales para diagnosticar fallos: los reportes pueden revelar rutas locales.

Separar explícitamente **prepare/setup** (selección y revisión de licencias, autorización de instalación/descarga y almacenamiento) de **inferencia**. No ejecutar setup por defecto para comprobar el entorno. `python -B runtime/preflight.py --profile cpu` inventaría localmente sin red, descargas, imports del proyecto ni ejecución de motores. Otros perfiles: `video`, `voice`, `animation`; `--manifest cinema/licenses.json` valida el registro y mantiene cerrada la puerta de release no certificado.

Los cuadernos no están certificados por este trabajo. Las referencias GGUF, revisiones, hashes y pins de dependencias siguen sin certificación; tampoco se garantiza compatibilidad ABI/CUDA o suficiencia de RAM/VRAM. Un preflight con comprobaciones locales superadas **no declara inferencia ni publicación listas**. Véase `cinema/REPRODUCIBILIDAD.md` para alcance, variables y códigos de salida.
