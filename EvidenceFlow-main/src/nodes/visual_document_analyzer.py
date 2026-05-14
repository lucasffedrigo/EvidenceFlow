import base64
import fitz  # PyMuPDF para conversão de PDF em imagens
from typing import List, Dict, Any, Optional
from langchain_core.messages import HumanMessage, SystemMessage
from ..models.state import AudioState, VisualDocumentAnalysis, VisualStep, DocumentType, ActionType
from .llm_provider import build_chat_model, invoke_with_retries, normalize_provider
import json
import os

class VisualDocumentAnalyzer:
    """
    Node 1: Analisador Visual de Documentos
    Especializado em processar screenshots de interface com elementos grifados
    """
    
    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.provider = normalize_provider(
            provider or os.getenv("VISION_PROVIDER") or os.getenv("LLM_PROVIDER") or "gemini"
        )
        self.llm = build_chat_model(
            self.provider,
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
            temperature=0.1,
            model=model,
            model_env_names=["VISION_MODEL", "OPENAI_VISION_MODEL", "GEMINI_VISION_MODEL"],
            force_json_output=True,
        )
    
    def convert_pdf_to_images(self, pdf_path: str, output_dir: str = "temp_images") -> List[str]:
        """Converte PDF em imagens para análise visual"""
        try:
            os.makedirs(output_dir, exist_ok=True)
            doc = fitz.open(pdf_path)
            image_paths = []
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                # Renderiza em alta resolução para melhor análise
                mat = fitz.Matrix(2.0, 2.0)  # 2x zoom
                pix = page.get_pixmap(matrix=mat)
                
                image_path = os.path.join(output_dir, f"page_{page_num + 1:03d}.png")
                pix.save(image_path)
                image_paths.append(image_path)
                
                print(f"📸 Página {page_num + 1} convertida: {image_path}")
            
            doc.close()
            return image_paths
            
        except Exception as e:
            raise Exception(f"Erro ao converter PDF em imagens: {str(e)}")
    
    def encode_image_to_base64(self, image_path: str) -> str:
        """Codifica imagem em base64 para envio ao modelo visual"""
        try:
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            raise Exception(f"Erro ao codificar imagem {image_path}: {str(e)}")
    
    def analyze_visual_interface(self, image_paths: List[str]) -> VisualDocumentAnalysis:
        """Analisa interfaces visuais usando o provedor configurado"""
        
        system_prompt = """
        Você é um ESPECIALISTA EM ANÁLISE VISUAL DE INTERFACES para automação de QA.
        
        MISSÃO CRÍTICA:
        - Analise cada screenshot como uma interface de usuário real
        - Identifique TODOS os elementos grifados (caixas laranjas/amarelas/coloridas)
        - Mapeie cada elemento grifado para uma ação específica
        - Extraia TODOS os passos sequenciais sem omissões
        
        REGRAS DE ANÁLISE VISUAL:
        1. FOCO NOS GRIFOS: Elementos destacados com bordas coloridas são os ALVOS das ações
        2. CONTEXTO UI: Identifique onde cada elemento está (menu, modal, formulário, etc.)
        3. TIPO DE AÇÃO: Determine se é clique, input, seleção, verificação, etc.
        4. SEQUÊNCIA LÓGICA: Mantenha a ordem natural do fluxo de trabalho
        5. FIDELIDADE TOTAL: Não omita nenhum passo mostrado nas imagens
        
        TIPOS DE AÇÃO SUPORTADOS:
        - CLICK: Botões, links, ícones clicáveis
        - INPUT: Campos de texto, áreas de digitação
        - SELECT: Dropdowns, listas de seleção
        - VERIFY: Validações visuais, confirmações
        - NAVIGATE: Mudanças de página/seção
        - UPLOAD: Upload de arquivos
        - DOWNLOAD: Download de arquivos
        - SCROLL: Rolagem de página ou elemento
        - HOVER: Passar mouse sobre elemento
        - WAIT: Aguardar carregamento ou resposta
        
        FORMATO DE SAÍDA (JSON ESTRITO):
        {
            "document_type": "qa_tutorial",
            "title": "Título extraído do documento",
            "system_name": "Nome do sistema/aplicação",
            "context": "Descrição geral do processo mostrado",
            "ui_flow_description": "Descrição do fluxo de interface",
            "prerequisites": ["pré-requisito 1", "pré-requisito 2"],
            "steps": [
                {
                    "step_number": 1,
                    "description": "Descrição clara da ação a ser executada",
                    "target_element": "Nome/tipo do elemento grifado",
                    "ui_context": "Localização na interface (ex: Menu Lateral, Modal de Edição)",
                    "action_type": "CLICK|INPUT|SELECT|VERIFY|NAVIGATE|UPLOAD|DOWNLOAD|SCROLL|HOVER|WAIT",
                    "notes": "Observações adicionais se necessário"
                }
            ]
        }
        
        IMPORTANTE: Retorne APENAS o JSON válido, sem explicações adicionais.
        """
        
        try:
            # Prepara mensagens com imagens
            messages = [SystemMessage(content=system_prompt)]
            
            # Adiciona cada imagem à análise
            for i, image_path in enumerate(image_paths):
                image_b64 = self.encode_image_to_base64(image_path)
                
                human_message_content = [
                    {
                        "type": "text",
                        "text": f"Analise esta página {i+1} do documento de evidência QA. Identifique todos os elementos grifados e extraia os passos de forma sequencial:"
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{image_b64}"
                        }
                    }
                ]
                
                messages.append(HumanMessage(content=human_message_content))
            
            # Adiciona prompt final para consolidação
            final_prompt = """
            Com base em TODAS as imagens analisadas, consolide os passos em uma sequência lógica completa.
            Garanta que todos os elementos grifados foram mapeados para ações específicas.
            Retorne o JSON estruturado final com TODOS os passos identificados.
            """
            
            messages.append(HumanMessage(content=final_prompt))
            
            # Chama modelo visual
            response = invoke_with_retries(self.llm, messages)
            
            # Processa resposta
            json_text = self._extract_json_from_response(self._response_to_text(response.content))
            analysis_data = json.loads(json_text)
            
            # Converte para objetos Pydantic
            steps = [
                VisualStep(
                    step_number=step["step_number"],
                    description=step["description"],
                    target_element=step["target_element"],
                    ui_context=step["ui_context"],
                    action_type=ActionType(step["action_type"]),
                    notes=step.get("notes")
                )
                for step in analysis_data["steps"]
            ]
            
            return VisualDocumentAnalysis(
                document_type=DocumentType(analysis_data["document_type"]),
                title=analysis_data["title"],
                system_name=analysis_data["system_name"],
                total_steps=len(steps),
                steps=steps,
                context=analysis_data["context"],
                ui_flow_description=analysis_data["ui_flow_description"],
                prerequisites=analysis_data.get("prerequisites", [])
            )
            
        except Exception as e:
            raise Exception(f"Erro na análise visual: {str(e)}")
    
    def _extract_json_from_response(self, response: str) -> str:
        """Extrai JSON da resposta do LLM"""
        import re
        
        # Remove markdown code blocks
        response = re.sub(r'```json\s*', '', response)
        response = re.sub(r'```\s*$', '', response)
        
        # Procura por JSON válido
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            return json_match.group(0)
        
        return response.strip()

    def _response_to_text(self, content: Any) -> str:
        """Converte respostas textuais ou multipart em string."""
        if isinstance(content, str):
            return content

        if isinstance(content, list):
            text_parts = []
            for part in content:
                if isinstance(part, dict):
                    text_parts.append(str(part.get("text") or part.get("content") or ""))
                else:
                    text_parts.append(str(part))
            return "".join(text_parts)

        return str(content)
    
    def cleanup_temp_images(self, image_paths: List[str]):
        """Remove imagens temporárias após análise"""
        try:
            for image_path in image_paths:
                if os.path.exists(image_path):
                    os.remove(image_path)
            
            # Remove diretório se vazio
            temp_dir = os.path.dirname(image_paths[0]) if image_paths else None
            if temp_dir and os.path.exists(temp_dir) and not os.listdir(temp_dir):
                os.rmdir(temp_dir)
                
        except Exception as e:
            print(f"⚠️ Aviso: Erro ao limpar imagens temporárias: {str(e)}")
    
    def __call__(self, state: AudioState) -> AudioState:
        """Executa a análise visual do documento"""
        image_paths = []
        
        try:
            print("🔍 Iniciando análise visual do documento...")
            
            # Converte PDF em imagens
            image_paths = self.convert_pdf_to_images(state.input_document_path)
            print(f"📸 {len(image_paths)} páginas convertidas para análise")
            
            # Analisa interfaces visuais
            print(f"🤖 Analisando elementos grifados com {self.provider.upper()}...")
            analysis = self.analyze_visual_interface(image_paths)
            
            # Atualiza estado
            state.document_analysis = analysis
            state.current_phase = "script_generation"
            
            print(f"✅ Análise visual concluída!")
            print(f"📊 Sistema: {analysis.system_name}")
            print(f"📝 Total de passos extraídos: {analysis.total_steps}")
            print(f"🎯 Fluxo UI: {analysis.ui_flow_description}")
            
            # Mostra resumo dos passos
            print("\n📋 PASSOS IDENTIFICADOS:")
            for step in analysis.steps[:5]:  # Mostra primeiros 5
                print(f"  {step.step_number}. [{step.action_type}] {step.target_element} - {step.description[:60]}...")
            
            if len(analysis.steps) > 5:
                print(f"  ... e mais {len(analysis.steps) - 5} passos")
            
            return state
            
        except Exception as e:
            state.analysis_errors.append(str(e))
            print(f"❌ Erro na análise visual: {str(e)}")
            return state
            
        finally:
            # Limpa imagens temporárias
            if image_paths:
                self.cleanup_temp_images(image_paths)
