# Testing and Coverage Policy

**Version:** 1.0  
**Last Updated:** 2026-01-25  
**Status:** Active

---

## 1. Purpose and Scope

This document establishes the testing strategy and coverage requirements for the Bluesky Notifications Dashboard project. It defines what code is subject to coverage measurement, what is explicitly excluded, and the milestone-based thresholds that enforce increasing test quality over time.

**Goals:**
- Drive coverage toward **near-100% where practical** for production code
- Maintain fast, hermetic tests that don't require external services in PR CI
- Clearly document what is excluded from coverage and why
- Enable ratcheting enforcement: coverage requirements increase with each milestone

---

## 2. Language-Specific Coverage Scope

### 2.0 Electron E2E Smoke Tests (Playwright)

The project includes **optional** Playwright-based E2E smoke tests that launch the Electron app and validate:
- The main window opens and renders the **status** screen
- The preload bridge (`window.electron`) is present
- A basic IPC flow works (e.g., `app:reload` / `app:quit`)

**Important:** These tests are designed to be **non-blocking** for PRs initially.
They should be run manually (or in a nightly workflow) because full end-to-end startup
may require Docker/Grafana/Python in real deployments.

**Run locally:**
```bash
npm run e2e
```

**Install browsers (first-time):**
```bash
npm run e2e:install
```

**Notes:**
- The smoke suite sets `PLAYWRIGHT_E2E=1` to skip backend startup during the run.
- The suite also sets `GRAFANA_URL` to a local `file://` fixture (`electron/dashboard-mock.html`) so the
  status page can transition to a “dashboard” without requiring Docker/Grafana.
- Artifacts: `test-results/` and `playwright-report/` (HTML)



### 2.1 JavaScript/TypeScript Coverage

**What Counts:**
- All JavaScript source files under:
  - `electron/` (main.js, preload.js, renderer scripts)
  - Root-level entry scripts (`start-detect.js`, `check-environment.js`, `build-detect.js`, `debug-start.js`, etc.)
  - Future: any `src/` directory for refactored modules

**Tooling:**
- **Test Framework:** Vitest (to be configured in Step 2)
- **Coverage Provider:** `@vitest/coverage-v8` (Istanbul-compatible V8 coverage)
- **Configuration:** `vitest.config.js` with per-file/per-directory thresholds

**Coverage Metrics:**
- **Lines:** Primary metric for overall health
- **Branches:** Critical for logic correctness (if/else, switch, ternaries)
- **Functions:** Secondary metric (useful for API surface coverage)
- **Statements:** Tracked but not separately enforced (similar to lines)

### 2.2 Python Coverage

**What Counts:**
- All Python source files under:
  - `start.py` (orchestration script)
  - `functions/firehose/` (notification service, excluding tests)
  - Future: any additional Python services or utilities

**Tooling:**
- **Test Framework:** Python stdlib `unittest` (already in use)
- **Coverage Tool:** `coverage.py` (to be configured in Step 5)
- **Configuration:** `.coveragerc` or `pyproject.toml` with `[tool.coverage]` section

**Coverage Metrics:**
- **Lines:** Primary metric
- **Branches:** Secondary metric (less critical in Python due to simpler control flow in this codebase)

---

## 3. Exclusion Policy

### 3.1 Mandatory Exclusions (Always Excluded from Coverage)

These paths are **never** included in coverage calculations and **do not require justification** in code:

#### JavaScript/Node.js Exclusions
```
node_modules/          # Third-party dependencies
dist/                  # Build output (electron-builder artifacts)
build/                 # Intermediate build artifacts
*.min.js               # Minified third-party scripts
coverage/              # Coverage report output directory
.nyc_output/           # Legacy coverage temp files
```

#### Python Exclusions
```
venv/                  # Checked-in virtual environment (legacy artifact)
__pycache__/           # Python bytecode cache
*.pyc, *.pyo, *.pyd    # Compiled Python files
.mypy_cache/           # Type checker cache
```

#### General Exclusions
```
.git/                  # Version control metadata
.github/               # CI/CD workflows (tested via integration, not unit tests)
.vscode/, .idea/       # IDE configuration
*.log                  # Log files
docker-compose.yml     # Infrastructure-as-code (validated via E2E)
grafana/, prometheus/  # Monitoring config (validated via deployment)
resources/             # Packaged artifacts (see Section 3.2)
```

### 3.2 Justified Exclusions (Must Be Documented)

These exclusions require **explicit inline comments** with justification:

#### Duplicate/Packaged Files
- **`resources/start.py`**: This is a **copy** of the root `start.py` packaged by electron-builder for distribution. It is NOT tested directly.
  - **Rationale:** Testing the original `start.py` already covers this code. The packaged copy is validated via E2E/smoke tests.
  - **Coverage Rule:** Exclude `resources/start.py` from Python coverage via `.coveragerc`:
    ```ini
    [run]
    omit =
        resources/*
        */resources/*
    ```

#### Unreachable/Platform-Specific Branches
- **Electron OS Detection**: Code like `if (process.platform === 'darwin')` may have unreachable branches in single-platform CI.
  - **Allowed Annotation:** `/* istanbul ignore next */` ONLY when:
    1. The branch is provably unreachable in CI (e.g., macOS-only code in Linux CI)
    2. Manual testing or E2E confirms the branch works on the target platform
    3. A comment explains: `/* istanbul ignore next: Windows-only path, tested manually */`
  
- **Electron Packaging/Native Modules**: Code that only executes in packaged `.app`/`.exe` (e.g., auto-updater, native menus).
  - **Allowed Annotation:** `/* istanbul ignore next: Packaging-only, validated in E2E */`

#### Python Pragma Exclusions
- **`# pragma: no cover`** allowed ONLY for:
  - Type-checking guards: `if TYPE_CHECKING:` blocks
  - `if __name__ == "__main__":` blocks (tested via integration)
  - Platform-specific branches (e.g., `if sys.platform == "win32":`) when provably unreachable

**Policy:** Any `istanbul ignore` or `pragma: no cover` must be justified in a PR review. Blanket ignores without comments are **not allowed**.

---

## 3.3 Coverage Baseline Report (Step 1)

**Baseline Date:** 2026-01-25  
**Milestone:** Post-tooling setup, pre-test-writing

This section documents the **initial coverage baseline** after test toolchains were configured but before application tests were written. This establishes the starting point for coverage ratcheting.

### JavaScript/TypeScript Baseline

**Test Command:**
```bash
npm run test:coverage  # or: bun run test:coverage
```

**Artifacts:**
- Text report: Terminal output
- LCOV format: `coverage/lcov.info`
- HTML report: `coverage/index.html`

**Overall Coverage:**

| Metric      | Coverage | Notes                                                    |
|-------------|----------|----------------------------------------------------------|
| Lines       | 0%       | No application tests yet (only test harness validation) |
| Branches    | 0%       | No application tests yet                                 |
| Functions   | 0%       | No application tests yet                                 |
| Statements  | 0%       | No application tests yet                                 |

**Per-File Baseline:**

| File                    | LOC   | Lines | Branches | Functions | Priority for Testing            |
|-------------------------|-------|-------|----------|-----------|--------------------------------|
| `electron/main.js`      | 1,080 | 0%    | 0%       | 0%        | HIGH (Refactor + test Step 2)  |
| `electron/preload.js`   | 27    | 0%    | 0%       | 0%        | CRITICAL (Security surface)    |
| `electron/status.js`    | 102   | 0%    | 0%       | 0%        | MEDIUM (UI helper)             |
| `start-detect.js`       | 179   | 0%    | 0%       | 0%        | HIGH (Entry point)             |
| `check-environment.js`  | 176   | 0%    | 0%       | 0%        | HIGH (Validation logic)        |
| `debug-start.js`        | 243   | 0%    | 0%       | 0%        | MEDIUM (Dev tooling)           |
| `start-dev-helpers.js`  | 156   | 0%    | 0%       | 0%        | MEDIUM (Dev tooling)           |
| `build-detect.js`       | 99    | 0%    | 0%       | 0%        | MEDIUM (Build orchestration)   |
| `build-desktop.js`      | 173   | 0%    | 0%       | 0%        | LOW (Build-time only)          |
| `fix-icons.js`          | 106   | 0%    | 0%       | 0%        | LOW (Build-time only)          |
| `test-build.js`         | 30    | 0%    | 0%       | 0%        | LOW (Manual validation)        |
| `test-icons.js`         | 36    | 0%    | 0%       | 0%        | LOW (Manual validation)        |

**Total JavaScript LOC:** ~2,367 lines

---

### Python Baseline

**Test Command:**
```bash
coverage run -m unittest discover -s functions/firehose -p "test_*.py" && coverage report --fail-under=80
```

**Overall Coverage:**

| Metric      | Coverage | Covered/Total | Notes                                  |
|-------------|----------|---------------|----------------------------------------|
| Lines       | 8.83%    | 150 / 1,343   | Only config/init logic tested          |
| Branches    | 0%       | 0 / 470       | No branching logic tested yet          |

**Per-File Baseline:**

| File                               | LOC   | Lines  | Branches | Priority for Testing            |
|------------------------------------|-------|--------|----------|--------------------------------|
| `functions/firehose/main.py`       | 941   | 8.78%  | 0%       | HIGH (Core firehose logic)     |
| `functions/firehose/metrics.py`    | 88    | 46.74% | 0%       | MEDIUM (Metrics aggregation)   |
| `start.py`                         | 293   | 0%     | 0%       | HIGH (Orchestration script)    |
| `functions/__init__.py`            | 0     | 100%   | N/A      | (Empty package marker)         |
| `functions/firehose/__init__.py`   | 0     | 100%   | N/A      | (Empty package marker)         |

**Total Python LOC:** ~1,343 lines (excluding tests and packages)

**Test Coverage:** 13/13 tests pass (all configuration/initialization tests)

---

### Target Coverage Thresholds

Based on the baseline assessment, the following thresholds are **realistic and achievable** with the refactoring and test-writing planned in Steps 2–5.

#### JavaScript Target Thresholds

**Overall Project Thresholds (Milestone A: Post-Step 4):**

| Metric      | Target | Rationale                                                    |
|-------------|--------|--------------------------------------------------------------|
| Lines       | 80%    | Achievable with refactored modules + entry script tests     |
| Branches    | 75%    | Some platform-specific branches will be manually tested     |
| Functions   | 80%    | Most exported functions should have unit tests              |
| Statements  | 80%    | Tracks with lines, not separately enforced                  |

**Per-Module Target Thresholds:**

| Module Category          | Target Lines | Target Branches | Notes                                      |
|--------------------------|--------------|-----------------|-------------------------------------------|
| `electron/preload.js`    | ≥ 95%        | ≥ 95%           | **Critical security surface** (whitelist) |
| Extracted pure modules   | ≥ 90%        | ≥ 85%           | Pure functions easy to test               |
| Entry scripts (refactor) | ≥ 85%        | ≥ 75%           | Main logic extracted, orchestration thin  |
| Electron main glue       | ≥ 60%        | ≥ 50%           | Some lifecycle code unreachable in tests  |
| Build-time scripts       | ≥ 50%        | ≥ 40%           | Low priority, manual validation preferred |

**Exclusion Policy:**
- Bootstrap glue in `electron/main.js` that only runs in packaged apps: Allow `/* istanbul ignore next: Packaging-only, validated in E2E */`
- Platform-specific branches unreachable in CI: Allow `/* istanbul ignore if: Windows-only, tested manually */`
- Build-time-only scripts (`build-desktop.js`, `fix-icons.js`): May remain at lower coverage if manual validation is sufficient

---

#### Python Target Thresholds

**Overall Project Thresholds (Milestone B: Post-Step 5):**

| Metric      | Target | Rationale                                                    |
|-------------|--------|--------------------------------------------------------------|
| Lines       | 80%    | Focus on core firehose logic and start.py orchestration     |
| Branches    | (reported)* | Tracked for metrics, not enforced as a gate            |

**Per-File Target Thresholds:**

| File                               | Target Lines | Target Branches | Notes                                      |
|------------------------------------|--------------|-----------------|-------------------------------------------|
| `functions/firehose/main.py`       | ≥ 80%        | ≥ 70%           | Core business logic, high priority        |
| `functions/firehose/metrics.py`    | ≥ 85%        | ≥ 75%           | Currently 47%, need more aggregation tests|
| `start.py`                         | ≥ 75%        | (reported)*     | Orchestration, some platform branches     |

---

## 4. Milestone-Based Coverage Thresholds

Coverage requirements **ratchet up** over time. Each milestone locks in a minimum threshold that cannot decrease.

### Milestone A: Post-Tooling Setup (After Steps 2–4)
**Target Date:** End of Step 4  
**Scope:** JS coverage tooling configured, initial tests for preload + entry scripts

| Language   | Metric       | Threshold | Notes                                      |
|------------|--------------|-----------|-------------------------------------------|
| JavaScript | Lines        | ≥ 80%     | Overall project average                   |
| JavaScript | Branches     | ≥ 75%     | Overall project average                   |
| JavaScript | Preload      | ≥ 95%     | Critical security surface (whitelist)     |
| Python     | N/A          | N/A       | Deferred to Milestone B                   |

**Enforcement:** Vitest `coverage.lines: 80, coverage.branches: 75` in `vitest.config.js`

### Milestone B: Post-Python Tests (After Step 5)
**Target Date:** End of Step 5  
**Scope:** Python coverage tooling configured, expanded tests for `start.py` + `functions/firehose/`

| Language   | Metric       | Threshold | Notes                                      |
|------------|--------------|-----------|-------------------------------------------|
| JavaScript | Lines        | ≥ 80%     | No change (maintained from Milestone A)   |
| JavaScript | Branches     | ≥ 75%     | No change                                 |
| JavaScript | Preload      | ≥ 95%     | No change                                 |
| Python     | Lines        | ≥ 80%     | Overall in-repo code (excluding venv/)    |
| Python     | Branches     | (reported)* | Tracked for metrics, not enforced as a gate |

**Enforcement:**
- JS: Unchanged from Milestone A
- Python: `coverage.py` with `fail_under = 80` in `.coveragerc`

### Milestone C: PR CI Enforcement (After Step 6)
**Target Date:** End of Step 6  
**Scope:** GitHub Actions CI enforces coverage gates on every PR

| Language   | Metric       | Threshold | Notes                                      |
|------------|--------------|-----------|-------------------------------------------|
| JavaScript | Lines        | ≥ 85%     | **Increased** from 80%                    |
| JavaScript | Branches     | ≥ 80%     | **Increased** from 75%                    |
| JavaScript | Preload      | ≥ 95%     | Maintained                                |
| Python     | Lines        | ≥ 80%     | Maintained                                |
| Python     | Branches     | (reported)* | Maintained (not enforced)                  |

**Enforcement:**
- GitHub Actions workflow `.github/workflows/pr-checks.yml`:
  - `bun run test --coverage` fails if JS thresholds not met
  - `coverage run -m unittest discover -s functions/firehose -p "test_*.py" && coverage report --fail-under=80` fails if Python thresholds not met
- **Blocking:** PR cannot merge until coverage gates pass

### Future Milestones (Post-Step 6)
- **Milestone D (Q2 2026):** JS ≥ 90% lines, ≥ 85% branches
- **Milestone E (Q3 2026):** Python ≥ 85% lines
- **Milestone F (Q4 2026):** Near-100% for all critical paths (auth, notifications, security)

**Process:** Future threshold increases require:
1. A dedicated PR updating this document + config files
2. Baseline confirmation (current coverage ≥ new target)
3. Approval from project maintainers

---

## 5. Coverage Computation Guidelines

### 5.1 JavaScript Coverage

**Tool:** Vitest with `@vitest/coverage-v8`

**Configuration Example (`vitest.config.js`):**
```javascript
export default {
  test: {
    coverage: {
      provider: 'v8',
      reporter: ['text', 'lcov', 'html'],
      exclude: [
        'node_modules/**',
        'dist/**',
        'coverage/**',
        'resources/**',
        '**/*.config.js',
        '**/*.spec.js',
        '**/*.test.js',
      ],
      lines: 80,         // Milestone A/B: 80%, Milestone C: 85%
      branches: 75,      // Milestone A/B: 75%, Milestone C: 80%
      functions: 70,     // Not enforced, informational only
      statements: 80,    // Tracks with lines, not separately enforced
      // Thresholds are global; per-file enforcement requires separate custom check.
      perFile: false,
      thresholdAutoUpdate: false,
    },
  },
};
```

**How Thresholds Are Computed:**
- **Overall Thresholds:** Aggregate across all non-excluded files.
- **Enforcement:** Future per-file thresholds (e.g., `preload.js` ≥95%) require a separate custom check or Vitest plugin as thresholds are currently global.
- **Failure Behavior:** If ANY threshold is not met, `vitest --coverage` exits with code 1.

### 5.2 Python Coverage

**Tool:** `coverage.py`

**Configuration Example (`.coveragerc`):**
```ini
[run]
source = .
omit =
    */venv/*
    */__pycache__/*
    */tests/*
    */test_*.py
    resources/*
    dist/*

[report]
exclude_lines =
    pragma: no cover
    if TYPE_CHECKING:
    if __name__ == "__main__":
    raise NotImplementedError
    @abstractmethod

precision = 2
show_missing = True
fail_under = 80

[html]
directory = coverage_html
```

**How Thresholds Are Computed:**
- **`fail_under`:** Minimum overall line coverage percentage
- **Missing Lines Report:** `coverage report --show-missing` lists untested lines
- **Failure Behavior:** `coverage report --fail-under=80` exits with code 1 if below threshold

---

---

## 6. Running Tests Locally

### 6.1 JavaScript/TypeScript Tests

**Run all tests:**
```bash
npm run test
```

**Run tests in watch mode (re-run on file changes):**
```bash
npm run test:watch
```

**Run tests with coverage:**
```bash
npm run test:coverage
```

Coverage reports will be generated in:
- Terminal output (text summary)
- `coverage/` directory (HTML report)
- `coverage/lcov.info` (for CI tools)

### 6.2 Python Tests

**Run all Python tests:**
```bash
python -m unittest discover -s functions/firehose -p "test_*.py"
```

**Run Python tests with coverage:**
```bash
coverage run -m unittest discover && coverage report --fail-under=80
```

**Generate HTML coverage report:**
```bash
python -m coverage html
# Open coverage_html/index.html in a browser
```

### 6.3 Electron E2E Tests (Playwright)

**Install Playwright browsers (one-time setup):**
```bash
npm run e2e:install
```

**Run E2E tests:**
```bash
npm run e2e
```

**Run the combined CI test script (both JS + Python):**
```bash
npm run ci:test
```

This will run JS coverage tests AND Python coverage tests in sequence, enforcing both language's coverage thresholds.

---

## 7. Test Execution Strategy

**What Runs on Every PR:**
- ✅ **JavaScript Unit Tests** (`bun run test`)
  - Hermetic, no Docker/network required
  - Covers: preload, entry scripts, refactored modules
  - Enforces: Coverage thresholds (Milestone C: 85% lines, 80% branches)
  
- ✅ **Python Unit Tests** (`python -m unittest discover -s functions/firehose -p "test_*.py"`)
  - Hermetic, no OneSignal/network required
  - Covers: `start.py` pure functions, `functions/firehose/` logic
  - Enforces: Coverage thresholds (80% lines): `coverage run -m unittest discover -s functions/firehose -p "test_*.py" && coverage report --fail-under=80`

- ✅ **Linting/Type Checking**
  - ESLint (if configured)
  - `mypy` for Python (optional)

**Duration Target:** < 2 minutes total  
**Blocking:** PR cannot merge if ANY of these fail

### 7.1 PR CI (Fast Tests)

**What Runs Separately (NOT blocking PRs):**
- 🌙 **Electron E2E Tests** (Playwright + Electron)
  - Requires Docker, OneSignal mock/sandbox
  - Validates: Full app lifecycle (launch → dashboard load → shutdown)
  - Frequency: Nightly cron OR manual trigger
  - **Rationale:** E2E tests are flaky and slow; they should NOT block fast PR merges

- 🌙 **Docker/Compose Integration Tests**
  - Validates: `docker-compose.yml`, Prometheus/Grafana startup
  - Frequency: Nightly OR pre-release

- 🌙 **Platform-Specific Tests**
  - macOS-only, Windows-only branches (tested on dedicated CI runners)
  - Frequency: Weekly OR before release builds

---

## 8. Handling Coverage Regressions

### 8.1 PR Introduces Coverage Drop

**Scenario:** A PR adds new code but does NOT add tests, causing coverage to drop below threshold.

**Process:**
1. CI fails with message: `Coverage below threshold: 82.3% (required: 85%)`
2. Developer must EITHER:
   - Add tests to restore coverage above threshold, OR
   - Add a justified exclusion (e.g., `/* istanbul ignore next: Packaging-only */`) with reviewer approval
3. PR cannot merge until coverage gate passes

### 8.2 Global Coverage Increase

**Scenario:** A developer adds tests that INCREASE coverage significantly (e.g., 80% → 92%).

**Process:**
1. Update thresholds in config files to lock in the gain:
   - `vitest.config.js`: Increase `lines: 92` (or nearest 5% increment)
   - `.coveragerc`: Increase `fail_under = 90`
2. Update this document (Section 4) to reflect new baseline
3. PR description notes: "Increases coverage floor from 80% → 90%"

### 8.3 Removing Dead Code

**Scenario:** Deleting untested code increases coverage percentage.

**Process:**
- ✅ **Allowed:** Removing dead code is encouraged and will naturally improve coverage
- ⚠️ **Caution:** Ensure the code is truly dead (not just untested but necessary)
- 📝 **Document:** Note in PR: "Removed unused function X, coverage improved 78% → 82%"

---

## 9. Tool-Specific Notes

### 9.1 Vitest Coverage (JavaScript)

**Ignoring Specific Lines:**
```javascript
/* istanbul ignore next */
function onlyInProduction() {
  // This code only runs in packaged app
}
```

**Ignoring Specific Blocks:**
```javascript
/* istanbul ignore if */
if (process.platform === 'win32') {
  // Windows-only logic
}
```

**Ignoring Entire Files:**
Add to `vitest.config.js`:
```javascript
exclude: ['path/to/generated-file.js']
```

### 9.2 Coverage.py (Python)

**Ignoring Specific Lines:**
```python
if __name__ == "__main__":  # pragma: no cover
    main()
```

**Ignoring Specific Blocks:**
```python
if TYPE_CHECKING:  # pragma: no cover
    from typing import SomeType
```

**Ignoring Entire Files:**
Add to `.coveragerc`:
```ini
omit = path/to/generated_file.py
```

---

## 10. Enforcement and Review

### 10.1 Automated Enforcement

| Stage          | Enforcer                  | Blocks Merge? | Threshold                     |
|----------------|---------------------------|---------------|-------------------------------|
| Local Dev      | `bun run test --coverage` | No            | Informational only            |
| PR CI          | GitHub Actions            | **Yes**       | Per milestone (see Section 4) |
| Pre-Merge      | Branch protection rule    | **Yes**       | Requires "Tests" check pass   |
| Nightly E2E    | GitHub Actions (cron)     | No            | Reports failures, no block    |

### 10.2 Manual Review

**Reviewer Checklist for Coverage Changes:**
- [ ] If coverage decreased: Are new exclusions justified?
- [ ] If `istanbul ignore` added: Is the comment clear and accurate?
- [ ] If coverage increased significantly: Should thresholds be raised?
- [ ] If new test files added: Do they follow existing patterns (hermetic, fast)?

**Approver Authority:**
- **Coverage Decreases < 2%:** Any maintainer can approve with justification
- **Coverage Decreases ≥ 2%:** Requires tech lead approval
- **Threshold Changes:** Requires tech lead + majority maintainer approval

---

## 11. Future Improvements

### 11.1 Planned Enhancements (Post-Milestone C)

- **Mutation Testing:** Integrate Stryker (JS) or `mutmut` (Python) to verify test quality
- **Diff Coverage:** Only enforce coverage on changed lines (via `diff-cover`)
- **Per-Module Thresholds:** Stricter thresholds for critical modules (e.g., `preload.js` 100%, `start.py` 95%)
- **Visual Coverage Reports:** Publish HTML coverage reports to GitHub Pages

### 11.2 Known Gaps (To Be Addressed)

- **Electron E2E Coverage:** Currently not measured (E2E tests validate behavior but don't contribute to unit coverage)
  - **Plan:** Instrument packaged app with coverage collector (complex, deferred to 2026 Q2)
  
- **Integration Test Coverage:** Docker/Compose tests don't feed into coverage metrics
  - **Plan:** Add smoke tests to Python suite that exercise integration points (deferred to 2026 Q2)

---

## 12. References

- **Vitest Documentation:** https://vitest.dev/guide/coverage.html
- **Coverage.py Documentation:** https://coverage.readthedocs.io/
- **Istanbul/V8 Coverage:** https://v8.dev/blog/javascript-code-coverage
- **Python unittest:** https://docs.python.org/3/library/unittest.html
- **Playwright Electron:** https://playwright.dev/docs/api/class-electronapplication

---

## 13. Changelog

| Date       | Version | Author           | Changes                                      |
|------------|---------|------------------|---------------------------------------------|
| 2026-01-24 | 1.0     | Research Agent   | Initial policy document created             |

---

**Document Owner:** Engineering Team  
**Review Cycle:** Quarterly (or when milestones change)  
**Next Review:** 2026-04-24
