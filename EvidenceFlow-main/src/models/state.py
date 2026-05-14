from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from enum import Enum

class DocumentType(str, Enum):
    """Tipos de documento suportados"""
    QA_TUTORIAL = "qa_tutorial"
    USER_MANUAL = "user_manual"
    TECHNICAL_GUIDE = "technical_guide"
    PROCESS_DOCUMENTATION = "process_documentation"

class ActionType(str, Enum):
    """Tipos de ação identificados na interface"""
    CLICK = "CLICK"
    INPUT = "INPUT"
    VERIFY = "VERIFY"
    SELECT = "SELECT"
    NAVIGATE = "NAVIGATE"
    UPLOAD = "UPLOAD"
    DOWNLOAD = "DOWNLOAD"
    SCROLL = "SCROLL"
    HOVER = "HOVER"
    WAIT = "WAIT"

class VisualStep(BaseModel):
    """Representa um passo visual extraído da interface"""
    step_number: int
    description: str
    target_element: str
    ui_context: str
    action_type: ActionType
    visual_coordinates: Optional[Dict[str, Any]] = None  # Para futuras extensões
    screenshot_reference: Optional[str] = None
    notes: Optional[str] = None

class VisualDocumentAnalysis(BaseModel):
    """Resultado da análise visual do documento"""
    document_type: DocumentType
    title: str
    system_name: str
    total_steps: int
    steps: List[VisualStep]
    context: str
    ui_flow_description: str
    prerequisites: List[str] = Field(default_factory=list)
    
class NarrativeScript(BaseModel):
    """Roteiro narrativo gerado"""
    introduction: str
    step_narrations: List[str]
    conclusion: str
    estimated_duration: int  # em segundos
    
class AudioGeneration(BaseModel):
    """Configuração e resultado da geração de áudio"""
    provider: str  # "elevenlabs" ou "edge-tts"
    voice_id: str
    audio_files: List[str]  # caminhos dos arquivos gerados
    total_duration: int

class AudioState(BaseModel):
    """Estado principal do grafo - focado em geração de áudio tutorial"""
    
    # Input
    input_document_path: str
    output_directory: str = "output"
    
    # Fase 1 - Análise Visual
    document_analysis: Optional[VisualDocumentAnalysis] = None
    analysis_errors: List[str] = Field(default_factory=list)
    
    # Fase 2 - Roteirização  
    narrative_script: Optional[NarrativeScript] = None
    script_errors: List[str] = Field(default_factory=list)
    
    # Fase 3 - Geração de Áudio
    audio_config: Dict[str, Any] = Field(default_factory=dict)
    audio_generation: Optional[AudioGeneration] = None
    audio_errors: List[str] = Field(default_factory=list)
    
    # Controle de fluxo
    current_phase: str = "analysis"
    is_complete: bool = False
    
    class Config:
        arbitrary_types_allowed = True