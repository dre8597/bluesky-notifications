# Bluesky Firehose Notifications with Metrics Visualization

This project provides real-time push notifications for Bluesky social network interactions along with a comprehensive metrics dashboard to monitor the service performance.

## Features

- **Real-time notifications** for Bluesky interactions via OneSignal
- **Comprehensive metrics dashboard** powered by Grafana and Prometheus
- **Real-time monitoring** of:
  - Memory usage
  - Message processing metrics
  - Notification metrics
  - Queue size monitoring
  - Subscription analytics
  - API performance metrics
  - Error tracking
- **Automated setup** with a single command
- **Desktop application** for Windows and macOS (with M1/M2 Apple Silicon support)

## Quick Start

The easiest way to get started is to use our automated setup script:

```bash
python start.py
```

This script will:

1. Check and install required dependencies
2. Verify Docker installation

## Desktop Application

### Running the App

The application now intelligently detects your platform and architecture:

```bash
# Start the app (auto-detects platform/architecture)
npm run start

# Force development mode
npm run dev
```

### Building the Desktop Application

To build the desktop application for your platform:

```bash
# Auto-detects platform and architecture (recommended)
npm run build

# Build specifically for Windows
npm run build:win

# Build specifically for macOS (Intel)
npm run build:mac

# Build specifically for macOS (Apple Silicon M1/M2)
npm run build:mac-arm

# Build universal macOS app (both Intel and ARM)
npm run build:universal-mac
```

### Helper Scripts

The project includes several helper scripts:

```bash
# Check your environment before building
npm run check-env

# Fix application icons if having build issues
npm run fix-icons

# Debug startup issues
npm run debug
```

### Troubleshooting

If you're having issues starting or building the application:

1. Run the diagnostic tool: `npm run debug` - This will check Python, Docker, and build artifacts
2. Check the console for error messages
3. On macOS, if seeing Python permission errors, run: `chmod +x $(which python3)`
4. Make sure Docker Desktop is installed and running

## Manual Setup

If you prefer to set up components manually:

### Prerequisites

**Note**: Docker and OneSignal are only required for the full feature set. You can run core functionality in dry-run mode without these dependencies. See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

- Python 3.8 or higher
- Docker and Docker Compose
- OneSignal account with API key

### Installation Steps

1. **Install Python dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

2. **Set up environment variables**:
   Create a `.env` file with the following variables:

   ```
   ONESIGNAL_REST_API_KEY=your_onesignal_rest_api_key
   ONESIGNAL_APP_ID=your_onesignal_app_id
   ```
   
   Optional: Enable dry-run mode for testing without OneSignal:
   ```
   FIREHOSE_DRY_RUN=1
   ```

3. **Start Prometheus and Grafana**:

   ```bash
   docker-compose up -d
   ```

4. **Start the Firehose service**:

   ```bash
   # Standard mode (requires OneSignal configuration)
   python -m functions.firehose.main
   
   # Dry-run mode (testing without sending notifications)
   python -m functions.firehose.main --dry-run
   
   # Override OneSignal App ID via command line
   python -m functions.firehose.main --onesignal-app-id YOUR_APP_ID
   ```

5. **Access the Dashboard**:
   Open <http://localhost:3000> in your browser.
   - Username: admin
   - Password: admin

## Dashboard Overview

The Grafana dashboard provides visualizations for:

1. **Memory Usage**: Track real-time and historical memory consumption
2. **Message Throughput**: Monitor messages received and processed
3. **Notification Statistics**: Track notifications sent, errors, and rate limited events
4. **Queue Size**: Monitor processing backlog
5. **Subscription Metrics**: Track active subscriptions and multi-device users
6. **Processing Time**: Monitor message processing and notification preparation time
7. **API Request Rates**: Track API requests to external services
8. **Error Metrics**: Monitor processing, notification, and API errors

## Configuration

### Modifying Prometheus Configuration

Edit `prometheus/prometheus.yml` to change:

- Scrape intervals
- Target endpoints
- Alert rules

### Customizing Grafana Dashboard

1. Log in to Grafana at <http://localhost:3000>
2. Navigate to the dashboard
3. Click the gear icon to enter edit mode
4. Add or modify panels as needed
5. Save your changes

### Adjusting Metrics Collection

The metrics collection is defined in `functions/firehose/metrics.py`. You can modify:

- Metric types
- Collection intervals
- Custom dimensions

## Troubleshooting

### Docker Issues

If you encounter Docker-related issues:

- Ensure Docker is running
- Check container status with `docker ps`
- View logs with `docker logs prometheus` or `docker logs grafana`

### Metrics Not Appearing

If metrics aren't showing up in Grafana:

1. Check if the Firehose service is running
2. Verify Prometheus can reach the metrics endpoint:
   - For Windows: Verify host.docker.internal resolves correctly
   - For Linux: You may need to modify the target in prometheus.yml to 172.17.0.1

### Dashboard Import

If the dashboard doesn't appear automatically:

1. Go to Grafana > Dashboards > Import
2. Upload the JSON file from `grafana/provisioning/dashboards/firehose-dashboard.json`

### Desktop App Issues

If you encounter issues with the desktop application:

1. **App won't start**:
   - Check if Docker Desktop is running
   - Verify Python is installed and in your PATH
   - Look for error logs in the app's data directory

2. **Services don't start**:
   - Check Docker Desktop settings
   - Verify network connectivity
   - Check for port conflicts on 3000 (Grafana) and 9091 (Prometheus)

3. **App crashes on startup**:
   - Try running with administrator/elevated privileges
   - Check for conflicting processes using required ports

For additional support options, see [SUPPORT.md](SUPPORT.md).

## Windows-Specific Notes

Windows users using the full metrics stack might need to:

1. Ensure Docker Desktop is configured to use the WSL 2 backend
2. Check firewall settings if Prometheus can't reach the metrics endpoint
3. For Windows 7/8/8.1 users, you might need to use Docker Toolbox instead of Docker Desktop

**Note**: Docker is only required for the metrics dashboard (Grafana/Prometheus). Core notification functionality works without Docker using dry-run mode.

---

## Contributing

We welcome contributions from the community! Whether you're fixing bugs, adding features, or improving documentation, your help is appreciated.

### Quick Start for Contributors

1. Read the [Contributing Guide](CONTRIBUTING.md) for detailed instructions
2. Check the [Code of Conduct](CODE_OF_CONDUCT.md)
3. Browse [open issues](https://github.com/demondrelivingston/bluesky-notifications/issues) or create a new one
4. Submit a pull request

**Note for Contributors**: You can contribute to core functionality without Docker or OneSignal by using dry-run mode. See [CONTRIBUTING.md](CONTRIBUTING.md) for details on minimal setup.

### Development Setup

For full development setup instructions, see [CONTRIBUTING.md](CONTRIBUTING.md).

**Quick minimal setup** (no Docker/OneSignal required):
```bash
pip install -r requirements.txt
npm install
python -m functions.firehose.main --dry-run
```

## Security

Security is important to us. If you discover a security vulnerability:

- **Do NOT** create a public GitHub issue
- See [SECURITY.md](SECURITY.md) for responsible disclosure instructions
- We'll work with you to address the issue promptly

### Security Best Practices

⚠️ **Never commit secrets**: This project requires API keys for OneSignal. Always use environment variables (`.env` file) and never commit credentials to version control.

See [SECURITY.md](SECURITY.md) for complete security guidelines.

## Support

Need help? Here's how to get support:

- 📖 **Documentation**: Check the [README](README.md) and [troubleshooting section](#troubleshooting)
- 💬 **Discussions**: Ask questions in [GitHub Discussions](https://github.com/demondrelivingston/bluesky-notifications/discussions)
- 🐛 **Bug Reports**: Create an [issue](https://github.com/demondrelivingston/bluesky-notifications/issues/new/choose) using the bug report template
- 💡 **Feature Requests**: Submit via [issues](https://github.com/demondrelivingston/bluesky-notifications/issues/new/choose)

⚠️ **Important**: Never share API keys, credentials, or sensitive information in issues or discussions. See [SUPPORT.md](SUPPORT.md) for details.

For more information, see [SUPPORT.md](SUPPORT.md).

## Governance

This project follows a lightweight, maintainer-driven governance model:

- **Decision Making**: Consensus-based with maintainer oversight
- **Becoming a Maintainer**: Demonstrated technical competence and community engagement
- **Release Process**: Semantic Versioning with regular minor releases

For details, see [GOVERNANCE.md](GOVERNANCE.md).

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for a detailed history of changes, releases, and version information.

We follow [Keep a Changelog](https://keepachangelog.com/) format and [Semantic Versioning](https://semver.org/).

---

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- [ATProto](https://github.com/bluesky-social/atproto) - The Bluesky protocol implementation
- [Prometheus](https://prometheus.io/) - Metrics collection and storage
- [Grafana](https://grafana.com/) - Dashboard and visualization
- [OneSignal](https://onesignal.com/) - Push notification service
- [Electron](https://www.electronjs.org/) - Desktop application framework
