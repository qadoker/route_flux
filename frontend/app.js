/**
 * RouteFlux Frontend Application
 */

// API Configuration
const API_BASE_URL = 'http://localhost:8000';

// DOM Elements
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const browseBtn = document.getElementById('browseBtn');
const fileInfo = document.getElementById('fileInfo');
const fileName = document.getElementById('fileName');
const fileSize = document.getElementById('fileSize');
const removeFile = document.getElementById('removeFile');
const optionsSection = document.getElementById('optionsSection');
const generateBtn = document.getElementById('generateBtn');
const statsPreview = document.getElementById('statsPreview');
const processingSection = document.getElementById('processingSection');
const resultSection = document.getElementById('resultSection');
const resultVideo = document.getElementById('resultVideo');
const downloadBtn = document.getElementById('downloadBtn');
const newVideoBtn = document.getElementById('newVideoBtn');

// State
let selectedFile = null;
let selectedPreset = 'instagram_reels';
let currentJobId = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
});

function initializeEventListeners() {
    // File upload events
    dropZone.addEventListener('click', () => fileInput.click());
    browseBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        fileInput.click();
    });
    
    fileInput.addEventListener('change', handleFileSelect);
    
    // Drag and drop
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });
    
    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });
    
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFile(files[0]);
        }
    });
    
    // Remove file
    removeFile.addEventListener('click', clearFile);
    
    // Preset buttons
    document.querySelectorAll('.preset-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.preset-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            selectedPreset = btn.dataset.preset;
        });
    });
    
    // Duration slider
    const durationSlider = document.getElementById('durationSlider');
    const durationValue = document.getElementById('durationValue');
    durationSlider.addEventListener('input', () => {
        durationValue.textContent = durationSlider.value;
    });
    
    // Generate button
    generateBtn.addEventListener('click', generateVideo);
    
    // Download button
    downloadBtn.addEventListener('click', downloadVideo);
    
    // New video button
    newVideoBtn.addEventListener('click', resetToUpload);
}

function handleFileSelect(e) {
    const files = e.target.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

function handleFile(file) {
    if (!file.name.toLowerCase().endsWith('.gpx')) {
        showError('Please select a GPX file');
        return;
    }
    
    selectedFile = file;
    
    // Update UI
    dropZone.style.display = 'none';
    fileInfo.style.display = 'flex';
    optionsSection.style.display = 'block';
    generateBtn.style.display = 'flex';
    
    fileName.textContent = file.name;
    fileSize.textContent = formatFileSize(file.size);
    
    // Analyze GPX
    analyzeGPX(file);
}

function clearFile() {
    selectedFile = null;
    fileInput.value = '';
    
    dropZone.style.display = 'block';
    fileInfo.style.display = 'none';
    optionsSection.style.display = 'none';
    generateBtn.style.display = 'none';
    statsPreview.style.display = 'none';
}

async function analyzeGPX(file) {
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/analyze-gpx`, {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to analyze GPX');
        }
        
        const data = await response.json();
        displayStats(data);
        
    } catch (error) {
        console.error('Analysis error:', error);
        // Don't show error, just hide stats - user can still generate video
    }
}

function displayStats(data) {
    const stats = data.stats;
    
    document.getElementById('statDistance').textContent = `${stats.distance.km} km`;
    document.getElementById('statDuration').textContent = stats.duration.formatted;
    document.getElementById('statSpeed').textContent = `${stats.speed.avg_kmh} km/h`;
    document.getElementById('statElevation').textContent = `+${stats.elevation.gain_m} m`;
    
    statsPreview.style.display = 'block';
}

async function generateVideo() {
    if (!selectedFile) return;
    
    const duration = document.getElementById('durationSlider').value;
    const watermark = document.getElementById('watermarkInput').value;
    
    // Show processing UI
    document.querySelector('.upload-card').style.display = 'none';
    statsPreview.style.display = 'none';
    processingSection.style.display = 'block';
    
    const formData = new FormData();
    formData.append('file', selectedFile);
    
    try {
        // Start video generation
        const response = await fetch(
            `${API_BASE_URL}/api/v1/generate-video?duration_seconds=${duration}&preset=${selectedPreset}&watermark=${encodeURIComponent(watermark)}`,
            {
                method: 'POST',
                body: formData
            }
        );
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Failed to start video generation');
        }
        
        const data = await response.json();
        currentJobId = data.job_id;
        
        // Poll for completion
        pollJobStatus(data.job_id);
        
    } catch (error) {
        console.error('Generation error:', error);
        showError(error.message);
        resetToUpload();
    }
}

async function pollJobStatus(jobId) {
    const progressFill = document.getElementById('progressFill');
    const processingStatus = document.getElementById('processingStatus');
    
    let progress = 0;
    const progressInterval = setInterval(() => {
        if (progress < 90) {
            progress += Math.random() * 5;
            progressFill.style.width = `${Math.min(progress, 90)}%`;
        }
    }, 500);
    
    const checkStatus = async () => {
        try {
            const response = await fetch(`${API_BASE_URL}/api/v1/job/${jobId}`);
            const data = await response.json();
            
            if (data.status === 'completed') {
                clearInterval(progressInterval);
                progressFill.style.width = '100%';
                processingStatus.textContent = 'Video ready!';
                
                setTimeout(() => {
                    showResult(data);
                }, 500);
                
            } else if (data.status === 'failed') {
                clearInterval(progressInterval);
                throw new Error(data.error || 'Video generation failed');
                
            } else {
                // Still processing, check again
                processingStatus.textContent = 'Rendering frames...';
                setTimeout(checkStatus, 2000);
            }
            
        } catch (error) {
            clearInterval(progressInterval);
            console.error('Status check error:', error);
            showError(error.message);
            resetToUpload();
        }
    };
    
    checkStatus();
}

function showResult(data) {
    processingSection.style.display = 'none';
    resultSection.style.display = 'block';
    
    const videoUrl = `${API_BASE_URL}${data.video_url}`;
    resultVideo.src = videoUrl;
    resultVideo.load();
}

function downloadVideo() {
    if (!currentJobId) return;
    
    const downloadUrl = `${API_BASE_URL}/api/v1/download/${currentJobId}`;
    window.open(downloadUrl, '_blank');
}

function resetToUpload() {
    processingSection.style.display = 'none';
    resultSection.style.display = 'none';
    document.querySelector('.upload-card').style.display = 'block';
    
    clearFile();
    currentJobId = null;
    
    // Reset progress
    document.getElementById('progressFill').style.width = '0%';
    document.getElementById('processingStatus').textContent = 'Rendering frames';
}

function showError(message) {
    // Simple alert for now - could be improved with a toast notification
    alert(`Error: ${message}`);
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}
