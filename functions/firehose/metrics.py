from typing import Optional

from prometheus_client import (
    start_http_server,
    Counter,
    Gauge,
    Histogram,
    CollectorRegistry,
    REGISTRY,
)

# Define metrics
class FirehoseMetrics:
    def __init__(self, port=9091, registry: Optional[CollectorRegistry] = None):
        self.port = port
        self.registry = registry
        metrics_registry = registry or REGISTRY
        
        # Memory metrics
        self.memory_usage = Gauge('firehose_memory_usage_mb', 'Current memory usage in MB', registry=metrics_registry)
        self.memory_limit = Gauge('firehose_memory_limit_mb', 'Memory limit in MB', registry=metrics_registry)
        self.memory_percent = Gauge('firehose_memory_percent', 'Memory usage as percentage of limit', registry=metrics_registry)
        
        # Subscription metrics
        self.total_subscriptions = Gauge('firehose_total_subscriptions', 'Total number of subscriptions', registry=metrics_registry)
        self.active_subscriptions = Gauge('firehose_active_subscriptions', 'Number of active subscriptions', registry=metrics_registry)
        self.users_with_multiple_devices = Gauge('firehose_users_with_multiple_devices', 'Number of users with multiple devices', registry=metrics_registry)
        self.devices_with_multiple_users = Gauge('firehose_devices_with_multiple_users', 'Number of devices with multiple users', registry=metrics_registry)
        
        # Processing metrics
        self.messages_received = Counter('firehose_messages_received_total', 'Total number of messages received', registry=metrics_registry)
        self.messages_processed = Counter('firehose_messages_processed_total', 'Total number of messages processed', registry=metrics_registry)
        self.processing_errors = Counter('firehose_processing_errors_total', 'Total number of processing errors', registry=metrics_registry)
        
        # Notification metrics
        self.notifications_sent = Counter('firehose_notifications_sent_total', 'Total number of notifications sent', registry=metrics_registry)
        self.notification_errors = Counter('firehose_notification_errors_total', 'Total number of notification errors', registry=metrics_registry)
        self.rate_limited_notifications = Counter('firehose_rate_limited_notifications_total', 'Total number of rate-limited notifications', registry=metrics_registry)
        
        # API metrics
        self.api_requests = Counter('firehose_api_requests_total', 'Total number of API requests', ['endpoint'], registry=metrics_registry)
        self.api_errors = Counter('firehose_api_errors_total', 'Total number of API errors', ['endpoint'], registry=metrics_registry)
        
        # Performance metrics
        self.message_processing_time = Histogram('firehose_message_processing_seconds', 'Time spent processing messages', registry=metrics_registry)
        self.notification_preparation_time = Histogram('firehose_notification_preparation_seconds', 'Time spent preparing notifications', registry=metrics_registry)
        self.api_request_time = Histogram('firehose_api_request_seconds', 'Time spent making API requests', ['endpoint'], registry=metrics_registry)
        
        # Queue metrics
        self.queue_size = Gauge('firehose_queue_size', 'Number of items in processing queue', registry=metrics_registry)
        
        # Runtime mode
        self.dry_run_mode = Gauge('firehose_dry_run_mode', 'Whether the service is running in dry-run mode (1=yes, 0=no)', registry=metrics_registry)
        
    def start_server(self):
        """Start the Prometheus HTTP server."""
        try:
            # Try the intended port first (9092 for default setup)
            target_port = self.port + 1
            print(f"Attempting to start Prometheus metrics server on port {target_port}...", flush=True)
            start_http_server(target_port, registry=self.registry or REGISTRY)
            print(f"✅ Prometheus metrics server started successfully on port {target_port}", flush=True)
            print(f"📊 Metrics available at: http://localhost:{target_port}/metrics", flush=True)
        except OSError as e:
            if "Address already in use" in str(e):
                # Try alternative ports if the default is in use
                print(f"⚠️  Port {target_port} is in use, trying alternative ports...", flush=True)
                for alt_port in [9093, 9094, 9095, 8092, 8093]:
                    try:
                        print(f"Trying port {alt_port}...", flush=True)
                        start_http_server(alt_port, registry=self.registry or REGISTRY)
                        print(f"✅ Prometheus metrics server started on alternative port {alt_port}", flush=True)
                        print(f"📊 Metrics available at: http://localhost:{alt_port}/metrics", flush=True)
                        return
                    except OSError:
                        continue
                print("❌ Could not start metrics server on any port", flush=True)
            else:
                print(f"❌ Error starting Prometheus server: {e}", flush=True)
        except Exception as e:
            print(f"❌ Unexpected error starting Prometheus server: {e}", flush=True)
            import traceback
            traceback.print_exc()

    def update_memory_metrics(self, current_mb, limit_mb):
        """Update memory usage metrics."""
        self.memory_usage.set(current_mb)
        self.memory_limit.set(limit_mb)
        percent = (current_mb / limit_mb) * 100 if limit_mb > 0 else 0
        self.memory_percent.set(percent)
        
    def update_subscription_metrics(self, total, active, multi_device_users, multi_user_devices):
        """Update subscription metrics."""
        self.total_subscriptions.set(total)
        self.active_subscriptions.set(active)
        self.users_with_multiple_devices.set(multi_device_users)
        self.devices_with_multiple_users.set(multi_user_devices)
        
    def update_queue_size(self, size):
        """Update queue size metric."""
        self.queue_size.set(size)
        
    def record_message_received(self):
        """Record a message received from the firehose."""
        self.messages_received.inc()
        
    def record_message_processed(self):
        """Record a successfully processed message."""
        self.messages_processed.inc()
        
    def record_processing_error(self):
        """Record a processing error."""
        self.processing_errors.inc()
        
    def record_notification_sent(self):
        """Record a notification sent."""
        self.notifications_sent.inc()
        
    def record_notification_error(self):
        """Record a notification error."""
        self.notification_errors.inc()
        
    def record_rate_limited_notification(self):
        """Record a rate-limited notification."""
        self.rate_limited_notifications.inc()
        
    def record_api_request(self, endpoint):
        """Record an API request."""
        self.api_requests.labels(endpoint=endpoint).inc()
        
    def record_api_error(self, endpoint):
        """Record an API error."""
        self.api_errors.labels(endpoint=endpoint).inc()
        
    def time_message_processing(self):
        """Time message processing."""
        return self.message_processing_time.time()
        
    def time_notification_preparation(self):
        """Time notification preparation."""
        return self.notification_preparation_time.time()
        
    def time_api_request(self, endpoint):
        """Time an API request."""
        return self.api_request_time.labels(endpoint=endpoint).time()
    
    def set_dry_run_mode(self, is_dry_run):
        """Set whether the service is running in dry-run mode."""
        self.dry_run_mode.set(1 if is_dry_run else 0)

# Singleton instance
metrics = FirehoseMetrics() 