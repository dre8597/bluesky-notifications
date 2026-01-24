# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- OSS governance and community artifacts
  - GitHub issue templates (bug report, feature request)
  - Pull request template with comprehensive checklist
  - LICENSE file (MIT)
  - CONTRIBUTING.md with development guidelines
  - CODE_OF_CONDUCT.md (Contributor Covenant 2.1)
  - SECURITY.md with vulnerability reporting process
  - SUPPORT.md with help resources and support boundaries
  - GOVERNANCE.md defining project structure and processes
  - This CHANGELOG.md following Keep a Changelog format
- Cross-references in README.md to all OSS meta files
- Documentation clarifying optional Docker/Grafana for contributors

### Changed
- README.md updated with Contributing, Security, Support, Governance, and Changelog sections

### Deprecated
- Nothing yet

### Removed
- Nothing yet

### Fixed
- Nothing yet

### Security
- Added security vulnerability reporting process
- Added warnings in all templates against posting secrets

## [0.1.0] - 2026-01-23

### Added
- Real-time push notifications for Bluesky interactions via OneSignal
- Comprehensive metrics dashboard powered by Grafana and Prometheus
- Real-time monitoring of memory usage, message processing, notifications, queue size, subscriptions, API performance, and errors
- Automated setup script (start.py) for easy deployment
- Desktop application for Windows and macOS with M1/M2 Apple Silicon support
- Intelligent platform and architecture detection
- Helper scripts for environment checking, icon fixing, and debugging
- Docker Compose setup for Prometheus and Grafana
- Configurable metrics collection via prometheus/prometheus.yml
- Customizable Grafana dashboard
- Comprehensive troubleshooting documentation

### Technical Details
- Electron-based desktop application
- Python 3.8+ backend for firehose processing
- ATProto integration for Bluesky protocol
- OneSignal push notification service integration
- Prometheus metrics collection and storage
- Grafana visualization and dashboarding
- Docker containerization for metrics stack

---

## Version History

### Versioning Strategy

This project follows [Semantic Versioning](https://semver.org/):

- **MAJOR version** (X.0.0): Incompatible API changes or breaking changes
- **MINOR version** (0.X.0): New features in a backward-compatible manner
- **PATCH version** (0.0.X): Backward-compatible bug fixes

### Release Tags

Releases are tagged in git as `vX.Y.Z` (e.g., `v0.1.0`).

### Types of Changes

- **Added**: New features
- **Changed**: Changes in existing functionality
- **Deprecated**: Soon-to-be removed features
- **Removed**: Removed features
- **Fixed**: Bug fixes
- **Security**: Vulnerability fixes and security improvements

### How to Contribute to Changelog

When submitting pull requests:

1. Add an entry under `[Unreleased]` section
2. Use the appropriate category (Added, Changed, Fixed, etc.)
3. Write clear, user-focused descriptions
4. Reference issue numbers when applicable

Example:
```markdown
### Fixed
- Fixed notification delivery on macOS M1 (#123)
```

### Release Process

When releasing a new version:

1. Move all `[Unreleased]` changes to a new version section
2. Add the release date in ISO format (YYYY-MM-DD)
3. Update the version in package.json and other relevant files
4. Create a git tag for the release
5. Create a GitHub release with the changelog content

---

[Unreleased]: https://github.com/demondrelivingston/bluesky-notifications/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/demondrelivingston/bluesky-notifications/releases/tag/v0.1.0
