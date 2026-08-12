import asyncio
import websockets
import json
import sys

async def test_connection():
    uri = "ws://localhost:8000/ws/dashboard"
    print(f"Connecting to {uri}...")
    try:
        async with websockets.connect(uri) as websocket:
            print("SUCCESS: Connected to Controller WebSocket.")
            print("Listening for messages (Ctrl+C to stop)...")
            
            async for message in websocket:
                data = json.loads(message)
                print(f"Received: {data['type']} | Size: {len(message)} bytes")
                if data['type'] == 'init':
                    print(f"-> Devices: {len(data['data']['devices'])}")
                
    except Exception as e:
        print(f"\nERROR: Connection failed or dropped: {e}")

if __name__ == "__main__":
    try:
        asyncio.run(test_connection())
    except KeyboardInterrupt:
        print("\nTest stopped.")
