'use strict';

const { buildPythonArgs, isTruthy } = require('../../electron/backend/python-args');

describe('electron/backend/python-args', () => {
  describe('isTruthy()', () => {
    it('treats booleans as expected', () => {
      expect(isTruthy(true)).toBe(true);
      expect(isTruthy(false)).toBe(false);
    });

    it('treats numbers as expected', () => {
      expect(isTruthy(1)).toBe(true);
      expect(isTruthy(0)).toBe(false);
      expect(isTruthy(2)).toBe(false);
    });

    it('treats strings as expected (case/whitespace)', () => {
      expect(isTruthy('1')).toBe(true);
      expect(isTruthy(' true ')).toBe(true);
      expect(isTruthy('YES')).toBe(true);
      expect(isTruthy('y')).toBe(true);
      expect(isTruthy('no')).toBe(false);
      expect(isTruthy('')).toBe(false);
    });

    it('treats other types as false', () => {
      expect(isTruthy(null)).toBe(false);
      expect(isTruthy(undefined)).toBe(false);
      expect(isTruthy({})).toBe(false);
    });
  });

  describe('buildPythonArgs()', () => {
    it('defaults to electron mode enabled', () => {
      expect(buildPythonArgs()).toEqual(['--electron-mode']);
    });

    it('can disable electron mode', () => {
      expect(buildPythonArgs({ electronMode: false })).toEqual([]);
    });

    it('adds --dry-run when firehoseDryRun is truthy', () => {
      expect(buildPythonArgs({ firehoseDryRun: '1' })).toEqual(['--electron-mode', '--dry-run']);
      expect(buildPythonArgs({ electronMode: false, firehoseDryRun: true })).toEqual(['--dry-run']);
    });

    it('does not add --dry-run when firehoseDryRun is falsy', () => {
      expect(buildPythonArgs({ firehoseDryRun: '0' })).toEqual(['--electron-mode']);
    });
  });
});
