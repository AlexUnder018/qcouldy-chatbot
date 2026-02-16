import asyncio
import httpx
import sys

BASE_URL = "http://localhost:8000"

async def main():
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        # 1. Register/Login
        email = "test_sprint2@example.com"
        password = "TestPassword123!"
        print(f"Logging in as {email}...")
        
        # Try login first
        response = await client.post("/auth/login", json={"email": email, "password": password})
        if response.status_code == 401 or response.status_code == 404:
            print("User not found or unauthorized, registering...")
            # Register
            reg_response = await client.post("/auth/register", json={"email": email, "password": password})
            if reg_response.status_code in (200, 201):
                 print("Registered successfully. Logging in...")
                 response = await client.post("/auth/login", json={"email": email, "password": password})
            elif reg_response.status_code == 409:
                 # Already exists? Try login again
                 print("User already exists (409). Logging in...")
                 response = await client.post("/auth/login", json={"email": email, "password": password})
            else:
                 print(f"Registration failed: {reg_response.text}")
                 sys.exit(1)

        if response.status_code != 200:
             print(f"Login failed: {response.text}")
             sys.exit(1)

        token = response.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("Logged in successfully.")

        # 2. Create Conversation
        print("Creating conversation...")
        response = await client.post("/conversations", json={"title": "Test Sprint 2"}, headers=headers)
        if response.status_code != 201:
            print(f"Create conversation failed: {response.text}")
            sys.exit(1)
        
        conversation_id = response.json()["id"]
        print(f"Conversation created: {conversation_id}")

        # 3. Send Message
        print("Sending message...")
        response = await client.post(f"/conversations/{conversation_id}/messages", json={"text": "Hello bot"}, headers=headers)
        if response.status_code != 201:
            print(f"Send message failed: {response.text}")
            sys.exit(1)
            
        message_id = response.json()["message_id"]
        status_resp = response.json()["status"]
        print(f"Message sent. ID: {message_id}, Status: {status_resp}")
        
        # 4. Poll for status
        print("Polling for status...")
        for _ in range(25):  # Poll for 25 seconds
            response = await client.get(f"/messages/{message_id}", headers=headers)
            if response.status_code != 200:
                print(f"Get message failed: {response.text}")
                continue
                
            data = response.json()
            status = data["status"]
            print(f"Status: {status}")
            
            if status == "done":
                print(f"Reply: {data.get('content')}")
                if "mock response generated after a delay" in data.get("content", ""):
                    print("SUCCESS: Received expected mock response.")
                    sys.exit(0)
                else:
                    print(f"FAILURE: Content does not match expected mock response. Got: {data.get('content')}")
                    sys.exit(1)
            elif status == "failed":
                print(f"FAILURE: Message processing failed. Error: {data.get('error')}")
                sys.exit(1)
                
            await asyncio.sleep(1)
            
        print("TIMEOUT: Message processing took too long.")
        sys.exit(1)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)
