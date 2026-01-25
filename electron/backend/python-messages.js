'use strict';

/**
 * Process a JSON message emitted by the Python backend.
 *
 * This function is kept free of Electron globals; callers pass callbacks.
 */
function processPythonJsonMessage({
  jsonMessage,
  sendAppStatus,
  sendAppError,
  updateServiceStatus,
  scheduleLoadDashboard,
  log = console
} = {}) {
  if (!jsonMessage || typeof jsonMessage !== 'object') return;
  if (!jsonMessage.status) return;

  try {
    if (typeof sendAppStatus === 'function') {
      sendAppStatus(jsonMessage);
    }
  } catch (err) {
    log?.error?.('Failed sending app:status:', err);
  }

  switch (jsonMessage.status) {
    case 'PYTHON_STARTED':
      log?.log?.('Python backend started successfully');
      updateServiceStatus?.('python', true);
      break;

    case 'SERVICES_READY':
      log?.log?.('All services are ready, loading dashboard...');
      updateServiceStatus?.('services', true);
      // Give it a moment for everything to fully initialize.
      if (typeof scheduleLoadDashboard === 'function') {
        scheduleLoadDashboard();
      }
      break;

    case 'ERROR': {
      const message = jsonMessage.message || 'Unknown error occurred';
      log?.error?.('Error from Python:', message);
      try {
        if (typeof sendAppError === 'function') {
          sendAppError({ message });
        }
      } catch (err) {
        log?.error?.('Failed sending app:error:', err);
      }
      break;
    }

    default:
      log?.log?.('Unknown status from Python:', jsonMessage.status);
  }
}

module.exports = {
  processPythonJsonMessage
};
