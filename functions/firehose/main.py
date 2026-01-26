import argparse
import asyncio
import datetime
import os
import sys
import time
from typing import Dict, List, Tuple, Optional, Any, Callable

import pytz
import websockets
from atproto import (
    CAR,
    AsyncFirehoseSubscribeReposClient,
    AtUri,
    models,
    parse_subscribe_repos_message
)
from dotenv import load_dotenv
import platform
from functions.firehose.metrics import metrics  

# Global clients - initialized conditionally based on runtime mode
onesignal_client = None
atproto_client = None

# Keep these constructors as module-level symbols so tests can patch them
# reliably via unittest.mock.patch.
try:
    from onesignal_sdk.client import AsyncClient as OneSignalClient
except Exception:  # pragma: no cover
    OneSignalClient = None

try:
    from atproto import Client as AtprotoClient
except Exception:  # pragma: no cover
    AtprotoClient = None

# Global runtime configuration
DRY_RUN = False
ONESIGNAL_APP_ID = None

# Load environment variables from .env file
load_dotenv()


def _is_users_content(user_did, subject):
    """Check if the subject refers to the user's content."""
    if not subject:
        return False
    try:
        # Handle subject being a string (URI directly) or a dictionary with a URI field
        if isinstance(subject, str):
            content_uri = subject
        else:
            content_uri = subject.get('uri', '')
            
        # Skip processing if no URI
        if not content_uri:
            return False
            
        content_did = content_uri.split('/')[2]
        return content_did == user_did
    except Exception as e:
        print(f"Error in _is_users_content: {e}")
        return False


def _is_in_thread_rules(user_did, post_data):
    """Check if a user is mentioned in thread rules."""
    rules = post_data.get('allow', [])
    for rule in rules:
        if rule.get('$type') == 'app.bsky.feed.threadgate#mentionRule':
            if user_did in rule.get('mentions', []):
                return True
    return False


def _is_quote_of(user_did, post_data):
    """Check if a post quotes a user's post."""
    if not post_data or not isinstance(post_data, dict):
        return False
        
    try:
        if 'embed' in post_data:
            embed = post_data.get('embed', {})
            if embed.get('$type') == 'app.bsky.embed.record':
                record = embed.get('record', {})
                author = record.get('author')
                
                # Handle different author data formats
                if isinstance(author, dict):
                    return author.get('did') == user_did
                elif isinstance(author, str):
                    return author == user_did
        return False
    except Exception as e:
        print(f"Error in _is_quote_of: {e}")
        return False


def _is_reply_to(user_did, post_data):
    """Check if a post is a reply to a user's post."""
    if not post_data or not isinstance(post_data, dict):
        return False
        
    try:
        if 'reply' in post_data:
            reply_parent = post_data.get('reply', {}).get('parent', {})
            if reply_parent:
                author = reply_parent.get('author')
                # Handle different author data formats
                if isinstance(author, dict):
                    return author.get('did') == user_did
                elif isinstance(author, str):
                    return author == user_did
        return False
    except Exception as e:
        print(f"Error in _is_reply_to: {e}")
        return False


def _is_mentioned(user_did, post_data):
    """Check if a user is mentioned in a post."""
    if not post_data or not isinstance(post_data, dict):
        return False
        
    try:
        # Check facets for mentions
        if 'facets' in post_data:
            for facet in post_data.get('facets', []):
                for feature in facet.get('features', []):
                    if (feature.get('$type') == 'app.bsky.richtext.facet#mention'):
                        # Handle different did formats
                        mention_did = feature.get('did')
                        if mention_did == user_did:
                            return True
        return False
    except Exception as e:
        print(f"Error in _is_mentioned: {e}")
        return False


async def _validate_subscription(player_id: str, external_user_id: Optional[str] = None) -> bool:
    """
    Validate that a subscription is still active and valid.
    In dry-run mode, always returns False (no subscriptions to validate).

    Args:
        player_id (str): OneSignal player ID
        external_user_id (str, optional): User's DID. If provided, checks association with this specific DID.

    Returns:
        bool: True if subscription is valid
    """
    global onesignal_client, DRY_RUN
    
    # In dry-run mode, skip validation
    if DRY_RUN:
        return False
    
    if onesignal_client is None:
        return False
        
    try:
        # Check device/subscription status in OneSignal
        response = await onesignal_client.view_device(player_id)

        # Parse response
        data = response.body  # Response is already parsed as JSON by the SDK

        # Check if device is invalid or unsubscribed
        if data.get('invalid_identifier', False):
            return False

        # If external_user_id is provided, verify it's associated with the device
        # We don't strictly require an exact match since multiple DIDs can share a device
        if external_user_id:
            # Check if the DID is in the device's tags
            did_tag = data.get('tags', {}).get('did')
            
            # Either this device is explicitly tagged with this DID,
            # or the device doesn't have any DID tag yet (new installation)
            if did_tag and did_tag != external_user_id:
                # Device has a different DID tag, but we allow multiple DIDs per device
                pass  # We'll still consider this valid
        
        # Check if device has been active recently (within 30 days)
        last_active = data.get('last_active')
        if last_active:
            try:
                last_active_date = datetime.datetime.fromtimestamp(last_active)
                thirty_days_ago = datetime.datetime.now() - datetime.timedelta(days=30)
                if last_active_date < thirty_days_ago:
                    return False
            except:
                pass

        return True

    except Exception as e:
        print(f"Error validating subscription {player_id}: {e}")
        return False


class FirehoseProcessor:
    def __init__(self, service_url="wss://relay1.us-east.bsky.network/xrpc"):
        """Initialize the FirehoseProcessor with configurable endpoint."""
        self.service_url = service_url # Store the service URL (for logging)
        # Constructor expects Params object or dict, not URL string. Defaults likely correct.
        self.client = AsyncFirehoseSubscribeReposClient(
            base_uri=service_url,
            recv_timeout=30.0,
        )
        # Modified: Dictionary to store user subscriptions: {did: set(onesignal_player_ids)}
        # This allows multiple devices to receive notifications for the same DID
        self.subscribed_users = {}
        # Dictionary to track multiple DIDs per device: {player_id: set(dids)}
        self.device_users = {}
        # Dictionary to store follow notification preferences: {user_did: set(followed_dids)}
        self.follow_notifications = {}
        # Dictionary to store temporary mutes: {user_did: {'until': datetime, 'muted_dids': set()}}
        self.muted_notifications = {}
        # Dictionary to store notification time preferences: {user_did: {'start_hour': int, 'end_hour': int, 'timezone': str}}
        self.time_preferences = {}
        
        # Subscription sync state
        self.last_sync_time = None
        self.sync_interval = 300  # 5 minutes (adjusted in main for Windows)
        self.subscription_cache = {}  # Cache OneSignal responses
        
        # Resource management (adjusted in main for Windows)
        self.max_memory_mb = 512  # Maximum memory usage in MB
        self.cleanup_threshold_mb = 384  # Memory threshold for cleanup
        self.max_batch_size = 50  # Maximum number of notifications to process in batch
        self.connection_retry_delay = 5  # Seconds to wait between connection retries
        self.max_retries = 3  # Maximum number of connection retry attempts
        
        # Connection pooling (adjusted in main for Windows)
        self._connection_pool = []
        self._max_pool_size = 2
        self._current_connection = None
        
        # Rate limiting
        self._last_notification_time = {}  # Track last notification time per user
        self._notification_cooldown = 1  # Minimum seconds between notifications
        
        # Platform-specific settings
        self._is_windows = platform.system() == "Windows"
        if self._is_windows:
            # Windows-specific adjustments
            self._memory_check_interval = 120  # Check memory every 2 minutes on Windows
            self._gc_threshold = 0.8  # Trigger GC at 80% of max memory
        else:
            self._memory_check_interval = 60  # Check every minute on Unix
            self._gc_threshold = 0.9  # Trigger GC at 90% of max memory
        
        # Sync task
        self._sync_task = None
        self._cleanup_task = None
        self._shutdown = False
        
        # Define interaction types we want to monitor
        self.interaction_types = {
            'app.bsky.feed.like': 'liked your post',
            'app.bsky.feed.repost': 'reposted your post',
            'app.bsky.feed.post': 'mentioned you in a post',
            'app.bsky.graph.follow': 'followed you',
            'app.bsky.feed.threadgate': 'added you to their thread rules',
            'app.bsky.graph.block': 'blocked you',  # Users might want to know this
            'app.bsky.feed.vote': 'voted on your post',
            'app.bsky.graph.list': 'added you to a list',
            'app.bsky.feed.generator': 'included your post in their feed',
        }
        
        # Profile cache
        self._profile_cache = {}  # {did: {'profile': {...}, 'timestamp': unix_time}}
        self._profile_cache_ttl = 3600  # Cache profiles for 1 hour
        self._profile_fetch_lock = asyncio.Lock()  # Lock for concurrent profile fetches

        self._has_received_firehose_message = False
        self._profile_fetch_semaphore = asyncio.Semaphore(5)  # Limit concurrent API calls

    async def _check_memory_usage(self):
        """Check current memory usage and trigger cleanup if needed."""
        import psutil
        import os
        import gc
        
        process = psutil.Process(os.getpid())
        memory_mb = process.memory_info().rss / 1024 / 1024
        
        # Update memory metrics
        metrics.update_memory_metrics(memory_mb, self.max_memory_mb)
        
        # On Windows, we need to be more aggressive with memory management
        if self._is_windows:
            # Force garbage collection if memory usage is high
            if memory_mb > (self.max_memory_mb * self._gc_threshold):
                gc.collect()
            
            # Use Windows-specific memory optimizations
            if hasattr(process, 'memory_info'):
                try:
                    process.memory_info().peak_wset  # Get peak working set size
                    if memory_mb > self.cleanup_threshold_mb:
                        # On Windows, also clear the file system cache
                        process.memory_maps()  # Force cache flush
                        await self._cleanup_resources()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        else:
            if memory_mb > self.cleanup_threshold_mb:
                await self._cleanup_resources()
            
        return memory_mb

    async def _cleanup_resources(self):
        """Clean up resources to reduce memory usage."""
        # Clear subscription cache
        self.subscription_cache.clear()
        
        # Remove expired mutes
        now = datetime.datetime.now(datetime.timezone.utc)
        expired_mutes = [
            did for did, mute_info in self.muted_notifications.items()
            if mute_info['until'] <= now
        ]
        for did in expired_mutes:
            del self.muted_notifications[did]
            
        # Clear old notification timestamps
        old_threshold = now - datetime.timedelta(hours=1)
        self._last_notification_time = {
            did: timestamp 
            for did, timestamp in self._last_notification_time.items()
            if timestamp > old_threshold
        }
        
        # Clean up profile cache - remove expired entries
        async with self._profile_fetch_lock:
            current_time = time.time()
            expired_profiles = [
                did for did, cache_entry in self._profile_cache.items()
                if current_time - cache_entry['timestamp'] > self._profile_cache_ttl
            ]
            for did in expired_profiles:
                del self._profile_cache[did]
            
            # If cache is still large, remove oldest entries
            if len(self._profile_cache) > 1000:  # Arbitrary limit
                # Sort by timestamp and keep only the 500 most recent
                sorted_entries = sorted(
                    self._profile_cache.items(),
                    key=lambda x: x[1]['timestamp'],
                    reverse=True
                )
                self._profile_cache = dict(sorted_entries[:500])
        
        # Close idle connections in pool
        for conn in self._connection_pool[:]:
            if not conn.active:
                await conn.close()
                self._connection_pool.remove(conn)
        
        # Windows-specific cleanup
        if self._is_windows:
            import gc
            # Force garbage collection
            gc.collect()
            # Clear Python's internal buffer cache
            import sys
            
            # Force garbage collection
            gc.collect()
            
            # Clear any caches we can
            if hasattr(sys, 'clear_type_cache'):  # Only available in some Python versions
                getattr(sys, 'clear_type_cache')()
            
            # Try to clear other known caches
            if hasattr(sys, 'getsizeof'):
                if hasattr(sys, '_clear_type_cache'):  # Alternative name in some versions
                    getattr(sys, '_clear_type_cache')()
            
            # Reset small object allocator if we have access
            gc.collect(0)  # Generation 0
            gc.collect(1)  # Generation 1
            gc.collect(2)  # Generation 2

    async def _get_connection(self):
        """Get a connection from the pool or create a new one."""
        # Try to get an existing connection
        for conn in self._connection_pool:
            if conn.active:
                return conn
                
        # Create new connection if pool not full
        if len(self._connection_pool) < self._max_pool_size:
            conn = AsyncFirehoseSubscribeReposClient(
                base_uri=self.service_url,
                recv_timeout=30.0,
            )
            self._connection_pool.append(conn)
            return conn
            
        # Wait for a connection to become available
        while True:
            await asyncio.sleep(0.1)
            for conn in self._connection_pool:
                if conn.active:
                    return conn

    async def _start_cleanup_task(self):
        """Start the periodic cleanup task."""
        if self._cleanup_task is not None:
            self._cleanup_task.cancel()
            
        self._cleanup_task = asyncio.create_task(self._periodic_cleanup())
        
    async def _periodic_cleanup(
        self,
        *,
        sleep: Callable[[float], Any] = asyncio.sleep,
    ):
        """Periodically clean up resources.

        `sleep` is injectable to keep unit tests fast and hermetic.
        """
        while not self._shutdown:
            try:
                await sleep(60)  # Check every minute
                await self._check_memory_usage()
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error in cleanup task: {e}")
                await sleep(5)

    async def initialize(self):
        """Initialize the processor with optimized resource management."""
        try:
            print("\n=== Initializing FirehoseProcessor ===")
            print("Desktop Mode - Optimizing for background operation")
            
            # Start cleanup task
            await self._start_cleanup_task()
            
            # Initialize with minimal resource usage
            initial_memory = await self._check_memory_usage()
            print(f"\nInitial memory usage: {initial_memory:.1f}MB")
            
            # Fetch subscriptions in batches
            subscriptions = []
            batch_size = 20
            offset = 0
            valid_count = 0
            
            while True:
                batch, has_more = await self._get_onesignal_subscriptions(limit=batch_size, offset=offset)
                
                if not batch:
                    if not has_more:
                        break
                    else:
                        print("Warning: Empty batch but has_more is true. Breaking loop.")
                        break
                        
                for sub in batch:
                    player_id = sub.get('player_id')
                    did = sub.get('external_user_id')
                    timezone = sub.get('timezone', 'UTC') # Assume UTC if missing
                    
                    if did and player_id:
                        self.add_user_subscription(did, player_id, timezone)
                        valid_count += 1
                    else:
                        pass # Silently skip invalid data now


                if not has_more:
                    break
                    
                offset += batch_size
                await asyncio.sleep(1) # Add a small delay between batches

            print(f"\nFinished fetching subscriptions. Total valid: {valid_count}")
            
            # Update subscription metrics
            multi_device_users = sum(1 for devices in self.subscribed_users.values() if len(devices) > 1)
            multi_user_devices = sum(1 for dids in self.device_users.values() if len(dids) > 1)
            metrics.update_subscription_metrics(
                total=len(self.subscribed_users),
                active=valid_count, 
                multi_device_users=multi_device_users,
                multi_user_devices=multi_user_devices
            )
            print("=== FirehoseProcessor Initialization Complete ===")
            
        except Exception as e:
            print(f"Error during initialization: {str(e)}")
            raise

    async def shutdown(self):
        """Gracefully shutdown the processor with resource cleanup."""
        print("Shutting down FirehoseProcessor...")
        self._shutdown = True
        
        # Cancel background tasks
        if self._sync_task is not None:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass
            self._sync_task = None
            
        if self._cleanup_task is not None:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None
        
        # Close all connections
        for conn in self._connection_pool:
            try:
                await conn.close()
            except:
                pass
        self._connection_pool.clear()
        
        # Clear all state
        self.subscribed_users.clear()
        self.device_users.clear()  # Clear the device_users mapping
        self.follow_notifications.clear()
        self.muted_notifications.clear()
        self.time_preferences.clear()
        self.subscription_cache.clear()
        self._last_notification_time.clear()
        
        # Force garbage collection
        import gc
        gc.collect()
        
        print("Shutdown complete")

    def add_user_subscription(self, user_did, player_id, timezone="UTC"):
        """Add a user subscription when they enable push notifications."""
        # Map DID to player ID(s)
        if user_did not in self.subscribed_users:
            self.subscribed_users[user_did] = set()
        self.subscribed_users[user_did].add(player_id)
        
        # Map player ID to DID(s)
        if player_id not in self.device_users:
            self.device_users[player_id] = set()
        self.device_users[player_id].add(user_did)
        
        # Initialize empty follow notifications preferences if not exists
        if user_did not in self.follow_notifications:
            self.follow_notifications[user_did] = set()
        # Initialize default time preferences (24/7)
        if user_did not in self.time_preferences:
            self.time_preferences[user_did] = {
                'start_hour': 0,
                'end_hour': 24,
                'timezone': timezone
            }
        print(f"Added subscription for user {user_did} on device {player_id}")

    def remove_user_subscription(self, user_did):
        """Remove a user's subscription when they disable push notifications."""
        if user_did in self.subscribed_users:
            player_ids = self.subscribed_users[user_did].copy()  # Make a copy to avoid modifying during iteration
            
            # Remove DID from all player ID mappings
            for player_id in player_ids:
                if player_id in self.device_users:
                    self.device_users[player_id].discard(user_did)
                    # If no more DIDs on this device, clean up
                    if not self.device_users[player_id]:
                        del self.device_users[player_id]
            
            # Remove from main subscriptions dict
            del self.subscribed_users[user_did]
            
            # Clean up all user preferences
            self.follow_notifications.pop(user_did, None)
            self.muted_notifications.pop(user_did, None)
            self.time_preferences.pop(user_did, None)
            print(f"Removed subscription for user {user_did} from {len(player_ids)} device(s)")

    def remove_device_subscription(self, player_id):
        """Remove a device subscription and update all associated DIDs."""
        if player_id in self.device_users:
            dids = self.device_users[player_id].copy()  # Make a copy to avoid modifying during iteration
            
            # Remove this player_id from all DIDs' subscriptions
            for did in dids:
                if did in self.subscribed_users:
                    self.subscribed_users[did].discard(player_id)
                    # If this DID has no more devices, clean up its subscription
                    if not self.subscribed_users[did]:
                        del self.subscribed_users[did]
                        # Also clean up preferences
                        self.follow_notifications.pop(did, None)
                        self.muted_notifications.pop(did, None)
                        self.time_preferences.pop(did, None)
            
            # Remove the device from our mapping
            del self.device_users[player_id]
            print(f"Removed device {player_id} with {len(dids)} associated profile(s)")

    def switch_active_profile(self, player_id, new_active_did):
        """
        Switch the active profile on a device. This maintains all subscriptions
        but updates the current active DID displayed in OneSignal.
        
        Args:
            player_id (str): OneSignal player ID
            new_active_did (str): The DID of the profile being switched to
        """
        if player_id not in self.device_users:
            # This device doesn't have any registered DIDs yet
            self.device_users[player_id] = {new_active_did}
            if new_active_did not in self.subscribed_users:
                self.subscribed_users[new_active_did] = set()
            self.subscribed_users[new_active_did].add(player_id)
            
            # Initialize preferences for the new DID
            if new_active_did not in self.follow_notifications:
                self.follow_notifications[new_active_did] = set()
            if new_active_did not in self.time_preferences:
                self.time_preferences[new_active_did] = {
                    'start_hour': 0,
                    'end_hour': 24,
                    'timezone': 'UTC'
                }
        else:
            # Add this DID to the device's set if not already there
            self.device_users[player_id].add(new_active_did)
            if new_active_did not in self.subscribed_users:
                self.subscribed_users[new_active_did] = set()
            self.subscribed_users[new_active_did].add(player_id)
            
            # Initialize preferences for the new DID if needed
            if new_active_did not in self.follow_notifications:
                self.follow_notifications[new_active_did] = set()
            if new_active_did not in self.time_preferences:
                self.time_preferences[new_active_did] = {
                    'start_hour': 0,
                    'end_hour': 24,
                    'timezone': 'UTC'
                }
                
        # We could update OneSignal here to indicate the active profile
        # This would be an async call, but for simplicity we're just updating our local state
        print(f"Switched active profile on device {player_id} to {new_active_did}")
        
        # Return the full set of DIDs on this device
        return self.device_users[player_id]

    def batch_enable_follow_notifications(self, user_did, followed_dids):
        """Enable notifications for multiple followed accounts at once."""
        if user_did in self.subscribed_users:
            if user_did not in self.follow_notifications:
                self.follow_notifications[user_did] = set()
            self.follow_notifications[user_did].update(followed_dids)
            print(f"Enabled follow notifications for {user_did} -> {len(followed_dids)} accounts")

    def batch_disable_follow_notifications(self, user_did, followed_dids):
        """Disable notifications for multiple followed accounts at once."""
        if user_did in self.follow_notifications:
            self.follow_notifications[user_did].difference_update(followed_dids)
            print(f"Disabled follow notifications for {user_did} -> {len(followed_dids)} accounts")

    def mute_notifications(self, user_did, duration_minutes, muted_dids=None):
        """Temporarily mute notifications."""
        if user_did in self.subscribed_users:
            mute_until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=duration_minutes)
            self.muted_notifications[user_did] = {
                'until': mute_until,
                'muted_dids': set(muted_dids) if muted_dids else None  # None means mute all
            }
            print(f"Muted notifications for {user_did} until {mute_until}")

    def unmute_notifications(self, user_did, unmute_dids=None):
        """Remove notification muting."""
        if user_did in self.muted_notifications:
            if unmute_dids is None or self.muted_notifications[user_did]['muted_dids'] is None:
                # Unmute everything
                del self.muted_notifications[user_did]
            else:
                # Unmute specific DIDs
                self.muted_notifications[user_did]['muted_dids'].difference_update(unmute_dids)
            print(f"Unmuted notifications for {user_did}")

    def set_notification_hours(self, user_did, start_hour, end_hour, timezone="UTC"):
        """Set the hours during which a user wants to receive notifications."""
        if user_did in self.subscribed_users:
            self.time_preferences[user_did] = {
                'start_hour': max(0, min(23, start_hour)),
                'end_hour': max(1, min(24, end_hour)),
                'timezone': timezone
            }
            print(f"Set notification hours for {user_did}: {start_hour}:00-{end_hour}:00 {timezone}")

    def _is_notification_time(self, user_did):
        """Check if it's within the user's preferred notification hours."""
        if user_did not in self.time_preferences:
            return True  # Default to always allow if no preferences set
            
        prefs = self.time_preferences[user_did]
        user_tz = pytz.timezone(prefs['timezone'])
        current_time = datetime.datetime.now(datetime.timezone.utc).astimezone(user_tz)
        current_hour = current_time.hour
        
        start_hour = prefs['start_hour']
        end_hour = prefs['end_hour']
        
        # Handle cases where notification window crosses midnight
        if end_hour <= start_hour:
            return current_hour >= start_hour or current_hour < end_hour
        return start_hour <= current_hour < end_hour

    def _is_muted(self, user_did, author_did):
        """Check if notifications are muted for this user/author combination."""
        if user_did not in self.muted_notifications:
            return False
            
        mute_info = self.muted_notifications[user_did]
        # Check if mute duration has expired
        if mute_info['until'] <= datetime.datetime.now(datetime.timezone.utc):
            del self.muted_notifications[user_did]
            return False
            
        # Check if all notifications are muted or just specific authors
        return (mute_info['muted_dids'] is None or 
                author_did in mute_info['muted_dids'])

    def _build_uri_from_record(self, commit, op, record) -> Optional[AtUri]:
        """Build an AtUri for a record based on record type and commit/op context."""
        try:
            record_type = record.get('$type') if isinstance(record, dict) else None
            if record_type == 'app.bsky.feed.post':
                return AtUri.from_str(f'at://{commit.repo}/{op.path}')

            if record_type == 'app.bsky.graph.follow' and isinstance(record, dict):
                subject_data = record.get('subject')
                if isinstance(subject_data, str):
                    # For follow records, subject is a DID string (e.g., "did:plc:...")
                    # We need to construct a valid AT-URI
                    if subject_data.startswith('did:'):
                        return AtUri.from_str(f'at://{subject_data}')
                    else:
                        return AtUri.from_str(subject_data)
                if isinstance(subject_data, dict) and 'uri' in subject_data:
                    return AtUri.from_str(subject_data['uri'])

            if record_type in ('app.bsky.feed.like', 'app.bsky.feed.repost') and isinstance(record, dict):
                subject_data = record.get('subject')
                if isinstance(subject_data, str):
                    return AtUri.from_str(subject_data)
                if isinstance(subject_data, dict) and 'uri' in subject_data:
                    return AtUri.from_str(subject_data['uri'])

            return None
        except Exception as e:
            print(f"Error building URI: {e}")
            return None

    async def _process_firehose_message(
        self,
        message: Any,
        *,
        parse_message: Callable[[Any], Any] = parse_subscribe_repos_message,
        car_from_bytes: Callable[[bytes], Any] = CAR.from_bytes,
    ) -> None:
        """Parse a raw firehose message, iterate commit operations, and dispatch records."""
        commit = parse_message(message)

        if not isinstance(commit, models.ComAtprotoSyncSubscribeRepos.Commit):
            return

        metrics.record_message_received()

        try:
            blocks_data = commit.blocks
            if isinstance(blocks_data, str):
                blocks_data = blocks_data.encode()

            car = car_from_bytes(blocks_data)

            for op_index, op in enumerate(commit.ops):
                try:
                    if op.action != 'create':
                        continue

                    if op.cid is None:
                        continue

                    record = car.blocks.get(op.cid)
                    if record is None:
                        continue

                    uri = self._build_uri_from_record(commit, op, record)
                    if not uri:
                        continue

                    commit_block = car.blocks.get(commit.commit)
                    if commit_block is None:
                        print(f"Warning: Could not find commit block for {commit.commit}")
                        continue

                    actor_did = commit_block.get('did') if isinstance(commit_block, dict) else None
                    if not actor_did:
                        print("Warning: No DID found in commit block")
                        continue

                    with metrics.time_message_processing():
                        await self.handle_record(uri, record, actor_did)
                        metrics.record_message_processed()

                except Exception as e:
                    print(f"Error processing operation {op_index + 1} ({getattr(op, 'action', 'unknown')}): {e}")
                    metrics.record_processing_error()
                    continue

        except Exception as e:
            print(f"Error processing commit: {e}")
            metrics.record_processing_error()

    async def start(
        self,
        *,
        max_loops: Optional[int] = None,
        sleep: Callable[[float], Any] = asyncio.sleep,
    ):
        """Start processing the firehose.

        Args:
            max_loops: Optional maximum number of (re)connection loops. Intended for tests.
            sleep: Sleep function injection (defaults to asyncio.sleep). Intended for tests.
        """

        async def on_message_callback(message):
            if not self._has_received_firehose_message:
                self._has_received_firehose_message = True
                print("✅ Firehose connected (first message received)")
            await self._process_firehose_message(message)

        async def on_error_callback(error):
            print(f"Error in firehose subscription: {error}")
            await sleep(1)

        loops = 0
        while not self._shutdown and (max_loops is None or loops < max_loops):
            try:
                full_uri = f"{self.service_url}/com.atproto.sync.subscribeRepos"
                print(f"Attempting to connect to firehose: {self.service_url} (Timeout: 30s)")
                print(f"Firehose websocket URI: {full_uri}")
                try:
                    async with websockets.connect(
                        full_uri,
                        open_timeout=10,
                        close_timeout=0.1,
                        max_size=1024 * 1024,
                    ):
                        pass
                    print("✅ Firehose websocket handshake succeeded")
                except Exception as e:
                    print(f"❌ Firehose websocket handshake failed: {e}")
                    loops += 1
                    if not self._shutdown and (max_loops is None or loops < max_loops):
                        await sleep(self.connection_retry_delay)
                    continue

                await self.client.start(on_message_callback, on_error_callback)
                print("Firehose connection closed, attempting to reconnect...")
                loops += 1
                if not self._shutdown and (max_loops is None or loops < max_loops):
                    await sleep(self.connection_retry_delay)
            except Exception as e:
                print(f"Connection error: {e}")
                loops += 1
                if not self._shutdown and (max_loops is None or loops < max_loops):
                    await sleep(self.connection_retry_delay)

    async def handle_record(self, uri: AtUri, record: dict, actor_did: str):
        """Handle a record from the firehose with optimized processing."""
        try:
            # Extract the record type and data
            record_type = record.get('$type')
            if not record_type:
                return
                
            # Skip processing if memory usage is too high
            if await self._check_memory_usage() > self.max_memory_mb:
                print("Skipping record processing due to high memory usage")
                return
                
            # Verify actor_did is valid
            if not actor_did or not isinstance(actor_did, str):
                print(f"Warning: Invalid actor_did format - {actor_did}")
                return
                
            # Validate DID format - accept all valid DID formats, not just did:plc:
            if not actor_did.startswith('did:'):
                print(f"Warning: Not a valid DID format - {actor_did}")
                return
                
            author_did = uri.hostname
            if not author_did:
                return

            # Find users who should be notified about this interaction
            try:
                # This now returns a dict mapping player_ids to DIDs
                relevant_user_mapping = await self.find_relevant_users(record_type, record, author_did, actor_did)
                if relevant_user_mapping:
                    await self.send_notification(record, relevant_user_mapping, record_type, actor_did)
            except Exception as e:
                import traceback
                error_info = traceback.format_exc()
                print(f"Error finding relevant users for {record_type}: {e}")
                print(f"Error traceback: {error_info}")

        except Exception as e:
            print(f"Error handling record: {e}")

    async def find_relevant_users(self, record_type, post_data, author_did, actor_did):
        """Find users who should be notified about this interaction with optimized filtering."""
        # Change from array to dict mapping player_ids to DIDs that should be notified
        relevant_users = {}
        
        # Skip if no subscribed users
        if not self.subscribed_users:
            return relevant_users
            
        # Get current time once for all checks
        now = datetime.datetime.now(datetime.timezone.utc)
        
        # Pre-filter muted notifications
        active_mutes = {
            did: info for did, info in self.muted_notifications.items()
            if info['until'] > now
        }
        
        for user_did, player_ids in self.subscribed_users.items():
            try:
                # Skip if the interaction is from the user themselves
                if user_did == actor_did:
                    continue
                    
                # Skip if notifications are muted
                if user_did in active_mutes:
                    mute_info = active_mutes[user_did]
                    if (mute_info['muted_dids'] is None or 
                        author_did in mute_info['muted_dids']):
                        continue
                
                # Skip if outside notification hours
                if not self._is_notification_time(user_did):
                    continue

                # Efficient interaction type checking
                should_notify = False
                
                if record_type == 'app.bsky.feed.post':
                    should_notify = (
                        _is_mentioned(user_did, post_data) or
                        _is_reply_to(user_did, post_data) or
                        _is_quote_of(user_did, post_data)
                    )
                elif record_type in ('app.bsky.feed.like', 'app.bsky.feed.repost'):
                    should_notify = _is_users_content(user_did, post_data.get('subject'))
                elif record_type in ('app.bsky.graph.follow', 'app.bsky.graph.block'):
                    should_notify = post_data.get('subject') == user_did
                elif record_type == 'app.bsky.feed.threadgate':
                    should_notify = _is_in_thread_rules(user_did, post_data)
                
                # Check for opted-in follow notifications last
                if not should_notify:
                    follow_set = self.follow_notifications.get(user_did, set())
                    should_notify = author_did in follow_set
                
                if should_notify:
                    # Add to the mapping of player_ids to DIDs that should be notified
                    for player_id in player_ids:
                        if player_id not in relevant_users:
                            relevant_users[player_id] = []
                        relevant_users[player_id].append(user_did)
                    
            except Exception as e:
                # Provide more context about which part of the code is failing
                import traceback
                error_location = traceback.format_exc().split('\n')[-4:-1]
                print(f"Error checking user {user_did} (type: {record_type}): {e}")
                print(f"Error context: {error_location}")
                continue
                
        return relevant_users

    async def _get_author_info(self, actor_did, record=None):
        """
        Extract author information from record or fetch it using actor_did.
        Uses caching to avoid repeated API calls for the same author.
        
        Args:
            actor_did (str): The DID of the author
            record (dict, optional): The record containing potential author info
            
        Returns:
            dict: Author information with handle, displayName, and avatar
        """
        try:
            # Validate DID format
            if not actor_did or not isinstance(actor_did, str):
                print(f"Warning: Invalid actor_did in _get_author_info: {actor_did}")
                return {'handle': '', 'displayName': '', 'avatar': ''}
                
            # Try to extract from record first if available
            if record and isinstance(record, dict):
                # Check if author info is directly in the record
                if 'author' in record and isinstance(record['author'], dict):
                    author_info = {
                        'handle': record['author'].get('handle', ''),
                        'displayName': record['author'].get('displayName', ''),
                        'avatar': record['author'].get('avatar', '')
                    }
                    # If we got complete info, update cache and return
                    if author_info['handle']:
                        await self._update_profile_cache(actor_did, author_info)
                        return author_info
                
                # Check if it's in record.author format
                author = record.get('author', {})
                if isinstance(author, dict):
                    author_info = {
                        'handle': author.get('handle', ''),
                        'displayName': author.get('displayName', ''),
                        'avatar': author.get('avatar', '')
                    }
                    # If we got complete info, update cache and return
                    if author_info['handle']:
                        await self._update_profile_cache(actor_did, author_info)
                        return author_info
            
            # Check cache before making API call
            cached_info = await self._get_cached_profile(actor_did)
            if cached_info:
                return cached_info
            
            # If we couldn't extract from record or cache, fetch from API
            # Make sure we're using a DID format that can be resolved
            if actor_did.startswith('did:'):
                profile_info = await self._fetch_profile_from_api(actor_did)
                if profile_info and profile_info.get('handle'):
                    return profile_info
                else:
                    print(f"Could not resolve profile for DID: {actor_did}")
                    return {'handle': '', 'displayName': f"User {actor_did[:15]}...", 'avatar': ''}
            else:
                # Not a DID, try as a handle
                return await self._fetch_profile_from_api(actor_did)
            
        except Exception as e:
            print(f"Error extracting author info: {e}")
            # Return default values on error
            return {
                'handle': '',
                'displayName': f"Unknown User ({actor_did[:10]}...)" if actor_did else "Unknown User",
                'avatar': ''
            }
    
    async def _update_profile_cache(self, did: str, profile_info: dict) -> None:
        """
        Update the profile cache with new information.
        
        Args:
            did (str): The DID of the profile
            profile_info (dict): The profile information to cache
        """
        async with self._profile_fetch_lock:
            self._profile_cache[did] = {
                'profile': profile_info,
                'timestamp': time.time()
            }
    
    async def _get_cached_profile(self, did: str) -> Optional[dict]:
        """
        Get a profile from cache if it exists and is not expired.
        
        Args:
            did (str): The DID of the profile to retrieve
            
        Returns:
            Optional[dict]: The cached profile or None if not found/expired
        """
        async with self._profile_fetch_lock:
            cache_entry = self._profile_cache.get(did)
            if not cache_entry:
                return None
                
            # Check if cache entry is expired
            if time.time() - cache_entry['timestamp'] > self._profile_cache_ttl:
                # Remove expired entry
                del self._profile_cache[did]
                return None
                
            return cache_entry['profile']
    
    async def _fetch_profile_from_api(self, did: str) -> dict:
        """
        Fetch profile information from the Bluesky API with retry logic.
        
        Args:
            did (str): The DID or handle of the profile to fetch
            
        Returns:
            dict: The profile information or empty defaults if not found
        """
        global atproto_client
        
        default_profile = {
            'handle': '',
            'displayName': '',
            'avatar': ''
        }
        
        # Use semaphore to limit concurrent API calls
        async with self._profile_fetch_semaphore:
            max_retries = 3
            retry_delay = 1  # Start with 1 second delay
            
            for attempt in range(max_retries):
                try:
                    # Check if we already have a cached result (might have been added by another concurrent request)
                    cached = await self._get_cached_profile(did)
                    if cached:
                        return cached
                    
                    loop = asyncio.get_event_loop()
                    
                    # Determine if this is a DID or a handle
                    is_did = did.startswith('did:')
                    
                    if is_did:
                        # Check if atproto client is available
                        if atproto_client is None:
                            return default_profile
                        
                        # Capture client reference for lambda
                        client = atproto_client
                        
                        # Record API request
                        metrics.record_api_request("get_profile")
                        
                        # For DIDs, use getProfile directly
                        with metrics.time_api_request("get_profile"):
                            raw_profile_response = await loop.run_in_executor(
                                None,
                                lambda: client.app.bsky.actor.get_profile({'actor': did})
                            )
                        
                        # Convert profile response to dictionary
                        profile_response = raw_profile_response.__dict__ if hasattr(raw_profile_response, '__dict__') else {}
                        
                        if profile_response:
                            profile = profile_response
                            profile_info = {
                                'handle': profile.get('handle', ''),
                                'displayName': profile.get('displayName', ''),
                                'avatar': profile.get('avatar', '')
                            }
                            # Cache the result
                            await self._update_profile_cache(did, profile_info)
                            return profile_info
                    else:
                        # Check if atproto client is available
                        if atproto_client is None:
                            return default_profile
                        
                        # Capture client reference for lambda
                        client = atproto_client
                        
                        # Record API request
                        metrics.record_api_request("resolve_handle")
                        
                        # For handles, use resolveHandle first
                        with metrics.time_api_request("resolve_handle"):
                            raw_response = await loop.run_in_executor(
                                None, 
                                lambda: client.com.atproto.identity.resolve_handle({'handle': did})
                            )
                        
                        # Convert response to dictionary
                        response = raw_response.__dict__ if hasattr(raw_response, '__dict__') else {}
                        
                        if response and 'did' in response:
                            # Check if atproto client is still available
                            if atproto_client is None:
                                return default_profile
                            
                            # Capture client reference for lambda
                            client = atproto_client
                            
                            # Now get the profile using the resolved DID
                            metrics.record_api_request("get_profile")
                            with metrics.time_api_request("get_profile"):
                                raw_profile_response = await loop.run_in_executor(
                                    None,
                                    lambda: client.app.bsky.actor.get_profile({'actor': response['did']})
                                )
                            
                            # Convert profile response to dictionary
                            profile_response = raw_profile_response.__dict__ if hasattr(raw_profile_response, '__dict__') else {}
                            
                            if profile_response:
                                profile = profile_response
                                profile_info = {
                                    'handle': profile.get('handle', ''),
                                    'displayName': profile.get('displayName', ''),
                                    'avatar': profile.get('avatar', '')
                                }
                                # Cache the result
                                await self._update_profile_cache(did, profile_info)
                                return profile_info
                    
                    # If we got here, we couldn't get the profile
                    return default_profile
                    
                except Exception as e:
                    # Record API error
                    metrics.record_api_error("profile_api")
                    
                    if attempt < max_retries - 1:
                        # Exponential backoff
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2
                    else:
                        print(f"Failed to fetch profile for {did} after {max_retries} attempts: {e}")
                        return default_profile
            
            return default_profile

    async def send_notification(self, record, player_id_to_dids, record_type, actor_did):
        """
        Send push notification via OneSignal with rate limiting and batching.
        In dry-run mode, logs the notification instead of sending.
        
        Args:
            record: The record data
            player_id_to_dids: Dict mapping player_ids to a list of DIDs that should receive notifications
            record_type: The type of record
            actor_did: The DID of the actor who created the record
        """
        global DRY_RUN
        
        try:
            # Get list of all player IDs
            player_ids = list(player_id_to_dids.keys())
            
            # Apply rate limiting
            now = datetime.datetime.now(datetime.timezone.utc)
            rate_limited_count = 0
            for player_id in player_ids[:]:
                last_time = self._last_notification_time.get(player_id)
                if last_time and (now - last_time).total_seconds() < self._notification_cooldown:
                    player_ids.remove(player_id)
                    rate_limited_count += 1
                    continue
                self._last_notification_time[player_id] = now
            
            # Record rate-limited notifications
            for _ in range(rate_limited_count):
                metrics.record_rate_limited_notification()
            
            if not player_ids:
                return
                
            # Get the interaction message
            interaction_msg = self.interaction_types.get(record_type, 'interacted with your post')
            
            # Fetch author info once
            author_info = await self._get_author_info(actor_did, record)
            
            # Create notification content based on interaction type
            text = record.get('text', '')
            if text:
                text = text[:50] + "..." if len(text) > 50 else text
            
            # Process notifications in batches to avoid memory spikes
            batch_size = self.max_batch_size
            successful_notifications = 0
            
            # Time the entire notification preparation process
            with metrics.time_notification_preparation():
                for i in range(0, len(player_ids), batch_size):
                    batch_player_ids = player_ids[i:i + batch_size]
                    
                    # For each player ID in this batch, prepare the notification
                    for player_id in batch_player_ids:
                        # Get the DIDs associated with this player ID that should be notified
                        dids_to_notify = player_id_to_dids[player_id]
                        
                        # If there are multiple DIDs, we need to decide which one to display in the notification
                        # For now, we'll just use the first one
                        primary_did = dids_to_notify[0]
                        
                        # Create notification data with additional DID information
                        notification = {
                            'contents': {
                                'en': f"{author_info.get('displayName') or author_info.get('handle')} {interaction_msg}"
                            },
                            'include_player_ids': [player_id],  # Send to just this player ID
                            'headings': {'en': 'New Bluesky Interaction'},
                            'data': {
                                'cid': str(record.get('cid', '')),
                                'uri': str(record.get('uri', '')),
                                'type': record_type.split('.')[-1] if isinstance(record_type, str) else '',
                                'author': {
                                    'did': actor_did,
                                    'handle': author_info.get('handle'),
                                    'displayName': author_info.get('displayName'),
                                    'avatarUrl': author_info.get('avatar')
                                },
                                'text': text,
                                'indexedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                'targetDids': dids_to_notify,
                                'primaryTargetDid': primary_did
                            }
                        }
                        
                        try:
                            # In dry-run mode, just log what would have been sent
                            if DRY_RUN:
                                print(f"[DRY-RUN] Would send notification to device {player_id} for DIDs: {dids_to_notify}")
                                print(f"[DRY-RUN]   Message: {notification['contents']['en']}")
                                print(f"[DRY-RUN]   Type: {notification['data']['type']}")
                                metrics.record_notification_sent()
                                successful_notifications += 1
                                continue
                            
                            # Check if client is initialized
                            if onesignal_client is None:
                                print(f"OneSignal client not initialized, skipping notification for {player_id}")
                                metrics.record_notification_error()
                                continue
                                
                            # Time the API request
                            with metrics.time_api_request("onesignal_send_notification"):
                                response = await onesignal_client.send_notification(notification)
                            
                            # Record successful notification
                            metrics.record_notification_sent()
                            successful_notifications += 1
                            
                            print(f"✅ Notification sent to device {player_id} for DIDs: {dids_to_notify}")
                            
                        except Exception as e:
                            print(f"❌ OneSignal API error for player_id {player_id}: {e}")
                            # Record notification error
                            metrics.record_notification_error()
                            continue
                    
                    # Check memory after each batch
                    await self._check_memory_usage()
                    await asyncio.sleep(0.1)  # Yield to event loop
                
                # Update queue metrics (approximation of work done vs pending)
                metrics.update_queue_size(len(player_id_to_dids) - successful_notifications)
            
        except Exception as e:
            print(f"Error preparing notification: {e}")
            # Record notification error
            metrics.record_notification_error()

    async def _get_onesignal_subscriptions(self, limit: int = 50, offset: int = 0) -> Tuple[List[Dict], bool]:
        """
        Fetch subscriptions from OneSignal with pagination support.
        Only returns active mobile push subscriptions.
        In dry-run mode, returns empty list (no subscriptions to process).

        Args:
            limit (int): Number of subscriptions to fetch per page
            offset (int): Offset for pagination

        Returns:
            Tuple[List[Dict], bool]: List of subscriptions and whether there are more pages
        """
        global DRY_RUN
        
        try:
            # In dry-run mode, return empty subscriptions
            if DRY_RUN:
                return [], False
            
            # Check if client is initialized
            if onesignal_client is None:
                return [], False
                
            # Use the view_devices endpoint to get all subscriptions
            request_query = {
                'limit': limit,
                'offset': offset,
            }
            response = await onesignal_client.view_devices(request_query)

            # Parse response
            data = response.body  # Response is already parsed as JSON by the SDK
            players = data.get('players', [])
            total_count = data.get('total_count', 0)

            # Check if there are more pages
            has_more = (offset + limit) < total_count

            # Filter for valid mobile push subscriptions with external user IDs (DIDs)
            valid_subscriptions = []
            invalid_count = 0
            for player in players:
                try:
                    # Extract details for logging
                    player_id = player.get('id')
                    device_type = player.get('device_type')
                    tags = player.get('tags', {})
                    # Skip invalid or unsubscribed devices
                    # if (player.get('invalid_identifier', False) or
                    #     not player.get('notification_types') or
                    #     player.get('notification_types') <= 0):
                    #     invalid_count += 1
                    #     continue

                    # device_type 0=iOS, 1=Android (Source: OneSignal API docs)
                    if device_type not in [0, 1]:
                        invalid_count += 1
                        continue

                    # Check for 'did' tag presence using the 'tags' variable defined earlier
                    if 'did' not in tags:
                        invalid_count += 1 # Using existing invalid_count
                        continue
                    else:
                        # Define external_id only if the 'did' tag exists and check format
                        external_id = tags.get('did')
                        if not external_id or not external_id.startswith('did:'):
                             # print(f"DEBUG: Skipping player_id={player_id}: Invalid 'did' format ('{external_id}').") # Removed TEMP_DEBUG
                             invalid_count += 1
                             continue

                    # print(f"TEMP_DEBUG: Appending valid subscription: player_id={player_id}, external_id={external_id}") # Removed TEMP_DEBUG
                    valid_subscriptions.append({
                        'player_id': player['id'],
                        'external_user_id': external_id,
                        'device_type': device_type,
                        'last_active': player.get('last_active')
                    })
                except Exception:
                    # Log specific error details
                    # print(f"TEMP_DEBUG: Error processing player_id={player.get('id', 'UNKNOWN')}: {type(e).__name__} - {e}") # Removed TEMP_DEBUG
                    # Keep the continue statement
                    continue

            if invalid_count > 0:
                print(f"Found {invalid_count} invalid/unsubscribed devices (skipped)")

            return valid_subscriptions, has_more

        except Exception as e:
            # print(f"TEMP_DEBUG: Error fetching from OneSignal API: {type(e).__name__} - {e}") # Removed TEMP_DEBUG
            print(f"Error fetching from OneSignal API: {type(e).__name__} - {e}") # Keep standard error log
            return [], False # Return empty list and no more pages on API error

    async def _fetch_all_subscriptions(self) -> List[Dict]:
        """
        Fetch all subscriptions from OneSignal using pagination.

        Returns:
            List[Dict]: Complete list of valid subscriptions
        """
        all_subscriptions = []
        offset = 0
        limit = 50  # Max allowed by OneSignal

        while True:
            subscriptions, has_more = await self._get_onesignal_subscriptions(
                limit=limit,
                offset=offset
            )

            all_subscriptions.extend(subscriptions)

            if not has_more:
                break

            offset += limit
            # Add a small delay to avoid rate limiting
            await asyncio.sleep(1)

        return all_subscriptions

    async def _start_sync_task(self):
        """Start the periodic subscription sync task."""
        if self._sync_task is not None:
            self._sync_task.cancel()
            
        self._shutdown = False
        self._sync_task = asyncio.create_task(self._periodic_sync())
        
    async def _periodic_sync(self):
        """Periodically sync subscriptions with OneSignal."""
        while not self._shutdown:
            try:
                # Wait for sync interval
                await asyncio.sleep(self.sync_interval)
                await self._sync_subscriptions_once(sleep=asyncio.sleep)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error during periodic sync: {e}")
                # Wait a bit before retrying after error
                await asyncio.sleep(60)

    async def _sync_subscriptions_once(self, *, sleep: Callable[[float], Any] = asyncio.sleep) -> None:
        """Run one subscription sync iteration.

        Extracted from `_periodic_sync` so tests can execute a single, hermetic pass
        without waiting for real timeouts.
        """

        if self._shutdown:
            return

        # Check memory usage before sync
        current_memory = await self._check_memory_usage()
        if current_memory > self.max_memory_mb:
            print("Skipping sync due to high memory usage")
            return

        print("Starting periodic subscription sync...")

        # Fetch current subscriptions in batches
        current_subscriptions: List[Dict] = []
        batch_size = 20
        offset = 0

        while True:
            batch = await self._get_onesignal_subscriptions(limit=batch_size, offset=offset)
            if not batch[0]:
                break

            current_subscriptions.extend(batch[0])
            if not batch[1]:  # No more pages
                break

            offset += batch_size
            await sleep(1)  # Rate limiting

        # Build current state mappings
        current_did_to_player_ids: Dict[str, set] = {}  # {did: set(player_ids)}
        current_player_id_to_dids: Dict[str, set] = {}  # {player_id: set(dids)}

        for sub in current_subscriptions:
            did = sub['external_user_id']
            player_id = sub['player_id']

            # Update both mappings
            if did not in current_did_to_player_ids:
                current_did_to_player_ids[did] = set()
            current_did_to_player_ids[did].add(player_id)

            if player_id not in current_player_id_to_dids:
                current_player_id_to_dids[player_id] = set()
            current_player_id_to_dids[player_id].add(did)

        # Find DIDs that are new or no longer exist
        current_dids = set(current_did_to_player_ids.keys())
        existing_dids = set(self.subscribed_users.keys())

        new_dids = current_dids - existing_dids
        removed_dids = existing_dids - current_dids

        # Find player_ids that are new or no longer exist
        current_player_ids = set(current_player_id_to_dids.keys())
        existing_player_ids = set(self.device_users.keys())

        new_player_ids = current_player_ids - existing_player_ids
        removed_player_ids = existing_player_ids - current_player_ids

        # Process new subscriptions in batches
        for i in range(0, len(new_dids), self.max_batch_size):
            batch_dids = list(new_dids)[i:i + self.max_batch_size]

            for did in batch_dids:
                # Get all player IDs for this DID
                player_ids = current_did_to_player_ids[did]

                # Add subscriptions for each device
                for player_id in player_ids:
                    if await _validate_subscription(player_id):
                        self.add_user_subscription(did, player_id)

            # Check memory after each batch
            await self._check_memory_usage()
            await sleep(0.1)  # Yield to event loop

        # Remove old subscriptions
        for did in removed_dids:
            self.remove_user_subscription(did)

        # Remove old devices
        for player_id in removed_player_ids:
            self.remove_device_subscription(player_id)

        # Update existing mappings with any changes
        for did, player_ids in current_did_to_player_ids.items():
            if did in self.subscribed_users:
                # Find player IDs to add and remove
                existing_player_ids = self.subscribed_users[did]
                to_add = player_ids - existing_player_ids
                to_remove = existing_player_ids - player_ids

                # Add new player IDs
                for player_id in to_add:
                    if await _validate_subscription(player_id):
                        self.subscribed_users[did].add(player_id)

                # Remove old player IDs
                for player_id in to_remove:
                    self.subscribed_users[did].discard(player_id)
                    # If empty, will be cleaned up later

        # Update device_users mapping
        for player_id, dids in current_player_id_to_dids.items():
            if player_id in self.device_users:
                # Find DIDs to add and remove
                existing_dids = self.device_users[player_id]
                to_add = dids - existing_dids
                to_remove = existing_dids - dids

                # Add new DIDs
                for did in to_add:
                    self.device_users[player_id].add(did)
                    # Make sure DID-to-player_id mapping exists
                    if did not in self.subscribed_users:
                        self.subscribed_users[did] = set()
                    self.subscribed_users[did].add(player_id)

                # Remove old DIDs
                for did in to_remove:
                    self.device_users[player_id].discard(did)
                    # Also update the reverse mapping
                    if did in self.subscribed_users:
                        self.subscribed_users[did].discard(player_id)
                        if not self.subscribed_users[did]:
                            del self.subscribed_users[did]

        # Clean up empty sets
        empty_dids = [did for did, player_ids in self.subscribed_users.items() if not player_ids]
        for did in empty_dids:
            del self.subscribed_users[did]
            self.follow_notifications.pop(did, None)
            self.muted_notifications.pop(did, None)
            self.time_preferences.pop(did, None)

        empty_player_ids = [pid for pid, dids in self.device_users.items() if not dids]
        for pid in empty_player_ids:
            del self.device_users[pid]

        # Update last sync time
        self.last_sync_time = datetime.datetime.now(datetime.timezone.utc)
        print(f"Sync complete. Added DIDs: {len(new_dids)}, Removed DIDs: {len(removed_dids)}")
        print(f"Added devices: {len(new_player_ids)}, Removed devices: {len(removed_player_ids)}")
        print(f"Unique devices: {len(self.device_users)}")
        print(f"Users with multiple profiles: {sum(1 for dids in self.device_users.values() if len(dids) > 1)}")
        print(f"Profiles with multiple devices: {sum(1 for devices in self.subscribed_users.values() if len(devices) > 1)}")

        # Update subscription metrics
        multi_device_users = sum(1 for devices in self.subscribed_users.values() if len(devices) > 1)
        multi_user_devices = sum(1 for dids in self.device_users.values() if len(dids) > 1)
        metrics.update_subscription_metrics(
            total=len(self.subscribed_users),
            active=len(self.subscribed_users),  # All subscriptions are considered active after sync
            multi_device_users=multi_device_users,
            multi_user_devices=multi_user_devices
        )

        # Clean up resources after sync
        await self._cleanup_resources()


def parse_arguments():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description='Bluesky Firehose Notification Service',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Normal mode (requires OneSignal credentials):
  python -m functions.firehose.main
  
  # Dry-run mode (no OneSignal required):
  python -m functions.firehose.main --dry-run
  
  # Override OneSignal App ID:
  python -m functions.firehose.main --onesignal-app-id YOUR_APP_ID
        """
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Run in dry-run mode (no OneSignal notifications sent, credentials not required)'
    )
    
    parser.add_argument(
        '--onesignal-app-id',
        type=str,
        help='OneSignal App ID (overrides ONESIGNAL_APP_ID env var)'
    )

    parser.add_argument(
        '--electron-mode',
        action='store_true',
        help='Run in Electron app mode (ignored by firehose service)'
    )
    
    return parser.parse_args()


def initialize_clients(dry_run=False, onesignal_app_id_override=None):
    """
    Initialize global clients based on runtime mode.
    
    Args:
        dry_run: If True, skip OneSignal initialization
        onesignal_app_id_override: Optional App ID override from CLI
        
    Returns:
        tuple: (onesignal_client, atproto_client, app_id)
        
    Raises:
        ValueError: If required env vars are missing in normal mode
    """
    global DRY_RUN, ONESIGNAL_APP_ID
    
    DRY_RUN = dry_run
    
    print(f"\n{'='*60}")
    if dry_run:
        print("🔧 DRY-RUN MODE ENABLED")
        print("  • OneSignal notifications will NOT be sent")
        print("  • OneSignal credentials are NOT required")
        print("  • Firehose processing will run normally")
        print(f"{'='*60}\n")
        
        # In dry-run mode, we still initialize AtProto client for profile lookups
        # but skip OneSignal entirely
        try:
            if AtprotoClient is None:
                raise RuntimeError("AtprotoClient is unavailable (import failed)")
            atproto_client = AtprotoClient()
            print("✅ AtProto client initialized for profile lookups")
        except Exception as e:
            print(f"⚠️  AtProto client initialization failed: {e}")
            print("   Profile lookups may not work, but continuing in dry-run mode...")
            atproto_client = None
        
        return None, atproto_client, None
    
    # Normal mode - validate required configuration
    print("🚀 NORMAL MODE - OneSignal notifications enabled")
    print(f"{'='*60}\n")
    
    # Check for required environment variables
    rest_api_key = os.environ.get('ONESIGNAL_REST_API_KEY')
    app_id = onesignal_app_id_override or os.environ.get('ONESIGNAL_APP_ID')
    
    errors = []
    if not rest_api_key:
        errors.append("  ❌ ONESIGNAL_REST_API_KEY is missing")
    if not app_id:
        errors.append("  ❌ ONESIGNAL_APP_ID is missing (set via env var or --onesignal-app-id flag)")
    
    if errors:
        print("⚠️  CONFIGURATION ERRORS:\n")
        for error in errors:
            print(error)
        print("\n📝 Required environment variables:")
        print("  • ONESIGNAL_REST_API_KEY - Your OneSignal REST API key")
        print("  • ONESIGNAL_APP_ID - Your OneSignal App ID")
        print("\n💡 Tip: Copy .env.example to .env and fill in your credentials")
        print("💡 Or use --dry-run to test without OneSignal\n")
        raise ValueError("Missing required configuration. See errors above.")
    
    ONESIGNAL_APP_ID = app_id
    
    try:
        if OneSignalClient is None:
            raise RuntimeError("OneSignalClient is unavailable (import failed)")
        onesignal_client = OneSignalClient(
            app_id=app_id,
            rest_api_key=rest_api_key,
        )
        print("✅ OneSignal client initialized")
        print(f"   App ID: {app_id[:20]}...{app_id[-4:]}")
    except Exception as e:
        print(f"❌ Failed to initialize OneSignal client: {e}")
        raise
    
    try:
        if AtprotoClient is None:
            raise RuntimeError("AtprotoClient is unavailable (import failed)")
        atproto_client = AtprotoClient()
        print("✅ AtProto client initialized")
    except Exception as e:
        print(f"⚠️  AtProto client initialization failed: {e}")
        print("   Profile lookups may not work, but continuing...")
        atproto_client = None
    
    print()
    return onesignal_client, atproto_client, app_id


async def main():
    """Main entry point for the Bluesky Firehose service."""
    global onesignal_client, atproto_client 

    # Parse command-line arguments
    args = parse_arguments()
    
    print("Starting Bluesky Firehose Notification Service...")
    
    try:
        # Initialize clients based on mode
        onesignal_client, atproto_client, app_id = initialize_clients(
            dry_run=args.dry_run,
            onesignal_app_id_override=args.onesignal_app_id
        )
        
    except Exception as e:
        print(f"\n❌ Initialization failed: {e}")
        sys.exit(1)
    
    # Start metrics server immediately after basic initialization
    try:
        metrics.start_server()
        metrics.set_dry_run_mode(args.dry_run)
        print("✅ Metrics server started (see console for port)")
    except Exception as e:
        print(f"⚠️  Failed to start metrics server: {e}")
        # Continue without metrics rather than exiting
        pass
    
    # Create and initialize the processor
    processor = FirehoseProcessor()
    
    # Initialize basic metrics with default values so dashboard shows something
    metrics.update_memory_metrics(50, 512)  # Default memory values
    metrics.update_subscription_metrics(0, 0, 0, 0)  # Default subscription values
    metrics.update_queue_size(0)  # Default queue size
    
    print("Starting processor initialization...")
    await processor.initialize()
    print("Processor initialization completed")
    
    try:
        # Start processing the firehose
        await processor.start()
    except KeyboardInterrupt:
        print("Keyboard interrupt received. Shutting down...")
    except Exception as e:
        print(f"Error in main: {e}")
    finally:
        # Ensure we always clean up
        await processor.shutdown()
        print("Firehose Notification Service stopped.")

if __name__ == "__main__":
    # Run the main async function only when script is executed directly
    asyncio.run(main())
