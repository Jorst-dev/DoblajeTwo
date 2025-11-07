# 🎙️ Proyecto de Doblaje Automático de Video — `doblaje_server.py`

Este proyecto implementa un **servidor HTTP** en Python que permite **transcribir, traducir y generar doblajes automáticos** de archivos de audio o video.  
Utiliza tecnologías de **IA de voz y lenguaje** como Whisper, gTTS, edge-TTS y Google Translate para lograr doblajes precisos y naturales.

---

## ⚙️ Requisitos previos

- **Python 3.10 o superior**
- Conexión a internet (para Google Translate y gTTS)
- (Opcional) GPU NVIDIA para acelerar Whisper con CUDA

---

## 🧩 Instalación del entorno virtual

1. Clona o descarga el repositorio:

   ```bash
   git clone https://github.com/Jorst-dev/Doblaje-Autom-tico-de-Video.git
   
   cd el-repositorio


## 🧩Crea un entorno virtual:

python -m venv venv


## 🧩Activa el entorno virtual:

Windows:

venv\Scripts\activate

venv/bin/activate


## 🧩Instala las dependencias necesarias:

pip install -r requirements.txt

🚀 Ejecución del servidor

## 🧩Ejecuta el servidor principal:

python doblaje_server.py


Por defecto, el servidor se inicia en:

http://localhost:8000
