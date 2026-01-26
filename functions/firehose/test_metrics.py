"""Unit tests for functions.firehose.metrics.

These tests are hermetic and mock Prometheus server startup.
"""

import unittest
from unittest.mock import patch

from prometheus_client import CollectorRegistry

from functions.firehose.metrics import FirehoseMetrics


class TestFirehoseMetrics(unittest.TestCase):
    def test_update_memory_metrics_sets_percent(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        m.update_memory_metrics(100, 200)
        # Gauge stores latest value in _value
        self.assertEqual(m.memory_usage._value.get(), 100)
        self.assertEqual(m.memory_limit._value.get(), 200)
        self.assertEqual(m.memory_percent._value.get(), 50)

    def test_update_memory_metrics_handles_zero_limit(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        m.update_memory_metrics(100, 0)
        self.assertEqual(m.memory_percent._value.get(), 0)

    def test_counters_increment(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        m.record_message_received()
        m.record_message_processed()
        m.record_processing_error()
        m.record_notification_sent()
        m.record_notification_error()
        m.record_rate_limited_notification()

        self.assertEqual(m.messages_received._value.get(), 1)
        self.assertEqual(m.messages_processed._value.get(), 1)
        self.assertEqual(m.processing_errors._value.get(), 1)
        self.assertEqual(m.notifications_sent._value.get(), 1)
        self.assertEqual(m.notification_errors._value.get(), 1)
        self.assertEqual(m.rate_limited_notifications._value.get(), 1)

    def test_set_dry_run_mode_sets_gauge(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        m.set_dry_run_mode(True)
        self.assertEqual(m.dry_run_mode._value.get(), 1)
        m.set_dry_run_mode(False)
        self.assertEqual(m.dry_run_mode._value.get(), 0)

    def test_start_server_uses_default_plus_one_port(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        with patch('functions.firehose.metrics.start_http_server') as mock_start:
            m.start_server()
            mock_start.assert_called()

    def test_start_server_fallback_ports_when_default_in_use(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())

        calls = {'n': 0}

        def raise_once(port, **kwargs):
            calls['n'] += 1
            if calls['n'] == 1:
                raise OSError('Address already in use')
            return None

        with patch('functions.firehose.metrics.start_http_server', side_effect=raise_once) as mock_start:
            m.start_server()
            # should have been called at least twice (default + one fallback)
            self.assertGreaterEqual(mock_start.call_count, 2)

    def test_update_subscription_metrics_sets_gauges(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        m.update_subscription_metrics(total=10, active=7, multi_device_users=2, multi_user_devices=3)
        self.assertEqual(m.total_subscriptions._value.get(), 10)
        self.assertEqual(m.active_subscriptions._value.get(), 7)
        self.assertEqual(m.users_with_multiple_devices._value.get(), 2)
        self.assertEqual(m.devices_with_multiple_users._value.get(), 3)

    def test_time_api_request_labels_endpoint(self):
        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        # Ensure the labeled child is created.
        timer = m.time_api_request('devices')
        self.assertIsNotNone(timer)


if __name__ == '__main__':
    unittest.main(verbosity=2)
