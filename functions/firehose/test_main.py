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
from unittest.mock import patch, MagicMock, AsyncMock
from io import StringIO
import asyncio
import datetime
import time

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

    def test_dry_run_atproto_init_failure_is_handled(self):
        # Cover the error branch in dry-run when AtProto client init fails.
        with patch('functions.firehose.main.AtprotoClient', side_effect=RuntimeError('boom')):
            onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(dry_run=True)
            self.assertIsNone(onesignal_client)
            self.assertIsNone(app_id)
            self.assertIsNone(atproto_client)

    def test_dry_run_atproto_client_none_is_handled(self):
        with patch('functions.firehose.main.AtprotoClient', None):
            onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(dry_run=True)
            self.assertIsNone(onesignal_client)
            self.assertIsNone(app_id)
            self.assertIsNone(atproto_client)
    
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

            # Cover the exception path when the OneSignal client constructor fails
            mock_onesignal.side_effect = RuntimeError('onesignal-init-fail')
            with self.assertRaises(RuntimeError):
                firehose_main.initialize_clients(dry_run=False)

            # Cover the OneSignalClient None branch
            mock_onesignal.side_effect = None
            with patch('functions.firehose.main.OneSignalClient', None):
                with self.assertRaises(RuntimeError):
                    firehose_main.initialize_clients(dry_run=False)
    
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

            # Cover the exception path when AtProto client constructor fails
            mock_atproto.side_effect = RuntimeError('atproto-init-fail')
            onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(
                dry_run=False,
                onesignal_app_id_override=override_app_id
            )
            self.assertIsNone(atproto_client)

            # Cover the AtprotoClient None branch
            mock_atproto.side_effect = None
            mock_atproto.return_value = MagicMock()
            with patch('functions.firehose.main.AtprotoClient', None):
                onesignal_client, atproto_client, app_id = firehose_main.initialize_clients(
                    dry_run=False,
                    onesignal_app_id_override=override_app_id
                )
                self.assertIsNone(atproto_client)
    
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


class TestFirehoseCoreProcessing(unittest.IsolatedAsyncioTestCase):
    """Hermetic unit tests for core firehose processing paths."""

    async def test_process_firehose_message_happy_path_post_create(self):
        processor = firehose_main.FirehoseProcessor()

        # Use a dummy commit type so we don't depend on pydantic model construction.
        class DummyCommit:
            def __init__(self):
                self.blocks = b'blocks-bytes'
                self.repo = 'did:plc:repo1'
                self.commit = object()
                self.ops = [
                    type('Op', (), {'action': 'create', 'path': 'app.bsky.feed.post/abc', 'cid': object()})()
                ]

        commit = DummyCommit()
        record = {'$type': 'app.bsky.feed.post', 'text': 'hello'}
        commit_block = {'did': 'did:plc:actor1'}

        class FakeCar:
            def __init__(self):
                self.blocks = {commit.ops[0].cid: record, commit.commit: commit_block}

        with patch('functions.firehose.main.models.ComAtprotoSyncSubscribeRepos.Commit', DummyCommit), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(processor, 'handle_record', new=AsyncMock()) as mock_handle:

            # metrics.time_message_processing is used as a context manager
            mock_metrics.time_message_processing.return_value.__enter__.return_value = None
            mock_metrics.time_message_processing.return_value.__exit__.return_value = None

            await processor._process_firehose_message(
                object(),
                parse_message=lambda _msg: commit,
                car_from_bytes=lambda _b: FakeCar(),
            )

            mock_metrics.record_message_received.assert_called_once()
            mock_handle.assert_awaited_once()
            mock_metrics.record_message_processed.assert_called_once()

    async def test_process_firehose_message_non_commit_is_ignored(self):
        processor = firehose_main.FirehoseProcessor()

        class DummyCommit:
            pass

        with patch('functions.firehose.main.models.ComAtprotoSyncSubscribeRepos.Commit', DummyCommit), \
             patch('functions.firehose.main.metrics') as mock_metrics:
            await processor._process_firehose_message(
                object(),
                parse_message=lambda _msg: object(),
                car_from_bytes=lambda _b: object(),
            )
            mock_metrics.record_message_received.assert_not_called()

    async def test_process_firehose_message_records_processing_error_when_handle_record_raises(self):
        processor = firehose_main.FirehoseProcessor()

        class DummyCommit:
            def __init__(self):
                self.blocks = b'blocks-bytes'
                self.repo = 'did:plc:repo1'
                self.commit = object()
                self.ops = [
                    type('Op', (), {'action': 'create', 'path': 'app.bsky.feed.post/abc', 'cid': object()})()
                ]

        commit = DummyCommit()
        record = {'$type': 'app.bsky.feed.post', 'text': 'hello'}
        commit_block = {'did': 'did:plc:actor1'}

        class FakeCar:
            def __init__(self):
                self.blocks = {commit.ops[0].cid: record, commit.commit: commit_block}

        async def boom(*args, **kwargs):
            raise RuntimeError('boom')

        with patch('functions.firehose.main.models.ComAtprotoSyncSubscribeRepos.Commit', DummyCommit), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(processor, 'handle_record', new=boom):

            mock_metrics.time_message_processing.return_value.__enter__.return_value = None
            mock_metrics.time_message_processing.return_value.__exit__.return_value = None

            await processor._process_firehose_message(
                object(),
                parse_message=lambda _msg: commit,
                car_from_bytes=lambda _b: FakeCar(),
            )
            mock_metrics.record_processing_error.assert_called()

    async def test_start_reconnects_and_respects_max_loops(self):
        processor = firehose_main.FirehoseProcessor()

        calls = {'n': 0}

        async def fake_start(on_msg, on_err):
            calls['n'] += 1
            if calls['n'] == 1:
                raise RuntimeError('connect-fail')
            return

        processor.client.start = fake_start
        processor.connection_retry_delay = 0.5

        sleeps = []

        async def fake_sleep(seconds):
            sleeps.append(seconds)

        await processor.start(max_loops=2, sleep=fake_sleep)
        self.assertEqual(calls['n'], 2)
        self.assertIn(0.5, sleeps)

    async def test_find_relevant_users_mentions_maps_player_to_did(self):
        processor = firehose_main.FirehoseProcessor()
        processor.subscribed_users = {
            'did:plc:target': {'player-1'}
        }

        with patch('functions.firehose.main._is_mentioned', return_value=True), \
             patch.object(processor, '_is_notification_time', return_value=True):
            mapping = await processor.find_relevant_users(
                'app.bsky.feed.post',
                {'facets': []},
                author_did='did:plc:author',
                actor_did='did:plc:actor'
            )
            self.assertEqual(mapping, {'player-1': ['did:plc:target']})

    async def test_send_notification_dry_run_records_sent_and_queue(self):
        processor = firehose_main.FirehoseProcessor()
        processor._notification_cooldown = 0

        record = {'text': 'a' * 80, 'cid': 'c', 'uri': 'u'}
        mapping = {'player-1': ['did:plc:target']}

        with patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(processor, '_get_author_info', return_value={'handle': 'h', 'displayName': 'dn', 'avatar': ''}), \
             patch.object(processor, '_check_memory_usage', return_value=0):

            mock_metrics.time_notification_preparation.return_value.__enter__.return_value = None
            mock_metrics.time_notification_preparation.return_value.__exit__.return_value = None

            firehose_main.DRY_RUN = True
            await processor.send_notification(record, mapping, 'app.bsky.feed.post', 'did:plc:actor')

            mock_metrics.record_notification_sent.assert_called_once()
            mock_metrics.update_queue_size.assert_called()

    async def test_shutdown_sets_flag_and_cancels_tasks(self):
        processor = firehose_main.FirehoseProcessor()

        async def never():
            await asyncio.sleep(3600)

        processor._sync_task = asyncio.create_task(never())
        processor._cleanup_task = asyncio.create_task(never())

        class Conn:
            def __init__(self):
                self.closed = False

            async def close(self):
                self.closed = True

        c1, c2 = Conn(), Conn()
        processor._connection_pool = [c1, c2]

        await processor.shutdown()
        self.assertTrue(processor._shutdown)
        self.assertTrue(c1.closed)
        self.assertTrue(c2.closed)


class TestFirehoseHelperPredicates(unittest.TestCase):
    """Direct tests for pure helper functions."""

    def test_is_users_content_handles_string_uri(self):
        did = 'did:plc:abc'
        uri = f'at://{did}/app.bsky.feed.post/123'
        self.assertTrue(firehose_main._is_users_content(did, uri))

    def test_is_users_content_handles_dict_with_uri(self):
        did = 'did:plc:abc'
        subject = {'uri': f'at://{did}/app.bsky.feed.post/123'}
        self.assertTrue(firehose_main._is_users_content(did, subject))

    def test_is_users_content_returns_false_on_empty_subject(self):
        self.assertFalse(firehose_main._is_users_content('did:plc:abc', None))
        self.assertFalse(firehose_main._is_users_content('did:plc:abc', {'uri': ''}))

    def test_is_users_content_returns_false_on_exception(self):
        # Passing an object without .get triggers the exception path.
        self.assertFalse(firehose_main._is_users_content('did:plc:abc', object()))

    def test_is_in_thread_rules_detects_mention_rule(self):
        did = 'did:plc:abc'
        post_data = {
            'allow': [
                {'$type': 'app.bsky.feed.threadgate#mentionRule', 'mentions': [did]}
            ]
        }
        self.assertTrue(firehose_main._is_in_thread_rules(did, post_data))

    def test_is_quote_of_handles_author_dict(self):
        did = 'did:plc:abc'
        post_data = {
            'embed': {
                '$type': 'app.bsky.embed.record',
                'record': {'author': {'did': did}}
            }
        }
        self.assertTrue(firehose_main._is_quote_of(did, post_data))

    def test_is_quote_of_returns_false_on_exception(self):
        did = 'did:plc:abc'
        # embed is not a dict, so embed.get(...) raises.
        self.assertFalse(firehose_main._is_quote_of(did, {'embed': object()}))

    def test_is_reply_to_handles_author_string(self):
        did = 'did:plc:abc'
        post_data = {
            'reply': {
                'parent': {'author': did}
            }
        }
        self.assertTrue(firehose_main._is_reply_to(did, post_data))

    def test_is_reply_to_returns_false_on_exception(self):
        did = 'did:plc:abc'
        # reply.parent is not a dict, so reply_parent.get(...) raises.
        self.assertFalse(firehose_main._is_reply_to(did, {'reply': {'parent': object()}}))

    def test_is_mentioned_detects_facet_mention(self):
        did = 'did:plc:abc'
        post_data = {
            'facets': [
                {'features': [{'$type': 'app.bsky.richtext.facet#mention', 'did': did}]}
            ]
        }
        self.assertTrue(firehose_main._is_mentioned(did, post_data))

    def test_is_mentioned_returns_false_on_exception(self):
        did = 'did:plc:abc'
        # facet is not a dict, so facet.get(...) raises.
        self.assertFalse(firehose_main._is_mentioned(did, {'facets': [object()]}))


class TestFirehoseRuntimeErrorPaths(unittest.IsolatedAsyncioTestCase):
    async def test_start_handshake_failure_sleeps_and_exits(self):
        processor = firehose_main.FirehoseProcessor()

        sleeps = []

        async def fake_sleep(seconds):
            sleeps.append(seconds)
            # Stop after first failure so the loop can exit.
            processor._shutdown = True

        # websockets.connect is used as an async context manager.
        def connect_raises(*args, **kwargs):
            raise RuntimeError('handshake-fail')

        with patch('functions.firehose.main.websockets.connect', new=connect_raises):
            await processor.start(max_loops=2, sleep=fake_sleep)

        self.assertTrue(sleeps, 'Expected sleep to be called after handshake failure')

    async def test_build_uri_from_record_exception_returns_none(self):
        p = firehose_main.FirehoseProcessor()
        commit = type('Commit', (), {'repo': 'did:plc:repo'})()
        op = type('Op', (), {'path': 'app.bsky.graph.follow/abc'})()

        # record.get('subject') returns an object; AtUri.from_str(object()) should raise.
        record = {'$type': 'app.bsky.graph.follow', 'subject': object()}
        uri = p._build_uri_from_record(commit, op, record)
        self.assertIsNone(uri)

    async def test_handle_record_logs_and_continues_when_find_relevant_users_raises(self):
        processor = firehose_main.FirehoseProcessor()

        uri = firehose_main.AtUri('at://did:plc:author/app.bsky.feed.post/123')
        record = {'$type': 'app.bsky.feed.post', 'text': 'hello'}

        with patch.object(processor, '_check_memory_usage', new=AsyncMock(return_value=0)), \
             patch.object(processor, 'find_relevant_users', new=AsyncMock(side_effect=RuntimeError('boom'))):
            # Should not raise.
            await processor.handle_record(uri, record, actor_did='did:plc:actor')

    async def test_find_relevant_users_catches_per_user_errors(self):
        processor = firehose_main.FirehoseProcessor()
        processor.subscribed_users = {'did:plc:user': {'player-1'}}

        with patch.object(processor, '_is_notification_time', side_effect=RuntimeError('boom')):
            mapping = await processor.find_relevant_users(
                'app.bsky.graph.follow',
                {'subject': 'did:plc:someone'},
                author_did='did:plc:author',
                actor_did='did:plc:actor',
            )
            self.assertEqual(mapping, {})

    async def test_main_handles_keyboard_interrupt_and_shuts_down(self):
        # Create a fake processor instance with predictable async behavior.
        fake_processor = MagicMock()
        fake_processor.initialize = AsyncMock(return_value=None)
        fake_processor.start = AsyncMock(side_effect=KeyboardInterrupt())
        fake_processor.shutdown = AsyncMock(return_value=None)

        # Stub args so main() runs in dry-run and doesn't require env.
        fake_args = type('Args', (), {'dry_run': True, 'onesignal_app_id': None})()

        with patch('functions.firehose.main.parse_arguments', return_value=fake_args), \
             patch('functions.firehose.main.initialize_clients', return_value=(None, None, None)), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch('functions.firehose.main.FirehoseProcessor', return_value=fake_processor):

            mock_metrics.start_server.return_value = None
            mock_metrics.set_dry_run_mode.return_value = None
            mock_metrics.update_memory_metrics.return_value = None
            mock_metrics.update_subscription_metrics.return_value = None
            mock_metrics.update_queue_size.return_value = None

            await firehose_main.main()

    async def test_main_metrics_start_failure_is_handled(self):
        # Covers the try/except around metrics.start_server()
        fake_args = type('Args', (), {'dry_run': True, 'onesignal_app_id': None})()

        fake_processor = MagicMock()
        fake_processor.initialize = AsyncMock(return_value=None)
        fake_processor.start = AsyncMock(return_value=None)
        fake_processor.shutdown = AsyncMock(return_value=None)

        with patch('functions.firehose.main.parse_arguments', return_value=fake_args), \
             patch('functions.firehose.main.initialize_clients', return_value=(None, None, None)), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch('functions.firehose.main.FirehoseProcessor', return_value=fake_processor):

            mock_metrics.start_server.side_effect = RuntimeError('metrics-fail')
            mock_metrics.set_dry_run_mode.return_value = None
            mock_metrics.update_memory_metrics.return_value = None
            mock_metrics.update_subscription_metrics.return_value = None
            mock_metrics.update_queue_size.return_value = None

            await firehose_main.main()

        fake_processor.shutdown.assert_awaited()

    async def test_main_exits_on_initialization_error(self):
        fake_args = type('Args', (), {'dry_run': True, 'onesignal_app_id': None})()

        with patch('functions.firehose.main.parse_arguments', return_value=fake_args), \
             patch('functions.firehose.main.initialize_clients', side_effect=RuntimeError('init-fail')), \
             patch('functions.firehose.main.sys.exit', side_effect=SystemExit(1)) as mock_exit:
            with self.assertRaises(SystemExit):
                await firehose_main.main()
            mock_exit.assert_called_with(1)


class TestFirehosePreferencesAndMuting(unittest.IsolatedAsyncioTestCase):
    async def test_is_notification_time_crosses_midnight(self):
        p = firehose_main.FirehoseProcessor()
        user = 'did:plc:user'
        p.time_preferences[user] = {'start_hour': 22, 'end_hour': 6, 'timezone': 'UTC'}

        fixed = datetime.datetime(2020, 1, 1, 23, 0, tzinfo=datetime.timezone.utc)

        class FixedDateTime(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed if tz else fixed.replace(tzinfo=None)

        with patch('functions.firehose.main.datetime.datetime', FixedDateTime):
            self.assertTrue(p._is_notification_time(user))

    async def test_is_muted_expires_and_removes(self):
        p = firehose_main.FirehoseProcessor()
        user = 'did:plc:user'
        p.muted_notifications[user] = {
            'until': datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc),
            'muted_dids': None,
        }
        self.assertFalse(p._is_muted(user, 'did:plc:author'))
        self.assertNotIn(user, p.muted_notifications)


class TestSubscriptionStateManagement(unittest.TestCase):
    def test_add_remove_and_switch_active_profile(self):
        p = firehose_main.FirehoseProcessor()
        did1, did2 = 'did:plc:one', 'did:plc:two'
        pid = 'player-1'

        p.add_user_subscription(did1, pid)
        self.assertEqual(p.subscribed_users[did1], {pid})
        self.assertEqual(p.device_users[pid], {did1})

        # switch adds second did on same device
        dids = p.switch_active_profile(pid, did2)
        self.assertEqual(dids, {did1, did2})
        self.assertEqual(p.device_users[pid], {did1, did2})
        self.assertIn(pid, p.subscribed_users[did2])

        # Cover the branch where the device has not been seen before.
        p2 = firehose_main.FirehoseProcessor()
        dids2 = p2.switch_active_profile('player-new', 'did:plc:new')
        self.assertEqual(dids2, {'did:plc:new'})
        self.assertIn('player-new', p2.subscribed_users['did:plc:new'])
        self.assertIn('did:plc:new', p2.follow_notifications)
        self.assertIn('did:plc:new', p2.time_preferences)

        # remove one did removes prefs and device mapping updates
        p.remove_user_subscription(did1)
        self.assertNotIn(did1, p.subscribed_users)
        self.assertIn(pid, p.device_users)
        self.assertEqual(p.device_users[pid], {did2})


class TestValidateSubscription(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_validate_subscription_dry_run_false(self):
        firehose_main.DRY_RUN = True
        firehose_main.onesignal_client = AsyncMock()
        ok = await firehose_main._validate_subscription('p1')
        self.assertFalse(ok)

    async def test_validate_subscription_invalid_identifier(self):
        firehose_main.DRY_RUN = False
        client = AsyncMock()
        client.view_device.return_value = type('Resp', (), {'body': {'invalid_identifier': True}})()
        firehose_main.onesignal_client = client
        ok = await firehose_main._validate_subscription('p1')
        self.assertFalse(ok)


class TestFirehoseSubscriptionFetch(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_get_onesignal_subscriptions_dry_run_returns_empty(self):
        p = firehose_main.FirehoseProcessor()
        firehose_main.DRY_RUN = True
        subs, has_more = await p._get_onesignal_subscriptions()
        self.assertEqual(subs, [])
        self.assertFalse(has_more)

    async def test_get_onesignal_subscriptions_filters_valid_mobile_did_tag(self):
        p = firehose_main.FirehoseProcessor()
        firehose_main.DRY_RUN = False
        client = AsyncMock()
        firehose_main.onesignal_client = client

        fake_body = {
            'players': [
                {'id': 'p1', 'device_type': 0, 'tags': {'did': 'did:plc:one'}, 'last_active': 1},
                {'id': 'p2', 'device_type': 1, 'tags': {'did': 'did:plc:two'}, 'last_active': 1},
                {'id': 'p3', 'device_type': 5, 'tags': {'did': 'did:plc:three'}},
                {'id': 'p4', 'device_type': 0, 'tags': {}},
                {'id': 'p5', 'device_type': 0, 'tags': {'did': 'not-a-did'}},
            ],
            'total_count': 5,
        }
        client.view_devices.return_value = type('Resp', (), {'body': fake_body})()

        subs, has_more = await p._get_onesignal_subscriptions(limit=50, offset=0)
        self.assertFalse(has_more)
        self.assertEqual([s['player_id'] for s in subs], ['p1', 'p2'])


class TestProfileCacheAndFetch(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.atproto_client = None

    async def test_get_author_info_uses_record_author_and_caches(self):
        p = firehose_main.FirehoseProcessor()
        did = 'did:plc:actor'
        record = {'author': {'handle': 'h', 'displayName': 'dn', 'avatar': 'a'}}

        with patch.object(p, '_update_profile_cache', new=AsyncMock()) as mock_cache:
            info = await p._get_author_info(did, record)
            self.assertEqual(info['handle'], 'h')
            mock_cache.assert_awaited_once()

    async def test_get_cached_profile_expires(self):
        p = firehose_main.FirehoseProcessor()
        did = 'did:plc:actor'
        p._profile_cache_ttl = 1
        p._profile_cache[did] = {'profile': {'handle': 'h'}, 'timestamp': time.time() - 100}
        prof = await p._get_cached_profile(did)
        self.assertIsNone(prof)
        self.assertNotIn(did, p._profile_cache)

    async def test_fetch_profile_from_api_returns_default_when_no_atproto_client(self):
        p = firehose_main.FirehoseProcessor()
        firehose_main.atproto_client = None
        prof = await p._fetch_profile_from_api('did:plc:any')
        self.assertEqual(prof, {'handle': '', 'displayName': '', 'avatar': ''})


class TestSendNotificationErrorAndRateLimit(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_send_notification_rate_limited_records_metric_and_returns(self):
        p = firehose_main.FirehoseProcessor()
        p._notification_cooldown = 1000
        now = datetime.datetime.now(datetime.timezone.utc)
        p._last_notification_time['player-1'] = now

        record = {'text': 'hi', 'cid': 'c', 'uri': 'u'}
        mapping = {'player-1': ['did:plc:target']}

        with patch('functions.firehose.main.metrics') as mock_metrics:
            await p.send_notification(record, mapping, 'app.bsky.feed.post', 'did:plc:actor')
            mock_metrics.record_rate_limited_notification.assert_called_once()

    async def test_send_notification_normal_mode_missing_onesignal_client_records_error(self):
        p = firehose_main.FirehoseProcessor()
        p._notification_cooldown = 0
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

        record = {'text': 'hi', 'cid': 'c', 'uri': 'u'}
        mapping = {'player-1': ['did:plc:target']}

        with patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(p, '_get_author_info', new=AsyncMock(return_value={'handle': 'h', 'displayName': 'dn', 'avatar': ''})), \
             patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)):

            mock_metrics.time_notification_preparation.return_value.__enter__.return_value = None
            mock_metrics.time_notification_preparation.return_value.__exit__.return_value = None

            await p.send_notification(record, mapping, 'app.bsky.feed.post', 'did:plc:actor')
            mock_metrics.record_notification_error.assert_called()


class TestSyncOnce(unittest.IsolatedAsyncioTestCase):
    async def test_sync_subscriptions_once_adds_and_removes(self):
        p = firehose_main.FirehoseProcessor()
        p.max_batch_size = 50

        # existing state: did:old with player-old
        p.subscribed_users = {'did:plc:old': {'player-old'}}
        p.device_users = {'player-old': {'did:plc:old'}}
        p.follow_notifications = {'did:plc:old': set()}
        p.muted_notifications = {}
        p.time_preferences = {'did:plc:old': {'start_hour': 0, 'end_hour': 24, 'timezone': 'UTC'}}

        async def fake_get(limit=20, offset=0):
            return ([{'external_user_id': 'did:plc:new', 'player_id': 'player-new'}], False)

        with patch.object(p, '_get_onesignal_subscriptions', new=fake_get), \
             patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)), \
             patch('functions.firehose.main._validate_subscription', new=AsyncMock(return_value=True)), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(p, '_cleanup_resources', new=AsyncMock()):

            await p._sync_subscriptions_once(sleep=AsyncMock())
            self.assertIn('did:plc:new', p.subscribed_users)
            self.assertIn('player-new', p.device_users)
            self.assertNotIn('did:plc:old', p.subscribed_users)
            mock_metrics.update_subscription_metrics.assert_called()


class TestResourceCleanup(unittest.IsolatedAsyncioTestCase):
    async def test_cleanup_resources_clears_subscription_cache_and_expires_mutes(self):
        p = firehose_main.FirehoseProcessor()
        p.subscription_cache = {'x': 1}
        p._last_notification_time = {
            'player': datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=2)
        }
        p.muted_notifications = {
            'did:plc:user': {
                'until': datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=1),
                'muted_dids': None,
            }
        }

        await p._cleanup_resources()
        self.assertEqual(p.subscription_cache, {})
        self.assertNotIn('did:plc:user', p.muted_notifications)
        self.assertEqual(p._last_notification_time, {})

    async def test_cleanup_resources_closes_inactive_connections_and_trims_profile_cache(self):
        p = firehose_main.FirehoseProcessor()

        # make cache huge to trigger trimming to 500
        now_ts = time.time()
        p._profile_cache = {f'did:plc:{i}': {'profile': {'handle': str(i)}, 'timestamp': now_ts - i} for i in range(1100)}

        class Conn:
            def __init__(self, active: bool):
                self.active = active
                self.closed = False

            async def close(self):
                self.closed = True

        inactive = Conn(active=False)
        active = Conn(active=True)
        p._connection_pool = [inactive, active]

        await p._cleanup_resources()

        self.assertTrue(inactive.closed)
        self.assertIn(active, p._connection_pool)
        self.assertNotIn(inactive, p._connection_pool)
        self.assertLessEqual(len(p._profile_cache), 500)


class TestHandleRecordAndRouting(unittest.IsolatedAsyncioTestCase):
    async def test_handle_record_skips_on_missing_type(self):
        p = firehose_main.FirehoseProcessor()

        class Uri:
            hostname = 'did:plc:author'

        await p.handle_record(Uri(), {}, 'did:plc:actor')

    async def test_handle_record_skips_on_high_memory(self):
        p = firehose_main.FirehoseProcessor()

        class Uri:
            hostname = 'did:plc:author'

        with patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=p.max_memory_mb + 1)):
            await p.handle_record(Uri(), {'$type': 'app.bsky.feed.post'}, 'did:plc:actor')

    async def test_handle_record_skips_on_invalid_actor_did(self):
        p = firehose_main.FirehoseProcessor()

        class Uri:
            hostname = 'did:plc:author'

        with patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)):
            await p.handle_record(Uri(), {'$type': 'app.bsky.feed.post'}, actor_did=123)
            await p.handle_record(Uri(), {'$type': 'app.bsky.feed.post'}, actor_did='not-a-did')

    async def test_handle_record_calls_send_notification_when_mapping_found(self):
        p = firehose_main.FirehoseProcessor()

        class Uri:
            hostname = 'did:plc:author'

        with patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)), \
             patch.object(p, 'find_relevant_users', new=AsyncMock(return_value={'player-1': ['did:plc:target']})), \
             patch.object(p, 'send_notification', new=AsyncMock()) as mock_send:
            await p.handle_record(Uri(), {'$type': 'app.bsky.feed.post', 'text': 'hi'}, 'did:plc:actor')
            mock_send.assert_awaited_once()


class TestFindRelevantUsersBranches(unittest.IsolatedAsyncioTestCase):
    async def test_find_relevant_users_handles_mute_and_time_window(self):
        p = firehose_main.FirehoseProcessor()
        p.subscribed_users = {'did:plc:user': {'player-1'}}
        # mute all until future
        p.muted_notifications = {
            'did:plc:user': {
                'until': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1),
                'muted_dids': None,
            }
        }

        mapping = await p.find_relevant_users(
            'app.bsky.feed.post',
            {'facets': []},
            author_did='did:plc:author',
            actor_did='did:plc:someone',
        )
        self.assertEqual(mapping, {})

        # unmute and block by time
        p.muted_notifications = {}
        with patch.object(p, '_is_notification_time', return_value=False):
            mapping = await p.find_relevant_users(
                'app.bsky.feed.post',
                {'facets': []},
                author_did='did:plc:author',
                actor_did='did:plc:someone',
            )
            self.assertEqual(mapping, {})

    async def test_find_relevant_users_like_and_follow_and_threadgate(self):
        p = firehose_main.FirehoseProcessor()
        p.subscribed_users = {
            'did:plc:user1': {'p1'},
            'did:plc:user2': {'p2'},
            'did:plc:user3': {'p3'},
        }

        # like -> only user1 should match
        with patch.object(p, '_is_notification_time', return_value=True), \
             patch('functions.firehose.main._is_users_content', side_effect=lambda did, _subj: did == 'did:plc:user1'):
            mapping_like = await p.find_relevant_users(
                'app.bsky.feed.like',
                {'subject': {'uri': 'at://did:plc:user1/app.bsky.feed.post/1'}},
                author_did='did:plc:author',
                actor_did='did:plc:someone',
            )
            self.assertEqual(mapping_like, {'p1': ['did:plc:user1']})

        # follow -> subject equals did
        mapping_follow = await p.find_relevant_users(
            'app.bsky.graph.follow',
            {'subject': 'did:plc:user2'},
            author_did='did:plc:author',
            actor_did='did:plc:someone',
        )
        self.assertEqual(mapping_follow, {'p2': ['did:plc:user2']})

        # threadgate -> mention rule matches all
        with patch.object(p, '_is_notification_time', return_value=True), \
             patch('functions.firehose.main._is_in_thread_rules', return_value=True):
            mapping_thread = await p.find_relevant_users(
                'app.bsky.feed.threadgate',
                {'allow': []},
                author_did='did:plc:author',
                actor_did='did:plc:someone',
            )
            self.assertEqual(mapping_thread, {'p1': ['did:plc:user1'], 'p2': ['did:plc:user2'], 'p3': ['did:plc:user3']})


class TestBuildUriFromRecord(unittest.TestCase):
    def test_build_uri_from_record_post_and_like(self):
        p = firehose_main.FirehoseProcessor()

        commit = type('Commit', (), {'repo': 'did:plc:repo'})()
        op = type('Op', (), {'path': 'app.bsky.feed.post/abc'})()

        uri_post = p._build_uri_from_record(commit, op, {'$type': 'app.bsky.feed.post'})
        self.assertIsNotNone(uri_post)

        # like with subject string
        uri_like = p._build_uri_from_record(commit, op, {'$type': 'app.bsky.feed.like', 'subject': 'at://did:plc:x/app.bsky.feed.post/1'})
        self.assertIsNotNone(uri_like)


class TestFetchAllSubscriptions(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_all_subscriptions_paginates(self):
        p = firehose_main.FirehoseProcessor()

        calls = {'n': 0}

        async def fake_get(limit=50, offset=0):
            calls['n'] += 1
            if calls['n'] == 1:
                return ([{'player_id': 'p1', 'external_user_id': 'did:plc:one'}], True)
            return ([{'player_id': 'p2', 'external_user_id': 'did:plc:two'}], False)

        with patch.object(p, '_get_onesignal_subscriptions', new=fake_get), \
             patch('functions.firehose.main.asyncio.sleep', new=AsyncMock()):
            subs = await p._fetch_all_subscriptions()
            self.assertEqual(len(subs), 2)


class TestMetricsApiLabelCounters(unittest.TestCase):
    def test_metrics_api_label_counters_increment(self):
        from prometheus_client import CollectorRegistry
        from functions.firehose.metrics import FirehoseMetrics

        m = FirehoseMetrics(port=9091, registry=CollectorRegistry())
        m.record_api_request('endpoint1')
        m.record_api_error('endpoint1')

        # labeled counters get stored with labels; validate total
        self.assertEqual(m.api_requests.labels(endpoint='endpoint1')._value.get(), 1)
        self.assertEqual(m.api_errors.labels(endpoint='endpoint1')._value.get(), 1)


class TestPeriodicSyncAndSyncOnce(unittest.IsolatedAsyncioTestCase):
    async def test_periodic_sync_calls_sync_once(self):
        p = firehose_main.FirehoseProcessor()

        # end the while loop after one iteration
        async def fake_sleep(_):
            p._shutdown = True

        with patch('functions.firehose.main.asyncio.sleep', new=fake_sleep), \
             patch.object(p, '_sync_subscriptions_once', new=AsyncMock()) as mock_once:
            await p._periodic_sync()
            mock_once.assert_awaited_once()

    async def test_sync_once_skips_when_shutdown_or_memory_high(self):
        p = firehose_main.FirehoseProcessor()

        p._shutdown = True
        with patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)), \
             patch.object(p, '_get_onesignal_subscriptions', new=AsyncMock()) as mock_get:
            await p._sync_subscriptions_once(sleep=AsyncMock())
            mock_get.assert_not_awaited()

        p._shutdown = False
        with patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=p.max_memory_mb + 1)), \
             patch.object(p, '_get_onesignal_subscriptions', new=AsyncMock()) as mock_get:
            await p._sync_subscriptions_once(sleep=AsyncMock())
            mock_get.assert_not_awaited()


class TestMoreFirehoseBranches(unittest.IsolatedAsyncioTestCase):
    async def test_initialize_breaks_on_empty_batch_with_has_more(self):
        p = firehose_main.FirehoseProcessor()

        calls = {'n': 0}

        async def fake_get(limit=20, offset=0):
            calls['n'] += 1
            return ([], True) if calls['n'] == 1 else ([], False)

        with patch.object(p, '_start_cleanup_task', new=AsyncMock()), \
             patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)), \
             patch.object(p, '_get_onesignal_subscriptions', new=fake_get), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch('functions.firehose.main.asyncio.sleep', new=AsyncMock()):

            await p.initialize()
            mock_metrics.update_subscription_metrics.assert_called_once()

    async def test_periodic_cleanup_handles_exception_and_sleeps(self):
        p = firehose_main.FirehoseProcessor()
        p._shutdown = False

        sleeps = []

        async def fake_sleep(seconds):
            sleeps.append(seconds)
            # stop after the error backoff
            if seconds == 5:
                p._shutdown = True

        async def boom():
            raise RuntimeError('boom')

        with patch.object(p, '_check_memory_usage', new=boom):
            await p._periodic_cleanup(sleep=fake_sleep)

        self.assertIn(60, sleeps)
        self.assertIn(5, sleeps)

    async def test_process_firehose_message_skips_missing_parts(self):
        processor = firehose_main.FirehoseProcessor()

        class DummyCommit:
            def __init__(self):
                self.blocks = 'blocks-as-str'
                self.repo = 'did:plc:repo1'
                self.commit = object()
                self.ops = [
                    type('Op', (), {'action': 'update', 'path': 'app.bsky.feed.post/abc', 'cid': object()})(),
                    type('Op', (), {'action': 'create', 'path': 'app.bsky.feed.post/abc', 'cid': None})(),
                    type('Op', (), {'action': 'create', 'path': 'app.bsky.feed.post/abc', 'cid': object()})(),
                ]

        commit = DummyCommit()

        class FakeCar:
            def __init__(self):
                # missing the record for last op.cid and missing commit block -> should skip
                self.blocks = {}

        with patch('functions.firehose.main.models.ComAtprotoSyncSubscribeRepos.Commit', DummyCommit), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(processor, 'handle_record', new=AsyncMock()) as mock_handle:

            mock_metrics.time_message_processing.return_value.__enter__.return_value = None
            mock_metrics.time_message_processing.return_value.__exit__.return_value = None

            await processor._process_firehose_message(
                object(),
                parse_message=lambda _msg: commit,
                car_from_bytes=lambda _b: FakeCar(),
            )

            mock_metrics.record_message_received.assert_called_once()
            mock_handle.assert_not_awaited()

    async def test_get_onesignal_subscriptions_has_more_true(self):
        p = firehose_main.FirehoseProcessor()
        firehose_main.DRY_RUN = False

        client = AsyncMock()
        client.view_devices.return_value = type(
            'Resp',
            (),
            {'body': {'players': [], 'total_count': 200}},
        )()
        firehose_main.onesignal_client = client

        subs, has_more = await p._get_onesignal_subscriptions(limit=50, offset=0)
        self.assertEqual(subs, [])
        self.assertTrue(has_more)

    async def test_get_author_info_invalid_did_returns_defaults(self):
        p = firehose_main.FirehoseProcessor()
        info = await p._get_author_info(actor_did=None)
        self.assertEqual(info, {'handle': '', 'displayName': '', 'avatar': ''})


class TestPreferenceMutingAndUriBuilders(unittest.TestCase):
    def test_batch_follow_and_mute_and_hours(self):
        p = firehose_main.FirehoseProcessor()
        did = 'did:plc:user'
        p.add_user_subscription(did, 'player-1')

        p.batch_enable_follow_notifications(did, {'did:plc:followed1', 'did:plc:followed2'})
        self.assertIn('did:plc:followed1', p.follow_notifications[did])

        p.batch_disable_follow_notifications(did, {'did:plc:followed2'})
        self.assertNotIn('did:plc:followed2', p.follow_notifications[did])

        p.mute_notifications(did, duration_minutes=10)
        self.assertIn(did, p.muted_notifications)

        p.unmute_notifications(did)
        self.assertNotIn(did, p.muted_notifications)

        p.set_notification_hours(did, start_hour=-5, end_hour=99, timezone='UTC')
        self.assertEqual(p.time_preferences[did]['start_hour'], 0)
        self.assertEqual(p.time_preferences[did]['end_hour'], 24)

    def test_build_uri_from_record_with_subject_dict(self):
        p = firehose_main.FirehoseProcessor()
        commit = type('Commit', (), {'repo': 'did:plc:repo'})()
        op = type('Op', (), {'path': 'app.bsky.feed.post/abc'})()

        uri = p._build_uri_from_record(
            commit,
            op,
            {'$type': 'app.bsky.feed.repost', 'subject': {'uri': 'at://did:plc:x/app.bsky.feed.post/1'}},
        )
        self.assertIsNotNone(uri)


class TestInitializeAndMemoryChecks(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_initialize_fetches_subscriptions_and_updates_metrics(self):
        p = firehose_main.FirehoseProcessor()

        async def fake_get(limit=20, offset=0):
            return ([{'player_id': 'p1', 'external_user_id': 'did:plc:u1', 'timezone': 'UTC'}], False)

        with patch.object(p, '_start_cleanup_task', new=AsyncMock()), \
             patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=10)), \
             patch.object(p, '_get_onesignal_subscriptions', new=fake_get), \
             patch('functions.firehose.main.metrics') as mock_metrics:

            await p.initialize()
            self.assertIn('did:plc:u1', p.subscribed_users)
            mock_metrics.update_subscription_metrics.assert_called_once()

    async def test_check_memory_usage_triggers_cleanup_on_windows(self):
        p = firehose_main.FirehoseProcessor()
        p._is_windows = True
        p.max_memory_mb = 10
        p.cleanup_threshold_mb = 5
        p._gc_threshold = 0.8

        # fake psutil module
        class FakeMem:
            rss = 20 * 1024 * 1024
            peak_wset = 0

        class FakeProc:
            def memory_info(self):
                return FakeMem()

            def memory_maps(self):
                return []

        class FakePsutil:
            class NoSuchProcess(Exception):
                pass

            class AccessDenied(Exception):
                pass

            def Process(self, pid):
                return FakeProc()

        with patch.dict('sys.modules', {'psutil': FakePsutil()}), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(p, '_cleanup_resources', new=AsyncMock()) as mock_cleanup:

            mb = await p._check_memory_usage()
            self.assertGreater(mb, 0)
            mock_metrics.update_memory_metrics.assert_called()
            mock_cleanup.assert_awaited()


class TestFirehoseStartLoop(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_start_reconnects_when_client_start_returns(self):
        p = firehose_main.FirehoseProcessor()
        p.connection_retry_delay = 0

        class FakeClient:
            def __init__(self):
                self.calls = 0

            async def start(self, on_message, on_error):
                self.calls += 1
                # simulate immediate close of connection
                return None

        p.client = FakeClient()

        sleep = AsyncMock()
        await p.start(max_loops=2, sleep=sleep)

        self.assertEqual(p.client.calls, 2)
        # reconnect delay should have been awaited at least once
        sleep.assert_awaited()

    async def test_start_handles_exception_and_retries(self):
        p = firehose_main.FirehoseProcessor()
        p.connection_retry_delay = 0

        class FakeClient:
            def __init__(self):
                self.calls = 0

            async def start(self, on_message, on_error):
                self.calls += 1
                raise RuntimeError('connect-fail')

        p.client = FakeClient()
        sleep = AsyncMock()
        await p.start(max_loops=2, sleep=sleep)
        self.assertEqual(p.client.calls, 2)
        sleep.assert_awaited()


class TestNotificationAndProfileApi(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None
        firehose_main.atproto_client = None

    async def test_send_notification_success_and_error(self):
        p = firehose_main.FirehoseProcessor()
        p._notification_cooldown = 0

        record = {'text': 'hello world', 'cid': 'c', 'uri': 'u'}
        mapping = {'player-1': ['did:plc:target']}

        client = AsyncMock()
        client.send_notification = AsyncMock(return_value=type('Resp', (), {'body': {}})())
        firehose_main.onesignal_client = client
        firehose_main.DRY_RUN = False

        with patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(p, '_get_author_info', new=AsyncMock(return_value={'handle': 'h', 'displayName': 'dn', 'avatar': ''})), \
             patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)):

            mock_metrics.time_notification_preparation.return_value.__enter__.return_value = None
            mock_metrics.time_notification_preparation.return_value.__exit__.return_value = None
            mock_metrics.time_api_request.return_value.__enter__.return_value = None
            mock_metrics.time_api_request.return_value.__exit__.return_value = None

            await p.send_notification(record, mapping, 'app.bsky.feed.post', 'did:plc:actor')
            mock_metrics.record_notification_sent.assert_called()

            # error path
            client.send_notification = AsyncMock(side_effect=RuntimeError('api down'))
            await p.send_notification(record, mapping, 'app.bsky.feed.post', 'did:plc:actor')
            mock_metrics.record_notification_error.assert_called()

    async def test_fetch_profile_from_api_did_and_handle_paths(self):
        p = firehose_main.FirehoseProcessor()

        class Client:
            class app:
                class bsky:
                    class actor:
                        @staticmethod
                        def get_profile(payload):
                            return type('Resp', (), {'__dict__': {'handle': 'h', 'displayName': 'dn', 'avatar': 'a'}})()

            class com:
                class atproto:
                    class identity:
                        @staticmethod
                        def resolve_handle(payload):
                            return type('Resp', (), {'__dict__': {'did': 'did:plc:resolved'}})()

        firehose_main.atproto_client = Client()

        async def run_in_executor(_executor, func):
            return func()

        loop = type('Loop', (), {'run_in_executor': AsyncMock(side_effect=run_in_executor)})()

        with patch('functions.firehose.main.asyncio.get_event_loop', return_value=loop), \
             patch('functions.firehose.main.metrics') as mock_metrics:

            mock_metrics.time_api_request.return_value.__enter__.return_value = None
            mock_metrics.time_api_request.return_value.__exit__.return_value = None

            prof1 = await p._fetch_profile_from_api('did:plc:actor')
            self.assertEqual(prof1['handle'], 'h')

            prof2 = await p._fetch_profile_from_api('handle.example')
            self.assertEqual(prof2['handle'], 'h')


class TestPeriodicCleanupAndMainEntry(unittest.IsolatedAsyncioTestCase):
    async def test_periodic_cleanup_runs_once(self):
        p = firehose_main.FirehoseProcessor()
        p._shutdown = False

        async def fake_sleep(_):
            # first sleep (60s) ends loop next iteration
            p._shutdown = True

        # Exercise the loop once by using the injected sleep hook.
        with patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)):
            await p._periodic_cleanup(sleep=fake_sleep)


class TestConnectionPooling(unittest.IsolatedAsyncioTestCase):
    async def test_get_connection_reuses_active(self):
        p = firehose_main.FirehoseProcessor()

        class Conn:
            def __init__(self, active: bool):
                self.active = active

        existing = Conn(active=True)
        p._connection_pool = [existing]
        conn = await p._get_connection()
        self.assertIs(conn, existing)

    async def test_get_connection_creates_when_pool_not_full(self):
        p = firehose_main.FirehoseProcessor()
        p._connection_pool = []
        p._max_pool_size = 2

        class Conn:
            active = True

        with patch('functions.firehose.main.AsyncFirehoseSubscribeReposClient', return_value=Conn()):
            conn = await p._get_connection()
            self.assertIsNotNone(conn)
            self.assertEqual(len(p._connection_pool), 1)

    async def test_get_connection_waits_until_active(self):
        p = firehose_main.FirehoseProcessor()
        p._max_pool_size = 1

        class Conn:
            def __init__(self):
                self.active = False

        conn_obj = Conn()
        p._connection_pool = [conn_obj]

        async def fake_sleep(_):
            conn_obj.active = True

        with patch('functions.firehose.main.asyncio.sleep', new=fake_sleep):
            got = await p._get_connection()
            self.assertIs(got, conn_obj)


class TestValidateSubscriptionMorePaths(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_validate_subscription_old_last_active_returns_false(self):
        firehose_main.DRY_RUN = False
        client = AsyncMock()
        old_ts = int((datetime.datetime.now() - datetime.timedelta(days=60)).timestamp())
        client.view_device.return_value = type('Resp', (), {'body': {'invalid_identifier': False, 'last_active': old_ts}})()
        firehose_main.onesignal_client = client
        ok = await firehose_main._validate_subscription('p1')
        self.assertFalse(ok)

    async def test_validate_subscription_recent_activity_returns_true(self):
        firehose_main.DRY_RUN = False
        client = AsyncMock()
        recent_ts = int((datetime.datetime.now() - datetime.timedelta(days=1)).timestamp())
        client.view_device.return_value = type('Resp', (), {'body': {'invalid_identifier': False, 'last_active': recent_ts}})()
        firehose_main.onesignal_client = client
        ok = await firehose_main._validate_subscription('p1', external_user_id='did:plc:any')
        self.assertTrue(ok)


class TestOneSignalSubscriptionsErrorPaths(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_get_onesignal_subscriptions_no_client_returns_empty(self):
        p = firehose_main.FirehoseProcessor()
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None
        subs, has_more = await p._get_onesignal_subscriptions()
        self.assertEqual(subs, [])
        self.assertFalse(has_more)

    async def test_get_onesignal_subscriptions_handles_exception(self):
        p = firehose_main.FirehoseProcessor()
        firehose_main.DRY_RUN = False
        client = AsyncMock()
        client.view_devices.side_effect = RuntimeError('boom')
        firehose_main.onesignal_client = client
        subs, has_more = await p._get_onesignal_subscriptions()
        self.assertEqual(subs, [])
        self.assertFalse(has_more)


class TestAuthorInfoAdditionalPaths(unittest.IsolatedAsyncioTestCase):
    async def test_get_author_info_returns_cached_profile(self):
        p = firehose_main.FirehoseProcessor()
        did = 'did:plc:actor'
        p._profile_cache[did] = {'profile': {'handle': 'h', 'displayName': 'dn', 'avatar': ''}, 'timestamp': time.time()}
        info = await p._get_author_info(did)
        self.assertEqual(info['handle'], 'h')

    async def test_get_author_info_handle_path_calls_fetch(self):
        p = firehose_main.FirehoseProcessor()
        with patch.object(p, '_fetch_profile_from_api', new=AsyncMock(return_value={'handle': 'h', 'displayName': 'dn', 'avatar': ''})) as mock_fetch:
            info = await p._get_author_info('handle.example')
            mock_fetch.assert_awaited_once()
            self.assertEqual(info['handle'], 'h')


class TestFetchProfileRetryAndErrors(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.atproto_client = None

    async def test_fetch_profile_from_api_retries_then_succeeds(self):
        p = firehose_main.FirehoseProcessor()

        class Client:
            class app:
                class bsky:
                    class actor:
                        @staticmethod
                        def get_profile(payload):
                            return type('Resp', (), {'__dict__': {'handle': 'h', 'displayName': 'dn', 'avatar': 'a'}})()

        firehose_main.atproto_client = Client()

        calls = {'n': 0}

        async def run_in_executor(_executor, func):
            calls['n'] += 1
            if calls['n'] == 1:
                raise RuntimeError('temporary')
            return func()

        loop = type('Loop', (), {'run_in_executor': AsyncMock(side_effect=run_in_executor)})()

        with patch('functions.firehose.main.asyncio.get_event_loop', return_value=loop), \
             patch('functions.firehose.main.asyncio.sleep', new=AsyncMock()), \
             patch('functions.firehose.main.metrics') as mock_metrics:

            mock_metrics.time_api_request.return_value.__enter__.return_value = None
            mock_metrics.time_api_request.return_value.__exit__.return_value = None

            prof = await p._fetch_profile_from_api('did:plc:actor')
            self.assertEqual(prof['handle'], 'h')
            self.assertGreaterEqual(calls['n'], 2)
            mock_metrics.record_api_error.assert_called()


class TestSendNotificationBatching(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        firehose_main.DRY_RUN = False
        firehose_main.onesignal_client = None

    async def test_send_notification_batches_and_updates_queue(self):
        p = firehose_main.FirehoseProcessor()
        p._notification_cooldown = 0
        p.max_batch_size = 1

        record = {'text': 'hello world', 'cid': 'c', 'uri': 'u'}
        mapping = {'player-1': ['did:plc:target'], 'player-2': ['did:plc:target']}

        client = AsyncMock()
        client.send_notification = AsyncMock(return_value=type('Resp', (), {'body': {}})())
        firehose_main.onesignal_client = client
        firehose_main.DRY_RUN = False

        with patch('functions.firehose.main.metrics') as mock_metrics, \
             patch.object(p, '_get_author_info', new=AsyncMock(return_value={'handle': 'h', 'displayName': 'dn', 'avatar': ''})), \
             patch.object(p, '_check_memory_usage', new=AsyncMock(return_value=0)), \
             patch('functions.firehose.main.asyncio.sleep', new=AsyncMock()):

            mock_metrics.time_notification_preparation.return_value.__enter__.return_value = None
            mock_metrics.time_notification_preparation.return_value.__exit__.return_value = None
            mock_metrics.time_api_request.return_value.__enter__.return_value = None
            mock_metrics.time_api_request.return_value.__exit__.return_value = None

            await p.send_notification(record, mapping, 'app.bsky.feed.post', 'did:plc:actor')
            self.assertEqual(client.send_notification.await_count, 2)
            mock_metrics.update_queue_size.assert_called()




class TestMainEntry(unittest.IsolatedAsyncioTestCase):
    async def test_main_runs_happy_path_and_calls_shutdown(self):
        args = type('Args', (), {'dry_run': True, 'onesignal_app_id': None})()

        class FakeProcessor:
            def __init__(self):
                self.initialize = AsyncMock()
                self.start = AsyncMock()
                self.shutdown = AsyncMock()

        fake = FakeProcessor()

        with patch('functions.firehose.main.parse_arguments', return_value=args), \
             patch('functions.firehose.main.initialize_clients', return_value=(None, None, None)), \
             patch('functions.firehose.main.metrics') as mock_metrics, \
             patch('functions.firehose.main.FirehoseProcessor', return_value=fake):

            await firehose_main.main()
            fake.initialize.assert_awaited_once()
            fake.start.assert_awaited_once()
            fake.shutdown.assert_awaited_once()
            mock_metrics.start_server.assert_called()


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
    suite.addTests(loader.loadTestsFromTestCase(TestFirehoseCoreProcessing))
    suite.addTests(loader.loadTestsFromTestCase(TestFirehoseHelperPredicates))
    suite.addTests(loader.loadTestsFromTestCase(TestFirehosePreferencesAndMuting))
    suite.addTests(loader.loadTestsFromTestCase(TestSubscriptionStateManagement))
    suite.addTests(loader.loadTestsFromTestCase(TestValidateSubscription))
    suite.addTests(loader.loadTestsFromTestCase(TestFirehoseSubscriptionFetch))
    suite.addTests(loader.loadTestsFromTestCase(TestProfileCacheAndFetch))
    suite.addTests(loader.loadTestsFromTestCase(TestSendNotificationErrorAndRateLimit))
    suite.addTests(loader.loadTestsFromTestCase(TestSyncOnce))
    suite.addTests(loader.loadTestsFromTestCase(TestResourceCleanup))
    suite.addTests(loader.loadTestsFromTestCase(TestHandleRecordAndRouting))
    suite.addTests(loader.loadTestsFromTestCase(TestFindRelevantUsersBranches))
    suite.addTests(loader.loadTestsFromTestCase(TestBuildUriFromRecord))
    suite.addTests(loader.loadTestsFromTestCase(TestFetchAllSubscriptions))
    suite.addTests(loader.loadTestsFromTestCase(TestMetricsApiLabelCounters))
    suite.addTests(loader.loadTestsFromTestCase(TestPeriodicSyncAndSyncOnce))
    suite.addTests(loader.loadTestsFromTestCase(TestInitializeAndMemoryChecks))
    suite.addTests(loader.loadTestsFromTestCase(TestNotificationAndProfileApi))
    suite.addTests(loader.loadTestsFromTestCase(TestPeriodicCleanupAndMainEntry))
    suite.addTests(loader.loadTestsFromTestCase(TestConnectionPooling))
    suite.addTests(loader.loadTestsFromTestCase(TestValidateSubscriptionMorePaths))
    suite.addTests(loader.loadTestsFromTestCase(TestOneSignalSubscriptionsErrorPaths))
    suite.addTests(loader.loadTestsFromTestCase(TestAuthorInfoAdditionalPaths))
    suite.addTests(loader.loadTestsFromTestCase(TestFetchProfileRetryAndErrors))
    suite.addTests(loader.loadTestsFromTestCase(TestSendNotificationBatching))
    suite.addTests(loader.loadTestsFromTestCase(TestMainEntry))

    # Include direct metrics tests (keeps coverage hermetic and ensures metrics.py is counted)
    try:
        from functions.firehose.test_metrics import TestFirehoseMetrics
        suite.addTests(loader.loadTestsFromTestCase(TestFirehoseMetrics))
    except ImportError:
        # If metrics test module isn't available for some reason, don't fail the suite
        pass
    
    # Run tests with verbose output
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result


if __name__ == '__main__':
    result = run_tests()
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)
