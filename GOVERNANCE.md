# Project Governance

This document describes the governance structure and processes for the Bluesky Firehose Notifications project.

## Overview

This project follows a lightweight, maintainer-driven governance model suitable for a small-to-medium open-source project. We value transparency, community input, and pragmatic decision-making.

## Roles and Responsibilities

### Maintainers

Maintainers have commit access to the repository and are responsible for:

- Reviewing and merging pull requests
- Triaging issues
- Making technical decisions
- Maintaining code quality
- Ensuring project health and sustainability
- Upholding the Code of Conduct

**Current Maintainers:**
- Demon Dre Livingston (@demondrelivingston)

### Contributors

Contributors are community members who contribute to the project through:

- Code contributions
- Bug reports
- Documentation improvements
- Helping other users
- Testing and feedback

All contributors are valued members of our community.

### Users

Users who use the project and provide:

- Feedback on features
- Bug reports
- Feature requests
- Community support

## Decision-Making Process

### Routine Decisions

For routine matters (bug fixes, documentation, minor features):

1. Contributors submit pull requests
2. Maintainers review and provide feedback
3. After approval, changes are merged

**Timeline**: 3-7 days for review

### Significant Changes

For significant changes (architecture changes, breaking changes, major features):

1. **Discussion Phase**
   - Open a GitHub Discussion or Issue
   - Describe the proposal and rationale
   - Gather community feedback
   - Duration: 1-2 weeks

2. **Review Phase**
   - Maintainers review proposal
   - Address concerns and questions
   - Refine proposal based on feedback
   - Duration: 3-5 days

3. **Decision Phase**
   - Maintainers reach consensus
   - Decision documented in issue/discussion
   - Implementation proceeds

### Consensus

- **Lazy Consensus**: Silence is consent; objections must be raised
- **Majority**: For contentious issues, majority of active maintainers
- **Benevolent Dictator**: In rare cases where consensus can't be reached, project founder makes final decision

## Becoming a Maintainer

### Criteria

To become a maintainer, a contributor should demonstrate:

1. **Technical Competence**
   - High-quality code contributions
   - Understanding of project architecture
   - Good judgment in reviews

2. **Community Engagement**
   - Regular participation over 3+ months
   - Helping other contributors
   - Constructive communication

3. **Alignment with Project Values**
   - Commitment to code quality
   - Respect for Code of Conduct
   - Focus on user needs

### Process

1. **Nomination**
   - Any maintainer can nominate a contributor
   - Or contributors can self-nominate

2. **Discussion**
   - Maintainers discuss nomination privately
   - Review contributions and engagement

3. **Decision**
   - Consensus among existing maintainers
   - Invitation extended to new maintainer

4. **Onboarding**
   - Repository access granted
   - Added to maintainer list
   - Introduction to maintainer processes

## Maintainer Responsibilities

### Code Review

- Review PRs within 3-7 days
- Provide constructive feedback
- Test changes when possible
- Ensure code quality and security

### Issue Triage

- Label issues appropriately
- Close duplicates or off-topic issues
- Respond to bug reports within 3-7 days
- Prioritize critical issues

### Communication

- Be respectful and professional
- Explain decisions clearly
- Welcome new contributors
- Uphold Code of Conduct

### Maintenance

- Keep dependencies up to date
- Address security vulnerabilities promptly
- Monitor project health
- Plan releases

## Response Time Expectations

| Type | Target Response Time |
|------|---------------------|
| Critical bugs/security | 24-48 hours |
| Bug reports | 3-7 days |
| Pull requests | 3-7 days |
| Feature requests | 1-2 weeks |
| Questions/discussions | Best effort |

**Note**: These are targets, not guarantees. Maintainers are volunteers.

## Release Process

### Versioning

We follow [Semantic Versioning](https://semver.org/) (SemVer):

- **MAJOR**: Breaking changes
- **MINOR**: New features (backward compatible)
- **PATCH**: Bug fixes (backward compatible)

### Release Cycle

- **Patch releases**: As needed for critical bugs
- **Minor releases**: Every 4-8 weeks (feature-driven)
- **Major releases**: When breaking changes are necessary

### Release Checklist

1. Update CHANGELOG.md
2. Update version in package.json/setup.py
3. Run full test suite
4. Build desktop applications for all platforms
5. Create GitHub release with notes
6. Tag release in git
7. Announce release

## Conflict Resolution

### Technical Disagreements

1. Discuss in GitHub Issue or Discussion
2. Present arguments and evidence
3. Seek consensus among maintainers
4. If consensus fails, vote (majority wins)
5. Document decision and rationale

### Code of Conduct Violations

See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for enforcement procedures.

### Maintainer Disputes

1. Private discussion among maintainers
2. Mediation if needed
3. Escalation to project founder if unresolved

## Changes to Governance

This governance document can be updated through:

1. Proposal via GitHub Discussion
2. Community feedback (2-week period)
3. Consensus among maintainers
4. Pull request updating this document

## Project Values

- **User-Focused**: Prioritize user needs and experience
- **Quality**: Maintain high code quality and testing standards
- **Security**: Take security seriously
- **Transparency**: Open discussion and decision-making
- **Inclusivity**: Welcome all contributors
- **Sustainability**: Avoid burnout; maintain project health

## Contact

- **GitHub Issues**: Technical questions and bugs
- **GitHub Discussions**: General questions and proposals
- **Maintainer**: Contact @demondrelivingston through GitHub

## Acknowledgments

This governance model is inspired by:
- [Node.js Governance](https://github.com/nodejs/node/blob/main/GOVERNANCE.md)
- [Rust Governance](https://www.rust-lang.org/governance)
- [Contributor Covenant](https://www.contributor-covenant.org/)

Thank you to all contributors and maintainers! 🙏
