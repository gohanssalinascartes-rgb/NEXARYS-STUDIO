# NEXARYS Studio 2.0
Generador de video real con Wan 2.1 (Diffusers), continuidad por fotograma final, sonido ambiental sintético original y montaje FFmpeg. Sin API comercial. Requiere GPU CUDA y descarga de pesos. No funciona en GitHub Pages ni en Android directamente.
En una sesión GPU de Colab (cuota gratuita no garantizada), abrir el notebook incluido y ejecutar sus celdas. La interfaz Gradio crea un enlace temporal público; no introducir datos privados. No se inicia ningún servicio de pago.
El modelo I2V 14B necesita memoria considerable incluso con offload; una GPU gratuita puede no ser suficiente. La duración se obtiene encadenando clips, no mediante una sola inferencia larga. No se ha probado en GPU.
