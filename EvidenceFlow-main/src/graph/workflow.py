from typing import Dict, Any
from langgraph.graph import StateGraph, END
from ..models.state import AudioState
from ..nodes.visual_document_analyzer import VisualDocumentAnalyzer
from ..nodes.script_generator import ScriptGenerator
from ..nodes.audio_generator import AudioGenerator
from ..nodes.llm_provider import normalize_provider
import os

class AudioTutorialWorkflow:
    """Grafo de Estados para geração de áudio tutorial (3 fases)"""
    
    def __init__(
        self,
        gemini_api_key: str = None,
        openai_api_key: str = None,
        audio_config: Dict[str, Any] = None,
        llm_provider: str = None,
        vision_provider: str = None,
        text_provider: str = None,
    ):
        self.gemini_api_key = gemini_api_key
        self.openai_api_key = openai_api_key
        self.audio_config = audio_config or {"provider": "edge-tts"}
        self.vision_provider = normalize_provider(
            vision_provider or llm_provider or os.getenv("VISION_PROVIDER") or os.getenv("LLM_PROVIDER") or "gemini"
        )
        self.text_provider = normalize_provider(
            text_provider or llm_provider or os.getenv("TEXT_PROVIDER") or os.getenv("LLM_PROVIDER") or self.vision_provider
        )
        
        # Inicializa nodes (apenas 3 fases)
        self.document_analyzer = VisualDocumentAnalyzer(
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
            provider=self.vision_provider,
        )
        self.script_generator = ScriptGenerator(
            gemini_api_key=gemini_api_key,
            openai_api_key=openai_api_key,
            provider=self.text_provider,
        )
        self.audio_generator = AudioGenerator(
            provider=self.audio_config.get("provider", "edge-tts"),
            voice_config=self.audio_config.get("voice_config", {})
        )
        
        # Constrói grafo
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Constrói o grafo de estados do workflow (3 fases)"""
        
        # Define o grafo
        workflow = StateGraph(AudioState)
        
        # Adiciona apenas os 3 nodes essenciais
        workflow.add_node("analyze_document", self.document_analyzer)
        workflow.add_node("generate_script", self.script_generator)
        workflow.add_node("generate_audio", self.audio_generator)
        
        # Define ponto de entrada
        workflow.set_entry_point("analyze_document")
        
        # Define transições condicionais
        workflow.add_conditional_edges(
            "analyze_document",
            self._should_continue_after_analysis,
            {
                "continue": "generate_script",
                "error": END
            }
        )
        
        workflow.add_conditional_edges(
            "generate_script",
            self._should_continue_after_script,
            {
                "continue": "generate_audio",
                "error": END
            }
        )
        
        # Finaliza após geração de áudio
        workflow.add_edge("generate_audio", END)
        
        return workflow.compile()
    
    def _should_continue_after_analysis(self, state: AudioState) -> str:
        """Decide se continua após análise do documento"""
        if state.analysis_errors:
            return "error"
        if state.document_analysis is None:
            return "error"
        return "continue"
    
    def _should_continue_after_script(self, state: AudioState) -> str:
        """Decide se continua após geração do roteiro"""
        if state.script_errors:
            return "error"
        if state.narrative_script is None:
            return "error"
        return "continue"
    
    def run(self, input_document_path: str, output_directory: str = "output") -> AudioState:
        """Executa o workflow completo (3 fases)"""
        
        # Estado inicial
        initial_state = AudioState(
            input_document_path=input_document_path,
            output_directory=output_directory,
            audio_config=self.audio_config
        )
        
        print("🚀 Iniciando geração de áudio tutorial...")
        print(f"📄 Documento: {input_document_path}")
        print(f"📁 Saída: {output_directory}")
        print("-" * 50)
        
        # Executa grafo
        try:
            final_state = self.graph.invoke(initial_state)
            
            if final_state.audio_generation and final_state.audio_generation.audio_files:
                print("\n🎉 ÁUDIO TUTORIAL GERADO COM SUCESSO!")
                print(f"🎵 Arquivo: {final_state.audio_generation.audio_files[0]}")
                print(f"⏱️ Duração: {final_state.audio_generation.total_duration}s")
                print(f"🎤 Voz: {final_state.audio_generation.voice_id}")
            else:
                print("\n❌ GERAÇÃO INTERROMPIDA")
                self._print_errors(final_state)
            
            return final_state
            
        except Exception as e:
            print(f"\n💥 ERRO CRÍTICO NO WORKFLOW: {str(e)}")
            initial_state.processing_errors.append(str(e))
            return initial_state
    
    def _print_errors(self, state: AudioState):
        """Imprime erros encontrados durante o processamento"""
        all_errors = (
            state.analysis_errors + 
            state.script_errors + 
            state.audio_errors
        )
        
        if all_errors:
            print("Erros encontrados:")
            for i, error in enumerate(all_errors, 1):
                print(f"  {i}. {error}")
    
    def run_partial(self, input_document_path: str, phases: list = None) -> AudioState:
        """Executa apenas fases específicas do workflow"""
        phases = phases or ["analysis", "script_generation"]
        
        initial_state = AudioState(
            input_document_path=input_document_path,
            output_directory="output_partial"
        )
        
        print(f"🧪 Executando fases: {', '.join(phases)}")
        
        current_state = initial_state
        
        if "analysis" in phases:
            print("📊 Executando análise...")
            current_state = self.document_analyzer(current_state)
        
        if "script_generation" in phases and not current_state.analysis_errors:
            print("📝 Executando geração de roteiro...")
            current_state = self.script_generator(current_state)
        
        if "audio_generation" in phases and not current_state.script_errors:
            print("🎵 Executando geração de áudio...")
            current_state = self.audio_generator(current_state)
        
        return current_state
