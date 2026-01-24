"""
Unit tests for the Bluesky Firehose notification service.

Tests cover:
- Argument parsing for --dry-run and --onesignal-app-id flags
- Configuration validation (env var requirements)
- Dry-run vs normal mode initialization behavior
"""

import os
import sys
import unittest
from unittest.mock import patch, MagicMock
from io import StringIO

# Import the module under test
from functions.firehose import main as firehose_main


class TestArgumentParsing(unittest.TestCase):
    """Test command-line argument parsing."""
    
    def test_parse_arguments_default(self):
        """Test default arguments (no flags)."""
        with patch('sys.argv', ['main.py']):
            args = firehose_main.parse_arguments()
            self.assertFalse(args.dry_run)
            self.assertIsNone(args.onesignal_app_id)
    
    def test_parse_arguments_dry_run(self):
        """Test --dry-run flag sets dry_run to True."""
        with patch('sys.argv', ['main.py', '--dry-run']):
            args = firehose_main.parse_arguments()
            self.assertTrue(args.dry_run)
            self.assertIsNone(args.onesignal_app_id)
    
    def test_parse_arguments_onesignal_app_id(self):
        """Test --onesignal-app-id flag sets app ID override."""
        test_app_id = 'test-app-id-12345'
        with patch('sys.argv', ['main.py', '--onesignal-app-id', test_app_id]):
            args = firehose_main.parse_arguments()
            self.assertFalse(args.dry_run)
            self.assertEqual(args.onesignal_app_id, test_app_id)
    
    def test_parse_arguments_both_flags(self):
        """Test both --dry-run and --onesignal-app-id together."""
        test_app_id = 'test-app-id-67890'
        with patch('sys.argv', ['main.py', '--dry-run', '--onesignal-app-id', test_app_id]):
            args = firehose_main.parse_arguments()
            self.assertTrue(args.dry_run)
            self.assertEqual(args.onesignal_app_id, test_app_id)


class TestClientInitialization(unittest.TestCase):
    """Test client initialization and configuration validation."""
    
    def setUp(self):
        """Save original environment and reset globals before each test."""
        self.original_env = os.environ.copy()
        # Reset module-level globals
        firehose_main.DRY_RUN = False
        firehose_main.ONESIGNAL_APP_ID = None
        firehose_main.onesignal_client = None
        firehose_main.atproto_client = None
    
    def tearDown(self):
        """Restore original environment after each test."""
        os.environ.clear()
        os.environ.update(self.original_env)
        # Reset globals again
        firehose_main.DRY_RUN = False
        firehose_main.ONESIGNAL_APP_ID = None
        firehose_main.onesignal_client = None
        firehose_main.atproto_client = None
    
    def test_dry_run_mode_without_env_vars(self):
        """Test that dry-run mode works without OneSignal env vars."""
        # Clear OneSignal env vars
        os.environ.pop('ONESIGNAL_REST_API_KEY', None)
        os.environ.pop('ONESIGNAL_APP_ID', None)
        
        # Should not raise an error
        try:
            onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(
                dry_run=True
            )
            # Verify dry-run results
            self.assertIsNone(onesignal_client, "OneSignal client should be None in dry-run mode")
            self.assertIsNone(app_id, "App ID should be None in dry-run mode")
            self.assertTrue(firehose_main.DRY_RUN, "DRY_RUN global should be True")
        except Exception as e:
            self.fail(f"Dry-run mode should not require OneSignal env vars, but raised: {e}")
    
    def test_normal_mode_missing_rest_api_key(self):
        """Test that normal mode fails when ONESIGNAL_REST_API_KEY is missing."""
        # Clear both env vars
        os.environ.pop('ONESIGNAL_REST_API_KEY', None)
        os.environ.pop('ONESIGNAL_APP_ID', None)
        
        with self.assertRaises(ValueError) as context:
            firehose_main.initialize_clients(dry_run=False)
        
        error_msg = str(context.exception)
        self.assertIn("Missing required configuration", error_msg)
    
    def test_normal_mode_missing_app_id(self):
        """Test that normal mode fails when ONESIGNAL_APP_ID is missing."""
        # Set only REST API key, not APP_ID
        os.environ['ONESIGNAL_REST_API_KEY'] = 'test-rest-api-key'
        os.environ.pop('ONESIGNAL_APP_ID', None)
        
        with self.assertRaises(ValueError) as context:
            firehose_main.initialize_clients(dry_run=False)
        
        error_msg = str(context.exception)
        self.assertIn("Missing required configuration", error_msg)
    
    def test_normal_mode_with_valid_env_vars(self):
        """Test that normal mode initializes with valid env vars."""
        os.environ['ONESIGNAL_REST_API_KEY'] = 'test-rest-api-key'
        os.environ['ONESIGNAL_APP_ID'] = 'test-app-id'
        
        # Mock the OneSignal and AtProto clients to avoid actual initialization
        with patch('functions.firehose.main.OneSignalClient') as mock_onesignal, \
             patch('functions.firehose.main.AtprotoClient') as mock_atproto:
            
            mock_onesignal_instance = MagicMock()
            mock_onesignal.return_value = mock_onesignal_instance
            
            mock_atproto_instance = MagicMock()
            mock_atproto.return_value = mock_atproto_instance
            
            onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(
                dry_run=False
            )
            
            # Verify clients were initialized
            self.assertIsNotNone(onesignal_client)
            self.assertIsNotNone(atproto_client)
            self.assertEqual(app_id, 'test-app-id')
            self.assertFalse(firehose_main.DRY_RUN)
            self.assertEqual(firehose_main.ONESIGNAL_APP_ID, 'test-app-id')
    
    def test_app_id_override_from_cli(self):
        """Test that CLI --onesignal-app-id overrides env var."""
        os.environ['ONESIGNAL_REST_API_KEY'] = 'test-rest-api-key'
        os.environ['ONESIGNAL_APP_ID'] = 'env-app-id'
        
        override_app_id = 'cli-app-id'
        
        with patch('functions.firehose.main.OneSignalClient') as mock_onesignal, \
             patch('functions.firehose.main.AtprotoClient') as mock_atproto:
            
            mock_onesignal_instance = MagicMock()
            mock_onesignal.return_value = mock_onesignal_instance
            
            mock_atproto_instance = MagicMock()
            mock_atproto.return_value = mock_atproto_instance
            
            onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(
                dry_run=False,
                onesignal_app_id_override=override_app_id
            )
            
            # Verify CLI override was used
            self.assertEqual(app_id, override_app_id)
            self.assertEqual(firehose_main.ONESIGNAL_APP_ID, override_app_id)
    
    def test_dry_run_flag_in_global(self):
        """Test that DRY_RUN global is set correctly."""
        # Test dry-run mode
        firehose_main.initialize_clients(dry_run=True)
        self.assertTrue(firehose_main.DRY_RUN)
        
        # Reset and test normal mode
        firehose_main.DRY_RUN = False
        os.environ['ONESIGNAL_REST_API_KEY'] = 'test-key'
        os.environ['ONESIGNAL_APP_ID'] = 'test-id'
        
        with patch('functions.firehose.main.OneSignalClient'), \
             patch('functions.firehose.main.AtprotoClient'):
            firehose_main.initialize_clients(dry_run=False)
            self.assertFalse(firehose_main.DRY_RUN)


class TestConfigurationValidation(unittest.TestCase):
    """Test configuration validation error messages."""
    
    def setUp(self):
        """Clear environment before each test."""
        self.original_env = os.environ.copy()
        os.environ.clear()
    
    def tearDown(self):
        """Restore environment after each test."""
        os.environ.clear()
        os.environ.update(self.original_env)
    
    def test_error_message_mentions_dry_run_option(self):
        """Test that error message suggests --dry-run as an option."""
        # Capture stdout to check error message content
        captured_output = StringIO()
        
        with self.assertRaises(ValueError):
            with patch('sys.stdout', captured_output):
                firehose_main.initialize_clients(dry_run=False)
        
        output = captured_output.getvalue()
        # Error message should mention dry-run as an alternative
        self.assertIn('--dry-run', output.lower())
    
    def test_error_message_lists_missing_vars(self):
        """Test that error message clearly lists missing env vars."""
        captured_output = StringIO()
        
        with self.assertRaises(ValueError):
            with patch('sys.stdout', captured_output):
                firehose_main.initialize_clients(dry_run=False)
        
        output = captured_output.getvalue()
        # Should mention both required env vars
        self.assertIn('ONESIGNAL_REST_API_KEY', output)
        self.assertIn('ONESIGNAL_APP_ID', output)


class TestDryRunBehavior(unittest.TestCase):
    """Test that dry-run mode actually prevents OneSignal calls."""
    
    def setUp(self):
        """Reset globals before each test."""
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None
    
    def tearDown(self):
        """Reset globals after each test."""
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None
    
    def test_dry_run_returns_no_onesignal_client(self):
        """Test that dry-run mode returns None for OneSignal client."""
        onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(
            dry_run=True
        )
        self.assertIsNone(onesignal_client)
        self.assertIsNone(app_id)


def run_tests():
    """Run all tests and return results."""
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestArgumentParsing))
    suite.addTests(loader.loadTestsFromTestCase(TestClientInitialization))
    suite.addTests(loader.loadTestsFromTestCase(TestConfigurationValidation))
    suite.addTests(loader.loadTestsFromTestCase(TestDryRunBehavior))
    
    # Run tests with verbose output
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result


if __name__ == '__main__':
    result = run_tests()
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)
