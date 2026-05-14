import os
import asyncio
from typing import List, Optional
from ..models.state import AudioState, AudioGeneration
import edge_tts

class AudioGenerator:
    """Node 3: Gerador de Áudio - Converte texto em áudio usando Edge-TTS ou ElevenLabs"""
    
    def __init__(self, provider: str = "edge-tts", voice_config: dict = None):
        self.provider = provider
        self.voice_config = voice_config or {}
        
        # Configurações padrão para Edge-TTS
        if provider == "edge-tts":
            self.voice_id = self.voice_config.get("voice", "pt-BR-AntonioNeural")
        
    async def generate_audio_edge_tts(self, texts: List[str], output_dir: str) -> List[str]:
        """Gera áudio usando Edge-TTS (gratuito) - VERSÃO ÚNICA FLUIDA"""
        
        os.makedirs(output_dir, exist_ok=True)
        
        # Combina todos os textos em um fluxo natural
        combined_text = " ".join(texts)
        
        # Gera um único arquivo de áudio
        output_file = os.path.join(output_dir, "tutorial_completo.mp3")
        
        try:
            communicate = edge_tts.Communicate(combined_text, self.voice_id)
            await communicate.save(output_file)
            
            print(f"✅ Áudio único gerado: {output_file}")
            print(f"📝 Segmentos combinados: {len(texts)}")
            print(f"🎵 Narração fluida e natural")
            
            return [output_file]
            
        except Exception as e:
            print(f"❌ Erro ao gerar áudio único: {str(e)}")
            raise
    
    def generate_audio_elevenlabs(self, texts: List[str], output_dir: str) -> List[str]:
        """Gera áudio usando ElevenLabs (requer API key) - VERSÃO ÚNICA FLUIDA"""
        try:
            from elevenlabs import generate, save, set_api_key
            
            api_key = self.voice_config.get("api_key")
            if not api_key:
                raise Exception("API key da ElevenLabs não fornecida")
            
            set_api_key(api_key)
            voice_id = self.voice_config.get("voice_id", "21m00Tcm4TlvDq8ikWAM")
            
            os.makedirs(output_dir, exist_ok=True)
            
            # Combina todos os textos de forma natural
            combined_text = " ".join(texts)
            
            # Gera um único arquivo
            output_file = os.path.join(output_dir, "tutorial_completo.mp3")
            
            audio = generate(
                text=combined_text,
                voice=voice_id,
                model="eleven_multilingual_v2"
            )
            
            save(audio, output_file)
            
            print(f"✅ Áudio único gerado: {output_file}")
            print(f"📝 Segmentos combinados: {len(texts)}")
            print(f"🎵 Narração fluida e natural")
            
            return [output_file]
            
        except ImportError:
            raise Exception("Biblioteca elevenlabs não instalada. Execute: pip install elevenlabs")
        except Exception as e:
            raise Exception(f"Erro na geração com ElevenLabs: {str(e)}")
    
    def calculate_total_duration(self, audio_files: List[str]) -> int:
        """Calcula duração total dos arquivos de áudio"""
        try:
            from moviepy.editor import AudioFileClip
            
            total_duration = 0
            for audio_file in audio_files:
                with AudioFileClip(audio_file) as clip:
                    total_duration += clip.duration
            
            return int(total_duration)
            
        except ImportError:
            print("⚠️ MoviePy não disponível para calcular duração")
            return 0
        except Exception as e:
            print(f"⚠️ Erro ao calcular duração: {str(e)}")
            return 0
    
    def __call__(self, state: AudioState) -> AudioState:
        """Executa a geração de áudio"""
        try:
            if not state.narrative_script:
                raise Exception("Roteiro narrativo não encontrado")
            
            script = state.narrative_script
            output_dir = os.path.join(state.output_directory, "audio")
            
            # Prepara textos para conversão
            texts_to_convert = [
                script.introduction,
                *script.step_narrations,
                script.conclusion
            ]
            
            # Gera áudio baseado no provider
            if self.provider == "edge-tts":
                audio_files = asyncio.run(
                    self.generate_audio_edge_tts(texts_to_convert, output_dir)
                )
            elif self.provider == "elevenlabs":
                audio_files = self.generate_audio_elevenlabs(texts_to_convert, output_dir)
            else:
                raise Exception(f"Provider não suportado: {self.provider}")
            
            # Calcula duração total
            total_duration = self.calculate_total_duration(audio_files)
            
            # Cria objeto de resultado
            audio_generation = AudioGeneration(
                provider=self.provider,
                voice_id=self.voice_id,
                audio_files=audio_files,
                total_duration=total_duration
            )
            
            # Atualiza estado
            state.audio_generation = audio_generation
            state.current_phase = "video_composition"
            
            print(f"✅ Geração de áudio concluída")
            print(f"🎵 Arquivo único gerado: {os.path.basename(audio_files[0])}")
            print(f"⏱️ Duração total: {total_duration}s")
            print(f"📝 Segmentos combinados: {len(texts_to_convert)}")
            
            return state
            
        except Exception as e:
            state.audio_errors.append(str(e))
            print(f"❌ Erro na geração de áudio: {str(e)}")
            return state