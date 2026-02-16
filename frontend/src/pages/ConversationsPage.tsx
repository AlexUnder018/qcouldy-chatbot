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
        <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 dark:from-slate-950 dark:to-slate-900">
            {/* Header */}
            <header className="border-b bg-white/80 dark:bg-slate-900/80 backdrop-blur-sm sticky top-0 z-10">
                <div className="max-w-3xl mx-auto px-4 py-3 flex items-center justify-between">
                    <div className="flex items-center gap-2">
                        <MessageSquare className="h-5 w-5 text-primary" />
                        <h1 className="text-lg font-semibold">AI ChatBot</h1>
                    </div>
                    <Button variant="ghost" size="sm" onClick={logout}>
                        <LogOut className="h-4 w-4 mr-2" />
                        Logout
                    </Button>
                </div>
            </header>

            <main className="max-w-3xl mx-auto px-4 py-8">
                {/* Create conversation */}
                <Card className="mb-8">
                    <CardHeader>
                        <CardTitle className="text-lg">New Conversation</CardTitle>
                    </CardHeader>
                    <CardContent>
                        <form onSubmit={handleCreate} className="flex gap-2">
                            <Input
                                placeholder="Conversation title (optional)"
                                value={newTitle}
                                onChange={(e) => setNewTitle(e.target.value)}
                            />
                            <Button type="submit" disabled={createMutation.isPending}>
                                {createMutation.isPending ? (
                                    <Loader2 className="h-4 w-4 animate-spin" />
                                ) : (
                                    <Plus className="h-4 w-4" />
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
                    <div className="text-center py-12 text-muted-foreground">
                        <MessageSquare className="h-12 w-12 mx-auto mb-4 opacity-30" />
                        <p>No conversations yet. Create one to get started!</p>
                    </div>
                )}

                <div className="space-y-3">
                    {data?.items.map((conv) => (
                        <Card
                            key={conv.id}
                            className="hover:shadow-md transition-shadow cursor-pointer group"
                        >
                            <CardContent className="p-4 flex items-center justify-between">
                                <div
                                    className="flex-1 min-w-0"
                                    onClick={() => navigate(`/chat/${conv.id}`)}
                                >
                                    <h3 className="font-medium truncate">
                                        {conv.title || "Untitled Conversation"}
                                    </h3>
                                    <p className="text-xs text-muted-foreground mt-1">
                                        {new Date(conv.created_at).toLocaleDateString("en-US", {
                                            month: "short",
                                            day: "numeric",
                                            year: "numeric",
                                            hour: "2-digit",
                                            minute: "2-digit",
                                        })}
                                    </p>
                                </div>
                                <Button
                                    variant="ghost"
                                    size="icon"
                                    className="opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-destructive"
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
