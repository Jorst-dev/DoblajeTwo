import http.server
import socketserver
import json
import os
import uuid
import shutil
import tempfile
import threading
from urllib.parse import urlparse, parse_qs
import subprocess
import time
import io

# full chat gpt XDDDDD
class MultipartFormDataParser:
    def __init__(self, headers, rfile, content_length):
        self.headers = headers
        self.rfile = rfile
        self.content_length = content_length
        self.boundary = self._get_boundary()
        
    def _get_boundary(self):
        content_type = self.headers.get('Content-Type', '')
        for part in content_type.split(';'):
            if 'boundary=' in part:
                return part.split('=')[1].strip()
        return None
    
    def parse(self):
        if not self.boundary:
            return {}
            
        data = {}
        boundary_bytes = f"--{self.boundary}".encode()
        end_boundary_bytes = f"--{self.boundary}--".encode()
        
        # Leer todo el contenido
        content = self.rfile.read(self.content_length)
        
        parts = content.split(boundary_bytes)
        for part in parts[1:]:  # Saltar el primer elemento vacío
            if part.strip() and not part.startswith(end_boundary_bytes):
                self._parse_part(part, data)
                
        return data
    
    def _parse_part(self, part, data):
        headers_end = part.find(b'\r\n\r\n')
        if headers_end == -1:
            return
            
        headers_part = part[:headers_end]
        body = part[headers_end + 4:]  # +4 para saltar \r\n\r\n
        
        headers = {}
        for line in headers_part.split(b'\r\n'):
            if b':' in line:
                key, value = line.split(b':', 1)
                headers[key.strip().decode()] = value.strip().decode()
        
        content_disposition = headers.get('Content-Disposition', '')
        if 'filename=' in content_disposition:
            # Es un archivo
            name_start = content_disposition.find('name="') + 6
            name_end = content_disposition.find('"', name_start)
            name = content_disposition[name_start:name_end]
            
            filename_start = content_disposition.find('filename="') + 10
            filename_end = content_disposition.find('"', filename_start)
            filename = content_disposition[filename_start:filename_end]
            
            data[name] = {
                'filename': filename,
                'data': body,
                'headers': headers
            }
        else:
            # Es un campo normal
            name_start = content_disposition.find('name="') + 6
            name_end = content_disposition.find('"', name_start)
            name = content_disposition[name_start:name_end]
            
            data[name] = body.decode().strip()

# Librerías mejoradas para doblaje preciso
try:
    import whisper
    from pydub import AudioSegment
    from googletrans import Translator
    from gtts import gTTS
    import edge_tts
    import asyncio
    import torch
    import torchaudio
    import speech_recognition as sr
    import numpy as np
    DOBLAJE_PRECISO = True
except ImportError as e:
    print(f"⚠️  Algunas librerías no disponibles: {e}")
    DOBLAJE_PRECISO = False

class VideoDubbingHandler(http.server.SimpleHTTPRequestHandler):
    
    def __init__(self, *args, **kwargs):
        # Cargar modelo Whisper para transcripción precisa
        self.whisper_model = None
        if DOBLAJE_PRECISO:
            try:
                print("🔄 Cargando modelo Whisper para transcripción precisa...")
                self.whisper_model = whisper.load_model("base")
                print("✅ Modelo Whisper cargado")
            except Exception as e:
                print(f"❌ Error cargando Whisper: {e}")
                self.whisper_model = None
        
        super().__init__(*args, **kwargs)
    
    def do_GET(self):
        """Manejar solicitudes GET"""
        parsed_path = urlparse(self.path)
        
        if parsed_path.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            
            html_content = self.get_html_content()
            self.wfile.write(html_content.encode('utf-8'))
            
        elif parsed_path.path.startswith('/download/'):
            filename = parsed_path.path.replace('/download/', '')
            file_path = f"outputs/{filename}"
            
            if os.path.exists(file_path):
                self.send_response(200)
                self.send_header('Content-type', 'video/mp4')
                self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
                self.end_headers()
                
                with open(file_path, 'rb') as f:
                    shutil.copyfileobj(f, self.wfile)
            else:
                self.send_error(404, "Archivo no encontrado")
                
        elif parsed_path.path == '/health':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {
                "status": "ok", 
                "message": "Servidor funcionando",
                "dubbing_precise": DOBLAJE_PRECISO,
                "whisper_loaded": self.whisper_model is not None
            }
            self.wfile.write(json.dumps(response).encode('utf-8'))
            
        else:
            self.send_error(404, "Ruta no encontrada")
    
    def do_POST(self):
        """Manejar solicitudes POST para subir videos"""
        if self.path == '/upload':
            try:
                content_type = self.headers.get('Content-Type', '')
                content_length = int(self.headers.get('Content-Length', 0))
                
                if not content_type.startswith('multipart/form-data'):
                    self.send_error(400, "Formato no soportado")
                    return
                
                # Usar nuestro parser moderno en lugar de cgi
                parser = MultipartFormDataParser(self.headers, self.rfile, content_length)
                form_data = parser.parse()
                
                if 'file' not in form_data:
                    self.send_error(400, "No se seleccionó archivo")
                    return
                
                file_item = form_data['file']
                source_lang = form_data.get('source_lang', 'auto')
                target_lang = form_data.get('target_lang', 'es')
                use_edge_tts = form_data.get('use_edge_tts', 'false') == 'true'
                
                filename = file_item.get('filename', 'video.mp4')
                file_data = file_item.get('data', b'')
                
                if not filename or not file_data:
                    self.send_error(400, "Archivo vacío o inválido")
                    return
                
                print(f"📹 Procesando: {filename} -> {target_lang}")
                print(f"🔍 Idioma origen: {source_lang} | TTS: {'Edge' if use_edge_tts else 'gTTS'}")
                
                # Crear nombre único
                video_id = str(uuid.uuid4())
                file_extension = os.path.splitext(filename)[1] or ".mp4"
                unique_filename = f"{video_id}{file_extension}"
                file_path = f"uploads/{unique_filename}"
                
                # Guardar archivo
                with open(file_path, 'wb') as f:
                    f.write(file_data)
                
                # Procesar doblaje preciso
                output_filename = f"dubbed_precise_{unique_filename}"
                output_path = f"outputs/{output_filename}"
                
                if DOBLAJE_PRECISO:
                    success, result_info = self.procesar_doblaje_preciso(
                        file_path, output_path, source_lang, target_lang, use_edge_tts
                    )
                else:
                    success = False
                    result_info = {"error": "Doblaje preciso no disponible"}
                
                if success:
                    self.send_response(200)
                    self.send_header('Content-type', 'application/json')
                    self.end_headers()
                    
                    response = {
                        "success": True,
                        "message": f"✅ Video doblado a {LANGUAGES[target_lang]} exitosamente!",
                        "download_url": f"/download/{output_filename}",
                        "dubbing_type": "preciso",
                        "transcribed_segments": result_info.get("transcribed_segments", 0),
                        "translated_segments": result_info.get("translated_segments", 0),
                        "total_duration": result_info.get("total_duration", 0)
                    }
                else:
                    response = {
                        "success": False,
                        "message": f"❌ Error en doblaje: {result_info.get('error', 'Error desconocido')}"
                    }
                
                self.wfile.write(json.dumps(response).encode('utf-8'))
                
            except Exception as e:
                print(f"❌ Error: {str(e)}")
                self.send_error(500, f"Error interno: {str(e)}")
        else:
            self.send_error(404, "Ruta no encontrada")
    
    def procesar_doblaje_preciso(self, input_path, output_path, source_lang, target_lang, use_edge_tts):
        """Doblaje preciso con segmentación temporal exacta"""
        try:
            print("🎯 Iniciando doblaje preciso...")
            
            # Crear directorio temporal
            temp_dir = tempfile.mkdtemp()
            
            try:
                # 1. Extraer audio del video usando FFmpeg
                print("🔊 Extrayendo audio...")
                audio_path = os.path.join(temp_dir, "audio_original.wav")
                if not self.extraer_audio_con_ffmpeg(input_path, audio_path):
                    return False, {"error": "Error extrayendo audio"}
                
                # 2. Transcripción precisa con Whisper (con timestamps)
                print("📝 Transcribiendo con Whisper...")
                segments = self.transcribir_con_whisper(audio_path, source_lang)
                
                if not segments:
                    return False, {"error": "No se pudo transcribir el audio"}
                
                print(f"✅ Transcritos {len(segments)} segmentos")
                
                # 3. Procesar cada segmento con timing exacto
                print("🔄 Procesando segmentos...")
                segmentos_procesados = []
                
                for i, segment in enumerate(segments):
                    if i % 5 == 0:  # Log cada 5 segmentos para no saturar
                        print(f"   Segmento {i+1}/{len(segments)}...")
                    
                    # Traducir texto
                    texto_traducido = self.traducir_texto_preciso(
                        segment['text'], source_lang, target_lang
                    )
                    
                    if texto_traducido and len(texto_traducido.strip()) > 0:
                        # Generar audio doblado
                        audio_segment_path = os.path.join(temp_dir, f"segment_{i}.mp3")
                        
                        if use_edge_tts:
                            success = self.generar_audio_edge_tts(
                                texto_traducido, audio_segment_path, target_lang
                            )
                        else:
                            success = self.generar_audio_gtts(
                                texto_traducido, audio_segment_path, target_lang
                            )
                        
                        if success:
                            segmentos_procesados.append({
                                'start': segment['start'],
                                'end': segment['end'],
                                'audio_path': audio_segment_path,
                                'text_original': segment['text'],
                                'text_translated': texto_traducido
                            })
                
                print(f"🎙️  Procesados {len(segmentos_procesados)} segmentos para doblaje")
                
                if not segmentos_procesados:
                    return False, {"error": "No se pudo procesar ningún segmento de audio"}
                
                # 4. Crear pista de audio doblada con timing exacto
                print("🔊 Construyendo pista de audio doblada...")
                audio_doblado_path = os.path.join(temp_dir, "audio_doblado.wav")
                if not self.construir_audio_doblado(segmentos_procesados, audio_doblado_path, 
                                                   self.obtener_duracion_audio(audio_path)):
                    return False, {"error": "Error construyendo audio doblado"}
                
                # 5. Reemplazar audio en video usando FFmpeg
                print("🎬 Reemplazando audio en video...")
                if self.reemplazar_audio_ffmpeg(input_path, audio_doblado_path, output_path):
                    return True, {
                        "transcribed_segments": len(segments),
                        "translated_segments": len(segmentos_procesados),
                        "total_duration": self.obtener_duracion_audio(audio_path)
                    }
                else:
                    return False, {"error": "Error reemplazando audio"}
                    
            finally:
                # Limpiar directorio temporal
                shutil.rmtree(temp_dir, ignore_errors=True)
                        
        except Exception as e:
            print(f"❌ Error en doblaje preciso: {e}")
            import traceback
            traceback.print_exc()
            return False, {"error": str(e)}
    
    def extraer_audio_con_ffmpeg(self, video_path, audio_output_path):
        """Extraer audio usando FFmpeg"""
        try:
            cmd = [
                'ffmpeg', '-i', video_path,
                '-q:a', '0', '-map', 'a',
                '-y', audio_output_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                print(f"❌ FFmpeg error: {result.stderr}")
            return result.returncode == 0
        except Exception as e:
            print(f"❌ Error extrayendo audio con FFmpeg: {e}")
            return False
    
    def transcribir_con_whisper(self, audio_path, source_lang):
        """Transcripción precisa con Whisper (con timestamps)"""
        try:
            if self.whisper_model is None:
                print("⚠️  Whisper no disponible, cargando modelo...")
                self.whisper_model = whisper.load_model("base")
            
            # Configurar lenguaje para detección automática o específica
            language = None if source_lang == 'auto' else source_lang
            
            result = self.whisper_model.transcribe(
                audio_path,
                language=language,
                task="transcribe",
                verbose=False,
                word_timestamps=False
            )
            
            return result.get('segments', [])
            
        except Exception as e:
            print(f"❌ Error en transcripción Whisper: {e}")
            return []
    
    def traducir_texto_preciso(self, texto, source_lang, target_lang):
        """Traducción precisa con manejo de errores"""
        try:
            if not texto.strip():
                return ""
            
            # Si el idioma origen es automático, detectarlo primero
            if source_lang == 'auto':
                try:
                    translator = Translator()
                    detected = translator.detect(texto)
                    source_lang = detected.lang
                    print(f"🔍 Idioma detectado: {source_lang}")
                except Exception as e:
                    print(f"⚠️  No se pudo detectar idioma: {e}")
                    source_lang = 'en'  # Fallback a inglés
            
            # Traducir texto
            translator = Translator()
            translation = translator.translate(texto, src=source_lang, dest=target_lang)
            
            return translation.text
            
        except Exception as e:
            print(f"⚠️  Error en traducción: {e}")
            return texto  # Devolver texto original si falla la traducción
    
    def generar_audio_gtts(self, texto, output_path, language):
        """Generar audio con gTTS"""
        try:
            if not texto.strip():
                return self.crear_silencio(output_path, 1.0)
            
            lang_map = {
                'es': 'es', 'en': 'en', 'fr': 'fr', 'de': 'de',
                'it': 'it', 'pt': 'pt', 'ja': 'ja', 'ko': 'ko',
                'zh': 'zh-cn', 'ru': 'ru', 'ar': 'ar', 'hi': 'hi'
            }
            
            tts_lang = lang_map.get(language, 'en')
            tts = gTTS(text=texto, lang=tts_lang, slow=False)
            tts.save(output_path)
            return os.path.exists(output_path)
            
        except Exception as e:
            print(f"❌ Error con gTTS: {e}")
            return False
    
    def generar_audio_edge_tts(self, texto, output_path, language):
        """Generar audio con Edge TTS (más natural)"""
        try:
            if not texto.strip():
                return self.crear_silencio(output_path, 1.0)
            
            # Mapeo de voces Edge TTS
            voice_map = {
                'es': 'es-ES-AlvaroNeural',    # Español masculino
                'en': 'en-US-ChristopherNeural', # Inglés masculino
                'fr': 'fr-FR-HenriNeural',     # Francés masculino
                'de': 'de-DE-ConradNeural',    # Alemán masculino
                'it': 'it-IT-DiegoNeural',     # Italiano masculino
                'pt': 'pt-BR-AntonioNeural',   # Portugués masculino
                'ja': 'ja-JP-KeitaNeural',     # Japonés masculino
                'ko': 'ko-KR-InJoonNeural',    # Coreano masculino
                'zh': 'zh-CN-YunxiNeural',     # Chino masculino
                'ru': 'ru-RU-DmitryNeural',    # Ruso masculino,
                'ar': 'ar-EG-SalmaNeural',     # Árabe femenino
                'hi': 'hi-IN-MadhurNeural'     # Hindi masculino
            }
            
            voice = voice_map.get(language, 'en-US-ChristopherNeural')
            
            # Ejecutar Edge TTS de forma síncrona
            async def generate_audio():
                try:
                    communicate = edge_tts.Communicate(texto, voice)
                    await communicate.save(output_path)
                    return True
                except Exception as e:
                    print(f"❌ Error en Edge TTS async: {e}")
                    return False
            
            success = asyncio.run(generate_audio())
            if success and os.path.exists(output_path):
                return True
            else:
                # Fallback a gTTS
                return self.generar_audio_gtts(texto, output_path, language)
            
        except Exception as e:
            print(f"❌ Error con Edge TTS: {e}")
            return self.generar_audio_gtts(texto, output_path, language)  # Fallback a gTTS
    
    def construir_audio_doblado(self, segmentos, output_path, duracion_total):
        """Construir pista de audio doblada con timing exacto"""
        try:
            # Crear pista de silencio del mismo length que el original
            pista_final = AudioSegment.silent(duration=int(duracion_total * 1000))  # ms
            
            for segmento in segmentos:
                try:
                    # Verificar que el archivo de audio existe
                    if not os.path.exists(segmento['audio_path']):
                        print(f"⚠️  Archivo de audio no encontrado: {segmento['audio_path']}")
                        continue
                    
                    # Cargar audio doblado
                    audio_doblado = AudioSegment.from_file(segmento['audio_path'])
                    
                    # Calcular posición en milisegundos
                    start_ms = int(segmento['start'] * 1000)
                    
                    # Asegurar que no nos salgamos de los límites
                    if start_ms + len(audio_doblado) > len(pista_final):
                        # Recortar audio si es muy largo
                        audio_doblado = audio_doblado[:len(pista_final) - start_ms]
                    
                    # Superponer audio doblado en la posición correcta
                    pista_final = pista_final.overlay(audio_doblado, position=start_ms)
                    
                except Exception as e:
                    print(f"⚠️  Error procesando segmento: {e}")
                    continue
            
            # Exportar audio final
            pista_final.export(output_path, format="wav")
            return os.path.exists(output_path)
            
        except Exception as e:
            print(f"❌ Error construyendo audio doblado: {e}")
            return False
    
    def obtener_duracion_audio(self, audio_path):
        """Obtener duración del audio"""
        try:
            audio = AudioSegment.from_file(audio_path)
            return len(audio) / 1000.0  # Convertir a segundos
        except Exception as e:
            print(f"⚠️  Error obteniendo duración: {e}")
            return 0
    
    def crear_silencio(self, output_path, duracion):
        """Crear archivo de audio silencioso"""
        try:
            silencio = AudioSegment.silent(duration=int(duracion * 1000))
            silencio.export(output_path, format="mp3")
            return os.path.exists(output_path)
        except Exception as e:
            print(f"❌ Error creando silencio: {e}")
            return False
    
    def reemplazar_audio_ffmpeg(self, video_path, audio_path, output_path):
        """Reemplazar audio usando FFmpeg"""
        try:
            cmd = [
                'ffmpeg', '-i', video_path, '-i', audio_path,
                '-c:v', 'copy', '-map', '0:v:0', '-map', '1:a:0',
                '-shortest', '-y', output_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                print(f"❌ FFmpeg error: {result.stderr}")
            return result.returncode == 0 and os.path.exists(output_path)
        except Exception as e:
            print(f"❌ Error reemplazando audio con FFmpeg: {e}")
            return False

    def get_html_content(self):
        """Generar el HTML de la aplicación"""
        languages_options = ""
        for code, name in LANGUAGES.items():
            languages_options += f'<option value="{code}">{name}</option>'
        
        dubbing_status = "✅ DOBLAJE PRECISO ACTIVADO" if DOBLAJE_PRECISO else "⚠️ DOBLAJE NO DISPONIBLE"
        whisper_status = "✅ Whisper cargado" if self.whisper_model else "❌ Whisper no disponible"
        
        return f"""
<!DOCTYPE html>
<html>
<head>
    <title>Doblaje Preciso - Transcripción Exacta</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
            color: #333;
        }}
        .container {{
            max-width: 900px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            padding: 40px;
            box-shadow: 0 20px 40px rgba(0,0,0,0.2);
        }}
        header {{ text-align: center; margin-bottom: 30px; }}
        h1 {{ color: #333; font-size: 2.5em; margin-bottom: 10px; }}
        .subtitle {{ color: #666; font-size: 1.2em; margin-bottom: 10px; }}
        .status-container {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
            margin-bottom: 20px;
        }}
        .status {{
            padding: 15px;
            border-radius: 10px;
            text-align: center;
            font-weight: bold;
        }}
        .status-online {{ background: #d4edda; color: #155724; border: 2px solid #c3e6cb; }}
        .status-offline {{ background: #f8d7da; color: #721c24; border: 2px solid #f5c6cb; }}
        .status-warning {{ background: #fff3cd; color: #856404; border: 2px solid #ffeaa7; }}
        .upload-container {{
            background: #f8f9fa;
            padding: 30px;
            border-radius: 15px;
            border: 3px dashed #dee2e6;
            margin-bottom: 25px;
        }}
        .form-group {{ margin-bottom: 25px; }}
        label {{ display: block; margin-bottom: 10px; font-weight: 600; color: #333; }}
        input[type="file"], select {{
            width: 100%;
            padding: 15px;
            border: 2px solid #ddd;
            border-radius: 10px;
            font-size: 16px;
            background: white;
        }}
        .checkbox-group {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 15px 0;
        }}
        button {{
            width: 100%;
            padding: 18px;
            background: linear-gradient(135deg, #4CAF50, #45a049);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 18px;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.2s;
        }}
        button:hover {{ transform: translateY(-2px); }}
        button:disabled {{ background: #cccccc; transform: none; cursor: not-allowed; }}
        .result {{ margin: 25px 0; padding: 25px; border-radius: 12px; text-align: center; }}
        .success {{ background: #d4edda; color: #155724; border: 2px solid #c3e6cb; }}
        .error {{ background: #f8d7da; color: #721c24; border: 2px solid #f5c6cb; }}
        .hidden {{ display: none; }}
        .download-btn {{
            display: inline-block;
            background: #28a745;
            color: white;
            padding: 15px 30px;
            text-decoration: none;
            border-radius: 8px;
            font-weight: 600;
            margin-top: 15px;
            transition: transform 0.2s;
        }}
        .download-btn:hover {{ transform: translateY(-2px); background: #218838; }}
        .progress {{ 
            width: 100%; 
            height: 20px; 
            background: #f0f0f0; 
            border-radius: 10px; 
            margin: 20px 0; 
            overflow: hidden;
        }}
        .progress-bar {{ 
            height: 100%; 
            background: linear-gradient(135deg, #4CAF50, #45a049);
            width: 0%;
            transition: width 0.3s ease;
        }}
        .features {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-top: 30px;
        }}
        .feature {{
            background: #e8f4fc;
            padding: 15px;
            border-radius: 10px;
            text-align: center;
            border-left: 4px solid #3498db;
        }}
        .file-info {{
            background: #e8f5e8;
            padding: 10px;
            border-radius: 5px;
            margin-top: 10px;
            border-left: 4px solid #2ecc71;
        }}
        .loading {{
            opacity: 0.7;
            position: relative;
        }}
        .loading::after {{
            content: ' ⏳';
            animation: pulse 1s infinite;
        }}
        @keyframes pulse {{
            0%, 100% {{ opacity: 1; }}
            50% {{ opacity: 0.5; }}
        }}
        @media (max-width: 768px) {{
            .container {{ padding: 20px; }}
            .status-container {{ grid-template-columns: 1fr; }}
            h1 {{ font-size: 2em; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🎯 Doblaje Preciso</h1>
            <p class="subtitle">Transcripción exacta con Whisper + Timing perfecto</p>
        </header>
        
        <div class="status-container">
            <div class="status status-online" id="serverStatus">
                ❌ Verificando servidor...
            </div>
            <div class="status {'status-online' if DOBLAJE_PRECISO else 'status-offline'}" id="dubbingStatus">
                {dubbing_status}
            </div>
        </div>

        <div class="upload-container">
            <form id="uploadForm">
                <div class="form-group">
                    <label for="file">📹 Selecciona tu video:</label>
                    <input type="file" id="file" accept="video/*" required>
                    <div class="file-info" id="fileInfo">Formatos soportados: MP4, AVI, MOV, MKV, WEBM</div>
                </div>
                
                <div class="form-group">
                    <label for="source_lang">🔍 Idioma original:</label>
                    <select id="source_lang">
                        <option value="auto">Auto-detección</option>
                        {languages_options}
                    </select>
                </div>
                
                <div class="form-group">
                    <label for="target_lang">🗣️ Idioma de doblaje:</label>
                    <select id="target_lang" required>
                        <option value="es">Español</option>
                        <option value="en">English</option>
                        <option value="fr">Français</option>
                        <option value="de">Deutsch</option>
                        <option value="it">Italiano</option>
                        <option value="pt">Português</option>
                        <option value="ja">日本語</option>
                        <option value="ko">한국어</option>
                        <option value="zh">中文</option>
                        <option value="ru">Русский</option>
                    </select>
                </div>
                
                <div class="checkbox-group">
                    <input type="checkbox" id="use_edge_tts" checked>
                    <label for="use_edge_tts">Usar Edge TTS (voces más naturales)</label>
                </div>
                
                <div class="progress hidden" id="progressContainer">
                    <div class="progress-bar" id="progressBar"></div>
                </div>
                
                <button type="submit" id="submitBtn">
                    {'🎯 INICIAR DOBLAJE PRECISO' if DOBLAJE_PRECISO else '⚠️ DOBLAJE NO DISPONIBLE'}
                </button>
            </form>
        </div>

        <div id="result" class="result hidden"></div>
        
        <div class="features">
            <div class="feature">
                <strong>🎯 Transcripción Exacta</strong><br>
                Usa Whisper AI para máxima precisión
            </div>
            <div class="feature">
                <strong>⏱️ Timing Perfecto</strong><br>
                Sincronización frame by frame
            </div>
            <div class="feature">
                <strong>🌍 12 Idiomas</strong><br>
                Traducción de alta calidad
            </div>
            <div class="feature">
                <strong>🎙️ Voces Naturales</strong><br>
                Edge TTS con IA neural
            </div>
        </div>
    </div>

    <script>
        let currentProgress = 0;
        
        async function checkServer() {{
            try {{
                const response = await fetch('/health');
                const data = await response.json();
                document.getElementById('serverStatus').className = 'status status-online';
                document.getElementById('serverStatus').innerHTML = 
                    '✅ SERVIDOR: ' + (data.whisper_loaded ? 'Whisper Cargado' : 'Sin Whisper');
                
                // Actualizar estado del botón
                const submitBtn = document.getElementById('submitBtn');
                if (data.dubbing_precise) {{
                    submitBtn.disabled = false;
                    submitBtn.innerHTML = '🎯 INICIAR DOBLAJE PRECISO';
                }} else {{
                    submitBtn.disabled = true;
                    submitBtn.innerHTML = '⚠️ DOBLAJE NO DISPONIBLE';
                }}
            }} catch (error) {{
                document.getElementById('serverStatus').className = 'status status-offline';
                document.getElementById('serverStatus').innerHTML = '❌ Servidor desconectado';
            }}
        }}

        // Verificar servidor cada 5 segundos
        setInterval(checkServer, 5000);
        checkServer(); // Verificar inmediatamente

        document.getElementById('uploadForm').addEventListener('submit', async function(e) {{
            e.preventDefault();
            
            const fileInput = document.getElementById('file');
            const submitBtn = document.getElementById('submitBtn');
            const resultDiv = document.getElementById('result');
            const progressContainer = document.getElementById('progressContainer');
            const progressBar = document.getElementById('progressBar');
            const useEdgeTTS = document.getElementById('use_edge_tts').checked;

            if (!fileInput.files[0]) {{
                showResult('error', '❌ Por favor, selecciona un archivo de video');
                return;
            }}

            // Validar tamaño del archivo (límite 500MB)
            const file = fileInput.files[0];
            if (file.size > 500 * 1024 * 1024) {{
                showResult('error', '❌ El archivo es demasiado grande. Límite: 500MB');
                return;
            }}

            submitBtn.disabled = true;
            submitBtn.classList.add('loading');
            submitBtn.innerHTML = '🎯 PROCESANDO DOBLAJE...';
            resultDiv.classList.add('hidden');
            progressContainer.classList.remove('hidden');
            currentProgress = 10;
            progressBar.style.width = currentProgress + '%';

            const formData = new FormData();
            formData.append('file', file);
            formData.append('source_lang', document.getElementById('source_lang').value);
            formData.append('target_lang', document.getElementById('target_lang').value);
            formData.append('use_edge_tts', useEdgeTTS);

            try {{
                // Simular progreso durante el procesamiento
                const progressInterval = setInterval(() => {{
                    if (currentProgress < 80) {{
                        currentProgress += 2;
                        progressBar.style.width = currentProgress + '%';
                    }}
                }}, 1000);

                const response = await fetch('/upload', {{
                    method: 'POST',
                    body: formData
                }});

                clearInterval(progressInterval);
                currentProgress = 100;
                progressBar.style.width = '100%';

                if (!response.ok) {{
                    const errorText = await response.text();
                    throw new Error(`Error del servidor: ${{response.status}} - ${{errorText}}`);
                }}

                const data = await response.json();

                if (data.success) {{
                    showResult('success', 
                        `✅ ${{data.message}}<br>
                         📊 Segmentos procesados: ${{data.transcribed_segments}} transcritos, ${{data.translated_segments}} doblados<br>
                         ⏱️ Duración total: ${{Math.round(data.total_duration)}} segundos<br><br>
                         <a href="${{data.download_url}}" class="download-btn" download>
                            📥 DESCARGAR VIDEO DOBLADO
                         </a>`
                    );
                }} else {{
                    showResult('error', `❌ ${{data.message}}`);
                }}

            }} catch (error) {{
                console.error('Error:', error);
                showResult('error', `❌ Error: ${{error.message}}`);
            }} finally {{
                submitBtn.disabled = false;
                submitBtn.classList.remove('loading');
                submitBtn.innerHTML = '🎯 INICIAR DOBLAJE PRECISO';
                setTimeout(() => {{
                    progressContainer.classList.add('hidden');
                    currentProgress = 0;
                    progressBar.style.width = '0%';
                }}, 2000);
            }}
        }});

        function showResult(type, message) {{
            const resultDiv = document.getElementById('result');
            resultDiv.className = `result ${{type}}`;
            resultDiv.innerHTML = message;
            resultDiv.classList.remove('hidden');
            resultDiv.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
        }}

        document.getElementById('file').addEventListener('change', function(e) {{
            if (this.files[0]) {{
                const file = this.files[0];
                const fileSize = (file.size / (1024 * 1024)).toFixed(2);
                const fileType = file.type || 'Desconocido';
                document.getElementById('fileInfo').innerHTML = 
                    `📁 <strong>${{file.name}}</strong> | 📊 ${{fileSize}} MB | 🎬 ${{fileType}}`;
            }} else {{
                document.getElementById('fileInfo').innerHTML = 
                    'Formatos soportados: MP4, AVI, MOV, MKV, WEBM';
            }}
        }});

        // Prevenir envío duplicado
        let isProcessing = false;
        document.getElementById('uploadForm').addEventListener('submit', function(e) {{
            if (isProcessing) {{
                e.preventDefault();
                return;
            }}
            isProcessing = true;
            setTimeout(() => {{ isProcessing = false; }}, 5000);
        }});
    </script>
</body>
</html>
"""

# Idiomas soportados
LANGUAGES = {
    'es': 'Español',
    'en': 'English', 
    'fr': 'Français',
    'de': 'Deutsch',
    'it': 'Italiano',
    'pt': 'Português',
    'ja': '日本語',
    'ko': '한국어',
    'zh': '中文',
    'ru': 'Русский',
    'ar': 'العربية',
    'hi': 'हिन्दी'
}

def main():
    # Crear directorios necesarios
    for folder in ["uploads", "outputs"]:
        os.makedirs(folder, exist_ok=True)
    
    # Verificar FFmpeg
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
        print("✅ FFmpeg disponible")
    except:
        print("❌ FFmpeg no encontrado. Es necesario para el procesamiento de video.")
        print("   Descarga desde: https://ffmpeg.org/download.html")
    
    PORT = 8000
    
    with socketserver.TCPServer(("", PORT), VideoDubbingHandler) as httpd:
        print("🎯" + "="*70)
        print("🚀 DOBLAJE PRECISO - Transcripción Exacta con Whisper")
        print("="*70)
        print(f"🌐 Servidor: http://localhost:{PORT}")
        print(f"🎯 Modo: {'DOBLAJE PRECISO' if DOBLAJE_PRECISO else 'DOBLAJE NO DISPONIBLE'}")
        print(f"🗣️ Idiomas: {len(LANGUAGES)} soportados")
        print(f"🔊 TTS: Edge TTS + gTTS")
        print("📹 Característica: Timing perfecto con segmentación Whisper")
        print("⚡ Compatible: Python 3.8+ (sin dependencias obsoletas)")
        print("🛑 Detener: Ctrl + C")
        print("="*70)
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n🛑 Servidor detenido correctamente")
        finally:
            httpd.server_close()

if __name__ == "__main__":
    main()