import os
from dotenv import load_dotenv
from .graph.workflow import AudioTutorialWorkflow

def main():
    """Função principal para executar o sistema"""
    
    # Carrega variáveis de ambiente
    load_dotenv()
    
    # Configurações
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")
    llm_provider = os.getenv("LLM_PROVIDER")
    
    # Configuração de áudio (pode ser alterada conforme necessário)
    audio_config = {
        "provider": "edge-tts",  # ou "elevenlabs"
        "voice_config": {
            "voice": "pt-BR-AntonioNeural",  # Para Edge-TTS
            # "api_key": "sua_api_key_elevenlabs",  # Para ElevenLabs
            # "voice_id": "21m00Tcm4TlvDq8ikWAM"  # Para ElevenLabs
        }
    }
    
    # Inicializa workflow
    workflow = AudioTutorialWorkflow(
        gemini_api_key=gemini_api_key,
        openai_api_key=openai_api_key,
        llm_provider=llm_provider,
        audio_config=audio_config
    )
    
    # Exemplo de uso
    input_document = "exemplo_documento.pdf"  # Substitua pelo caminho do seu PDF
    output_dir = "output"
    
    # Executa workflow
    result = workflow.run(
        input_document_path=input_document,
        output_directory=output_dir
    )
    
    return result

def test_analysis_only():
    """Função para testar apenas a análise do documento"""
    
    load_dotenv()
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")
    llm_provider = os.getenv("LLM_PROVIDER")
    
    workflow = AudioTutorialWorkflow(
        gemini_api_key=gemini_api_key,
        openai_api_key=openai_api_key,
        llm_provider=llm_provider,
    )
    
    # Testa apenas análise e geração de roteiro
    result = workflow.run_partial(
        input_document_path="exemplo_documento.pdf",
        phases=["analysis", "script_generation"]
    )
    
    # Mostra resultados
    if result.document_analysis:
        print("\n📊 ANÁLISE DO DOCUMENTO:")
        analysis = result.document_analysis
        print(f"Título: {analysis.title}")
        print(f"Sistema: {analysis.system_name}")
        print(f"Tipo: {analysis.document_type}")
        print(f"Total de passos: {analysis.total_steps}")
        print(f"Contexto: {analysis.context}")
    
    if result.narrative_script:
        print("\n📝 ROTEIRO GERADO:")
        script = result.narrative_script
        print(f"Duração estimada: {script.estimated_duration}s")
        print(f"Introdução: {script.introduction[:100]}...")
        print(f"Total de narrações: {len(script.step_narrations)}")
    
    return result

if __name__ == "__main__":
    # Para teste completo, descomente a linha abaixo:
    # main()
    
    # Para teste apenas da análise:
    test_analysis_only()
