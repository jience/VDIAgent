import { useState, useEffect, useRef, useCallback } from 'react';

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  messageId?: string;
}

type ConnectionState = 'idle' | 'connecting' | 'connected' | 'reconnecting' | 'recovered';

const deriveSessionTitle = (text: string) => {
  const normalized = text.replace(/\s+/g, ' ').trim();
  if (!normalized) {
    return '';
  }

  if (normalized.length <= 32) {
    return normalized;
  }

  return `${normalized.slice(0, 32).trimEnd()}...`;
};

const mergeAssistantContent = (currentContent: string, incomingContent: string) => {
  if (!currentContent) {
    return incomingContent;
  }

  if (incomingContent.startsWith(currentContent)) {
    return incomingContent;
  }

  if (currentContent.endsWith(incomingContent)) {
    return currentContent;
  }

  return currentContent + incomingContent;
};

export const useChat = (
  threadId: string | null,
  token: string | null,
  onThreadTitleChange?: (threadId: string, title: string) => void,
) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [connectionState, setConnectionState] = useState<ConnectionState>('idle');
  const ws = useRef<WebSocket | null>(null);
  const reconnectTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const recoveredTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeThreadRef = useRef<string | null>(threadId);
  const pendingAssistantRef = useRef<{ threadId: string; messageId: string } | null>(null);
  const hasConnectedOnceRef = useRef(false);
  const intentionalCloseRef = useRef(false);
  const autoTitleRequestedRef = useRef<string | null>(null);

  const clearRecoveredTimeout = () => {
    if (recoveredTimeout.current) {
      clearTimeout(recoveredTimeout.current);
      recoveredTimeout.current = null;
    }
  };

  const loadHistory = useCallback(async (historyThreadId?: string | null) => {
    const targetThreadId = historyThreadId ?? threadId;
    if (!targetThreadId || !token) return;

    setIsLoadingHistory(true);
    try {
      const response = await fetch(`/api/v1/history/${targetThreadId}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (response.ok) {
        const history = await response.json();
        if (activeThreadRef.current === targetThreadId) {
          setMessages(history);
          pendingAssistantRef.current = null;
        }
      }
    } catch (error) {
      console.error('Failed to load history:', error);
    } finally {
      if (activeThreadRef.current === targetThreadId) {
        setIsLoadingHistory(false);
      }
    }
  }, [threadId, token]);

  const connect = useCallback(() => {
    if (!threadId || !token) {
      setConnectionState('idle');
      return;
    }

    // Clear any existing connection
    if (ws.current) {
      intentionalCloseRef.current = true;
      ws.current.close();
    }
    clearRecoveredTimeout();
    setConnectionState(hasConnectedOnceRef.current ? 'reconnecting' : 'connecting');

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host || 'localhost:8000';
    // Support both local dev (localhost:8000) and production (same host)
    const wsHost = host.includes('localhost') ? 'localhost:8000' : host;
    
    try {
      const socket = new WebSocket(`${protocol}//${wsHost}/ws/chat?token=${token}`);

      socket.onopen = () => {
        console.log('WebSocket Connected');
        setIsConnected(true);
        if (hasConnectedOnceRef.current) {
          setConnectionState('recovered');
          clearRecoveredTimeout();
          recoveredTimeout.current = setTimeout(() => {
            setConnectionState('connected');
            recoveredTimeout.current = null;
          }, 2400);
        } else {
          setConnectionState('connected');
        }
        hasConnectedOnceRef.current = true;
        void loadHistory(threadId);
        if (reconnectTimeout.current) {
          clearTimeout(reconnectTimeout.current);
          reconnectTimeout.current = null;
        }
      };

      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);

          if (data.type === 'chunk') {
            setIsStreaming(true);
            setMessages((prev) => {
              if (!threadId || activeThreadRef.current !== threadId) {
                return prev;
              }

              const messageId = typeof data.message_id === 'string' ? data.message_id : null;
              const pendingAssistant = pendingAssistantRef.current;
              if (
                messageId &&
                prev.some((message) => message.role === 'assistant' && message.messageId === messageId)
              ) {
                return prev.map((message) => {
                  if (message.role !== 'assistant' || message.messageId !== messageId) {
                    return message;
                  }

                  return {
                    ...message,
                    content: mergeAssistantContent(message.content, data.content),
                  };
                });
              }

              const lastMessage = prev[prev.length - 1];
              if (
                messageId &&
                pendingAssistant &&
                pendingAssistant.threadId === threadId &&
                pendingAssistant.messageId === messageId &&
                lastMessage &&
                lastMessage.role === 'assistant' &&
                lastMessage.messageId === messageId
              ) {
                return [
                  ...prev.slice(0, -1),
                  {
                    ...lastMessage,
                    content: mergeAssistantContent(lastMessage.content, data.content),
                  },
                ];
              } else {
                const timestamp = new Date().toISOString();
                const nextMessageId = messageId ?? `${threadId}:${timestamp}`;
                pendingAssistantRef.current = { threadId, messageId: nextMessageId };
                return [
                  ...prev,
                  {
                    role: 'assistant',
                    content: data.content,
                    timestamp,
                    messageId: nextMessageId,
                  },
                ];
              }
            });
          } else if (data.type === 'end') {
            setIsStreaming(false);
            if (!data.message_id || pendingAssistantRef.current?.messageId === data.message_id) {
              pendingAssistantRef.current = null;
            }
          }
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e);
        }
      };

      socket.onclose = (event) => {
        console.log(`WebSocket Disconnected: ${event.reason}`);
        setIsConnected(false);
        setIsStreaming(false);
        pendingAssistantRef.current = null;
        clearRecoveredTimeout();

        if (intentionalCloseRef.current) {
          intentionalCloseRef.current = false;
          return;
        }
        setConnectionState('reconnecting');
        
        // Simple exponential backoff or fixed interval for reconnection
        if (threadId && token && !reconnectTimeout.current) {
          reconnectTimeout.current = setTimeout(() => {
            reconnectTimeout.current = null;
            connect();
          }, 3000);
        }
      };

      socket.onerror = (error) => {
        console.error('WebSocket Error:', error);
      };

      ws.current = socket;
    } catch (e) {
      console.error('WebSocket connection failed:', e);
    }
  }, [threadId, token]);

  useEffect(() => {
    activeThreadRef.current = threadId;
    pendingAssistantRef.current = null;
    hasConnectedOnceRef.current = false;
    autoTitleRequestedRef.current = null;
    clearRecoveredTimeout();

    if (!threadId) {
      setMessages([]);
      setIsStreaming(false);
      setIsLoadingHistory(false);
      setIsConnected(false);
      setConnectionState('idle');
    } else if (token) {
      setConnectionState('connecting');
    }

    if (ws.current && ws.current.readyState === WebSocket.OPEN) {
      intentionalCloseRef.current = true;
      ws.current.close();
    }
  }, [threadId, token]);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectTimeout.current) {
        clearTimeout(reconnectTimeout.current);
      }
      clearRecoveredTimeout();
      intentionalCloseRef.current = true;
      ws.current?.close();
    };
  }, [connect]);

  const sendMessage = (text: string) => {
    if (ws.current && ws.current.readyState === WebSocket.OPEN && threadId) {
      const shouldAutoTitle =
        Boolean(token) &&
        autoTitleRequestedRef.current !== threadId &&
        !messages.some((message) => message.role === 'user');
      const nextTitle = shouldAutoTitle ? deriveSessionTitle(text) : '';

      const userMessage: Message = {
        role: 'user',
        content: text,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMessage]);

      if (shouldAutoTitle && nextTitle) {
        autoTitleRequestedRef.current = threadId;
        onThreadTitleChange?.(threadId, nextTitle);
        void fetch(`/api/v1/sessions/${threadId}/auto-title`, {
          method: 'PATCH',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ title: nextTitle }),
        }).catch((error) => {
          console.error('Failed to update session title:', error);
        });
      }

      ws.current.send(JSON.stringify({ text, thread_id: threadId }));
    } else {
      console.error('WebSocket is not open. Current state:', ws.current?.readyState);
    }
  };

  return { messages, sendMessage, isStreaming, isConnected, isLoadingHistory, loadHistory, connectionState };
};
