export interface TokenResponse {
    access_token: string;
    refresh_token: string;
    token_type: string;
}

export interface AccessTokenResponse {
    access_token: string;
    token_type: string;
}

export interface Conversation {
    id: string;
    owner_user_id: string;
    title: string | null;
    created_at: string;
}

export interface ConversationListResponse {
    items: Conversation[];
    total: number;
    page: number;
    limit: number;
}

export interface Message {
    id: string;
    conversation_id: string;
    role: "user" | "assistant";
    content: string;
    status: "queued" | "processing" | "done" | "failed";
    provider: string | null;
    latency_ms: number | null;
    error: string | null;
    created_at: string;
}

export interface ConversationDetail extends Conversation {
    messages: Message[];
}

export interface SendMessageResponse {
    message_id: string;
    status: string;
}
