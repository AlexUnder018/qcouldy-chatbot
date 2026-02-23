#!/usr/bin/env python3
"""Test end-to-end flow with Ollama."""
import asyncio
import httpx
import sys

BASE_URL = "http://localhost:8000"

async def main():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
        # 1. Register/Login
        email = "test_ollama@example.com"
        password = "TestPassword123!"
        print(f"1. Logging in as {email}...")
        
        response = await client.post("/auth/login", json={"email": email, "password": password})
        if response.status_code != 200:
            print("   User not found, registering...")
            reg_response = await client.post("/auth/register", json={"email": email, "password": password})
            if reg_response.status_code in (200, 201):
                print("   Registered successfully. Logging in...")
                response = await client.post("/auth/login", json={"email": email, "password": password})
            elif reg_response.status_code == 409:
                print("   User exists. Trying login again...")
                response = await client.post("/auth/login", json={"email": email, "password": password})

        if response.status_code != 200:
            print(f"   ✗ Login failed: {response.text}")
            sys.exit(1)

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("   ✓ Logged in successfully")

        # 2. Create Conversation
        print("\n2. Creating conversation...")
        response = await client.post("/conversations", json={"title": "Ollama Test"}, headers=headers)
        if response.status_code != 201:
            print(f"   ✗ Failed: {response.text}")
            sys.exit(1)
        
        conversation_id = response.json()["id"]
        print(f"   ✓ Conversation created: {conversation_id}")

        # 3. Send Message
        print("\n3. Sending message...")
        response = await client.post(
            f"/conversations/{conversation_id}/messages",
            json={"text": "What is 2+2? Answer in one short sentence."},
            headers=headers
        )
        if response.status_code != 201:
            print(f"   ✗ Failed: {response.text}")
            sys.exit(1)
            
        message_id = response.json()["message_id"]
        status = response.json()["status"]
        print(f"   ✓ Message sent. ID: {message_id}, Status: {status}")
        
        # 4. Poll for status
        print("\n4. Waiting for bot response...")
        for i in range(60):
            await asyncio.sleep(1)
            response = await client.get(f"/messages/{message_id}", headers=headers)
            if response.status_code != 200:
                print(f"   ✗ Get message failed: {response.text}")
                continue
                
            data = response.json()
            status = data["status"]
            
            if status == "done":
                print(f"   ✓ Status: {status}")
                print(f"   ✓ Provider: {data.get('provider', 'N/A')}")
                print(f"   ✓ Latency: {data.get('latency_ms', 'N/A')}ms")
                print(f"\n   Bot Response:\n   {data.get('content', 'N/A')}")
                print("\n✓ SUCCESS: Full flow working with Ollama!")
                sys.exit(0)
            elif status == "failed":
                print(f"   ✗ Status: {status}")
                print(f"   ✗ Error: {data.get('error', 'N/A')}")
                sys.exit(1)
            elif i % 5 == 0:
                print(f"   Status: {status} (waiting {i}s...)")
            
        print("   ✗ TIMEOUT: Message processing took too long")
        sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
