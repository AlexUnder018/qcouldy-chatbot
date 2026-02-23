# Real-Time Streaming Feature

## Overview

The AI ChatBot now supports **real-time streaming** of AI responses using Server-Sent Events (SSE). Instead of waiting 2-5 seconds for a complete response, users see text appear in real-time as the LLM generates it, providing a more responsive and engaging experience.

## Architecture

### Request Flow

```
Frontend                 API                      Ollama
   |                      |                         |
   |--POST /messages/----→|                         |
   |   stream             |                         |
   |                      |--Create messages in DB→|
   |                      |                         |
   |                      |--Search FAQ context-→ |
   |                      |                         |
   |                      |--POST /api/chat------→|
   |                      |   (stream=true)         |
   |                      |                         |
   |←--SSE: message_id---|←-----------------------|
   |←--SSE: content------|←--Stream chunks---------|
   |←--SSE: content------|                         |
   |←--SSE: content------|                         |
   |←--SSE: done---------|                         |
   |                      |                         |
   |                      |--Update message in DB→|
```

### Technology Stack

- **Backend**: FastAPI `StreamingResponse` with `text/event-stream` media type
- **LLM Provider**: Ollama streaming API (`stream=True` parameter)
- **Frontend**: Fetch API with `ReadableStream` + custom SSE parser
- **Format**: Server-Sent Events (SSE) - simple, standard, unidirectional

## Backend Implementation

### 1. OllamaProvider Streaming Method

**File**: `backend/providers/ollama_provider.py`

```python
async def generate_stream(
    self, 
    messages: list[dict[str, str]]
) -> AsyncGenerator[str, None]:
    """
    Stream AI response chunks as they're generated.
    
    Yields:
        str: Content chunks from the LLM
    """
    url = f"{self.base_url}/api/chat"
    payload = {
        "model": self.model,
        "messages": messages,
        "stream": True,  # Enable streaming
        "options": {"temperature": 0.7}
    }
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        async with client.stream("POST", url, json=payload) as response:
            response.raise_for_status()
            
            async for line in response.aiter_lines():
                if not line:
                    continue
                
                data = json.loads(line)
                
                # Check if streaming is complete
                if data.get("done", False):
                    break
                
                # Yield content chunk
                if "message" in data and "content" in data["message"]:
                    yield data["message"]["content"]
```

**Key Features**:
- Uses `httpx.stream()` for async HTTP streaming
- Parses JSON lines as they arrive
- Yields content chunks immediately
- Handles `done` flag to terminate stream
- 30s timeout (configurable)

### 2. API Streaming Endpoint

**File**: `backend/api/messages.py`

```python
@router.post("/conversations/{conversation_id}/messages/stream")
async def send_message_stream(
    conversation_id: UUID,
    body: SendMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Send a message and stream the AI response in real-time using SSE.
    
    SSE Event Types:
    - message_id: UUID of the assistant message
    - content: Text chunk from the LLM
    - done: Streaming complete (includes latency_ms)
    - error: Error occurred during streaming
    """
    
    async def event_stream():
        try:
            start_time = time.time()
            
            # 1. Create user message (done) and assistant message (empty)
            user_message = Message(...)
            assistant_message = Message(content="", status="processing")
            db.add_all([user_message, assistant_message])
            await db.commit()
            
            # 2. Send message_id event
            yield f"data: {json.dumps({'type': 'message_id', 'message_id': str(assistant_message.id)})}\n\n"
            
            # 3. Get conversation context (last 20 messages)
            context = await get_conversation_context(db, conversation_id)
            
            # 4. Search FAQ for relevant context
            faq_items = await FAQService.search_relevant(db, body.text, limit=3)
            faq_context = FAQService.format_context(faq_items)
            
            # 5. Build LLM messages with FAQ context
            system_prompt = "You are a helpful AI assistant."
            if faq_context:
                system_prompt += f"\n\n{faq_context}"
            
            llm_messages = [{"role": "system", "content": system_prompt}]
            llm_messages.extend(context)
            llm_messages.append({"role": "user", "content": body.text})
            
            # 6. Stream from Ollama
            provider = OllamaProvider()
            full_response = ""
            
            async for chunk in provider.generate_stream(llm_messages):
                full_response += chunk
                # Send content event
                yield f"data: {json.dumps({'type': 'content', 'content': chunk})}\n\n"
            
            # 7. Update message in DB
            latency_ms = int((time.time() - start_time) * 1000)
            assistant_message.content = full_response
            assistant_message.status = "done"
            assistant_message.latency_ms = latency_ms
            await db.commit()
            
            # 8. Send done event
            yield f"data: {json.dumps({'type': 'done', 'latency_ms': latency_ms})}\n\n"
            
        except Exception as e:
            logger.error(f"Streaming error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        }
    )
```

**Key Features**:
- Creates messages in DB before streaming
- Integrates FAQ search (RAG-lite)
- Streams chunks as they arrive from Ollama
- Updates DB with complete response when done
- Proper error handling with error events
- No-cache headers for immediate delivery

### 3. SSE Event Format

All events follow this structure:

```
data: {"type": "event_type", ...other_fields}\n\n
```

**Event Types**:

1. **message_id** - Sent first, contains the assistant message UUID
   ```json
   {"type": "message_id", "message_id": "uuid-here"}
   ```

2. **content** - Text chunk from the LLM (sent multiple times)
   ```json
   {"type": "content", "content": "chunk of text"}
   ```

3. **done** - Streaming complete, includes latency
   ```json
   {"type": "done", "latency_ms": 1234}
   ```

4. **error** - Error occurred during streaming
   ```json
   {"type": "error", "message": "error description"}
   ```

## Frontend Implementation

### 1. Streaming Utility

**File**: `frontend/src/lib/streaming.ts`

```typescript
export interface StreamEvent {
    type: "message_id" | "content" | "done" | "error";
    message_id?: string;
    content?: string;
    latency_ms?: number;
    message?: string;
}

export interface StreamCallbacks {
    onMessageId?: (messageId: string) => void;
    onContent?: (chunk: string) => void;
    onDone?: (latencyMs?: number) => void;
    onError?: (error: string) => void;
}

export async function sendMessageStream(
    conversationId: string,
    text: string,
    accessToken: string,
    callbacks: StreamCallbacks
): Promise<void> {
    const response = await fetch(
        `http://localhost:8000/conversations/${conversationId}/messages/stream`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${accessToken}`,
            },
            body: JSON.stringify({ text }),
        }
    );

    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
        throw new Error("No response body");
    }

    const decoder = new TextDecoder();
    let buffer = "";

    try {
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop() || "";

            for (const line of lines) {
                if (!line.startsWith("data: ")) continue;

                const dataStr = line.slice(6); // Remove "data: "
                const event: StreamEvent = JSON.parse(dataStr);

                switch (event.type) {
                    case "message_id":
                        callbacks.onMessageId?.(event.message_id!);
                        break;
                    case "content":
                        callbacks.onContent?.(event.content!);
                        break;
                    case "done":
                        callbacks.onDone?.(event.latency_ms);
                        break;
                    case "error":
                        callbacks.onError?.(event.message || "Unknown error");
                        break;
                }
            }
        }
    } finally {
        reader.releaseLock();
    }
}
```

**Key Features**:
- Uses Fetch API with `ReadableStream`
- Parses SSE format: `data: {...}\n\n`
- Callback-based API for each event type
- Proper cleanup with `releaseLock()`
- Buffer management for partial lines

### 2. ChatPage Integration

**File**: `frontend/src/pages/ChatPage.tsx`

```typescript
// State management
const [useStreaming, setUseStreaming] = useState(true);
const [isStreaming, setIsStreaming] = useState(false);
const [streamingContent, setStreamingContent] = useState("");

// Handle message send
const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const accessToken = localStorage.getItem("access_token");
    if (!text.trim() || !id || !accessToken) return;

    const messageText = text.trim();
    setText("");

    if (useStreaming) {
        // Streaming mode
        setIsStreaming(true);
        setStreamingContent("");

        try {
            await sendMessageStream(id, messageText, accessToken, {
                onMessageId: () => {
                    queryClient.invalidateQueries({ queryKey: ["conversation", id] });
                },
                onContent: (chunk) => {
                    setStreamingContent((prev) => prev + chunk);
                },
                onDone: () => {
                    setIsStreaming(false);
                    setStreamingContent("");
                    queryClient.invalidateQueries({ queryKey: ["conversation", id] });
                },
                onError: (error) => {
                    console.error("Streaming error:", error);
                    setIsStreaming(false);
                    setStreamingContent("");
                    queryClient.invalidateQueries({ queryKey: ["conversation", id] });
                },
            });
        } catch (error) {
            console.error("Failed to send streaming message:", error);
            setIsStreaming(false);
            setStreamingContent("");
        }
    } else {
        // Regular mode (fallback)
        sendMutation.mutate(messageText);
    }
};

// Render streaming message
{isStreaming && streamingContent && (
    <div className="flex gap-3 justify-start">
        <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center mt-1">
            <Bot className="h-4 w-4 text-primary animate-pulse" />
        </div>
        <div className="max-w-[75%] rounded-2xl px-4 py-3 bg-white dark:bg-slate-800 border shadow-sm">
            <p className="text-sm whitespace-pre-wrap">{streamingContent}</p>
            <div className="mt-2 flex items-center gap-2">
                <Badge variant="secondary">
                    <Zap className="h-3 w-3 mr-1" />
                    Streaming...
                </Badge>
            </div>
        </div>
    </div>
)}
```

**Key Features**:
- Toggle between streaming and regular mode
- Accumulates chunks in `streamingContent` state
- Shows streaming message with animated icon
- Auto-scrolls to bottom as content arrives
- Invalidates cache when done to refresh message list

### 3. UI Controls

**Streaming Toggle Button**:
```tsx
<Button
    type="button"
    variant={useStreaming ? "default" : "outline"}
    size="icon"
    onClick={() => setUseStreaming(!useStreaming)}
    title={useStreaming ? "Streaming enabled" : "Streaming disabled"}
>
    <Zap className="h-4 w-4" />
</Button>
```

- **Enabled** (default): Lightning icon highlighted
- **Disabled**: Outline button, falls back to regular Celery worker mode
- Located next to the Send button in the input area

## Testing

### Backend Test Script

**File**: `backend/scripts/test_streaming.py`

```bash
# Test with default message
docker compose exec api python /app/scripts/test_streaming.py

# Test with custom message
docker compose exec api python /app/scripts/test_streaming.py \
    --message "Tell me about stress management"

# Test with specific conversation
docker compose exec api python /app/scripts/test_streaming.py \
    --conversation uuid-here \
    --message "Follow-up question"
```

**Sample Output**:
```
✅ Created conversation: 9a4d2ae3-e66d-4ea3-b5a0-4e220f75ff66

📤 Sending message: 'Tell me about stress management'
================================================================================
📡 Streaming response:

🆔 Message ID: a620d227-78e1-4da5-8b8b-d8cb114e6a51

Stress management involves techniques or methods that help individuals deal with
 and cope with stressful situations effectively...
================================================================================
✅ Stream complete!
   Total tokens: 160
   Total chars: 1141
```

### Manual Testing

1. **Start services**:
   ```bash
   docker compose up -d
   ```

2. **Open frontend**: http://localhost:3000

3. **Login/Register** and create a conversation

4. **Send a message**:
   - With streaming enabled (default): Text appears in real-time
   - With streaming disabled: Shows "processing" status, then complete response

5. **Test FAQ integration**:
   - Send: "What is anxiety?" (should find relevant FAQ items)
   - Send: "Tell me about depression" (should inject FAQ context)

6. **Test error handling**:
   - Stop Ollama: `docker compose stop ollama`
   - Send a message: Should show error event
   - Restart: `docker compose start ollama`

## Performance Considerations

### Latency Comparison

| Mode | Time to First Token | Total Response Time | User Experience |
|------|---------------------|---------------------|-----------------|
| **Regular (Celery)** | 2-5 seconds | 2-5 seconds | Wait → Complete response |
| **Streaming** | ~300-500ms | 2-5 seconds | Immediate chunks → Progressive display |

**Key Insight**: While total generation time is the same, streaming provides **immediate feedback** and perceived performance improvement.

### Throughput

- **No significant overhead**: SSE is lightweight (plain text + JSON)
- **Connection management**: Each stream holds one HTTP connection
- **Scalability**: Same as regular mode, Ollama is the bottleneck

### Caching Behavior

- FAQ search still happens per request (not cached)
- Conversation context cached in Redis (120s TTL)
- Streaming bypasses Celery, so no Celery queue overhead
- DB writes happen after streaming complete (single update)

## Configuration

All settings use existing `.env` values:

```bash
# Ollama configuration (used for streaming)
OLLAMA_BASE_URL=http://ollama:11434
OLLAMA_MODEL=qwen2.5:1.5b

# No additional config needed for streaming
```

## Troubleshooting

### Issue: No chunks appearing in UI

**Symptoms**: Loading spinner, but no text

**Causes**:
1. Nginx buffering enabled
2. EventStream parsing failed
3. CORS issues

**Solutions**:
1. Check API response headers: `X-Accel-Buffering: no`
2. Check browser console for JS errors
3. Verify streaming endpoint URL matches API base URL

### Issue: Streaming stops mid-response

**Symptoms**: Partial response, no "done" event

**Causes**:
1. Ollama timeout (default 30s)
2. Network interruption
3. Client disconnected

**Solutions**:
1. Increase timeout in `OllamaProvider.generate_stream()`
2. Check Ollama logs: `docker compose logs ollama`
3. Add reconnection logic in frontend

### Issue: Complete response not saved to DB

**Symptoms**: streaming works, but message list doesn't update

**Causes**:
1. DB commit failed
2. Query invalidation not triggered
3. Frontend not refreshing

**Solutions**:
1. Check API logs for DB errors
2. Ensure `queryClient.invalidateQueries()` called in `onDone`
3. Verify message appears after manual page refresh

## Future Enhancements

### Potential Improvements

1. **Markdown Streaming**: Parse and render markdown as it arrives (current: plain text)
2. **Token-by-Token Animation**: Highlight individual tokens as they appear
3. **Abort Stream**: Add cancel button to stop generation mid-stream
4. **Stream Resume**: Reconnect on network error and continue from last chunk
5. **Typing Indicator Duration**: Show "thinking..." before first chunk arrives
6. **Stream Compression**: Use gzip for SSE events (low priority, already efficient)

### Known Limitations

1. **No Stream History**: Only current message streams, old messages load complete
2. **Single User Stream**: Each user can only stream one message at a time
3. **No Backpressure**: Frontend consumes chunks as fast as they arrive (not an issue for text)
4. **Memory**: Full response accumulated in memory before DB write (fine for chat messages)

## References

- [Server-Sent Events (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
- [FastAPI StreamingResponse](https://fastapi.tiangolo.com/advanced/custom-response/#streamingresponse)
- [Ollama API - Streaming](https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion)
- [Fetch API Streams](https://developer.mozilla.org/en-US/docs/Web/API/Streams_API/Using_readable_streams)

---

**Implementation Date**: January 2025  
**Sprint**: Post-Sprint 4 Enhancement  
**Status**: Production-Ready ✅
