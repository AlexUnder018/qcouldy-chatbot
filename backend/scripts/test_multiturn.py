#!/usr/bin/env python3
"""Test multi-turn conversation with Ollama."""
import asyncio
import httpx
import sys

BASE_URL = "http://localhost:8000"

async def send_and_wait(client, conv_id, text, headers):
    """Send a message and wait for response."""
    print(f"\n→ User: {text}")
    
    response = await client.post(
        f"/conversations/{conv_id}/messages",
        json={"text": text},
        headers=headers
    )
    message_id = response.json()["message_id"]
    
    # Poll for response
    for _ in range(30):
        await asyncio.sleep(1)
        response = await client.get(f"/messages/{message_id}", headers=headers)
        data = response.json()
        
        if data["status"] == "done":
            print(f"← Bot: {data['content']}")
            return True
        elif data["status"] == "failed":
            print(f"✗ Failed: {data.get('error')}")
            return False
    
    print("✗ Timeout")
    return False

async def main():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
        # Login
        email = "test_multiturn@example.com"
        password = "TestPassword123!"
        
        response = await client.post("/auth/login", json={"email": email, "password": password})
        if response.status_code != 200:
            response = await client.post("/auth/register", json={"email": email, "password": password})
            response = await client.post("/auth/login", json={"email": email, "password": password})
        
        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        
        # Create conversation
        response = await client.post("/conversations", json={"title": "Multi-turn Test"}, headers=headers)
        conv_id = response.json()["id"]
        print(f"Conversation: {conv_id}")
        
        # Multi-turn conversation
        success = True
        success &= await send_and_wait(client, conv_id, "Hello! What's your name?", headers)
        success &= await send_and_wait(client, conv_id, "What is 2+2?", headers)
        success &= await send_and_wait(client, conv_id, "What did I just ask you?", headers)
        success &= await send_and_wait(client, conv_id, "Tell me a short joke", headers)
        
        if success:
            print("\n✓ All messages succeeded!")
            sys.exit(0)
        else:
            print("\n✗ Some messages failed")
            sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
