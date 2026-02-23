import { useState, useRef, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { sendMessageStream } from "@/lib/streaming";
import type { ConversationDetail, Message, SendMessageResponse } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
    ArrowLeft,
    Send,
    Loader2,
    RefreshCw,
    Bot,
    User,
    Zap,
} from "lucide-react";

function StatusBadge({ status }: { status: Message["status"] }) {
    const map: Record<string, { label: string; variant: "default" | "secondary" | "destructive" | "outline" }> = {
        queued: { label: "Queued", variant: "outline" },
        processing: { label: "Processing…", variant: "secondary" },
        done: { label: "Done", variant: "default" },
        failed: { label: "Failed", variant: "destructive" },
    };
    const info = map[status] || { label: status, variant: "outline" as const };
    return <Badge variant={info.variant}>{info.label}</Badge>;
}

export default function ChatPage() {
    const { id } = useParams<{ id: string }>();
    const navigate = useNavigate();
    const queryClient = useQueryClient();
    const [text, setText] = useState("");
    const [useStreaming, setUseStreaming] = useState(true); // Enable streaming by default
    const [isStreaming, setIsStreaming] = useState(false);
    const [streamingContent, setStreamingContent] = useState("");
    const messagesEndRef = useRef<HTMLDivElement>(null);

    const { data, isLoading, error } = useQuery({
        queryKey: ["conversation", id],
        queryFn: async () => {
            const res = await api.get<ConversationDetail>(`/conversations/${id}`);
            return res.data;
        },
        refetchInterval: (query) => {
            const data = query.state.data;
            if (!data?.messages) return false;
            
            const hasPending = data.messages.some(
                (m: Message) => m.status === "queued" || m.status === "processing"
            );
            return hasPending ? 1000 : false;
        },
        refetchIntervalInBackground: true,
    });

    const sendMutation = useMutation({
        mutationFn: async (text: string) => {
            const res = await api.post<SendMessageResponse>(
                `/conversations/${id}/messages`,
                { text }
            );
            return res.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["conversation", id] });
            setText("");
        },
    });

    const retryMutation = useMutation({
        mutationFn: async (messageText: string) => {
            const res = await api.post<SendMessageResponse>(
                `/conversations/${id}/messages`,
                { text: messageText }
            );
            return res.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["conversation", id] });
        },
    });

    // Auto-scroll to bottom
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [data?.messages, streamingContent]);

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
                        // Invalidate to show the user message immediately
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

    // Find the user message before a failed assistant message for retry
    const findUserMessageBefore = (failedMsg: Message): string | null => {
        if (!data?.messages) return null;
        const idx = data.messages.findIndex((m) => m.id === failedMsg.id);
        for (let i = idx - 1; i >= 0; i--) {
            if (data.messages[i].role === "user") return data.messages[i].content;
        }
        return null;
    };

    return (
        <div className="h-screen flex flex-col bg-gradient-to-br from-slate-50 to-slate-100 dark:from-slate-950 dark:to-slate-900">
            {/* Header */}
            <header className="border-b bg-white/80 dark:bg-slate-900/80 backdrop-blur-sm flex-shrink-0">
                <div className="max-w-3xl mx-auto px-4 py-3 flex items-center gap-3">
                    <Button variant="ghost" size="icon" onClick={() => navigate("/")}>
                        <ArrowLeft className="h-4 w-4" />
                    </Button>
                    <h1 className="text-lg font-semibold truncate">
                        {data?.title || "Chat"}
                    </h1>
                </div>
            </header>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto">
                <div className="max-w-3xl mx-auto px-4 py-6 space-y-4">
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
                        <div className="text-center py-12 text-muted-foreground">
                            <Bot className="h-12 w-12 mx-auto mb-4 opacity-30" />
                            <p>Send a message to start the conversation!</p>
                        </div>
                    )}

                    {data?.messages.map((msg) => (
                        <div
                            key={msg.id}
                            className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                        >
                            {msg.role === "assistant" && (
                                <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center mt-1">
                                    <Bot className="h-4 w-4 text-primary" />
                                </div>
                            )}
                            <div
                                className={`max-w-[75%] rounded-2xl px-4 py-3 ${msg.role === "user"
                                        ? "bg-primary text-primary-foreground"
                                        : "bg-white dark:bg-slate-800 border shadow-sm"
                                    }`}
                            >
                                <p className="text-sm whitespace-pre-wrap">{msg.content || "…"}</p>
                                <div className="mt-2 flex items-center gap-2">
                                    {msg.role === "assistant" && msg.status !== "done" && (
                                        <StatusBadge status={msg.status} />
                                    )}
                                    {msg.status === "failed" && msg.error && (
                                        <span className="text-xs text-destructive">{msg.error}</span>
                                    )}
                                    {msg.status === "failed" && (
                                        <Button
                                            variant="ghost"
                                            size="sm"
                                            className="h-6 text-xs"
                                            onClick={() => {
                                                const userText = findUserMessageBefore(msg);
                                                if (userText) retryMutation.mutate(userText);
                                            }}
                                        >
                                            <RefreshCw className="h-3 w-3 mr-1" />
                                            Retry
                                        </Button>
                                    )}
                                    {msg.status === "processing" && (
                                        <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
                                    )}
                                </div>
                            </div>
                            {msg.role === "user" && (
                                <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary flex items-center justify-center mt-1">
                                    <User className="h-4 w-4 text-primary-foreground" />
                                </div>
                            )}
                        </div>
                    ))}

                    {/* Streaming message (in progress) */}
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

                    <div ref={messagesEndRef} />
                </div>
            </div>

            {/* Input */}
            <div className="border-t bg-white/80 dark:bg-slate-900/80 backdrop-blur-sm flex-shrink-0">
                <form
                    onSubmit={handleSend}
                    className="max-w-3xl mx-auto px-4 py-3"
                >
                    <div className="flex gap-2 items-center">
                        <Input
                            placeholder="Type a message..."
                            value={text}
                            onChange={(e) => setText(e.target.value)}
                            disabled={sendMutation.isPending}
                            className="flex-1"
                        />
                        <Button
                            type="button"
                            variant={useStreaming ? "default" : "outline"}
                            size="icon"
                            onClick={() => setUseStreaming(!useStreaming)}
                            title={useStreaming ? "Streaming enabled" : "Streaming disabled"}
                        >
                            <Zap className="h-4 w-4" />
                        </Button>
                        <Button
                            type="submit"
                            disabled={!text.trim() || sendMutation.isPending}
                        >
                            {sendMutation.isPending ? (
                                <Loader2 className="h-4 w-4 animate-spin" />
                            ) : (
                                <Send className="h-4 w-4" />
                            )}
                        </Button>
                    </div>
                </form>
            </div>
        </div>
    );
}
