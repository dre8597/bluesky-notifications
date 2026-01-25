# Contributing to Bluesky Firehose Notifications

Thank you for your interest in contributing! This document provides guidelines and instructions for contributing to this project.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Making Changes](#making-changes)
- [Coding Standards](#coding-standards)
- [Testing](#testing)
- [Submitting Changes](#submitting-changes)
- [Security](#security)

## Code of Conduct

This project adheres to a [Code of Conduct](CODE_OF_CONDUCT.md). By participating, you are expected to uphold this code.

## Getting Started

### Prerequisites

- **Required:**
  - Node.js 18.x or higher
  - Python 3.8 or higher
  - Git

- **Optional (for full feature development):**
  - Docker and Docker Compose (for metrics dashboard)
  - OneSignal account (for push notifications)

**Note:** You can contribute to core functionality without Docker or OneSignal by using dry-run mode (see Development Setup).

### Fork and Clone

1. Fork the repository on GitHub
2. Clone your fork locally:
   ```bash
   git clone https://github.com/YOUR-USERNAME/bluesky-notifications.git
   cd bluesky-notifications
   ```
3. Add the upstream repository:
   ```bash
   git remote add upstream https://github.com/demondrelivingston/bluesky-notifications.git
   ```

## Development Setup

### Full Setup (with Docker and OneSignal)

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Install Node.js dependencies:
   ```bash
   npm install
   ```

3. Create a `.env` file based on `.env.example`:
   ```bash
   cp .env.example .env
   ```
   
4. Configure your OneSignal API key in `.env`

5. Start the development environment:
   ```bash
   python start.py
   ```

### Minimal Setup (without Docker/OneSignal)

For contributors working on core functionality without needing the full stack:

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Install Node.js dependencies:
   ```bash
   npm install
   ```

3. Run in dry-run mode (skips Docker and OneSignal):
   ```bash
   # This mode allows testing core logic without external dependencies
   python -m functions.firehose.main --dry-run
   ```

## Making Changes

### Branching Strategy

1. Create a feature branch from `main`:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. Use descriptive branch names:
   - `feature/` - New features
   - `fix/` - Bug fixes
   - `docs/` - Documentation updates
   - `refactor/` - Code refactoring
   - `test/` - Test additions/updates

### Commit Messages

Write clear, descriptive commit messages:

```
type: Brief description (50 chars or less)

More detailed explanation if needed. Wrap at 72 characters.
Explain the problem this commit solves and why this approach was taken.

Fixes #123
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`

## Coding Standards

### Python

- Follow [PEP 8](https://pep8.org/) style guide
- Use type hints where appropriate
- Maximum line length: 100 characters
- Use meaningful variable and function names

### JavaScript/TypeScript

- Use ES6+ features
- Use `const` and `let`, not `var`
- Use async/await over raw Promises
- Follow existing code style (see `.eslintrc` if present)

### General

- Write self-documenting code with clear names
- Add comments for complex logic
- Keep functions small and focused
- Avoid premature optimization

## Testing

### Running Tests

```bash
# Run firehose unit tests (using stdlib unittest)
python -m unittest functions.firehose.test_main

# Alternative: Run tests directly from the module
python -m functions.firehose.test_main

# JavaScript tests (if applicable)
npm test
```

**Note**: The project uses Python's built-in `unittest` framework. We don't currently use pytest.

### Firehose Tests

The firehose module includes regression tests for core functionality:

```bash
# Run firehose tests specifically
python -m functions.firehose.test_main
```

These tests cover:
- ✅ Argument parsing (`--dry-run`, `--onesignal-app-id`)
- ✅ Configuration validation (env var requirements)
- ✅ Dry-run mode works without OneSignal credentials
- ✅ Normal mode fails fast with clear errors when config is missing
- ✅ CLI overrides for OneSignal App ID

**Note:** These tests are hermetic and don't require network access or OneSignal credentials.

### Writing Tests

- Write tests for all new features
- Ensure existing tests pass before submitting PR
- Aim for good test coverage, especially for critical paths
- Use descriptive test names that explain what is being tested

## Submitting Changes

### Pull Request Process

1. **Update documentation** - Ensure README and other docs reflect your changes

2. **Update CHANGELOG.md** - Add an entry under "Unreleased" for user-facing changes

3. **Ensure tests pass** - Run the full test suite

4. **Self-review** - Review your own code for:
   - Code quality and style
   - Security issues
   - No committed secrets or credentials
   - Proper error handling

5. **Create Pull Request** - Use the PR template and fill it out completely

6. **Address feedback** - Respond to review comments and make requested changes

### Pull Request Checklist

Before submitting, ensure:

- [ ] Code follows project style guidelines
- [ ] Tests added/updated and passing
- [ ] Documentation updated
- [ ] CHANGELOG.md updated (if user-facing)
- [ ] No secrets or credentials committed
- [ ] Commit messages are clear and descriptive
- [ ] Branch is up to date with main

## Security

### Reporting Vulnerabilities

**Do not report security vulnerabilities through public GitHub issues.**

See [SECURITY.md](SECURITY.md) for instructions on reporting security vulnerabilities.

### Security Best Practices

- Never commit API keys, passwords, or credentials
- Use environment variables for sensitive configuration
- Validate and sanitize all user input
- Keep dependencies up to date
- Follow the principle of least privilege

## Questions?

If you have questions, please:

1. Check the [documentation](README.md)
2. Search [existing issues](https://github.com/demondrelivingston/bluesky-notifications/issues)
3. See [SUPPORT.md](SUPPORT.md) for support channels

## Recognition

Contributors will be recognized in the project's README and release notes.

Thank you for contributing! 🎉
