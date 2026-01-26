'use strict';

/**
 * Minimal status store for backend/service readiness.
 *
 * DI-friendly: provide a `send` callback to publish updates.
 */
function createServiceStatusTracker({ initialStatus, send, log = console } = {}) {
  const state = {
    python: false,
    docker: false,
    services: false,
    ...(initialStatus && typeof initialStatus === 'object' ? initialStatus : {})
  };

  const safeSend = typeof send === 'function' ? send : () => {};

  function update(service, status) {
    if (typeof service !== 'string' || service.length === 0) return;
    state[service] = Boolean(status);

    try {
      safeSend({
        service,
        status: Boolean(status),
        allServices: { ...state }
      });
    } catch (err) {
      log?.error?.('Failed to send service status update:', err);
    }
  }

  function getAll() {
    return { ...state };
  }

  return {
    update,
    getAll
  };
}

module.exports = {
  createServiceStatusTracker
};
