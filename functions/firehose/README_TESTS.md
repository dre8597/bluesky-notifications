# Firehose Tests

This directory contains unit tests for the Bluesky Firehose notification service.

## Running Tests

```bash
# Run from project root
python -m functions.firehose.test_main
```

## Test Coverage

### `test_main.py`

Regression tests for the core firehose functionality:

#### 1. **Argument Parsing** (`TestArgumentParsing`)
- Validates `--dry-run` flag behavior
- Validates `--onesignal-app-id` flag behavior
- Tests flag combinations

#### 2. **Client Initialization** (`TestClientInitialization`)
- Dry-run mode starts without OneSignal environment variables
- Normal mode fails fast with clear error messages when config is missing
- Configuration override via CLI flags
- Global state management (`DRY_RUN`, `ONESIGNAL_APP_ID`)

#### 3. **Configuration Validation** (`TestConfigurationValidation`)
- Error messages list missing environment variables
- Error messages suggest `--dry-run` as alternative
- Clear guidance for fixing configuration issues

#### 4. **Dry-Run Behavior** (`TestDryRunBehavior`)
- Dry-run mode returns None for OneSignal client
- No OneSignal initialization in dry-run mode

## Test Characteristics

- **Hermetic**: No network calls or external dependencies
- **Fast**: All tests complete in ~0.12 seconds
- **Isolated**: Each test cleans up environment and globals
- **Standard Library**: Uses Python's built-in `unittest` (no external dependencies)

## Adding New Tests

When adding new features to the firehose:

1. Add test methods to the appropriate test class
2. Follow existing patterns for setup/teardown
3. Use descriptive test names: `test_<feature>_<scenario>`
4. Mock external dependencies (OneSignal, AtProto clients)
5. Verify both success and failure cases

## Requirements

- Python 3.8+
- No additional packages required (uses stdlib `unittest`)

## CI/CD Integration

These tests should be run as part of the verification step in any deployment pipeline:

```bash
# Example CI step
python -m functions.firehose.test_main || exit 1
```

Exit code:
- `0` = All tests passed
- `1` = One or more tests failed
