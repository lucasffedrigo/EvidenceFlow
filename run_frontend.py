"""
Script para executar o EvidenceFlow
"""

import os
import sys
from dotenv import load_dotenv

def main():
    """Executa o frontend web"""
    
    # Carrega variáveis de ambiente
    load_dotenv()
    
    print("🚀 EVIDENCEFLOW - AUTOMAÇÃO DE VÍDEOS TUTORIAIS")
    print("=" * 60)
    
    # Verifica configuração
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        print("❌ ERRO: GEMINI_API_KEY não configurada!")
        print("   Configure no arquivo .env:")
        print("   GEMINI_API_KEY=sua_chave_aqui")
        print()
        return False
    
    print("✅ GEMINI_API_KEY configurada")
    print()
    
    # Informações do sistema
    print("📋 FUNCIONALIDADES:")
    print("   📄 Upload de PDF com análise visual automática")
    print("   🔍 Identificação de elementos grifados (27 passos)")
    print("   ✏️ Editor interativo de roteiro")
    print("   🎵 Geração de áudio com Edge-TTS brasileiro")
    print("   💾 Download do áudio final (MP3)")
    print()
    
    print("🌐 ACESSO:")
    print("   URL: http://localhost:5000")
    print("   Interface: Web responsiva com Bootstrap")
    print("   Compatibilidade: Todos os navegadores modernos")
    print()
    
    print("🎯 FLUXO DE USO:")
    print("   1. Faça upload do PDF de evidência QA")
    print("   2. Aguarde a análise visual automática")
    print("   3. Edite o roteiro gerado conforme necessário")
    print("   4. Gere o áudio com narração brasileira")
    print("   5. Baixe o arquivo MP3 final")
    print()
    
    # Executa o frontend
    try:
        print("🚀 Iniciando servidor web...")
        print("   Pressione Ctrl+C para parar")
        print("-" * 60)
        
        # Importa e executa o app Flask
        sys.path.append(os.path.join(os.path.dirname(__file__), 'frontend'))
        from app import app
        
        app.run(debug=True, host='0.0.0.0', port=5000)
        
    except KeyboardInterrupt:
        print("\n👋 Servidor parado pelo usuário")
        return True
    except Exception as e:
        print(f"\n❌ Erro ao iniciar servidor: {str(e)}")
        return False

if __name__ == "__main__":
    success = main()
    if not success:
        sys.exit(1)