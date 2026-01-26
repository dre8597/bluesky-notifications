/**
 * Simple helper functions for testing the Vitest harness
 * 
 * This module provides basic utilities to validate that the test
 * infrastructure is working correctly. Subsequent steps will add
 * real tests for application code.
 */

/**
 * Add two numbers together
 * @param {number} a - First number
 * @param {number} b - Second number
 * @returns {number} Sum of a and b
 */
function add(a, b) {
  return a + b;
}

/**
 * Check if a value is defined (not null or undefined)
 * @param {*} value - Value to check
 * @returns {boolean} True if value is defined
 */
function isDefined(value) {
  return value !== null && value !== undefined;
}

/**
 * Get the Node.js platform identifier
 * @returns {string} Platform string (darwin, win32, linux, etc.)
 */
function getPlatform() {
  return process.platform;
}

module.exports = {
  add,
  isDefined,
  getPlatform,
};
