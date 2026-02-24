#!/bin/bash
set -e

OLLAMA_BASE_URL="${OLLAMA_BASE_URL:-http://ollama:11434}"
OLLAMA_MODEL="${OLLAMA_MODEL:-qwen2.5:1.5b}"

python3 - <<EOF
import json
import sys
import time
import urllib.request
import urllib.error

base_url = "${OLLAMA_BASE_URL}"
model = "${OLLAMA_MODEL}"

# 1. Wait for Ollama to be ready
print("🔍 Checking Ollama availability...")
for attempt in range(1, 13):
    try:
        urllib.request.urlopen(f"{base_url}/api/tags", timeout=5)
        print("✓ Ollama is ready!")
        break
    except Exception:
        if attempt == 12:
            print("✗ Ollama did not become available in time. Check: docker compose logs ollama")
            sys.exit(1)
        print(f"  Waiting for Ollama... (attempt {attempt}/12)")
        time.sleep(5)

# 2. Pull the model
print(f"\n📥 Pulling model {model}...")
req = urllib.request.Request(
    f"{base_url}/api/pull",
    data=json.dumps({"name": model}).encode(),
    headers={"Content-Type": "application/json"},
    method="POST",
)
last_status = None
with urllib.request.urlopen(req, timeout=600) as resp:
    for raw_line in resp:
        try:
            obj = json.loads(raw_line)
            # Skip byte-count progress lines (they have "total"/"completed" keys)
            if "total" in obj:
                continue
            status = obj.get("status", "")
            if status and status != last_status:
                print(f"  {status}")
                last_status = status
        except Exception:
            pass
print("✓ Model pulled successfully!")

# 3. Test generation
print("\n🧪 Testing model generation...")
req = urllib.request.Request(
    f"{base_url}/api/generate",
    data=json.dumps({"model": model, "prompt": "Say hello in one sentence.", "stream": False}).encode(),
    headers={"Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(req, timeout=60) as resp:
    result = json.load(resp)
    response_text = result.get("response", "")

if response_text:
    print(response_text)
    print("✓ Model generation test successful!")
else:
    print("✗ Generation test failed. The model may not have loaded correctly.")
    sys.exit(1)

print("\n✅ Ollama setup complete!")
EOF