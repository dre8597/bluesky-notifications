# Bluesky Notifications Service

## Overview
The Bluesky Notifications Service is a real-time notification system that monitors the Bluesky firehose for relevant events and delivers push notifications to users through OneSignal. The service is designed to be efficient, scalable, and highly customizable.

## Core Features

### 1. Real-time Event Processing
- Connects to the Bluesky firehose stream
- Processes posts, replies, and mentions in real-time
- Efficiently filters relevant content for each user

### 2. Smart Notification Management
- **User Subscriptions**: Manages user preferences and OneSignal player IDs
- **Follow Notifications**: Allows users to receive notifications from specific accounts
- **Mention & Reply Tracking**: Automatically notifies users of direct interactions

### 3. Advanced Filtering Options
- **Temporary Muting**: Users can mute notifications for specified durations
- **Time Windows**: Set preferred notification hours with timezone support
- **Batch Operations**: Efficiently manage multiple follow notifications at once

## Architecture

### Components
1. **FirehoseProcessor**
   - Main service class handling the Bluesky firehose connection
   - Manages user subscriptions and preferences
   - Processes and filters notifications

2. **OneSignal Integration**
   - Handles push notification delivery
   - Supports targeted notifications to specific users
   - Manages notification content and routing

### Data Structures
1. **User Subscriptions** (Multi-Device Support)
   ```python
   # Maps user DIDs to sets of OneSignal player IDs (supports multiple devices per user)
   self.subscribed_users = {
       "user_did": set(["player_id_1", "player_id_2"])
   }
   
   # Reverse mapping: device to users (supports multiple accounts per device)
   self.device_users = {
       "player_id": set(["user_did_1", "user_did_2"])
   }
   ```

2. **Follow Notifications**
   ```python
   self.follow_notifications = {
       "user_did": set(["followed_did1", "followed_did2"])
   }
   ```

3. **Mute Settings**
   ```python
   self.muted_notifications = {
       "user_did": {
           "until": datetime,
           "muted_dids": set(["muted_did1", "muted_did2"])
       }
   }
   ```

4. **Time Preferences**
   ```python
   self.time_preferences = {
       "user_did": {
           "start_hour": 9,
           "end_hour": 22,
           "timezone": "America/New_York"
       }
   }
   ```

## Usage Examples

### Basic Setup
```python
processor = FirehoseProcessor()
await processor.start()
```

### Managing User Subscriptions
```python
# Enable notifications
processor.add_user_subscription(
    user_did="did:plc:user123",
    player_id="onesingal-id-123",
    timezone="America/New_York"
)

# Disable notifications
processor.remove_user_subscription(user_did="did:plc:user123")
```

### Follow Notifications
```python
# Enable notifications for multiple accounts
processor.batch_enable_follow_notifications(
    user_did="did:plc:user123",
    followed_dids=["did:plc:account1", "did:plc:account2"]
)

# Disable notifications for specific accounts
processor.batch_disable_follow_notifications(
    user_did="did:plc:user123",
    followed_dids=["did:plc:account1"]
)
```

### Notification Controls
```python
# Mute notifications for 30 minutes
processor.mute_notifications(
    user_did="did:plc:user123",
    duration_minutes=30
)

# Set notification hours
processor.set_notification_hours(
    user_did="did:plc:user123",
    start_hour=9,
    end_hour=22,
    timezone="America/New_York"
)
```

## Best Practices

1. **Error Handling**
   - All operations include proper error handling
   - Failed notifications are logged but don't block the service
   - Automatic cleanup of expired mutes and invalid subscriptions

2. **Performance**
   - Use batch operations for managing multiple follows
   - Efficient set operations for quick lookups
   - Smart filtering before sending notifications

3. **User Experience**
   - Respect user preferences and time windows
   - Clear feedback on notification status
   - Flexible muting options

## Configuration

The service requires the following environment variables for production use:
- `ONESIGNAL_REST_API_KEY`: Your OneSignal REST API key
- `ONESIGNAL_APP_ID`: Your OneSignal application ID

Optional environment variables:
- `FIREHOSE_DRY_RUN`: Set to `1` or `true` to run without sending notifications (useful for testing)

**Dry-Run Mode**: You can also use the `--dry-run` CLI flag to test the service without OneSignal credentials:
```bash
python -m functions.firehose.main --dry-run
```

## Monitoring and Maintenance

1. **Logging**
   - All major operations are logged
   - Error tracking for failed notifications
   - User preference changes are recorded

2. **Health Checks**
   - Firehose connection status
   - OneSignal service availability
   - User subscription status

3. **Cleanup Tasks**
   - Automatic removal of expired mutes
   - Cleanup of invalid subscriptions
   - Regular validation of user preferences
