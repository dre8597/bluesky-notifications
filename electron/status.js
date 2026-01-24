let progress = 10;
const progressBar = document.getElementById('progress');

// Track which services have started
let servicesStarted = {
  docker: false,
  prometheus: false,
  grafana: false,
  firehose: false
};

// Update progress based on services started
function updateProgress() {
  const startedCount = Object.values(servicesStarted).filter(Boolean).length;
  const totalServices = Object.keys(servicesStarted).length;
  const newProgress = Math.max(10, (startedCount / totalServices) * 100);
  
  if (newProgress > progress) {
    progress = newProgress;
    progressBar.style.width = progress + '%';
  }
}

// Update service status in UI
function updateServiceStatus(serviceId, status, text) {
  const statusItem = document.getElementById(serviceId);
  if (statusItem) {
    const icon = statusItem.querySelector('.status-icon');
    const textEl = statusItem.querySelector('.status-text');
    
    if (status === 'success') {
      icon.innerHTML = '✓';
      icon.className = 'status-icon success';
      servicesStarted[serviceId.replace('-status', '')] = true;
    } else if (status === 'error') {
      icon.innerHTML = '✗';
      icon.className = 'status-icon error';
      icon.style.color = '#f44336';
    } else {
      icon.innerHTML = '⟳';
      icon.className = 'status-icon loading';
    }
    
    if (text) {
      textEl.textContent = text;
    }
    
    updateProgress();
  }
}

// Listen for messages from the main process
window.electron?.receive('app:status', (status) => {
  console.log('Status update:', status);
  
  if (status.status === 'PYTHON_STARTED') {
    updateServiceStatus('firehose-status', 'success', 'Firehose service started');
  } else if (status.status === 'SERVICES_READY') {
    // Mark all services as completed
    updateServiceStatus('docker-status', 'success', 'Docker services started');
    updateServiceStatus('prometheus-status', 'success', 'Prometheus started');
    updateServiceStatus('grafana-status', 'success', 'Grafana started');
    updateServiceStatus('firehose-status', 'success', 'Firehose service started');
  }
});

window.electron?.receive('service:status', (statusData) => {
  console.log('Service status update:', statusData);
  
  if (statusData.service === 'python' && statusData.status) {
    updateServiceStatus('firehose-status', 'success', 'Firehose service started');
  }
});

window.electron?.receive('app:error', (error) => {
  console.error('Application error:', error);
  
  // Show error in UI
  const container = document.querySelector('.container');
  const errorDiv = document.createElement('div');
  errorDiv.style.cssText = `
    background: #f44336;
    color: white;
    padding: 15px;
    border-radius: 5px;
    margin-top: 20px;
    text-align: left;
  `;
  errorDiv.innerHTML = `
    <strong>Error:</strong> ${error.message || 'An unknown error occurred'}
  `;
  container.appendChild(errorDiv);
});

window.electron?.receive('app:ready', () => {
  console.log('Dashboard ready');
  progress = 100;
  progressBar.style.width = '100%';
});

// Start with initial progress
updateProgress();
