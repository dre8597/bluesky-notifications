/**
 * Test suite for test/helpers.js
 * 
 * This is a minimal starter test to validate that:
 * 1. Vitest test runner works correctly
 * 2. Coverage reporting is functioning
 * 3. The testing infrastructure is properly configured
 * 
 * Subsequent steps will add real tests for application code.
 * 
 * Note: Using Vitest globals mode (describe, it, expect available globally)
 */

const { add, isDefined, getPlatform } = require('./helpers');

describe('Test Harness Validation', () => {
  describe('add()', () => {
    it('should add two positive numbers', () => {
      expect(add(2, 3)).toBe(5);
    });

    it('should add negative numbers', () => {
      expect(add(-1, -2)).toBe(-3);
    });

    it('should handle zero', () => {
      expect(add(0, 5)).toBe(5);
      expect(add(5, 0)).toBe(5);
    });
  });

  describe('isDefined()', () => {
    it('should return true for defined values', () => {
      expect(isDefined(0)).toBe(true);
      expect(isDefined('')).toBe(true);
      expect(isDefined(false)).toBe(true);
      expect(isDefined([])).toBe(true);
      expect(isDefined({})).toBe(true);
    });

    it('should return false for null', () => {
      expect(isDefined(null)).toBe(false);
    });

    it('should return false for undefined', () => {
      expect(isDefined(undefined)).toBe(false);
    });
  });

  describe('getPlatform()', () => {
    it('should return a valid platform string', () => {
      const platform = getPlatform();
      expect(platform).toBeTruthy();
      expect(typeof platform).toBe('string');
      
      // Should be one of the known Node.js platforms
      const validPlatforms = ['darwin', 'win32', 'linux', 'freebsd', 'openbsd', 'sunos', 'aix'];
      expect(validPlatforms).toContain(platform);
    });

    it('should match process.platform', () => {
      expect(getPlatform()).toBe(process.platform);
    });
  });
});
