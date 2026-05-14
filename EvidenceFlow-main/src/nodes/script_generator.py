from typing import List
from langchain_core.messages import HumanMessage, SystemMessage
from ..models.state import AudioState, NarrativeScript
from .llm_provider import build_chat_model, invoke_with_retries, normalize_provider
import json
import os

class ScriptGenerator:
    """Node 2: Gerador de Roteiro - Cria narrativa fluida a partir dos passos"""
    
    def __init__(
        self,
        gemini_api_key: str = None,
        openai_api_key: str = None,
        provider: str = None,
        model: str = None,
    ):
        self.provider = normalize_provider(
            provider or os.getenv("TEXT_PROVIDER") or os.getenv("LLM_PROVIDER") or "gemini"
        )
        self.llm = build_chat_model(
            self.provider,
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
            temperature=0.2,  # Meio termo entre criatividade e precisão
            model=model,
            model_env_names=["TEXT_MODEL", "OPENAI_TEXT_MODEL", "GEMINI_TEXT_MODEL"],
            force_json_output=True,
        )
    
    def generate_narrative_script(self, state: AudioState) -> NarrativeScript:
        """Gera roteiro narrativo baseado na análise do documento"""
        
        analysis = state.document_analysis
        
        system_prompt = """
        Você é um especialista em roteiros para vídeos tutoriais técnicos.
        Crie narrativas claras e informativas, mas sem excessos desnecessários.
        
        DIRETRIZES PARA O ROTEIRO:
        1. Use linguagem clara e profissional
        2. Inclua detalhes importantes para compreensão
        3. Evite repetições e redundâncias excessivas
        4. Faça transições naturais entre os passos
        5. Mencione elementos da interface quando relevante
        6. Use conectivos para fluidez: "agora", "em seguida", "então"
        7. Mantenha 2-3 frases por passo (nem muito curto, nem muito longo)
        8. Foque no essencial sem ser superficial
        
        ESTRUTURA:
        - Introdução: Apresente o processo brevemente
        - Narração por passo: Explique a ação com contexto necessário
        - Conclusão: Resuma o resultado alcançado
        
        FORMATO DE SAÍDA (JSON):
        {
            "introduction": "Texto de introdução do vídeo",
            "step_narrations": ["Narração do passo 1", "Narração do passo 2", ...],
            "conclusion": "Texto de conclusão",
            "estimated_duration": 180
        }
        """
        
        # Prepara informações dos passos visuais
        steps_info = []
        for step in analysis.steps:
            step_info = f"""
            Passo {step.step_number}: {step.description}
            Ação: {step.action_type.value}
            Elemento alvo: {step.target_element}
            Contexto UI: {step.ui_context}
            Observações: {step.notes or 'N/A'}
            """
            steps_info.append(step_info)
        
        human_prompt = f"""
        Crie um roteiro narrativo para tutorial baseado nas seguintes informações:
        
        DOCUMENTO: {analysis.title}
        SISTEMA: {analysis.system_name}
        CONTEXTO: {analysis.context}
        TOTAL DE PASSOS: {analysis.total_steps}
        
        PASSOS DO PROCESSO:
        {chr(10).join(steps_info)}
        
        DIRETRIZES PARA NARRAÇÃO:
        - Mencione elementos da interface quando necessário
        - Inclua contexto suficiente para compreensão
        - Use linguagem que guie o usuário ("clique no botão", "preencha o campo")
        - Evite repetições desnecessárias mas mantenha clareza
        - Faça transições naturais entre ações
        - 2-3 frases por passo (detalhado mas não excessivo)
        - Antecipe resultados importantes das ações
        
        Retorne APENAS o JSON estruturado.
        Duração: ~18-20 segundos por passo + introdução/conclusão.
        """
        
        try:
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt)
            ]
            
            response = invoke_with_retries(self.llm, messages)
            
            # Extrai JSON da resposta
            json_text = self._extract_json_from_response(response.content)
            script_data = json.loads(json_text)
            
            return NarrativeScript(
                introduction=script_data["introduction"],
                step_narrations=script_data["step_narrations"],
                conclusion=script_data["conclusion"],
                estimated_duration=script_data["estimated_duration"]
            )
            
        except Exception as e:
            raise Exception(f"Erro na geração do roteiro: {str(e)}")
    
    def _extract_json_from_response(self, response: str) -> str:
        """Extrai JSON da resposta do LLM"""
        import re
        
        # Remove markdown code blocks se existirem
        response = re.sub(r'```json\s*', '', response)
        response = re.sub(r'```\s*$', '', response)
        
        # Procura por JSON válido
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            return json_match.group(0)
        
        return response.strip()
    
    def __call__(self, state: AudioState) -> AudioState:
        """Executa a geração do roteiro"""
        try:
            if not state.document_analysis:
                raise Exception("Análise do documento não encontrada")
            
            # Gera roteiro narrativo
            script = self.generate_narrative_script(state)
            
            # Atualiza estado
            state.narrative_script = script
            state.current_phase = "audio_generation"
            
            print(f"✅ Roteiro gerado")
            print(f"⏱️ Duração estimada: {script.estimated_duration}s")
            print(f"📝 Passos narrados: {len(script.step_narrations)}")
            
            return state
            
        except Exception as e:
            state.script_errors.append(str(e))
            print(f"❌ Erro na geração do roteiro: {str(e)}")
            return state
