import os
from dotenv import load_dotenv

# Load environment variables from .env file
print("Loading .env file...")
load_dotenv()

# Check if ONESIGNAL_REST_API_KEY is set
api_key = os.environ.get('ONESIGNAL_REST_API_KEY')
if api_key:
    print(f"ONESIGNAL_REST_API_KEY is set! Length: {len(api_key)}")
    # Print first and last few characters for verification
    print(f"Key starts with: {api_key[:10]}...")
    print(f"Key ends with: ...{api_key[-10:]}")
else:
    print("ERROR: ONESIGNAL_REST_API_KEY is not set!")
    print("Current environment variables:")
    for key, value in os.environ.items():
        if 'API' in key or 'KEY' in key or 'SECRET' in key:
            print(f"  {key}: {value[:5]}...")
        else:
            print(f"  {key}: {value}") 