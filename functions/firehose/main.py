import asyncio
import datetime
import os
from typing import Dict, List, Tuple

import pytz
from atproto import (
    CAR,
    AsyncFirehoseSubscribeReposClient,
    AtUri,
    models,
    parse_subscribe_repos_message
)
from dotenv import load_dotenv
from onesignal_sdk.client import AsyncClient as OneSignalClient

# Load environment variables from .env file
load_dotenv()

# Initialize OneSignal client
rest_api_key = os.environ.get('ONESIGNAL_REST_API_KEY')
if not rest_api_key:
    raise ValueError("ONESIGNAL_REST_API_KEY environment variable is required. Make sure it's set in your .env file.")

onesignal_client = OneSignalClient(
    app_id='7f7755f1-2215-4177-92ee-c1a97797518c',
    rest_api_key=rest_api_key,
)


def _is_users_content(user_did, subject):
    """Check if the subject refers to the user's content."""
    if not subject:
        return False
    try:
        content_uri = subject.get('uri', '')
        content_did = content_uri.split('/')[2]
        return content_did == user_did
    except:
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
    if 'embed' in post_data:
        embed = post_data.get('embed', {})
        if embed.get('$type') == 'app.bsky.embed.record':
            record = embed.get('record', {})
            return record.get('author', {}).get('did') == user_did
    return False


def _is_reply_to(user_did, post_data):
    """Check if a post is a reply to a user's post."""
    if 'reply' in post_data:
        reply_parent = post_data.get('reply', {}).get('parent', {})
        if reply_parent:
            return reply_parent.get('author', {}).get('did') == user_did
    return False


def _is_mentioned(user_did, post_data):
    """Check if a user is mentioned in a post."""
    # Check facets for mentions
    if 'facets' in post_data:
        for facet in post_data.get('facets', []):
            for feature in facet.get('features', []):
                if (feature.get('$type') == 'app.bsky.richtext.facet#mention' and
                    feature.get('did') == user_did):
                    return True
    return False


async def _validate_subscription(player_id: str, external_user_id: str) -> bool:
    """
    Validate that a subscription is still active and valid.

    Args:
        player_id (str): OneSignal player ID
        external_user_id (str): User's DID

    Returns:
        bool: True if subscription is valid
    """
    try:
        # Check device/subscription status in OneSignal
        response = await onesignal_client.view_device(player_id)

        # Parse response
        data = response.body  # Response is already parsed as JSON by the SDK

        # Check if device is invalid or unsubscribed
        if data.get('invalid_identifier', False):
            return False

        # Verify the external ID matches
        if data.get('external_user_id') != external_user_id:
            return False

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
    def __init__(self, service_url="wss://bsky.social/xrpc"):
        """Initialize the FirehoseProcessor with configurable endpoint."""
        self.client = AsyncFirehoseSubscribeReposClient()
        # Dictionary to store user subscriptions: {did: onesignal_player_id}
        self.subscribed_users = {}
        # Dictionary to store follow notification preferences: {user_did: set(followed_dids)}
        self.follow_notifications = {}
        # Dictionary to store temporary mutes: {user_did: {'until': datetime, 'muted_dids': set()}}
        self.muted_notifications = {}
        # Dictionary to store notification time preferences: {user_did: {'start_hour': int, 'end_hour': int, 'timezone': str}}
        self.time_preferences = {}
        
        # Subscription sync state
        self.last_sync_time = None
        self.sync_interval = 300  # 5 minutes
        self.subscription_cache = {}  # Cache OneSignal responses
        
        # Resource management
        self.max_memory_mb = 512  # Maximum memory usage in MB
        self.cleanup_threshold_mb = 384  # Memory threshold for cleanup
        self.max_batch_size = 50  # Maximum number of notifications to process in batch
        self.connection_retry_delay = 5  # Seconds to wait between connection retries
        self.max_retries = 3  # Maximum number of connection retry attempts
        
        # Connection pooling
        self._connection_pool = []
        self._max_pool_size = 2
        self._current_connection = None
        
        # Rate limiting
        self._last_notification_time = {}  # Track last notification time per user
        self._notification_cooldown = 1  # Minimum seconds between notifications
        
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

    async def _check_memory_usage(self):
        """Check current memory usage and trigger cleanup if needed."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        memory_mb = process.memory_info().rss / 1024 / 1024
        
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
        
        # Close idle connections in pool
        for conn in self._connection_pool[:]:
            if not conn.active:
                await conn.close()
                self._connection_pool.remove(conn)

    async def _get_connection(self):
        """Get a connection from the pool or create a new one."""
        # Try to get an existing connection
        for conn in self._connection_pool:
            if conn.active:
                return conn
                
        # Create new connection if pool not full
        if len(self._connection_pool) < self._max_pool_size:
            conn = AsyncFirehoseSubscribeReposClient()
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
        
    async def _periodic_cleanup(self):
        """Periodically clean up resources."""
        while not self._shutdown:
            try:
                await asyncio.sleep(60)  # Check every minute
                await self._check_memory_usage()
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error in cleanup task: {e}")
                await asyncio.sleep(5)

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
            
            while True:
                batch = await self._get_onesignal_subscriptions(limit=batch_size, offset=offset)
                if not batch[0]:
                    break
                    
                subscriptions.extend(batch[0])
                if not batch[1]:  # No more pages
                    break
                    
                offset += batch_size
                await asyncio.sleep(1)  # Rate limiting
                
            print(f"\nFound {len(subscriptions)} OneSignal subscriptions")
            
            valid_count = 0
            skipped_count = 0
            
            # Process subscriptions in batches
            for i in range(0, len(subscriptions), self.max_batch_size):
                batch = subscriptions[i:i + self.max_batch_size]
                
                for sub in batch:
                    try:
                        did = sub['external_user_id']
                        player_id = sub['player_id']
                        
                        if not await _validate_subscription(player_id, did):
                            skipped_count += 1
                            continue
                        
                        self.subscribed_users[did] = player_id
                        valid_count += 1
                        
                        if did not in self.follow_notifications:
                            self.follow_notifications[did] = set()
                        
                        if did not in self.time_preferences:
                            self.time_preferences[did] = {
                                'start_hour': 0,
                                'end_hour': 24,
                                'timezone': 'UTC'
                            }
                            
                    except Exception as e:
                        print(f"Error processing subscription: {str(e)}")
                        skipped_count += 1
                        continue
                
                # Check memory usage after each batch
                current_memory = await self._check_memory_usage()
                if current_memory > self.max_memory_mb:
                    print(f"Warning: High memory usage ({current_memory:.1f}MB)")
                    await self._cleanup_resources()
                
                await asyncio.sleep(0.1)  # Yield to event loop
            
            # Start periodic sync with optimized interval
            await self._start_sync_task()
            
            final_memory = await self._check_memory_usage()
            print(f"\nFinal memory usage: {final_memory:.1f}MB")
            print(f"Valid subscriptions: {valid_count}")
            print(f"Skipped subscriptions: {skipped_count}")
            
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
        self.subscribed_users[user_did] = player_id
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
        print(f"Added subscription for user {user_did}")

    def remove_user_subscription(self, user_did):
        """Remove a user's subscription when they disable push notifications."""
        if user_did in self.subscribed_users:
            del self.subscribed_users[user_did]
            # Clean up all user preferences
            self.follow_notifications.pop(user_did, None)
            self.muted_notifications.pop(user_did, None)
            self.time_preferences.pop(user_did, None)
            print(f"Removed subscription for user {user_did}")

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

    async def start(self):
        """Start processing the firehose."""
        async def on_message_callback(message):
            commit = parse_subscribe_repos_message(message)
            
            if not isinstance(commit, models.ComAtprotoSyncSubscribeRepos.Commit):
                return
                
            try:
                car = CAR.from_bytes(commit.blocks)
                for op in commit.ops:
                    try:
                        if op.action == 'create':
                            # Get the record from the CAR file
                            record = car.blocks.get(op.cid)
                            if not record:
                                continue
                                
                            # Parse record
                            uri = None
                            if record.get('$type') == 'app.bsky.feed.post':
                                # For posts, we construct the URI from the commit operation
                                uri = AtUri.from_str(f'at://{op.path}')
                            elif 'subject' in record:
                                # For other record types that have a subject field
                                if isinstance(record['subject'], list):
                                    uri = AtUri.from_str(record['subject'][1]['uri'])
                                elif isinstance(record['subject'], str):
                                    uri = AtUri.from_str(record['subject'])
                                elif isinstance(record['subject'], dict):
                                    uri = AtUri.from_str(record['subject']['uri'])
                            
                            if uri:
                                actor_did = car.blocks.get(commit.commit)['did']
                                await self.handle_record(uri, record, actor_did)
                            
                        elif op.action == 'delete':
                            # Handle deletions if needed
                            pass
                            
                        elif op.action == 'update':
                            # Handle updates if needed
                            pass
                            
                    except Exception as e:
                        print(f"Error processing operation: {e}")
                        continue
                        
            except Exception as e:
                print(f"Error processing commit: {e}")

        async def on_error_callback(error):
            print(f"Error in firehose subscription: {error}")
            # Implement reconnection logic here if needed
            await asyncio.sleep(1)

        while True:
            try:
                await self.client.start(on_message_callback, on_error_callback)
            except Exception as e:
                print(f"Connection error: {e}")
                await asyncio.sleep(5)  # Wait before retrying

    async def handle_record(self, uri: AtUri, record: dict, actor_did: AtUri):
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
                
            author_did = uri.hostname
            if not author_did:
                return

            # Find users who should be notified about this interaction
            relevant_users = await self.find_relevant_users(record_type, record, author_did, actor_did)
            if relevant_users:
                await self.send_notification(record, relevant_users, record_type, actor_did)

        except Exception as e:
            print(f"Error handling record: {e}")

    async def find_relevant_users(self, record_type, post_data, author_did, actor_did):
        """Find users who should be notified about this interaction with optimized filtering."""
        relevant_users = []
        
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
        
        for user_did, player_id in self.subscribed_users.items():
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
                    relevant_users.append(player_id)
                    
            except Exception as e:
                print(f"Error checking user {user_did}: {e}")
                continue
                
        return relevant_users

    async def send_notification(self, record, player_ids, record_type, actor_did):
        """Send push notification via OneSignal with rate limiting and batching."""
        try:
            # Rate limiting check
            now = datetime.datetime.now(datetime.timezone.utc)
            for player_id in player_ids[:]:
                last_time = self._last_notification_time.get(player_id)
                if last_time and (now - last_time).total_seconds() < self._notification_cooldown:
                    player_ids.remove(player_id)
                    continue
                self._last_notification_time[player_id] = now
            
            if not player_ids:
                return
                
            # Get the interaction message
            interaction_msg = self.interaction_types.get(record_type, 'interacted with your post')
            
            # Create notification content based on interaction type
            text = record.get('text', '')
            if text:
                text = text[:50] + "..." if len(text) > 50 else text
            
            # Process notifications in batches to avoid memory spikes
            batch_size = self.max_batch_size
            for i in range(0, len(player_ids), batch_size):
                batch_ids = player_ids[i:i + batch_size]
                
                notification = {
                    'contents': {
                        'en': f"Someone {interaction_msg}" + (f": {text}" if text else "")
                    },
                    'include_player_ids': batch_ids,
                    'headings': {'en': 'New Bluesky Interaction'},
                    'url': f"https://bsky.app/profile/{record.get('author')}/post/{record.get('rkey', '')}"
                }
                
                try:
                    response = await onesignal_client.send_notification(notification)
                    print(f"Notification batch sent to {len(batch_ids)} users")
                    
                    # Check memory usage after each batch
                    await self._check_memory_usage()
                    
                    # Small delay between batches
                    if i + batch_size < len(player_ids):
                        await asyncio.sleep(0.1)
                        
                except Exception as e:
                    print(f"OneSignal API error for batch: {e}")
                    continue
                
        except Exception as e:
            print(f"Error preparing notification: {e}")

    async def _get_onesignal_subscriptions(self, limit: int = 50, offset: int = 0) -> Tuple[List[Dict], bool]:
        """
        Fetch subscriptions from OneSignal with pagination support.
        Only returns active mobile push subscriptions.

        Args:
            limit (int): Number of subscriptions to fetch per page
            offset (int): Offset for pagination

        Returns:
            Tuple[List[Dict], bool]: List of subscriptions and whether there are more pages
        """
        try:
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
                    # Skip invalid or unsubscribed devices
                    # if (player.get('invalid_identifier', False) or
                    #     not player.get('notification_types') or
                    #     player.get('notification_types') <= 0):
                    #     invalid_count += 1
                    #     continue

                    # Skip non-mobile devices (0=iOS, 1=Android)
                    device_type = player.get('device_type')
                    if device_type not in [0, 1]:
                        continue

                    external_id = player.get('tags').get('did')
                    if not external_id or not external_id.startswith('did:'):
                        continue

                    valid_subscriptions.append({
                        'player_id': player['id'],
                        'external_user_id': external_id,
                        'device_type': device_type,
                        'last_active': player.get('last_active')
                    })
                except Exception as e:
                    print(f"Error processing subscription entry: {str(e)}")
                    continue

            if invalid_count > 0:
                print(f"Found {invalid_count} invalid/unsubscribed devices (skipped)")

            return valid_subscriptions, has_more

        except Exception as e:
            print(f"Error fetching OneSignal subscriptions: {str(e)}")
            return [], False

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


async def main():
    """Main entry point for the firehose service optimized for desktop background operation."""
    processor = None
    
    try:
        # Set up optimized event loop
        import uvloop
        import platform
        if platform.system() != "Windows":
            uvloop.install()
        
        # Configure logging for background operation
        import logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('firehose.log'),
                logging.StreamHandler()
            ]
        )
        logger = logging.getLogger('firehose')
        
        # Set up resource limits
        import resource
        import psutil
        
        # Get available memory
        memory = psutil.virtual_memory()
        available_mb = memory.available / 1024 / 1024
        
        # Set soft limit to 75% of available memory or 512MB, whichever is lower
        memory_limit = min(int(available_mb * 0.75), 512) * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
        
        logger.info(f"Starting firehose processor (Memory limit: {memory_limit/1024/1024:.1f}MB)")
        
        # Initialize the processor
        processor = FirehoseProcessor()
        await processor.initialize()
        
        # Set up signal handlers for graceful shutdown
        import signal
        loop = asyncio.get_running_loop()
        
        def signal_handler():
            logger.info("Shutdown signal received")
            if processor:
                loop.create_task(processor.shutdown())
        
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, signal_handler)
        
        # Start processing with automatic reconnection
        retry_count = 0
        max_retries = 3
        retry_delay = 5
        
        while retry_count < max_retries:
            try:
                logger.info("Starting firehose processing")
                await processor.start()
            except Exception as e:
                retry_count += 1
                logger.error(f"Error in firehose processing (attempt {retry_count}/{max_retries}): {e}")
                if retry_count < max_retries:
                    logger.info(f"Retrying in {retry_delay} seconds...")
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2  # Exponential backoff
                else:
                    logger.error("Max retries reached, shutting down")
                    break
        
    except Exception as e:
        logger.error(f"Fatal error in main: {e}")
        raise
    finally:
        if processor:
            await processor.shutdown()
        logger.info("Firehose processor shutdown complete")

if __name__ == "__main__":
    # Set up optimized event loop policy
    if platform.system() != "Windows":
        uvloop.install()
    
    # Run the async main function
    asyncio.run(main())