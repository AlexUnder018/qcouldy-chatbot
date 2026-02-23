#!/usr/bin/env python3
"""Test script to verify Ollama is working."""
import sys
import httpx

OLLAMA_URL = "http://ollama:11434"

def test_ollama():
    """Test Ollama connection and generation."""
    print("Testing Ollama connection...")
    
    try:
        # Test health
        response = httpx.get(f"{OLLAMA_URL}/api/tags", timeout=5.0)
        response.raise_for_status()
        models = response.json().get("models", [])
        print(f"✓ Ollama is running. Available models: {len(models)}")
        for model in models:
            print(f"  - {model['name']}")
        
        # Test generation
        print("\nTesting generation...")
        payload = {
            "model": "qwen2.5:1.5b",
            "messages": [{"role": "user", "content": "Say hello in one sentence."}],
            "stream": False,
            "options": {"temperature": 0.7}
        }
        
        response = httpx.post(
            f"{OLLAMA_URL}/api/chat",
            json=payload,
            timeout=30.0
        )
        response.raise_for_status()
        result = response.json()
        
        answer = result.get("message", {}).get("content", "")
        print(f"✓ Generation successful!")
        print(f"Response: {answer}")
        
        return True
        
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

if __name__ == "__main__":
    success = test_ollama()
    sys.exit(0 if success else 1)
