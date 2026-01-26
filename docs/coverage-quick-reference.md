# Coverage Policy Quick Reference

**Source:** [testing-and-coverage.md](./testing-and-coverage.md)  
**Last Updated:** 2026-01-25

---

## PR CI Enforcement (What Blocks Merges)

### JavaScript (Vitest)
```bash
bun run test --coverage
```

| Milestone | Lines | Branches | Preload Branches |
|-----------|-------|----------|------------------|
| A (Step 4) | ≥80% | ≥75%     | ≥95%            |
| B (Step 5) | ≥80% | ≥75%     | ≥95%            |
| **C (Step 6)** | **≥85%** | **≥80%** | **≥95%**    |

### Python (coverage.py)
```bash
coverage run -m unittest discover && coverage report --fail-under=80
```

| Milestone | Lines | Branches |
|-----------|-------|----------|
| A (Step 4) | N/A   | N/A      |
| **B (Step 5)** | **≥80%** | (reported)* |
| C (Step 6) | ≥80% | (reported)* |

*\*Branch coverage is tracked for reporting but not enforced as a gating threshold in CI.*

---

## Exclusion Globs (Copy-Paste Ready)

### JavaScript Vitest Config
```javascript
// vitest.config.js
exclude: [
  'node_modules/**',
  'dist/**',
  'build/**',
  'coverage/**',
  'resources/**',      // Packaged duplicates
  '**/*.config.js',
  '**/*.spec.js',
  '**/*.test.js',
]
```

### Python .coveragerc
```ini
[run]
omit =
    */venv/*
    */__pycache__/*
    */tests/*
    */test_*.py
    resources/*          # Packaged duplicates
    dist/*
```

---

## Allowed Inline Exclusions (With Justification)

### JavaScript
```javascript
/* istanbul ignore next: Windows-only path, tested manually */
if (process.platform === 'win32') { ... }
```

### Python
```python
if __name__ == "__main__":  # pragma: no cover
    main()
```

**Rule:** MUST include justification comment. Blanket ignores = PR rejection.

---

## Nightly/Manual Tests (NON-Blocking)

These do **NOT** block PR merges:
- 🌙 Electron E2E (Playwright)
- 🌙 Docker/Compose integration
- 🌙 Platform-specific branches (macOS/Windows)

**Run Trigger:** GitHub Actions cron OR manual dispatch

---

## Coverage Regression Process

1. **CI Fails:** "Coverage below threshold: 82.3% (required: 85%)"
2. **Developer Action:**
   - Add tests to restore coverage, OR
   - Add justified exclusion with reviewer approval
3. **Merge:** Blocked until gate passes

---

## Configuration File Locations

| File | Purpose | Owned By |
|------|---------|----------|
| `vitest.config.js` | JS coverage thresholds | Step 2 |
| `.coveragerc` | Python coverage config | Step 5 |
| `.github/workflows/pr-checks.yml` | CI enforcement | Step 6 |

---

## Quick Checklist for PRs

**Before submitting a PR that adds code:**
- [ ] Run `bun run test --coverage` locally (JS)
- [ ] Run `coverage run -m unittest discover && coverage report --fail-under=80` locally (Python)
- [ ] If coverage drops: Add tests OR justify exclusion
- [ ] If adding `istanbul ignore` / `pragma: no cover`: Include comment

**Reviewer checks:**
- [ ] Coverage did not decrease without justification
- [ ] New exclusions have clear comments
- [ ] Tests are hermetic (no Docker/network in PR CI)
