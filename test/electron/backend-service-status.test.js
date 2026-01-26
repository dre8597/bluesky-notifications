'use strict';

const { createServiceStatusTracker } = require('../../electron/backend/service-status');

describe('electron/backend/service-status', () => {
  it('initializes with defaults and merges initialStatus', () => {
    const tracker = createServiceStatusTracker({ initialStatus: { docker: true } });
    expect(tracker.getAll()).toEqual({ python: false, docker: true, services: false });
  });

  it('update() sets state and calls send with expanded allServices', () => {
    const send = vi.fn();
    const tracker = createServiceStatusTracker({ send });

    tracker.update('python', true);

    expect(send).toHaveBeenCalledWith({
      service: 'python',
      status: true,
      allServices: { python: true, docker: false, services: false }
    });
  });

  it('update() ignores invalid service name', () => {
    const send = vi.fn();
    const tracker = createServiceStatusTracker({ send });
    tracker.update('', true);
    expect(send).not.toHaveBeenCalled();
  });

  it('does not throw if send throws (logs error)', () => {
    const send = vi.fn(() => {
      throw new Error('boom');
    });
    const log = { error: vi.fn() };

    const tracker = createServiceStatusTracker({ send, log });

    expect(() => tracker.update('docker', true)).not.toThrow();
    expect(log.error).toHaveBeenCalled();
  });
});
