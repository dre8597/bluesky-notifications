import os
from dotenv import load_dotenv

# Test environment variables
print("Testing environment variables...")
load_dotenv()
api_key = os.environ.get('ONESIGNAL_REST_API_KEY')
print(f"API Key found: {bool(api_key)}")
if api_key:
    print(f"API Key length: {len(api_key)}")

# Test helpers functions
print("\nTesting helper functions...")

def test_is_users_content():
    from main import _is_users_content
    
    # Test with string
    result1 = _is_users_content("did:plc:test123", "at://did:plc:test123/app.bsky.feed.post/1234")
    print(f"String test: {result1}")
    
    # Test with dictionary
    result2 = _is_users_content("did:plc:test123", {"uri": "at://did:plc:test123/app.bsky.feed.post/1234"})
    print(f"Dict test: {result2}")
    
    # Test with None
    result3 = _is_users_content("did:plc:test123", None)
    print(f"None test: {result3}")

def test_is_quoted():
    from main import _is_quote_of
    
    # Test normal case
    post_data = {
        "embed": {
            "$type": "app.bsky.embed.record",
            "record": {
                "author": {
                    "did": "did:plc:test123"
                }
            }
        }
    }
    result1 = _is_quote_of("did:plc:test123", post_data)
    print(f"Normal quote test: {result1}")
    
    # Test string author case
    post_data2 = {
        "embed": {
            "$type": "app.bsky.embed.record",
            "record": {
                "author": "did:plc:test123"
            }
        }
    }
    result2 = _is_quote_of("did:plc:test123", post_data2)
    print(f"String author test: {result2}")
    
    # Test bad data
    result3 = _is_quote_of("did:plc:test123", "not a dictionary")
    print(f"Bad data test: {result3}")

def test_is_reply():
    from main import _is_reply_to
    
    # Test normal case
    post_data = {
        "reply": {
            "parent": {
                "author": {
                    "did": "did:plc:test123"
                }
            }
        }
    }
    result1 = _is_reply_to("did:plc:test123", post_data)
    print(f"Normal reply test: {result1}")
    
    # Test string author case
    post_data2 = {
        "reply": {
            "parent": {
                "author": "did:plc:test123"
            }
        }
    }
    result2 = _is_reply_to("did:plc:test123", post_data2)
    print(f"String author test: {result2}")
    
    # Test bad data
    result3 = _is_reply_to("did:plc:test123", "not a dictionary")
    print(f"Bad data test: {result3}")

if __name__ == "__main__":
    print("Running tests...")
    test_is_users_content()
    print("")
    test_is_quoted()
    print("")
    test_is_reply()
    print("\nTests completed.") 