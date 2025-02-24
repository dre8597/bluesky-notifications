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
        
        # Sync task
        self._sync_task = None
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

    async def initialize(self):
        """
        Initialize the processor by fetching existing subscriptions and setting up sync.
        """
        try:
            print("\n=== Initializing FirehoseProcessor ===")
            print("Local Development Mode - Showing full subscription details")
            
            # Fetch all existing subscriptions
            subscriptions = await self._fetch_all_subscriptions()
            print(f"\nFound {len(subscriptions)} OneSignal subscriptions")
            
            valid_count = 0
            skipped_count = 0
            
            # Initialize state for each subscription
            for sub in subscriptions:
                try:
                    did = sub['external_user_id']
                    player_id = sub['player_id']
                    
                    # Validate the subscription
                    if not await _validate_subscription(player_id, did):
                        print(f"❌ Invalid subscription - DID: {did}")
                        print(f"   Player ID: {player_id}")
                        print(f"   Device Type: {sub.get('device_type')}")
                        print(f"   Last Active: {sub.get('last_active')}\n")
                        skipped_count += 1
                        continue
                    
                    # Add to subscribed users
                    self.subscribed_users[did] = player_id
                    valid_count += 1
                    
                    # Initialize empty follow notifications set
                    if did not in self.follow_notifications:
                        self.follow_notifications[did] = set()
                    
                    # Initialize default time preferences (24/7 in UTC)
                    if did not in self.time_preferences:
                        self.time_preferences[did] = {
                            'start_hour': 0,
                            'end_hour': 24,
                            'timezone': 'UTC'
                        }
                    
                    print(f"✅ Valid subscription initialized:")
                    print(f"   DID: {did}")
                    print(f"   Player ID: {player_id}")
                    print(f"   Device Type: {sub.get('device_type')}")
                    print(f"   Last Active: {sub.get('last_active')}")
                    print(f"   Time Preferences: {self.time_preferences[did]}\n")
                    
                except Exception as e:
                    print(f"❌ Error processing subscription:")
                    print(f"   Error: {str(e)}")
                    print(f"   Data: {sub}\n")
                    skipped_count += 1
                    continue
            
            # Print summary
            print("\n=== Initialization Summary ===")
            print(f"Total subscriptions found: {len(subscriptions)}")
            print(f"Valid subscriptions: {valid_count}")
            print(f"Skipped subscriptions: {skipped_count}")
            
            print("\nActive Subscriber Details:")
            for did, player_id in self.subscribed_users.items():
                print(f"• DID: {did}")
                print(f"  Player ID: {player_id}")
                print(f"  Time Preferences: {self.time_preferences[did]}")
                print(f"  Following Count: {len(self.follow_notifications.get(did, set()))}")
                print()
            
            # Start periodic sync
            await self._start_sync_task()
            
            print("\n=== Initialization Complete ===\n")
            
        except Exception as e:
            print(f"❌ Error during initialization: {str(e)}")
            raise
            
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
                
                if self._shutdown:
                    break
                    
                print("Starting periodic subscription sync...")
                
                # Fetch current subscriptions
                current = await self._fetch_all_subscriptions()
                current_dids = {sub['external_user_id'] for sub in current}
                current_mapping = {sub['external_user_id']: sub['player_id'] for sub in current}
                
                # Find new and removed subscriptions
                existing_dids = set(self.subscribed_users.keys())
                new_dids = current_dids - existing_dids
                removed_dids = existing_dids - current_dids
                
                # Add new subscriptions
                for did in new_dids:
                    player_id = current_mapping[did]
                    if await _validate_subscription(player_id, did):
                        self.add_user_subscription(did, player_id)
                
                # Remove old subscriptions
                for did in removed_dids:
                    self.remove_user_subscription(did)
                
                # Update last sync time
                self.last_sync_time = datetime.datetime.now(datetime.timezone.utc)
                print(f"Sync complete. Added: {len(new_dids)}, Removed: {len(removed_dids)}")
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error during periodic sync: {e}")
                # Wait a bit before retrying after error
                await asyncio.sleep(60)
                
    async def shutdown(self):
        """Gracefully shutdown the processor."""
        print("Shutting down FirehoseProcessor...")
        self._shutdown = True
        
        if self._sync_task is not None:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass
            self._sync_task = None
            
        # Clear all state
        self.subscribed_users.clear()
        self.follow_notifications.clear()
        self.muted_notifications.clear()
        self.time_preferences.clear()
        self.subscription_cache.clear()
        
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
        """Handle a record from the firehose."""
        try:
            # Extract the record type and data
            record_type = record.get('$type')
            author_did = uri.hostname

            # Find users who should be notified about this interaction
            relevant_users = await self.find_relevant_users(record_type, record, author_did, actor_did)
            if relevant_users:
                await self.send_notification(record, relevant_users, record_type, actor_did)

        except Exception as e:
            print(f"Error handling record: {e}")

    async def find_relevant_users(self, record_type, post_data, author_did, actor_did):
        """Find users who should be notified about this interaction.
        
        Args:
            record_type (str): The type of record (e.g., 'app.bsky.feed.post')
            post_data (dict): The post data from the firehose
            author_did (str): The DID of the post's author
            
        Returns:
            list: List of OneSignal player IDs for users who should be notified
        """
        relevant_users = []
        
        for user_did, player_id in self.subscribed_users.items():
            # Skip if the interaction is from the user themselves
            if user_did == author_did:
                if actor_did == user_did:
                    continue
                
            # Skip if notifications are muted
            if self._is_muted(user_did, author_did):
                continue
                
            # Skip if outside notification hours
            if not self._is_notification_time(user_did):
                continue

            # Check different types of interactions
            if record_type == 'app.bsky.feed.post':
                # Check for mentions in the post
                if _is_mentioned(user_did, post_data):
                    relevant_users.append(player_id)
                    continue
                    
                # Check for replies to the user's posts
                if _is_reply_to(user_did, post_data):
                    relevant_users.append(player_id)
                    continue
                    
                # Check for quotes of the user's posts
                if _is_quote_of(user_did, post_data):
                    relevant_users.append(player_id)
                    continue

            elif record_type == 'app.bsky.feed.like':
                # Check if the like is on the user's post
                if _is_users_content(user_did, post_data.get('subject')):
                    relevant_users.append(player_id)
                    continue

            elif record_type == 'app.bsky.feed.repost':
                # Check if the repost is of the user's post
                if _is_users_content(user_did, post_data.get('subject')):
                    relevant_users.append(player_id)
                    continue

            elif record_type == 'app.bsky.graph.follow':
                # Check if the user is being followed
                if post_data.get('subject') == user_did:
                    relevant_users.append(player_id)
                    continue

            elif record_type == 'app.bsky.graph.block':
                # Optionally notify users when they're blocked
                if post_data.get('subject') == user_did:
                    relevant_users.append(player_id)
                    continue

            elif record_type == 'app.bsky.feed.threadgate':
                # Check if user is mentioned in thread rules
                if _is_in_thread_rules(user_did, post_data):
                    relevant_users.append(player_id)
                    continue

            # Check for opted-in follow notifications
            if (user_did in self.follow_notifications and 
                author_did in self.follow_notifications[user_did]):
                relevant_users.append(player_id)
                
        return relevant_users

    async def send_notification(self, record, player_ids, record_type, actor_did):
        """Send push notification via OneSignal."""
        try:
            # Get the interaction message
            interaction_msg = self.interaction_types.get(record_type, 'interacted with your post')
            
            # Create notification content based on interaction type
            text = record.get('text', '')
            
            # Create the bsky.app URL
            # The record URI will be constructed by the caller using AtUri
            notification = {
                'contents': {
                    'en': f"Someone {interaction_msg}" + (f": {text[:50]}..." if text else "")
                },
                'include_player_ids': player_ids,
                'headings': {'en': 'New Bluesky Interaction'},
                'url': f"https://bsky.app/profile/{record.get('author')}/post/{record.get('rkey', '')}"
            }
            
            try:
                response = await onesignal_client.send_notification(notification)
                print(f"Notification sent to {len(player_ids)} users: {response.body}")
            except Exception as e:
                print(f"OneSignal API error: {e}")
                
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
    """Main entry point for local debugging of the firehose service."""
    processor = None
    try:
        # Initialize the processor
        processor = FirehoseProcessor()
        
        # Initialize with existing subscriptions
        await processor.initialize()
        
        print("Starting firehose processor...")
        print("Add your breakpoint on the 'for record in commit.ops:' line")
        
        # Start processing the firehose
        await processor.start()
        
    except KeyboardInterrupt:
        print("\nShutting down gracefully...")
    except Exception as e:
        print(f"Error in main: {e}")
        raise
    finally:
        if processor:
            await processor.shutdown()

if __name__ == "__main__":
    # Set up logging for better debug output
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run the async main function
    asyncio.run(main())