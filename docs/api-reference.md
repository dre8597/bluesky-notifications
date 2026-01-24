# API Reference

## FirehoseProcessor Class

### Initialization
```python
processor = FirehoseProcessor(service_url="wss://bsky.social/xrpc")
```

#### Parameters
- `service_url` (str, optional): The Bluesky network service URL. Defaults to "wss://bsky.social/xrpc"

### User Subscription Methods

#### add_user_subscription
```python
processor.add_user_subscription(user_did, player_id, timezone="UTC")
```
Adds or updates a user's push notification subscription.

**Parameters:**
- `user_did` (str): The user's DID
- `player_id` (str): OneSignal player ID for the user
- `timezone` (str, optional): User's timezone. Defaults to "UTC"

#### remove_user_subscription
```python
processor.remove_user_subscription(user_did)
```
Removes a user's push notification subscription and all associated preferences.

**Parameters:**
- `user_did` (str): The user's DID to unsubscribe

### Follow Notification Methods

#### batch_enable_follow_notifications
```python
processor.batch_enable_follow_notifications(user_did, followed_dids)
```
Enable notifications for multiple followed accounts at once.

**Parameters:**
- `user_did` (str): The user's DID
- `followed_dids` (list): List of DIDs to receive notifications from

#### batch_disable_follow_notifications
```python
processor.batch_disable_follow_notifications(user_did, followed_dids)
```
Disable notifications for multiple followed accounts at once.

**Parameters:**
- `user_did` (str): The user's DID
- `followed_dids` (list): List of DIDs to stop receiving notifications from

### Notification Control Methods

#### mute_notifications
```python
processor.mute_notifications(user_did, duration_minutes, muted_dids=None)
```
Temporarily mute notifications for a specified duration.

**Parameters:**
- `user_did` (str): The user's DID
- `duration_minutes` (int): How long to mute in minutes
- `muted_dids` (set, optional): Specific DIDs to mute. If None, mutes all

#### unmute_notifications
```python
processor.unmute_notifications(user_did, unmute_dids=None)
```
Remove notification muting for a user.

**Parameters:**
- `user_did` (str): The user's DID
- `unmute_dids` (set, optional): Specific DIDs to unmute. If None, unmutes all

#### set_notification_hours
```python
processor.set_notification_hours(user_did, start_hour, end_hour, timezone="UTC")
```
Set the hours during which a user wants to receive notifications.

**Parameters:**
- `user_did` (str): The user's DID
- `start_hour` (int): Hour to start notifications (0-23)
- `end_hour` (int): Hour to end notifications (0-24)
- `timezone` (str, optional): User's timezone. Defaults to "UTC"

### Service Control Methods

#### start
```python
await processor.start()
```
Start processing the firehose. This is an async method that runs continuously.

### Internal Methods

#### _is_notification_time
```python
processor._is_notification_time(user_did)
```
Internal method to check if current time is within user's notification hours.

**Parameters:**
- `user_did` (str): The user's DID
**Returns:**
- `bool`: True if within notification hours, False otherwise

#### _is_muted
```python
processor._is_muted(user_did, author_did)
```
Internal method to check if notifications are muted for a user/author combination.

**Parameters:**
- `user_did` (str): The user's DID
- `author_did` (str): The author's DID
**Returns:**
- `bool`: True if notifications are muted, False otherwise

## Error Handling

The service uses Python's standard exception handling. All methods include proper error handling and logging. Common errors include:

- `KeyError`: When accessing non-existent user preferences
- `ValueError`: When providing invalid parameters
- `ConnectionError`: When firehose connection fails
- `OneSignalError`: When push notification delivery fails

Example error handling:
```python
try:
    processor.add_user_subscription(user_did, player_id)
except Exception as e:
    print(f"Error adding subscription: {e}")
```

## Environment Variables

Required environment variables for production use:
```bash
ONESIGNAL_REST_API_KEY=your_onesignal_rest_api_key
ONESIGNAL_APP_ID=your_onesignal_app_id
```

Optional environment variables:
```bash
# Enable dry-run mode (no actual notifications sent, useful for testing)
FIREHOSE_DRY_RUN=1
```

**Note**: The `--dry-run` CLI flag can also be used to enable dry-run mode without setting environment variables.

## OneSignal Notification Format

Notifications are sent in the following format:
```python
{
    'contents': {'en': 'notification text'},
    'include_player_ids': ['player_id1', 'player_id2'],
    'headings': {'en': 'Notification Title'},
    'url': 'https://bsky.app/profile/...'
}
```

## Best Practices

1. **Error Handling**
   ```python
   try:
       await processor.start()
   except Exception as e:
       logger.error(f"Firehose error: {e}")
       # Implement retry logic
   ```

2. **Batch Operations**
   ```python
   # Prefer batch operations for multiple accounts
   processor.batch_enable_follow_notifications(user_did, multiple_dids)
   ```

3. **Resource Cleanup**
   ```python
   # Always clean up when done
   processor.remove_user_subscription(user_did)
   ```
