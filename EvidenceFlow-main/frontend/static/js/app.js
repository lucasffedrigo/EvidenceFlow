/**
 * Frontend JavaScript para Sistema de Automação de Áudio Tutoriais QA
 */

class AudioTutorialApp {
    constructor() {
        this.currentStep = 1;
        this.analysisData = null;
        this.scriptData = null;
        
        this.initializeEventListeners();
        this.updateProgress();
    }
    
    initializeEventListeners() {
        // Upload do PDF
        document.getElementById('upload-btn').addEventListener('click', () => this.uploadPDF());
        
        // Geração de áudio
        document.getElementById('generate-audio-btn').addEventListener('click', () => this.generateAudio());
        
        // Preview do roteiro
        document.getElementById('preview-script-btn').addEventListener('click', () => this.previewScript());
        
        // Novo documento
        document.getElementById('new-document-btn').addEventListener('click', () => this.resetApp());
        
        // Debug (será adicionado dinamicamente quando necessário)
        document.addEventListener('click', (e) => {
            if (e.target.id === 'debug-btn') {
                this.debugSession();
            }
        });
        
        // Validação de arquivo
        document.getElementById('pdf-file').addEventListener('change', (e) => this.validateFile(e));
    }
    
    validateFile(event) {
        const file = event.target.files[0];
        const uploadBtn = document.getElementById('upload-btn');
        
        if (file) {
            if (file.type !== 'application/pdf') {
                this.showAlert('Apenas arquivos PDF são permitidos.', 'warning');
                uploadBtn.disabled = true;
                return;
            }
            
            if (file.size > 50 * 1024 * 1024) { // 50MB
                this.showAlert('Arquivo muito grande. Máximo 50MB.', 'warning');
                uploadBtn.disabled = true;
                return;
            }
            
            uploadBtn.disabled = false;
        } else {
            uploadBtn.disabled = true;
        }
    }
    
    async uploadPDF() {
        const fileInput = document.getElementById('pdf-file');
        const file = fileInput.files[0];
        
        if (!file) {
            this.showAlert('Selecione um arquivo PDF primeiro.', 'warning');
            return;
        }
        
        // Mostra loading
        this.showLoading('upload-loading');
        this.updateStepStatus('step-upload', 'loading');
        
        const formData = new FormData();
        formData.append('pdf_file', file);
        
        try {
            const response = await fetch('/upload', {
                method: 'POST',
                body: formData
            });
            
            const data = await response.json();
            
            if (!response.ok) {
                const details = Array.isArray(data.details) ? data.details.join(' | ') : data.details;
                throw new Error([data.error, details].filter(Boolean).join(': ') || 'Erro no upload');
            }
            
            // Sucesso na análise
            this.analysisData = data.analysis;
            this.scriptData = data.script;
            
            this.updateStepStatus('step-upload', 'success');
            this.updateStepStatus('step-analysis', 'success');
            this.currentStep = 2;
            this.updateProgress();
            
            this.populateScriptEditor();
            this.showScriptSection();
            this.updateDocumentInfo();
            
        } catch (error) {
            console.error('Erro no upload:', error);
            this.showAlert(`Erro na análise: ${error.message}`, 'danger');
            this.updateStepStatus('step-upload', 'error');
        } finally {
            this.hideLoading('upload-loading');
        }
    }
    
    populateScriptEditor() {
        // Preenche introdução
        document.getElementById('introduction').value = this.scriptData.introduction;
        
        // Preenche conclusão
        document.getElementById('conclusion').value = this.scriptData.conclusion;
        
        // Preenche passos
        const stepsContainer = document.getElementById('steps-container');
        stepsContainer.innerHTML = '';
        
        this.scriptData.step_narrations.forEach((narration, index) => {
            const step = this.analysisData.steps[index];
            const stepElement = this.createStepElement(step, narration, index);
            stepsContainer.appendChild(stepElement);
        });
    }
    
    createStepElement(step, narration, index) {
        const div = document.createElement('div');
        div.className = 'step-item';
        div.innerHTML = `
            <div class="d-flex justify-content-between align-items-start mb-2">
                <div>
                    <h6 class="mb-1">
                        <span class="badge bg-primary me-2">${step.step_number}</span>
                        ${step.target_element}
                    </h6>
                    <div class="text-muted small">
                        <span class="badge action-badge bg-secondary me-1">${step.action_type}</span>
                        <i class="fas fa-map-marker-alt"></i> ${step.ui_context}
                    </div>
                </div>
            </div>
            <div class="mb-2">
                <strong>Ação:</strong> ${step.description}
                ${step.notes ? `<br><small class="text-info"><i class="fas fa-info-circle"></i> ${step.notes}</small>` : ''}
            </div>
            <div>
                <label class="form-label"><strong>Narração:</strong></label>
                <textarea class="form-control step-narration" data-step="${index}" rows="3">${narration}</textarea>
            </div>
        `;
        return div;
    }
    
    async generateAudio() {
        // Coleta dados do roteiro editado
        const introduction = document.getElementById('introduction').value.trim();
        const conclusion = document.getElementById('conclusion').value.trim();
        
        const stepNarrations = [];
        document.querySelectorAll('.step-narration').forEach(textarea => {
            stepNarrations.push(textarea.value.trim());
        });
        
        // Validação
        if (!introduction || !conclusion || stepNarrations.some(text => !text)) {
            this.showAlert('Preencha todos os campos do roteiro antes de gerar o áudio.', 'warning');
            return;
        }
        
        // Mostra loading
        this.showLoading('audio-loading');
        this.updateStepStatus('step-script', 'success');
        this.updateStepStatus('step-audio', 'loading');
        
        const requestData = {
            introduction: introduction,
            step_narrations: stepNarrations,
            conclusion: conclusion
        };
        
        try {
            const response = await fetch('/generate_audio', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestData)
            });
            
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Erro na geração de áudio');
            }
            
            // Sucesso na geração
            this.updateStepStatus('step-audio', 'success');
            this.currentStep = 3;
            this.updateProgress();
            
            this.showResultSection(data);
            
        } catch (error) {
            console.error('Erro na geração de áudio:', error);
            this.showAlert(`Erro na geração de áudio: ${error.message}`, 'danger');
            this.updateStepStatus('step-audio', 'error');
        } finally {
            this.hideLoading('audio-loading');
        }
    }
    
    previewScript() {
        const introduction = document.getElementById('introduction').value;
        const conclusion = document.getElementById('conclusion').value;
        
        const stepNarrations = [];
        document.querySelectorAll('.step-narration').forEach(textarea => {
            stepNarrations.push(textarea.value);
        });
        
        const fullScript = [introduction, ...stepNarrations, conclusion].join(' ');
        
        const previewContent = document.getElementById('script-preview-content');
        previewContent.innerHTML = `
            <div class="mb-3">
                <h6><i class="fas fa-play text-primary"></i> Introdução</h6>
                <p class="border-start border-primary ps-3">${introduction}</p>
            </div>
            
            <div class="mb-3">
                <h6><i class="fas fa-list-ol text-info"></i> Passos (${stepNarrations.length})</h6>
                ${stepNarrations.map((narration, index) => `
                    <div class="mb-2">
                        <strong>${index + 1}.</strong> ${narration}
                    </div>
                `).join('')}
            </div>
            
            <div class="mb-3">
                <h6><i class="fas fa-flag-checkered text-success"></i> Conclusão</h6>
                <p class="border-start border-success ps-3">${conclusion}</p>
            </div>
            
            <div class="alert alert-info">
                <strong>Estatísticas:</strong><br>
                Caracteres: ${fullScript.length}<br>
                Palavras: ${fullScript.split(' ').length}<br>
                Duração estimada: ${Math.ceil(fullScript.split(' ').length / 3)} segundos
            </div>
        `;
        
        const modal = new bootstrap.Modal(document.getElementById('scriptPreviewModal'));
        modal.show();
    }
    
    showScriptSection() {
        const uploadSection = document.getElementById('upload-section');
        const scriptSection = document.getElementById('script-section');
        
        uploadSection.style.display = 'none';
        scriptSection.style.display = 'block';
        scriptSection.classList.add('fade-in');
        
        // Scroll suave para a seção
        scriptSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    
    showResultSection(data) {
        // Mantém a seção de script visível para permitir edições
        const resultSection = document.getElementById('result-section');
        resultSection.style.display = 'block';
        resultSection.classList.add('fade-in');
        
        // Atualiza o botão para indicar que pode regenerar
        document.getElementById('generate-btn-text').textContent = 'Regenerar Áudio';
        const hintElement = document.getElementById('regenerate-hint');
        hintElement.style.display = 'block';
        hintElement.classList.add('fade-in');
        
        // Atualiza informações do resultado
        const sessionId = data.audio_file.split('/').pop(); // Extrai session_id da URL
        
        document.getElementById('download-link').href = data.audio_file;
        document.getElementById('file-size').textContent = this.formatFileSize(data.file_size);
        document.getElementById('segments-count').textContent = data.segments_count;
        
        // Adiciona link alternativo
        const downloadContainer = document.getElementById('download-link').parentElement;
        
        // Remove links alternativos anteriores
        const existingAlt = downloadContainer.querySelector('.alt-download');
        if (existingAlt) existingAlt.remove();
        
        // Adiciona novo link alternativo
        const altLink = document.createElement('a');
        altLink.href = `/serve_audio/${sessionId}`;
        altLink.className = 'btn btn-outline-success alt-download';
        altLink.target = '_blank';
        altLink.innerHTML = '<i class="fas fa-play"></i> Reproduzir/Baixar';
        
        downloadContainer.appendChild(altLink);
        
        // Scroll suave para a seção de resultado
        setTimeout(() => {
            resultSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 300);
    }
    
    updateDocumentInfo() {
        if (this.analysisData) {
            document.getElementById('system-name').textContent = this.analysisData.system_name;
            document.getElementById('total-steps').textContent = this.analysisData.total_steps;
            document.getElementById('estimated-duration').textContent = 
                `${Math.ceil(this.scriptData.estimated_duration / 60)} min`;
            
            document.getElementById('doc-info').style.display = 'block';
        }
    }
    
    updateProgress() {
        const progress = (this.currentStep / 3) * 100;
        const progressBar = document.getElementById('progress-bar');
        progressBar.style.width = `${progress}%`;
        progressBar.textContent = `${Math.round(progress)}%`;
    }
    
    updateStepStatus(stepId, status) {
        const step = document.getElementById(stepId);
        const icon = step.querySelector('i');
        
        // Remove classes anteriores
        icon.className = icon.className.replace(/text-\w+/, '');
        step.classList.remove('list-group-item-success', 'list-group-item-danger');
        
        switch (status) {
            case 'loading':
                icon.className += ' fas fa-spinner fa-spin text-primary';
                break;
            case 'success':
                icon.className += ' fas fa-check text-success';
                step.classList.add('list-group-item-success');
                break;
            case 'error':
                icon.className += ' fas fa-times text-danger';
                step.classList.add('list-group-item-danger');
                break;
            default:
                icon.className += ' text-muted';
        }
    }
    
    showLoading(elementId) {
        document.getElementById(elementId).style.display = 'block';
    }
    
    hideLoading(elementId) {
        document.getElementById(elementId).style.display = 'none';
    }
    
    showAlert(message, type = 'info') {
        // Remove alertas anteriores
        const existingAlerts = document.querySelectorAll('.alert-dismissible');
        existingAlerts.forEach(alert => alert.remove());
        
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        document.querySelector('.card-body').insertBefore(alertDiv, document.querySelector('.card-body').firstChild);
    }
    
    async debugSession() {
        const sessionId = this.getSessionId();
        if (!sessionId) {
            this.showAlert('Nenhuma sessão ativa para debug', 'warning');
            return;
        }
        
        try {
            const response = await fetch(`/debug/${sessionId}`);
            const data = await response.json();
            
            console.log('Debug info:', data);
            
            let debugHtml = `
                <h6>Informações de Debug</h6>
                <p><strong>Session ID:</strong> ${data.session_id}</p>
                <p><strong>Diretório da sessão existe:</strong> ${data.session_dir_exists ? '✅' : '❌'}</p>
                <p><strong>Diretório de áudio existe:</strong> ${data.audio_dir_exists ? '✅' : '❌'}</p>
                
                <h6>Arquivos da Sessão:</h6>
                <ul>${data.session_files.map(f => `<li>${f}</li>`).join('')}</ul>
                
                <h6>Arquivos de Áudio:</h6>
            `;
            
            if (data.audio_files.length > 0) {
                debugHtml += '<ul>';
                data.audio_files.forEach(file => {
                    debugHtml += `<li>${file.name} (${this.formatFileSize(file.size)})</li>`;
                });
                debugHtml += '</ul>';
            } else {
                debugHtml += '<p class="text-danger">Nenhum arquivo de áudio encontrado</p>';
            }
            
            this.showAlert(debugHtml, 'info');
            
        } catch (error) {
            console.error('Erro no debug:', error);
            this.showAlert(`Erro no debug: ${error.message}`, 'danger');
        }
    }
    
    getSessionId() {
        // Extrai session ID do link de download
        const downloadLink = document.getElementById('download-link');
        if (downloadLink && downloadLink.href) {
            const match = downloadLink.href.match(/\/download_audio\/([^\/]+)/);
            return match ? match[1] : null;
        }
        return null;
    }
    
    resetApp() {
        // Reset do estado
        this.currentStep = 1;
        this.analysisData = null;
        this.scriptData = null;
        
        // Reset da interface
        document.getElementById('upload-section').style.display = 'block';
        document.getElementById('script-section').style.display = 'none';
        document.getElementById('result-section').style.display = 'none';
        document.getElementById('doc-info').style.display = 'none';
        
        // Reset do formulário
        document.getElementById('pdf-file').value = '';
        document.getElementById('upload-btn').disabled = true;
        
        // Reset do progresso
        this.updateProgress();
        
        // Reset dos status dos passos
        ['step-upload', 'step-analysis', 'step-script', 'step-audio'].forEach(stepId => {
            this.updateStepStatus(stepId, 'default');
        });
        
        // Remove alertas
        document.querySelectorAll('.alert-dismissible').forEach(alert => alert.remove());
    }
    
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
}

// Inicializa a aplicação quando o DOM estiver carregado
document.addEventListener('DOMContentLoaded', () => {
    new AudioTutorialApp();
});
