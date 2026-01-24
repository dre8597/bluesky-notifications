# Security Policy

## Supported Versions

We release patches for security vulnerabilities in the following versions:

| Version | Supported          |
| ------- | ------------------ |
| latest  | :white_check_mark: |
| < latest| :x:                |

We recommend always using the latest version to ensure you have all security updates.

## Reporting a Vulnerability

**Please do not report security vulnerabilities through public GitHub issues.**

Instead, please report them responsibly:

### How to Report

1. **GitHub Security Advisories**: Use the [Security tab](https://github.com/demondrelivingston/bluesky-notifications/security/advisories/new) to privately report a vulnerability
2. **Email**: Alternatively, contact the maintainer directly through GitHub
3. **Subject Line**: Include "SECURITY" in the subject
4. **Include**:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

### What to Expect

1. **Acknowledgment**: We'll acknowledge receipt within 48 hours
2. **Assessment**: We'll assess the vulnerability and determine severity
3. **Timeline**: We'll provide an estimated timeline for a fix
4. **Resolution**: We'll notify you when the vulnerability is fixed
5. **Disclosure**: We'll coordinate public disclosure after the fix is released

### Disclosure Timeline

- **Day 0**: Vulnerability reported
- **Day 1-2**: Acknowledgment sent
- **Day 3-7**: Initial assessment and severity determination
- **Day 7-30**: Fix developed and tested
- **Day 30+**: Fix released and public disclosure (coordinated with reporter)

## Security Best Practices for Contributors

### Never Commit Secrets

- **Never** commit API keys, passwords, tokens, or credentials
- Use environment variables (`.env` files) for sensitive configuration
- Add `.env` to `.gitignore`
- Use `.env.example` for documenting required variables (without actual values)

### Dependencies

- Keep dependencies up to date
- Review dependency security advisories regularly
- Use `npm audit` or `pip-audit` to check for known vulnerabilities

### Code Review

- Review PRs for security implications
- Validate user input
- Sanitize data before use
- Use parameterized queries for database operations
- Implement proper error handling (don't expose sensitive info in errors)

### OneSignal API Keys

This project uses OneSignal for push notifications. **Important**:

- Never commit OneSignal API keys to the repository
- Store keys in `.env` file (which is gitignored)
- Rotate keys if accidentally exposed
- Use read-only keys where possible

### Docker Security

- Keep Docker images up to date
- Don't run containers as root when possible
- Review Dockerfile for security best practices
- Scan images for vulnerabilities

## Known Security Considerations

### API Key Storage

This application requires OneSignal API credentials. These must be stored securely:

- ✅ Use environment variables (`.env`)
- ✅ Use system keychains/credential managers for production
- ❌ Never hardcode in source files
- ❌ Never commit to version control

### Network Communication

- All API communications use HTTPS
- Validate SSL certificates
- Use secure WebSocket connections for firehose

### Electron Security

The desktop application follows Electron security best practices:

- Context isolation enabled
- Node integration disabled in renderers
- Content Security Policy implemented
- No eval() or similar dynamic code execution

## Security Updates

Security updates will be:

- Released as soon as possible after discovery
- Documented in CHANGELOG.md
- Announced in release notes
- Tagged with security labels in GitHub releases

## Questions?

For security-related questions that aren't vulnerabilities, you can:

- Open a discussion on GitHub Discussions
- See [SUPPORT.md](SUPPORT.md) for other support channels

## Recognition

We appreciate responsible disclosure and will acknowledge security researchers who report vulnerabilities (with their permission) in our security advisories and release notes.

Thank you for helping keep this project and its users safe!
