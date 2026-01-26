'use strict';

function isTruthy(value) {
  if (value === true) return true;
  if (typeof value === 'number') return value === 1;
  if (typeof value === 'string') {
    const v = value.trim().toLowerCase();
    return v === '1' || v === 'true' || v === 'yes' || v === 'y';
  }
  return false;
}

/**
 * Build Python args for start.py.
 * Pure/DI-friendly: caller supplies flags.
 */
function buildPythonArgs({ electronMode = true, firehoseDryRun } = {}) {
  const args = [];
  if (electronMode) args.push('--electron-mode');
  if (isTruthy(firehoseDryRun)) args.push('--dry-run');
  return args;
}

module.exports = {
  buildPythonArgs,
  isTruthy
};
