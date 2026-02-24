import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";
import type { ConversationListResponse } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
    Card,
    CardHeader,
    CardTitle,
    CardContent,
} from "@/components/ui/card";
import {
    MessageSquare,
    Plus,
    Trash2,
    LogOut,
    Loader2,
} from "lucide-react";

export default function ConversationsPage() {
    const [newTitle, setNewTitle] = useState("");
    const { logout } = useAuth();
    const navigate = useNavigate();
    const queryClient = useQueryClient();

    const { data, isLoading, error } = useQuery({
        queryKey: ["conversations"],
        queryFn: async () => {
            const res = await api.get<ConversationListResponse>(
                "/conversations?limit=50"
            );
            return res.data;
        },
    });

    const createMutation = useMutation({
        mutationFn: async (title: string) => {
            const res = await api.post("/conversations", {
                title: title || null,
            });
            return res.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["conversations"] });
            setNewTitle("");
        },
    });

    const deleteMutation = useMutation({
        mutationFn: async (id: string) => {
            await api.delete(`/conversations/${id}`);
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["conversations"] });
        },
    });

    const handleCreate = (e: React.FormEvent) => {
        e.preventDefault();
        createMutation.mutate(newTitle);
    };

    return (
        <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50/30 to-slate-100 dark:from-slate-950 dark:via-blue-950/10 dark:to-slate-900">
            {/* Header */}
            <header className="border-b bg-white/90 dark:bg-slate-900/90 backdrop-blur-md shadow-sm sticky top-0 z-10">
                <div className="max-w-4xl mx-auto px-4 py-4 flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-primary to-primary/80 flex items-center justify-center shadow-lg shadow-primary/30">
                            <MessageSquare className="h-5 w-5 text-white" />
                        </div>
                        <div>
                            <h1 className="text-xl font-bold text-slate-900 dark:text-slate-100">AI ChatBot</h1>
                            <p className="text-xs text-slate-500 dark:text-slate-400">Powered by Ollama</p>
                        </div>
                    </div>
                    <Button variant="ghost" size="sm" onClick={logout} className="hover:bg-destructive/10 hover:text-destructive">
                        <LogOut className="h-4 w-4 mr-2" />
                        Logout
                    </Button>
                </div>
            </header>

            <main className="max-w-4xl mx-auto px-4 py-8">
                {/* Create conversation */}
                <Card className="mb-8 border-2 border-primary/20 shadow-lg hover:shadow-xl transition-shadow">
                    <CardHeader className="pb-4">
                        <CardTitle className="text-xl flex items-center gap-2">
                            <Plus className="h-5 w-5 text-primary" />
                            Start New Conversation
                        </CardTitle>
                    </CardHeader>
                    <CardContent>
                        <form onSubmit={handleCreate} className="flex gap-3">
                            <Input
                                placeholder="Enter conversation title (optional)..."
                                value={newTitle}
                                onChange={(e) => setNewTitle(e.target.value)}
                                className="h-11 border-slate-300 dark:border-slate-600 focus-visible:ring-primary shadow-sm"
                            />
                            <Button type="submit" disabled={createMutation.isPending} size="lg" className="px-6 shadow-lg hover:shadow-xl transition-all">
                                {createMutation.isPending ? (
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                ) : (
                                    <>
                                        <Plus className="h-4 w-4 mr-2" />
                                        Create
                                    </>
                                )}
                                <span className="ml-2">Create</span>
                            </Button>
                        </form>
                    </CardContent>
                </Card>

                {/* Conversations list */}
                {isLoading && (
                    <div className="flex justify-center py-12">
                        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
                    </div>
                )}

                {error && (
                    <div className="rounded-md bg-destructive/10 p-4 text-sm text-destructive">
                        Failed to load conversations
                    </div>
                )}

                {data && data.items.length === 0 && (
                    <div className="text-center py-16 text-muted-foreground">
                        <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-primary/10 mb-4">
                            <MessageSquare className="h-8 w-8 text-primary" />
                        </div>
                        <h3 className="text-lg font-medium text-slate-900 dark:text-slate-100 mb-2">No conversations yet</h3>
                        <p className="text-sm">Create your first conversation to start chatting!</p>
                    </div>
                )}

                <div className="space-y-4">
                    {data?.items.map((conv) => (
                        <Card
                            key={conv.id}
                            className="hover:shadow-lg hover:border-primary/30 transition-all duration-200 cursor-pointer group border-2"
                        >
                            <CardContent className="p-5 flex items-center justify-between">
                                <div
                                    className="flex-1 min-w-0 flex items-center gap-4"
                                    onClick={() => navigate(`/chat/${conv.id}`)}
                                >
                                    <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-primary/20 to-primary/10 flex items-center justify-center ring-2 ring-primary/10 group-hover:ring-primary/30 transition-all">
                                        <MessageSquare className="h-6 w-6 text-primary" />
                                    </div>
                                    <div className="flex-1 min-w-0">
                                        <h3 className="font-semibold text-base truncate text-slate-900 dark:text-slate-100 group-hover:text-primary transition-colors">
                                            {conv.title || "Untitled Conversation"}
                                        </h3>
                                        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 flex items-center gap-2">
                                            <span>
                                                {new Date(conv.created_at).toLocaleDateString("en-US", {
                                                    month: "short",
                                                    day: "numeric",
                                                    year: "numeric",
                                                })}
                                            </span>
                                            <span>•</span>
                                            <span>
                                                {new Date(conv.created_at).toLocaleTimeString("en-US", {
                                                    hour: "2-digit",
                                                    minute: "2-digit",
                                                })}
                                            </span>
                                        </p>
                                    </div>
                                </div>
                                <Button
                                    variant="ghost"
                                    size="icon"
                                    className="opacity-0 group-hover:opacity-100 transition-all text-slate-400 hover:text-destructive hover:bg-destructive/10"
                                    onClick={(e) => {
                                        e.stopPropagation();
                                        deleteMutation.mutate(conv.id);
                                    }}
                                >
                                    <Trash2 className="h-4 w-4" />
                                </Button>
                            </CardContent>
                        </Card>
                    ))}
                </div>
            </main>
        </div>
    );
}
