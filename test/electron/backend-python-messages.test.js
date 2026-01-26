'use strict';

const { processPythonJsonMessage } = require('../../electron/backend/python-messages');

describe('electron/backend/python-messages', () => {
  it('no-ops on invalid input', () => {
    const sendAppStatus = vi.fn();
    processPythonJsonMessage({ jsonMessage: null, sendAppStatus });
    expect(sendAppStatus).not.toHaveBeenCalled();
  });

  it('sends app:status for any message with status', () => {
    const sendAppStatus = vi.fn();

    processPythonJsonMessage({
      jsonMessage: { status: 'PYTHON_STARTED' },
      sendAppStatus,
      updateServiceStatus: vi.fn(),
      log: { log: vi.fn(), error: vi.fn() }
    });

    expect(sendAppStatus).toHaveBeenCalledWith({ status: 'PYTHON_STARTED' });
  });

  it('handles PYTHON_STARTED: updates python service', () => {
    const updateServiceStatus = vi.fn();

    processPythonJsonMessage({
      jsonMessage: { status: 'PYTHON_STARTED' },
      sendAppStatus: vi.fn(),
      updateServiceStatus,
      log: { log: vi.fn(), error: vi.fn() }
    });

    expect(updateServiceStatus).toHaveBeenCalledWith('python', true);
  });

  it('handles SERVICES_READY: updates services and schedules dashboard load', () => {
    const updateServiceStatus = vi.fn();
    const scheduleLoadDashboard = vi.fn();

    processPythonJsonMessage({
      jsonMessage: { status: 'SERVICES_READY' },
      sendAppStatus: vi.fn(),
      updateServiceStatus,
      scheduleLoadDashboard,
      log: { log: vi.fn(), error: vi.fn() }
    });

    expect(updateServiceStatus).toHaveBeenCalledWith('services', true);
    expect(scheduleLoadDashboard).toHaveBeenCalledTimes(1);
  });

  it('handles ERROR: sends app:error message with fallback', () => {
    const sendAppError = vi.fn();

    processPythonJsonMessage({
      jsonMessage: { status: 'ERROR' },
      sendAppStatus: vi.fn(),
      sendAppError,
      updateServiceStatus: vi.fn(),
      log: { log: vi.fn(), error: vi.fn() }
    });

    expect(sendAppError).toHaveBeenCalledWith({ message: 'Unknown error occurred' });
  });

  it('does not throw if sendAppStatus throws', () => {
    const log = { log: vi.fn(), error: vi.fn() };

    expect(() =>
      processPythonJsonMessage({
        jsonMessage: { status: 'PYTHON_STARTED' },
        sendAppStatus: () => {
          throw new Error('boom');
        },
        updateServiceStatus: vi.fn(),
        log
      })
    ).not.toThrow();

    expect(log.error).toHaveBeenCalled();
  });
});
