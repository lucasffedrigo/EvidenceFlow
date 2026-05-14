"""
Frontend Web para EvidenceFlow
Permite upload de PDF, edição de roteiro e geração de áudio
"""

import os
import sys
import asyncio
from flask import Flask, render_template, request, jsonify, send_file, session
from werkzeug.utils import secure_filename
import uuid
import mimetypes
from datetime import datetime

# Adiciona o diretório pai ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.nodes.visual_document_analyzer import VisualDocumentAnalyzer
from src.nodes.script_generator import ScriptGenerator
from src.nodes.audio_generator import AudioGenerator
from src.nodes.llm_provider import configured_for_provider, normalize_provider
from src.models.state import AudioState
from dotenv import load_dotenv

# Carrega variáveis de ambiente
load_dotenv()

app = Flask(__name__)
app.secret_key = 'evidenceflow_secret_key_2024'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB para PDFs, audios e videos gravados

# Configurações
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
OUTPUT_FOLDER = os.path.join(os.path.dirname(__file__), 'outputs')
ALLOWED_EXTENSIONS = {'pdf'}
ALLOWED_AUDIO_EXTENSIONS = {'mp3', 'wav', 'm4a', 'aac', 'ogg', 'webm', 'mp4'}

# Cria diretórios necessários
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

def allowed_file(filename):
    """Verifica se o arquivo é permitido"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def allowed_audio_file(filename):
    """Verifica se o arquivo de audio e permitido"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_AUDIO_EXTENSIONS

def session_audio_dir(session_id):
    return os.path.join(OUTPUT_FOLDER, session_id, "audio")

def resolve_audio_file(session_id, source=None):
    """Localiza o audio ativo da sessao."""
    audio_dir = session_audio_dir(session_id)
    if not os.path.exists(audio_dir):
        return None

    selected_source = source or request.args.get("source") or session.get("audio_source")
    source_patterns = {
        "uploaded": ["uploaded_audio"],
        "generated": ["tutorial_completo"],
    }

    search_order = source_patterns.get(selected_source, ["uploaded_audio", "tutorial_completo"])
    candidates = []
    for basename in search_order:
        for ext in ALLOWED_AUDIO_EXTENSIONS:
            candidates.append(os.path.join(audio_dir, f"{basename}.{ext}"))

    for candidate in candidates:
        if os.path.exists(candidate) and os.path.getsize(candidate) > 0:
            return candidate

    audio_files = [
        os.path.join(audio_dir, filename)
        for filename in os.listdir(audio_dir)
        if allowed_audio_file(filename)
    ]
    if not audio_files:
        return None

    return max(audio_files, key=os.path.getmtime)

def audio_mimetype(path):
    guessed_type, _ = mimetypes.guess_type(path)
    return guessed_type or "application/octet-stream"

def get_provider_config():
    """Resolve provedores e chaves de IA a partir do ambiente."""
    llm_provider = os.getenv("LLM_PROVIDER")
    vision_provider = normalize_provider(os.getenv("VISION_PROVIDER") or llm_provider or "gemini")
    text_provider = normalize_provider(os.getenv("TEXT_PROVIDER") or llm_provider or vision_provider)
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")

    for provider, label in [(vision_provider, "analise visual"), (text_provider, "geracao de roteiro")]:
        if not configured_for_provider(
            provider,
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
        ):
            key_name = "OPENAI_API_KEY" if provider == "openai" else "GEMINI_API_KEY"
            raise ValueError(f"{key_name} nao configurada para {label}")

    return {
        "vision_provider": vision_provider,
        "text_provider": text_provider,
        "gemini_api_key": gemini_api_key,
        "openai_api_key": openai_api_key,
    }

@app.route('/')
def index():
    """Página inicial"""
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_pdf():
    """Faz upload do PDF e executa análise visual"""
    
    if 'pdf_file' not in request.files:
        return jsonify({'error': 'Nenhum arquivo enviado'}), 400
    
    file = request.files['pdf_file']
    
    if file.filename == '':
        return jsonify({'error': 'Nenhum arquivo selecionado'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Apenas arquivos PDF são permitidos'}), 400
    
    try:
        # Gera ID único para a sessão
        session_id = str(uuid.uuid4())
        session['session_id'] = session_id
        
        # Salva arquivo
        filename = secure_filename(file.filename)
        file_path = os.path.join(UPLOAD_FOLDER, f"{session_id}_{filename}")
        file.save(file_path)
        
        # Executa análise visual
        try:
            provider_config = get_provider_config()
        except ValueError as config_error:
            return jsonify({'error': str(config_error)}), 500
        analyzer = VisualDocumentAnalyzer(
            gemini_api_key=provider_config["gemini_api_key"],
            openai_api_key=provider_config["openai_api_key"],
            provider=provider_config["vision_provider"],
        )
        
        # Estado inicial
        state = AudioState(
            input_document_path=file_path,
            output_directory=os.path.join(OUTPUT_FOLDER, session_id)
        )
        
        # Executa análise
        state = analyzer(state)
        
        if state.analysis_errors:
            return jsonify({
                'error': 'Erro na análise do documento',
                'details': state.analysis_errors
            }), 500
        
        if not state.document_analysis:
            return jsonify({'error': 'Nenhuma análise foi gerada'}), 500
        
        # Gera roteiro inicial
        script_generator = ScriptGenerator(
            gemini_api_key=provider_config["gemini_api_key"],
            openai_api_key=provider_config["openai_api_key"],
            provider=provider_config["text_provider"],
        )
        state = script_generator(state)
        
        if state.script_errors:
            return jsonify({
                'error': 'Erro na geração do roteiro',
                'details': state.script_errors
            }), 500
        
        # Prepara dados para o frontend
        analysis = state.document_analysis
        script = state.narrative_script
        
        response_data = {
            'session_id': session_id,
            'analysis': {
                'title': analysis.title,
                'system_name': analysis.system_name,
                'total_steps': analysis.total_steps,
                'context': analysis.context,
                'ui_flow_description': analysis.ui_flow_description,
                'prerequisites': analysis.prerequisites,
                'steps': [
                    {
                        'step_number': step.step_number,
                        'action_type': step.action_type.value,
                        'target_element': step.target_element,
                        'ui_context': step.ui_context,
                        'description': step.description,
                        'notes': step.notes
                    }
                    for step in analysis.steps
                ]
            },
            'script': {
                'introduction': script.introduction,
                'step_narrations': script.step_narrations,
                'conclusion': script.conclusion,
                'estimated_duration': script.estimated_duration
            }
        }
        
        return jsonify(response_data)
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@app.route('/generate_audio', methods=['POST'])
def generate_audio():
    """Gera áudio a partir do roteiro editado"""
    
    try:
        data = request.get_json()
        
        if 'session_id' not in session:
            return jsonify({'error': 'Sessão não encontrada'}), 400
        
        session_id = session['session_id']
        
        # Extrai roteiro editado
        introduction = data.get('introduction', '')
        step_narrations = data.get('step_narrations', [])
        conclusion = data.get('conclusion', '')
        
        if not introduction or not step_narrations or not conclusion:
            return jsonify({'error': 'Roteiro incompleto'}), 400
        
        # Prepara textos para áudio
        texts_to_convert = [introduction] + step_narrations + [conclusion]
        
        print(f"🎵 Starting audio generation for session: {session_id}")
        print(f"📝 Texts to convert: {len(texts_to_convert)}")
        
        # Configura gerador de áudio
        audio_generator = AudioGenerator(
            provider="edge-tts",
            voice_config={"voice": "pt-BR-AntonioNeural"}
        )
        
        # Gera áudio
        output_dir = os.path.join(OUTPUT_FOLDER, session_id, "audio")
        
        print(f"📁 Audio output dir: {output_dir}")
        
        # Cria diretório se não existir
        os.makedirs(output_dir, exist_ok=True)
        print(f"✅ Directory created/exists: {os.path.exists(output_dir)}")
        
        # Executa geração assíncrona
        try:
            # Tenta obter o loop existente ou cria um novo
            try:
                loop = asyncio.get_event_loop()
                if loop.is_closed():
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            audio_files = loop.run_until_complete(
                audio_generator.generate_audio_edge_tts(texts_to_convert, output_dir)
            )
            print(f"✅ Audio files generated: {audio_files}")
            
            # Verifica se o arquivo foi realmente criado
            if audio_files and len(audio_files) > 0:
                audio_file_path = audio_files[0]
                print(f"🔍 Checking file: {audio_file_path}")
                print(f"📄 File exists: {os.path.exists(audio_file_path)}")
                if os.path.exists(audio_file_path):
                    file_size = os.path.getsize(audio_file_path)
                    print(f"📊 File size: {file_size} bytes")
                
        except Exception as e:
            print(f"❌ Error in audio generation: {str(e)}")
            import traceback
            traceback.print_exc()
            return jsonify({'error': f'Erro na geração de áudio: {str(e)}'}), 500
        
        if not audio_files or not os.path.exists(audio_files[0]):
            print(f"❌ Generation failed: file not found - {audio_files[0] if audio_files else 'No files'}")
            
            # Lista arquivos no diretório para debug
            if os.path.exists(output_dir):
                files = os.listdir(output_dir)
                print(f"📋 Files in output dir: {files}")
            
            return jsonify({'error': 'Falha na geração do áudio - arquivo não criado'}), 500
        
        # Informações do arquivo gerado
        audio_file = audio_files[0]
        file_size = os.path.getsize(audio_file)
        session['audio_source'] = 'generated'
        
        return jsonify({
            'success': True,
            'audio_file': f"/download_audio/{session_id}",
            'audio_url': f"/serve_audio/{session_id}?source=generated",
            'audio_source': 'generated',
            'file_size': file_size,
            'segments_count': len(texts_to_convert)
        })
        
    except Exception as e:
        print(f"❌ Error in generate_audio route: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Erro na geração de áudio: {str(e)}'}), 500

@app.route('/upload_audio', methods=['POST'])
def upload_audio():
    """Recebe um audio narrado pelo usuario e o torna o audio ativo."""

    if 'session_id' not in session:
        return jsonify({'error': 'Sessao nao encontrada. Envie um PDF primeiro.'}), 400

    if 'audio_file' not in request.files:
        return jsonify({'error': 'Nenhum audio enviado'}), 400

    audio_file = request.files['audio_file']
    if audio_file.filename == '':
        return jsonify({'error': 'Nenhum audio selecionado'}), 400

    if not allowed_audio_file(audio_file.filename):
        return jsonify({'error': 'Formato de audio nao suportado'}), 400

    try:
        session_id = session['session_id']
        audio_dir = session_audio_dir(session_id)
        os.makedirs(audio_dir, exist_ok=True)

        for filename in os.listdir(audio_dir):
            if filename.startswith('uploaded_audio.'):
                os.remove(os.path.join(audio_dir, filename))

        safe_name = secure_filename(audio_file.filename)
        ext = safe_name.rsplit('.', 1)[1].lower()
        audio_path = os.path.join(audio_dir, f"uploaded_audio.{ext}")
        audio_file.save(audio_path)
        session['audio_source'] = 'uploaded'

        return jsonify({
            'success': True,
            'audio_file': f"/download_audio/{session_id}?source=uploaded",
            'audio_url': f"/serve_audio/{session_id}?source=uploaded",
            'audio_source': 'uploaded',
            'file_size': os.path.getsize(audio_path),
            'filename': safe_name
        })

    except Exception as e:
        print(f"Erro no upload de audio: {str(e)}")
        return jsonify({'error': f'Erro no upload de audio: {str(e)}'}), 500

@app.route('/download_audio/<session_id>')
def download_audio(session_id):
    """Download do arquivo de áudio gerado"""
    selected_audio = resolve_audio_file(session_id, request.args.get("source"))
    if not selected_audio or not os.path.exists(selected_audio):
        return jsonify({'error': 'Arquivo de audio nao encontrado'}), 404

    return send_file(
        os.path.abspath(selected_audio),
        as_attachment=True,
        download_name=f"tutorial_{session_id}{os.path.splitext(selected_audio)[1]}",
        mimetype=audio_mimetype(selected_audio)
    )
    
    try:
        # Caminho para o arquivo de áudio
        audio_file = resolve_audio_file(session_id, request.args.get("source"))
        
        print(f"🔍 Looking for file: {audio_file}")
        print(f"📄 File exists: {os.path.exists(audio_file)}")
        
        if not os.path.exists(audio_file):
            # Debug: lista arquivos
            audio_dir = os.path.dirname(audio_file)
            if os.path.exists(audio_dir):
                files = os.listdir(audio_dir)
                print(f"📋 Files in audio dir: {files}")
            
            session_dir = os.path.join(OUTPUT_FOLDER, session_id)
            if os.path.exists(session_dir):
                all_files = []
                for root, dirs, files in os.walk(session_dir):
                    for file in files:
                        all_files.append(os.path.join(root, file))
                print(f"📋 All files in session: {all_files}")
            
            return jsonify({'error': 'Arquivo de áudio não encontrado'}), 404
        
        # Verifica tamanho do arquivo
        file_size = os.path.getsize(audio_file)
        if file_size == 0:
            return jsonify({'error': 'Arquivo de áudio está vazio'}), 404
        
        print(f"✅ Sending file: {audio_file} ({file_size} bytes)")
        
        return send_file(
            os.path.abspath(audio_file),
            as_attachment=True,
            download_name=f"tutorial_{session_id}.mp3",
            mimetype='audio/mpeg'
        )
        
    except Exception as e:
        print(f"❌ Download error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Erro no download: {str(e)}'}), 500

@app.route('/serve_audio/<session_id>')
def serve_audio(session_id):
    """Serve o arquivo de áudio diretamente"""
    selected_audio = resolve_audio_file(session_id, request.args.get("source"))
    if not selected_audio or not os.path.exists(selected_audio):
        return jsonify({'error': 'Arquivo nao encontrado'}), 404

    return send_file(
        os.path.abspath(selected_audio),
        mimetype=audio_mimetype(selected_audio),
        as_attachment=False
    )
    
    try:
        audio_file = os.path.join(OUTPUT_FOLDER, session_id, "audio", "tutorial_completo.mp3")
        
        if not os.path.exists(audio_file):
            return jsonify({'error': 'Arquivo não encontrado'}), 404
        
        return send_file(
            os.path.abspath(audio_file),
            mimetype='audio/mpeg',
            as_attachment=False
        )
        
    except Exception as e:
        return jsonify({'error': f'Erro: {str(e)}'}), 500

@app.route('/debug/<session_id>')
def debug_session(session_id):
    """Debug da sessão para identificar problemas"""
    
    try:
        session_dir = os.path.join(OUTPUT_FOLDER, session_id)
        audio_dir = os.path.join(session_dir, "audio")
        
        debug_info = {
            'session_id': session_id,
            'output_folder': OUTPUT_FOLDER,
            'session_dir': session_dir,
            'audio_dir': audio_dir,
            'session_dir_exists': os.path.exists(session_dir),
            'audio_dir_exists': os.path.exists(audio_dir),
            'session_files': [],
            'audio_files': []
        }
        
        if os.path.exists(session_dir):
            debug_info['session_files'] = os.listdir(session_dir)
        
        if os.path.exists(audio_dir):
            debug_info['audio_files'] = [
                {
                    'name': f,
                    'size': os.path.getsize(os.path.join(audio_dir, f)),
                    'path': os.path.join(audio_dir, f)
                }
                for f in os.listdir(audio_dir)
            ]
        
        return jsonify(debug_info)
        
    except Exception as e:
        return jsonify({'error': f'Erro no debug: {str(e)}'}), 500

@app.route('/merge_video_audio', methods=['POST'])
def merge_video_audio():
    """Combina vídeo e áudio usando FFmpeg"""
    
    try:
        if 'video' not in request.files or 'audio' not in request.files:
            return jsonify({'error': 'Vídeo e áudio são obrigatórios'}), 400
        
        video_file = request.files['video']
        audio_file = request.files['audio']
        try:
            audio_offset = float(request.form.get('audio_offset', 0) or 0)
        except ValueError:
            audio_offset = 0
        
        # Gera ID único
        merge_id = str(uuid.uuid4())
        temp_dir = os.path.join(OUTPUT_FOLDER, 'temp', merge_id)
        os.makedirs(temp_dir, exist_ok=True)
        
        # Salva arquivos temporários
        video_path = os.path.join(temp_dir, 'input_video.webm')
        audio_path = os.path.join(temp_dir, 'input_audio.mp3')
        output_path = os.path.join(temp_dir, 'output.mp4')
        
        video_file.save(video_path)
        audio_file.save(audio_path)
        
        print(f"📹 Video saved: {video_path}")
        print(f"🎵 Audio saved: {audio_path}")
        
        # Verifica se FFmpeg está disponível
        import subprocess
        import shutil
        
        if not shutil.which('ffmpeg'):
            return jsonify({
                'error': 'FFmpeg não está instalado no sistema',
                'details': 'Instale o FFmpeg: https://ffmpeg.org/download.html'
            }), 500
        
        # Comando FFmpeg otimizado para combinar vídeo e áudio
        cmd = [
            'ffmpeg',
            '-i', video_path,      # Input vídeo
            '-i', audio_path,      # Input áudio
            '-c:v', 'libx264',     # Codec de vídeo
            '-preset', 'fast',     # Preset de velocidade
            '-crf', '23',          # Qualidade (18-28, menor = melhor)
            '-c:a', 'aac',         # Codec de áudio
            '-b:a', '192k',        # Bitrate do áudio
            '-shortest',           # Usa a duração do menor arquivo
            '-y',                  # Sobrescreve arquivo de saída
            output_path
        ]
        
        print(f"🔧 Running FFmpeg command...")
        cmd = ['ffmpeg', '-i', video_path]
        if audio_offset < 0:
            cmd.extend(['-ss', f'{abs(audio_offset):.3f}', '-i', audio_path])
        else:
            cmd.extend(['-i', audio_path])

        if audio_offset > 0:
            delay_ms = int(audio_offset * 1000)
            cmd.extend([
                '-filter_complex', f'[1:a]adelay={delay_ms}|{delay_ms}[a]',
                '-map', '0:v:0',
                '-map', '[a]',
            ])
        else:
            cmd.extend(['-map', '0:v:0', '-map', '1:a:0'])

        cmd.extend([
            '-c:v', 'libx264',
            '-preset', 'fast',
            '-crf', '23',
            '-c:a', 'aac',
            '-b:a', '192k',
            '-shortest',
            '-y',
            output_path
        ])

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode != 0:
            print(f"❌ FFmpeg error: {result.stderr}")
            return jsonify({
                'error': 'Erro ao processar vídeo com FFmpeg',
                'details': result.stderr
            }), 500
        
        if not os.path.exists(output_path):
            return jsonify({'error': 'Arquivo de saída não foi criado'}), 500
        
        print(f"✅ Video merged successfully: {output_path}")
        print(f"📊 File size: {os.path.getsize(output_path)} bytes")
        
        # Retorna o arquivo
        return send_file(
            output_path,
            as_attachment=True,
            download_name=f'tutorial_final_{merge_id}.mp4',
            mimetype='video/mp4'
        )
        
    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Timeout: O processamento demorou muito tempo'}), 500
    except Exception as e:
        print(f"❌ Error in merge_video_audio: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Erro ao combinar vídeo e áudio: {str(e)}'}), 500

@app.route('/health')
def health():
    """Endpoint de saúde da aplicação"""
    llm_provider = os.getenv("LLM_PROVIDER")
    vision_provider = normalize_provider(os.getenv("VISION_PROVIDER") or llm_provider or "gemini")
    text_provider = normalize_provider(os.getenv("TEXT_PROVIDER") or llm_provider or vision_provider)

    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'gemini_configured': bool(os.getenv("GEMINI_API_KEY")),
        'openai_configured': bool(os.getenv("OPENAI_API_KEY")),
        'vision_provider': vision_provider,
        'text_provider': text_provider,
        'upload_folder': UPLOAD_FOLDER,
        'output_folder': OUTPUT_FOLDER
    })

if __name__ == '__main__':
    print("🚀 Iniciando EvidenceFlow")
    print("=" * 60)
    print("📍 URL: http://localhost:5000")
    print("📄 Upload de PDF: Análise visual automática")
    print("✏️ Edição de roteiro: Interface interativa")
    print("🎵 Geração de áudio: Edge-TTS brasileiro")
    print("-" * 60)
    
    # Verifica configuracao
    try:
        provider_config = get_provider_config()
        print(f"✅ Analise visual: {provider_config['vision_provider'].upper()}")
        print(f"✅ Geracao de roteiro: {provider_config['text_provider'].upper()}")
    except ValueError as config_error:
        print(f"⚠️ AVISO: {config_error}")
        print("   Configure as chaves no arquivo .env antes de usar")
    
    print("\n🌐 Acesse: http://localhost:5000")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
