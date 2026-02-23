#!/usr/bin/env python3
"""
Test script for streaming endpoint.
Demonstrates SSE message streaming from the API.
"""
import sys
import asyncio
import httpx
from typing import AsyncIterator


async def test_streaming(
    base_url: str = "http://localhost:8000",
    conversation_id: str = None,
    message: str = "Hello, how are you?"
) -> None:
    """
    Test the streaming endpoint by sending a message and displaying chunks.
    
    Args:
        base_url: API base URL
        conversation_id: Conversation ID (if None, will create new)
        message: Message to send
    """
    # Login first (or register if needed)
    async with httpx.AsyncClient() as client:
        # Default test user credentials
        email = "streaming_test@example.com"
        password = "Test123456!"
        
        # Try to login
        login_data = {"email": email, "password": password}
        login_resp = await client.post(f"{base_url}/auth/login", json=login_data)
        
        # If login fails, try to register
        if login_resp.status_code == 401:
            print(f"🔐 User not found, registering {email}...")
            reg_resp = await client.post(
                f"{base_url}/auth/register",
                json={"email": email, "password": password}
            )
            if reg_resp.status_code != 201:
                print(f"❌ Registration failed: {reg_resp.status_code}")
                print(reg_resp.text)
                return
            print(f"✅ Registered successfully")
            # Login again
            login_resp = await client.post(f"{base_url}/auth/login", json=login_data)
        
        if login_resp.status_code != 200:
            print(f"❌ Login failed: {login_resp.status_code}")
            print(login_resp.text)
            return
        
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create conversation if not provided
        if not conversation_id:
            conv_resp = await client.post(
                f"{base_url}/conversations",
                json={"title": "Streaming Test"},
                headers=headers
            )
            if conv_resp.status_code != 201:
                print(f"❌ Create conversation failed: {conv_resp.status_code}")
                print(conv_resp.text)
                return
            conversation_id = conv_resp.json()["id"]
            print(f"✅ Created conversation: {conversation_id}")
        
        # Test streaming endpoint
        print(f"\n📤 Sending message: '{message}'")
        print("=" * 80)
        
        async with client.stream(
            "POST",
            f"{base_url}/conversations/{conversation_id}/messages/stream",
            json={"text": message},  # Use "text" field, not "content"
            headers=headers,
            timeout=30.0
        ) as response:
            if response.status_code != 200:
                print(f"❌ Stream failed: {response.status_code}")
                text = await response.aread()
                print(text.decode())
                return
            
            print("📡 Streaming response:\n")
            message_id = None
            full_content = ""
            
            async for line in response.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                
                # Parse SSE format: "data: {json}\n\n"
                data_str = line[6:]  # Remove "data: " prefix
                
                try:
                    import json
                    data = json.loads(data_str)
                    event_type = data.get("type")
                    
                    if event_type == "message_id":
                        message_id = data["message_id"]
                        print(f"🆔 Message ID: {message_id}\n")
                    
                    elif event_type == "content":
                        chunk = data["content"]
                        full_content += chunk
                        print(chunk, end="", flush=True)
                    
                    elif event_type == "done":
                        print("\n")
                        print("=" * 80)
                        print(f"✅ Stream complete!")
                        print(f"   Total tokens: {len(full_content.split())}")
                        print(f"   Total chars: {len(full_content)}")
                        if data.get("latency_ms"):
                            print(f"   Latency: {data['latency_ms']}ms")
                    
                    elif event_type == "error":
                        print(f"\n❌ Error: {data.get('message', 'Unknown error')}")
                
                except json.JSONDecodeError as e:
                    print(f"\n⚠️  Failed to parse: {data_str[:100]}")
                    print(f"    Error: {e}")


async def main():
    """Main entry point."""
    import argparse
    parser = argparse.ArgumentParser(description="Test streaming endpoint")
    parser.add_argument(
        "--url",
        default="http://localhost:8000",
        help="API base URL"
    )
    parser.add_argument(
        "--conversation",
        help="Conversation ID (creates new if not provided)"
    )
    parser.add_argument(
        "--message",
        default="Tell me a short joke",
        help="Message to send"
    )
    
    args = parser.parse_args()
    
    try:
        await test_streaming(
            base_url=args.url,
            conversation_id=args.conversation,
            message=args.message
        )
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
