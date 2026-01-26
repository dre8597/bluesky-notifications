# JavaScript Test Suite

This directory contains the JavaScript/Node.js test suite for the Bluesky Notifications Dashboard.

## Running Tests

### Run all tests once
```bash
npm run test
```

### Run tests in watch mode (auto-rerun on file changes)
```bash
npm run test:watch
```

### Run tests with coverage report
```bash
npm run test:coverage
```

## Test Structure

Tests are organized using Vitest with the following structure:

```
test/
├── README.md           # This file
├── helpers.js          # Simple test utilities
└── helpers.test.js     # Tests for helpers (starter test)
```

## Writing Tests

Tests use Vitest with globals mode enabled, so `describe`, `it`, and `expect` are available without imports:

```javascript
// test/example.test.js
const { myFunction } = require('../path/to/module');

describe('myFunction', () => {
  it('should do something', () => {
    expect(myFunction()).toBe('expected result');
  });
});
```

## Coverage Configuration

Coverage is powered by `@vitest/coverage-v8` and configured in `vitest.config.js`.

### Coverage Exclusions

The following are excluded from coverage reporting:
- `node_modules/` - Third-party dependencies
- `dist/`, `build/` - Build artifacts
- `resources/` - Packaged duplicates
- `venv/` - Python virtual environment
- Test files themselves (`**/*.test.js`, `**/*.spec.js`)

See `docs/testing-and-coverage.md` for the complete coverage policy.

### Coverage Outputs

Running `npm run test:coverage` generates:
1. **Console output** - Text summary with uncovered line numbers
2. **LCOV report** - `coverage/lcov.info` (for CI integration)
3. **HTML report** - `coverage/index.html` (open in browser)

### Current Status (Step 1: Harness Setup)

- ✅ Test runner configured (Vitest)
- ✅ Coverage provider configured (V8)
- ✅ Starter test passing (8 tests)
- ⏳ Thresholds disabled until Step 2 (real tests for entry scripts)

## Next Steps

**Step 2** will add tests for:
- `start-detect.js`
- `check-environment.js`
- `test-build.js`

**Step 3** will add tests for:
- `electron/main.js` (refactored into testable modules)

**Step 4** will add tests for:
- `electron/preload.js` (security-critical IPC whitelist)

## Troubleshooting

### Tests not running?
- Ensure you've run `npm install` to install dependencies
- Check that Node.js version is compatible (Node 20 LTS (20+))

### Coverage not showing?
- Verify files are being imported by tests (coverage only reports on imported files)
- Check `vitest.config.js` exclusions if files are unexpectedly missing

### Watch mode not updating?
- Try restarting the watch process
- Check that file patterns in `vitest.config.js` match your test files

## References

- [Vitest Documentation](https://vitest.dev/)
- [V8 Coverage Provider](https://vitest.dev/guide/coverage.html#coverage-providers)
- [Project Coverage Policy](../docs/testing-and-coverage.md)
