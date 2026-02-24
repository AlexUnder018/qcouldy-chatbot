import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";
import { sendMessageStream } from "@/lib/streaming";
import type { ConversationListResponse, ConversationDetail } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import MarkdownMessage from "@/components/MarkdownMessage";
import {
  MessageSquare,
  Plus,
  Trash2,
  LogOut,
  Loader2,
  Bot,
  User,
  Zap,
  Send,
  Menu,
  X,
  UserCircle,
} from "lucide-react";
import { useRef, useEffect } from "react";

export default function MainLayout() {
  const { id } = useParams<{ id?: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(window.innerWidth >= 1024);
  const [text, setText] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState("");
  const [streamingMessageId, setStreamingMessageId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Fetch conversations list
  const { data: conversations, isLoading: conversationsLoading } = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const res = await api.get<ConversationListResponse>("/conversations?limit=50");
      return res.data;
    },
  });

  // Fetch current conversation if id exists
  const { data: currentConversation, isLoading: chatLoading } = useQuery({
    queryKey: ["conversation", id],
    queryFn: async () => {
      if (!id) return null;
      const res = await api.get<ConversationDetail>(`/conversations/${id}`);
      return res.data;
    },
    enabled: !!id,
  });

  // Create new conversation
  const createMutation = useMutation({
    mutationFn: async (title: string) => {
      const res = await api.post("/conversations", {
        title: title || null,
      });
      return res.data;
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
      navigate(`/chat/${data.id}`);
    },
  });

  // Delete conversation
  const deleteMutation = useMutation({
    mutationFn: async (conversationId: string) => {
      await api.delete(`/conversations/${conversationId}`);
    },
    onSuccess: (_, deletedId) => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
      if (id === deletedId) {
        navigate("/");
      }
    },
  });

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [currentConversation?.messages, streamingContent]);

  // Clear streaming UI once message is persisted in DB
  useEffect(() => {
    if (streamingMessageId && currentConversation?.messages) {
      const persistedMessage = currentConversation.messages.find(
        (msg) => msg.id === streamingMessageId && msg.content
      );
      if (persistedMessage) {
        // Schedule state updates to avoid cascading renders
        Promise.resolve().then(() => {
          setIsStreaming(false);
          setStreamingContent("");
          setStreamingMessageId(null);
        });
      }
    }
  }, [streamingMessageId, currentConversation?.messages]);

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
          queryClient.invalidateQueries({ queryKey: ["conversation", id] });
        },
        onContent: (chunk) => {
          setStreamingContent((prev) => prev + chunk);
        },
        onDone: () => {
          queryClient.invalidateQueries({ queryKey: ["conversation", id] });
          // Also refresh conversations list to update the auto-generated title
          queryClient.invalidateQueries({ queryKey: ["conversations"] });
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

  const handleNewChat = () => {
    navigate("/");
    setText("");
    setStreamingContent("");
    setIsStreaming(false);
    // Close sidebar on mobile
    if (window.innerWidth < 1024) {
      setSidebarOpen(false);
    }
  };

  const handleSelectConversation = (convId: string) => {
    navigate(`/chat/${convId}`);
    // Close sidebar on mobile
    if (window.innerWidth < 1024) {
      setSidebarOpen(false);
    }
  };

  return (
    <div className="h-screen flex bg-gradient-to-br from-slate-50 via-blue-50/30 to-slate-100 dark:from-slate-950 dark:via-blue-950/10 dark:to-slate-900 relative">
      {/* Sidebar Overlay (Mobile) */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <div
        className={`${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        } fixed lg:relative z-50 lg:z-0 h-full w-80 transition-transform duration-300 border-r bg-white/95 dark:bg-slate-900/95 backdrop-blur-md shadow-2xl lg:shadow-lg flex flex-col`}
      >
        {/* Sidebar Header */}
        <div className="p-4 border-b flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-primary to-primary/80 flex items-center justify-center shadow-lg shadow-primary/30">
              <MessageSquare className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-slate-900 dark:text-slate-100">ChatBot</h1>
              <p className="text-[10px] text-slate-500 dark:text-slate-400">Powered by Ollama</p>
            </div>
          </div>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        {/* New Chat Button */}
        <div className="p-3 border-b">
          <Button
            onClick={handleNewChat}
            className="w-full justify-start gap-2 shadow-md"
            variant={!id ? "default" : "outline"}
          >
            <Plus className="h-4 w-4" />
            New Chat
          </Button>
        </div>

        {/* Conversations List */}
        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          {conversationsLoading && (
            <div className="flex justify-center py-8">
              <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
            </div>
          )}

          {conversations?.items.map((conv) => (
            <div
              key={conv.id}
              className={`group relative rounded-lg p-3 cursor-pointer transition-all hover:bg-slate-100 dark:hover:bg-slate-800 ${
                id === conv.id ? "bg-slate-100 dark:bg-slate-800 border-2 border-primary/30" : "border border-transparent"
              }`}
              onClick={() => handleSelectConversation(conv.id)}
            >
              <div className="flex items-center gap-2">
                <MessageSquare className={`h-4 w-4 flex-shrink-0 ${id === conv.id ? "text-primary" : "text-slate-400"}`} />
                <span className="text-sm font-medium truncate flex-1">
                  {conv.title || "Untitled Chat"}
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-6 w-6 text-slate-400 hover:text-destructive hover:bg-destructive/10 transition-colors"
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteMutation.mutate(conv.id);
                  }}
                >
                  <Trash2 className="h-3 w-3" />
                </Button>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 ml-6">
                {new Date(conv.created_at).toLocaleDateString()}
              </p>
            </div>
          ))}

          {conversations?.items.length === 0 && !conversationsLoading && (
            <div className="text-center py-8 text-slate-500 dark:text-slate-400">
              <MessageSquare className="h-8 w-8 mx-auto mb-2 opacity-30" />
              <p className="text-sm">No conversations yet</p>
            </div>
          )}
        </div>

        {/* Sidebar Footer */}
        <div className="p-3 border-t space-y-2">
          <Button
            variant="outline"
            className="w-full justify-start gap-2"
            disabled
          >
            <UserCircle className="h-4 w-4" />
            Profile (Coming Soon)
          </Button>
          <Button
            variant="ghost"
            className="w-full justify-start gap-2 hover:bg-destructive/10 hover:text-destructive"
            onClick={logout}
          >
            <LogOut className="h-4 w-4" />
            Logout
          </Button>
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top Bar */}
        <header className="border-b bg-white/90 dark:bg-slate-900/90 backdrop-blur-md shadow-sm flex-shrink-0">
          <div className="px-4 py-4 flex items-center gap-3">
            {!sidebarOpen && (
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setSidebarOpen(true)}
                className="lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </Button>
            )}
            <div className="flex-1">
              {id ? (
                <>
                  <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
                    {currentConversation?.title || "Chat"}
                  </h1>
                  {currentConversation?.messages && currentConversation.messages.length > 0 && (
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {currentConversation.messages.length} messages
                    </p>
                  )}
                </>
              ) : (
                <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
                  New Chat
                </h1>
              )}
            </div>
          </div>
        </header>

        {/* Messages Area */}
        <div className="flex-1 overflow-y-auto scrollbar-thin scrollbar-thumb-slate-300 dark:scrollbar-thumb-slate-700">
          <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
            {!id && !chatLoading && (
              <div className="text-center py-16">
                <div className="inline-flex items-center justify-center w-20 h-20 rounded-full bg-gradient-to-br from-primary/20 to-primary/10 mb-6 ring-4 ring-primary/10">
                  <Bot className="h-10 w-10 text-primary" />
                </div>
                <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-100 mb-3">
                  Start a New Conversation
                </h2>
                <p className="text-slate-600 dark:text-slate-400 mb-6 max-w-md mx-auto">
                  Create a new chat to begin talking with the AI assistant. Your conversations will be saved in the sidebar.
                </p>
                <Button
                  onClick={() => createMutation.mutate("")}
                  disabled={createMutation.isPending}
                  size="lg"
                  className="shadow-lg"
                >
                  {createMutation.isPending ? (
                    <Loader2 className="h-5 w-5 animate-spin mr-2" />
                  ) : (
                    <Plus className="h-5 w-5 mr-2" />
                  )}
                  Create New Chat
                </Button>
              </div>
            )}

            {chatLoading && id && (
              <div className="flex justify-center py-12">
                <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
              </div>
            )}

            {id && currentConversation?.messages.length === 0 && !chatLoading && (
              <div className="text-center py-16 text-muted-foreground">
                <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-primary/10 mb-4">
                  <Bot className="h-8 w-8 text-primary" />
                </div>
                <h3 className="text-lg font-medium text-slate-900 dark:text-slate-100 mb-2">Start a conversation</h3>
                <p className="text-sm">Send a message to begin chatting with the AI assistant</p>
              </div>
            )}

            {currentConversation?.messages.map((msg) => {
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
                    <div className="text-sm leading-relaxed">
                      <MarkdownMessage content={msg.content} isUser={msg.role === "user"} />
                    </div>
                    <span className="text-[10px] opacity-50 mt-2 block">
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

            {isStreaming && (
              <div className="flex gap-3 justify-start animate-in fade-in slide-in-from-bottom-2 duration-300">
                <div className="flex-shrink-0 w-10 h-10 rounded-full bg-gradient-to-br from-primary/20 to-primary/10 flex items-center justify-center mt-1 ring-2 ring-primary/20 animate-pulse">
                  <Bot className="h-5 w-5 text-primary" />
                </div>
                <div className="max-w-[70%] rounded-2xl px-5 py-3 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-md">
                  <div className="text-sm leading-relaxed min-h-6">
                    {streamingContent ? (
                      <MarkdownMessage content={streamingContent} />
                    ) : (
                      <span className="inline-flex items-center gap-1 text-slate-400">
                        <span className="animate-bounce" style={{ animationDelay: '0ms' }}>●</span>
                        <span className="animate-bounce" style={{ animationDelay: '150ms' }}>●</span>
                        <span className="animate-bounce" style={{ animationDelay: '300ms' }}>●</span>
                      </span>
                    )}
                  </div>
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

        {/* Input Area */}
        <div className="border-t bg-white/90 dark:bg-slate-900/90 backdrop-blur-md shadow-lg flex-shrink-0">
          <form onSubmit={handleSend} className="max-w-4xl mx-auto px-4 py-4">
            <div className="flex gap-3 items-end">
              <div className="flex-1">
                <Input
                  placeholder={id ? "Type your message here..." : "Create a chat first to start messaging"}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  disabled={isStreaming || !id}
                  className="h-12 text-base border-slate-300 dark:border-slate-600 focus-visible:ring-primary shadow-sm"
                />
              </div>
              <Button
                type="submit"
                disabled={!text.trim() || isStreaming || !id}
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
    </div>
  );
}
