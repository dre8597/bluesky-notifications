// @ts-check
const { defineConfig } = require('vitest/config');

/**
 * Vitest Configuration for Bluesky Notifications Dashboard
 * 
 * Coverage Policy: See docs/testing-and-coverage.md
 * Current Milestone: A (Post-Tooling Setup)
 * 
 * Thresholds (Milestone A):
 * - Overall Lines: >= 80% (will be enabled in Step 2)
 * - Overall Branches: >= 75% (will be enabled in Step 2)
 * - Preload Security Surface: >= 95% branches (will be enabled in Step 4)
 */
module.exports = defineConfig({
  test: {
    // Test environment for Node.js/Electron tests
    environment: 'node',
    
    // Enable globals to avoid needing import statements
    globals: true,
    
    // Coverage configuration
    coverage: {
      provider: 'v8',
      
      // Output formats (CI-friendly)
      reporter: ['text', 'lcov', 'html'],
      
      // Explicitly include application code for coverage measurement
      // This ensures all source files are reported, even if not imported by tests
      // (Added in Step 1 to generate baseline coverage report)
      include: [
        'electron/**/*.js',
      ],
      
      // Coverage output directory
      reportsDirectory: './coverage',
      
      // Exclusions (per policy: Section 3)
      exclude: [
        // Third-party dependencies
        'node_modules/**',
        
        // Build artifacts
        'dist/**',
        'build/**',
        
        // Coverage output
        'coverage/**',
        
        // Packaged resources (duplicates of source)
        'resources/**',
        
        // Python virtual environment (legacy artifact)
        'venv/**',
        
        // Config files
        '**/*.config.js',
        '**/*.config.ts',
        
        // Test files themselves
        '**/*.test.js',
        '**/*.test.ts',
        '**/*.spec.js',
        '**/*.spec.ts',
        'test/**',
        'tests/**',
        
        // IDE/tooling
        '.vscode/**',
        '.idea/**',

        // Root-level CLI/build scripts (validated via smoke/manual runs)
        'build-desktop.js',
        'build-detect.js',
        'check-environment.js',
        'debug-start.js',
        'fix-icons.js',
        'start-detect.js',
        'start-dev-helpers.js',
        'test-build.js',
        'test-icons.js',

        // Electron bootstrap glue (covered via unit tests of extracted modules + E2E)
        'electron/main.js',

        // Renderer-only DOM code (covered via Playwright E2E)
        'electron/status.js',
      ],
      
      // Milestone A Thresholds (Section 4.1)
      // NOTE: Thresholds are initially set to 0 until real tests are added in Step 2
      // Will be enabled after refactoring entry scripts (Step 2)
      lines: 0,
      branches: 0,
      functions: 0,
      statements: 0,
      
      // Per-file enforcement
      perFile: false,
      
      // Only report coverage for files that are actually imported by tests
      // This prevents reporting 0% for all files before tests are written
      // NOTE: Set to true temporarily in Step 1 to generate baseline report
      //       Set back to false for normal development to avoid noisy 0% reports
      //       Will be set to true again when enforcing thresholds in Step 2
      all: false,
    },
    
    // Test file patterns
    include: [
      'test/**/*.test.js',
      'test/**/*.spec.js',
      '**/__tests__/**/*.js',
    ],
    
    // Global test timeout (10 seconds)
    testTimeout: 10000,
  },
});
