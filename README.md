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
- **Desktop application** for Windows and macOS

## Quick Start

The easiest way to get started is to use our automated setup script:

```bash
python start.py
```

This script will:
1. Check and install required dependencies
2. Verify Docker installation
3. Create necessary configuration files
4. Start Prometheus and Grafana in Docker containers
5. Start the Bluesky Firehose service
6. Open the Grafana dashboard in your web browser

## Desktop Application

For a more integrated experience, you can build and use the desktop application version.

### Building the Desktop App

#### Prerequisites
- Node.js 16 or higher
- npm 7 or higher
- Python 3.8 or higher
- Docker Desktop

#### Build Process

1. **For Windows**:
   ```
   build-desktop.bat
   ```

2. **For macOS/Linux**:
   ```
   ./build-desktop.sh
   ```

The build process will:
1. Check for required dependencies
2. Install Node.js and Python packages
3. Create application icons if needed
4. Package the application for your platform
5. Create executable installers in the `dist` folder

#### Installation

After building, you'll find the installer in the `dist` folder:
- Windows: `dist/Bluesky Notifications Dashboard Setup.exe`
- macOS: `dist/Bluesky Notifications Dashboard.dmg`

#### Features of the Desktop App

- Single-click startup of all services
- System tray integration for quick access
- Automatic service management
- Graceful shutdown of all components
- Native desktop notifications
- No command-line interaction required

## Manual Setup

If you prefer to set up components manually:

### Prerequisites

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
   ONESIGNAL_REST_API_KEY=your_onesignal_api_key
   ```

3. **Start Prometheus and Grafana**:
   ```bash
   docker-compose up -d
   ```

4. **Start the Firehose service**:
   ```bash
   python -m functions.firehose.main
   ```

5. **Access the Dashboard**:
   Open http://localhost:3000 in your browser.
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

1. Log in to Grafana at http://localhost:3000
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
   - Check for port conflicts on 3000 (Grafana) and 9090 (Prometheus)

3. **App crashes on startup**:
   - Try running with administrator/elevated privileges
   - Check for conflicting processes using required ports

## Windows-Specific Notes

Windows users might need to:
1. Ensure Docker Desktop is configured to use the WSL 2 backend
2. Check firewall settings if Prometheus can't reach the metrics endpoint
3. For Windows 7/8/8.1 users, you might need to use Docker Toolbox instead of Docker Desktop

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- [ATProto](https://github.com/bluesky-social/atproto) - The Bluesky protocol implementation
- [Prometheus](https://prometheus.io/) - Metrics collection and storage
- [Grafana](https://grafana.com/) - Dashboard and visualization
- [OneSignal](https://onesignal.com/) - Push notification service
- [Electron](https://www.electronjs.org/) - Desktop application framework 