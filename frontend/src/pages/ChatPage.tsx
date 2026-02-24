import { useState, useRef, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { sendMessageStream } from "@/lib/streaming";
import type { ConversationDetail } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  ArrowLeft,
  Send,
  Loader2,
  Bot,
  User,
  Zap,
} from "lucide-react";

export default function ChatPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [text, setText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState("");
  const [streamingMessageId, setStreamingMessageId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["conversation", id],
    queryFn: async () => {
      const res = await api.get<ConversationDetail>(`/conversations/${id}`);
      return res.data;
    },
  });

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [data?.messages, streamingContent]);

  // Clear streaming UI once message is persisted in DB
  useEffect(() => {
    if (streamingMessageId && data?.messages) {
      const persistedMessage = data.messages.find(
        (msg) => msg.id === streamingMessageId && msg.content
      );
      if (persistedMessage) {
        // Message is now in DB with content, clear streaming UI
        setIsStreaming(false);
        setStreamingContent("");
        setStreamingMessageId(null);
      }
    }
  }, [streamingMessageId, data?.messages]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const accessToken = localStorage.getItem("access_token");
    if (!text.trim() || !id || !accessToken || isStreaming) return;

    const messageText = text.trim();
    setText("");
    setIsStreaming(true);
    setStreamingContent("");

    try {
      await sendMessageStream(id, messageText, accessToken, {
        onMessageId: (msgId) => {
          setStreamingMessageId(msgId);
          // Invalidate to show the user message immediately
          queryClient.invalidateQueries({ queryKey: ["conversation", id] });
        },
        onContent: (chunk) => {
          setStreamingContent((prev) => prev + chunk);
        },
        onDone: () => {
          // Keep streaming UI visible until message is persisted
          // The useEffect below will clear it once the message appears in query data
          queryClient.invalidateQueries({ queryKey: ["conversation", id] });
        },
        onError: (error) => {
          console.error("Streaming error:", error);
          setIsStreaming(false);
          setStreamingContent("");
          setStreamingMessageId(null);
          queryClient.invalidateQueries({ queryKey: ["conversation", id] });
        },
      });
    } catch (error) {
      console.error("Failed to send streaming message:", error);
      setIsStreaming(false);
      setStreamingContent("");
      setStreamingMessageId(null);
    }
  };

  return (
    <div className="h-screen flex flex-col bg-gradient-to-br from-slate-50 via-blue-50/30 to-slate-100 dark:from-slate-950 dark:via-blue-950/10 dark:to-slate-900">
      {/* Header */}
      <header className="border-b bg-white/90 dark:bg-slate-900/90 backdrop-blur-md shadow-sm flex-shrink-0">
        <div className="max-w-4xl mx-auto px-4 py-4 flex items-center gap-3">
          <Button variant="ghost" size="icon" onClick={() => navigate("/")} className="hover:bg-slate-100 dark:hover:bg-slate-800">
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div className="flex-1">
            <h1 className="text-lg font-semibold truncate text-slate-900 dark:text-slate-100">
              {data?.title || "Chat"}
            </h1>
            {data?.messages && data.messages.length > 0 && (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {data.messages.length} messages
              </p>
            )}
          </div>
        </div>
      </header>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto scrollbar-thin scrollbar-thumb-slate-300 dark:scrollbar-thumb-slate-700">
        <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
          {isLoading && (
            <div className="flex justify-center py-12">
              <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
            </div>
          )}

          {error && (
            <div className="rounded-md bg-destructive/10 p-4 text-sm text-destructive">
              Failed to load conversation
            </div>
          )}

          {data?.messages.length === 0 && !isLoading && (
            <div className="text-center py-16 text-muted-foreground">
              <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-primary/10 mb-4">
                <Bot className="h-8 w-8 text-primary" />
              </div>
              <h3 className="text-lg font-medium text-slate-900 dark:text-slate-100 mb-2">Start a conversation</h3>
              <p className="text-sm">Send a message to begin chatting with the AI assistant</p>
            </div>
          )}

          {data?.messages.map((msg) => {
            // Hide assistant messages with empty content (they're being streamed)
            if (msg.role === "assistant" && !msg.content) {
              return null;
            }
            
            return (
              <div
                key={msg.id}
                className={`flex gap-3 animate-in fade-in slide-in-from-bottom-2 duration-500 ${
                  msg.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {msg.role === "assistant" && (
                  <div className="flex-shrink-0 w-10 h-10 rounded-full bg-gradient-to-br from-primary/20 to-primary/10 flex items-center justify-center mt-1 ring-2 ring-primary/10">
                    <Bot className="h-5 w-5 text-primary" />
                  </div>
                )}
                <div
                  className={`max-w-[70%] rounded-2xl px-5 py-3 transition-all hover:shadow-md ${
                    msg.role === "user"
                      ? "bg-gradient-to-br from-primary to-primary/90 text-primary-foreground shadow-lg shadow-primary/20"
                      : "bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm"
                  }`}
                >
                  <p className="text-sm leading-relaxed whitespace-pre-wrap">
                    {msg.content}
                  </p>
                  <span className="text-[10px] opacity-50 mt-1 block">
                    {new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </span>
                </div>
                {msg.role === "user" && (
                  <div className="flex-shrink-0 w-10 h-10 rounded-full bg-gradient-to-br from-primary to-primary/80 flex items-center justify-center mt-1 shadow-lg shadow-primary/30">
                    <User className="h-5 w-5 text-primary-foreground" />
                  </div>
                )}
              </div>
            );
          })}

          {/* Streaming message (in progress) */}
          {isStreaming && (
            <div className="flex gap-3 justify-start animate-in fade-in slide-in-from-bottom-2 duration-300">
              <div className="flex-shrink-0 w-10 h-10 rounded-full bg-gradient-to-br from-primary/20 to-primary/10 flex items-center justify-center mt-1 ring-2 ring-primary/20 animate-pulse">
                <Bot className="h-5 w-5 text-primary" />
              </div>
              <div className="max-w-[70%] rounded-2xl px-5 py-3 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-md">
                <p className="text-sm leading-relaxed whitespace-pre-wrap min-h-[1.5rem]">
                  {streamingContent || (
                    <span className="inline-flex items-center gap-1 text-slate-400">
                      <span className="animate-bounce" style={{ animationDelay: '0ms' }}>●</span>
                      <span className="animate-bounce" style={{ animationDelay: '150ms' }}>●</span>
                      <span className="animate-bounce" style={{ animationDelay: '300ms' }}>●</span>
                    </span>
                  )}
                </p>
                <div className="mt-3 flex items-center gap-2">
                  <Badge variant="secondary" className="text-xs">
                    <Zap className="h-3 w-3 mr-1 animate-pulse" />
                    Generating...
                  </Badge>
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* Input */}
      <div className="border-t bg-white/90 dark:bg-slate-900/90 backdrop-blur-md shadow-lg flex-shrink-0">
        <form onSubmit={handleSend} className="max-w-4xl mx-auto px-4 py-4">
          <div className="flex gap-3 items-end">
            <div className="flex-1">
              <Input
                placeholder="Type your message here..."
                value={text}
                onChange={(e) => setText(e.target.value)}
                disabled={isStreaming}
                className="h-12 text-base border-slate-300 dark:border-slate-600 focus-visible:ring-primary shadow-sm"
              />
            </div>
            <Button
              type="submit"
              disabled={!text.trim() || isStreaming}
              size="lg"
              className="h-12 px-6 shadow-lg hover:shadow-xl transition-all"
            >
              {isStreaming ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : (
                <>
                  <Send className="h-5 w-5 mr-2" />
                  Send
                </>
              )}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
