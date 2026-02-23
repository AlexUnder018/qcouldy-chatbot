/**
 * Utility for streaming AI responses using Server-Sent Events (SSE)
 */

export interface StreamEvent {
  type: 'message_id' | 'content' | 'done' | 'error';
  message_id?: string;
  content?: string;
  error?: string;
}

export interface StreamCallbacks {
  onMessageId?: (messageId: string) => void;
  onContent?: (chunk: string) => void;
  onDone?: (messageId: string) => void;
  onError?: (error: string) => void;
}

/**
 * Send a message with streaming response
 */
export async function sendMessageStream(
  conversationId: string,
  text: string,
  accessToken: string,
  callbacks: StreamCallbacks
): Promise<void> {
  const url = `${import.meta.env.VITE_API_URL || 'http://localhost:8000'}/api/conversations/${conversationId}/messages/stream`;
  
  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ text }),
  });

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  if (!response.body) {
    throw new Error('Response body is null');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      
      if (done) {
        break;
      }

      // Decode chunk and add to buffer
      buffer += decoder.decode(value, { stream: true });

      // Process complete SSE messages
      const lines = buffer.split('\n');
      buffer = lines.pop() || ''; // Keep incomplete line in buffer

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6); // Remove 'data: ' prefix
          
          try {
            const event: StreamEvent = JSON.parse(data);
            
            switch (event.type) {
              case 'message_id':
                if (event.message_id && callbacks.onMessageId) {
                  callbacks.onMessageId(event.message_id);
                }
                break;
              
              case 'content':
                if (event.content && callbacks.onContent) {
                  callbacks.onContent(event.content);
                }
                break;
              
              case 'done':
                if (event.message_id && callbacks.onDone) {
                  callbacks.onDone(event.message_id);
                }
                break;
              
              case 'error':
                if (event.error && callbacks.onError) {
                  callbacks.onError(event.error);
                }
                break;
            }
          } catch (e) {
            console.error('Failed to parse SSE event:', data, e);
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}
