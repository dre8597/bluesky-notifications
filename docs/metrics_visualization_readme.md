# Bluesky Firehose Metrics Visualization

This project adds metrics collection and visualization to the Bluesky Firehose notifications service. It uses Prometheus for metrics collection and Grafana for visualization.

## Features

- Real-time monitoring of memory usage and allocation
- Message processing metrics (received, processed, errors)
- Notification metrics (sent, errors, rate-limited)
- Queue size monitoring
- Subscription analytics
- API performance metrics
- Error tracking

## Setup Instructions

### Prerequisites

- Docker and Docker Compose installed
- Python 3.8+ with pip

### Installation

1. Install the required Python packages:

```bash
pip install -r requirements.txt
```

2. Start the Prometheus and Grafana containers:

```bash
docker-compose up -d
```

3. Run the Firehose service:

```bash
cd functions/firehose
python main.py
```

### Accessing the Dashboard

1. Open Grafana in your browser:

```
http://localhost:3000
```

2. Log in with the default credentials:
   - Username: `admin`
   - Password: `admin`

3. Navigate to the pre-configured "Bluesky Firehose Metrics" dashboard.

## Dashboard Panels

The dashboard includes the following panels:

- **Memory Usage**: Shows current memory usage vs. allocated limit
- **Memory Usage %**: Gauge showing percentage of memory used
- **Messages Received vs Processed**: Line graph showing message throughput
- **Notifications**: Statistics on sent, failed, and rate-limited notifications
- **Queue Size**: Gauge showing the current processing queue size
- **Subscription Metrics**: Information about user subscriptions
- **Processing Time**: Average time spent processing messages and preparing notifications
- **API Request Rate**: Number of API calls per second
- **API Response Time**: Average time for API responses
- **Error Metrics**: Counters for different types of errors

## Customizing the Dashboard

The dashboard can be customized through the Grafana UI:

1. Log in to Grafana
2. Hover over a panel and click the edit icon
3. Modify the queries, visualization options, or thresholds
4. Click "Apply" to save your changes

## Troubleshooting

- If metrics aren't showing up, check that the Prometheus metrics endpoint is running on port 9092 (default)
- Verify that Prometheus can reach your application (check the prometheus.yml configuration)
- Check the logs of both the Firehose service and Prometheus for any errors

## Notes for Windows Users

For Windows Docker Desktop users:
- The Prometheus configuration is set to use `host.docker.internal` to access the host machine
- If you experience issues, you may need to adjust the network settings in the docker-compose.yml file 