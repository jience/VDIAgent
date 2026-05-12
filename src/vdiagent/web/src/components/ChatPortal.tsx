import React, { useState, useEffect, useRef } from 'react';
import { useChat } from '../hooks/useChat';
import { Bot, Check, ChevronRight, Loader2, Menu, MessageSquare, Pencil, Plus, Send, Shield, Sparkles, Trash2, User2, Wifi, WifiOff, X } from 'lucide-react';
import { useI18n } from '../App';
import { LanguageSwitcher } from './LanguageSwitcher';

interface SessionItem {
  thread_id: string;
  title?: string | null;
  last_message_preview?: string | null;
  updated_at?: string;
}

const formatSessionTimestamp = (value?: string) => {
  if (!value) {
    return '';
  }

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return '';
  }

  return parsed.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
};

export const ChatPortal = ({ token }: { token: string }) => {
  const t = useI18n();
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [currentThreadId, setCurrentThreadId] = useState<string | null>(null);
  const [inputValue, setInputValue] = useState('');
  const [editingThreadId, setEditingThreadId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');
  const [isMobileSessionsOpen, setIsMobileSessionsOpen] = useState(false);
  const messagesContainerRef = useRef<HTMLDivElement>(null);

  const handleThreadTitleChange = (threadId: string, title: string) => {
    setSessions((prev) => prev.map((session) => (
      session.thread_id === threadId
        ? { ...session, title }
        : session
    )));
  };

  const { messages, sendMessage, isStreaming, isConnected, isLoadingHistory, loadHistory, connectionState } = useChat(
    currentThreadId,
    token,
    handleThreadTitleChange,
  );

  const connectionStatus = (() => {
    if (connectionState === 'connected') {
      return {
        icon: <Wifi size={14} className="text-emerald-500" />,
        label: t.web_connected || 'Connected',
      };
    }
    if (connectionState === 'recovered') {
      return {
        icon: <Wifi size={14} className="text-emerald-500" />,
        label: t.web_connection_restored || 'Connection restored',
      };
    }
    if (connectionState === 'connecting') {
      return {
        icon: <WifiOff size={14} className="text-amber-500" />,
        label: t.web_connecting || 'Connecting...',
      };
    }
    if (connectionState === 'reconnecting') {
      return {
        icon: <WifiOff size={14} className="text-amber-500" />,
        label: t.web_reconnecting || 'Reconnecting',
      };
    }
    return {
      icon: <WifiOff size={14} className="text-rose-500" />,
      label: t.web_offline || 'Offline',
    };
  })();

  useEffect(() => {
    fetchSessions();
  }, []);

  useEffect(() => {
    if (currentThreadId) {
      loadHistory();
    }
  }, [currentThreadId]);

  useEffect(() => {
    if (!currentThreadId || messages.length === 0) {
      return;
    }

    const lastMessage = messages[messages.length - 1];
    setSessions((prev) => prev.map((session) => (
      session.thread_id === currentThreadId
        ? {
            ...session,
            last_message_preview: lastMessage.content,
            updated_at: lastMessage.timestamp,
          }
        : session
    )));
  }, [messages, currentThreadId]);

  // Keep the message list pinned without scrolling the whole document.
  useEffect(() => {
    const container = messagesContainerRef.current;
    if (!container) return;
    container.scrollTo({
      top: container.scrollHeight,
      behavior: 'smooth',
    });
  }, [messages, isStreaming]);

  const fetchSessions = async () => {
    try {
      const res = await fetch('/api/v1/sessions', {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setSessions(data);
        if (data.length === 0) {
          setCurrentThreadId(null);
          return;
        }
        if (!currentThreadId || !data.some((session: SessionItem) => session.thread_id === currentThreadId)) {
          setCurrentThreadId(data[0].thread_id);
        }
      }
    } catch (e) {
      console.error('Failed to fetch sessions:', e);
    }
  };

  const createNewSession = async () => {
    try {
      const res = await fetch('/api/v1/sessions', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        const { thread_id } = await res.json();
        await fetchSessions();
        setCurrentThreadId(thread_id);
      }
    } catch (e) {
      console.error('Failed to create session:', e);
    }
  };

  const handleSend = () => {
    if (inputValue.trim() && isConnected) {
      sendMessage(inputValue);
      setInputValue('');
    }
  };

  const beginRenaming = (session: SessionItem) => {
    setEditingThreadId(session.thread_id);
    setEditingTitle(session.title || '');
  };

  const cancelRenaming = () => {
    setEditingThreadId(null);
    setEditingTitle('');
  };

  const saveRename = async (threadId: string) => {
    const nextTitle = editingTitle.trim();
    if (!nextTitle) {
      return;
    }

    try {
      const res = await fetch(`/api/v1/sessions/${threadId}`, {
        method: 'PATCH',
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ title: nextTitle }),
      });
      if (!res.ok) {
        throw new Error('rename failed');
      }
      setSessions((prev) => prev.map((session) => (
        session.thread_id === threadId
          ? { ...session, title: nextTitle }
          : session
      )));
      cancelRenaming();
    } catch (e) {
      console.error('Failed to rename session:', e);
    }
  };

  const deleteThread = async (threadId: string) => {
    const confirmed = window.confirm(t.web_session_delete_confirm || 'Delete this conversation permanently?');
    if (!confirmed) {
      return;
    }

    try {
      const res = await fetch(`/api/v1/sessions/${threadId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        throw new Error('delete failed');
      }

      const remaining = sessions.filter((session) => session.thread_id !== threadId);
      setSessions(remaining);
      if (currentThreadId === threadId) {
        setCurrentThreadId(remaining[0]?.thread_id ?? null);
      }
      if (editingThreadId === threadId) {
        cancelRenaming();
      }
    } catch (e) {
      console.error('Failed to delete session:', e);
    }
  };

  const renderSessionCard = (session: SessionItem, closeAfterSelect = false) => (
    <div
      key={session.thread_id}
      className={`w-full rounded-[1.2rem] border px-4 py-4 text-left transition-all ${
        currentThreadId === session.thread_id
          ? 'border-slate-900/10 bg-slate-950 text-white shadow-[0_18px_40px_rgba(15,23,42,0.16)]'
          : 'border-transparent bg-white/[0.55] text-slate-500 hover:border-slate-900/10 hover:bg-white/[0.85] hover:text-slate-900'
      }`}
    >
      <div className="flex items-start gap-3">
        <div className={`mt-0.5 rounded-xl p-2 ${currentThreadId === session.thread_id ? 'bg-white/10 text-amber-300' : 'bg-slate-900/5 text-slate-500'}`}>
          <MessageSquare size={16} />
        </div>
        <button
          type="button"
          onClick={() => {
            setCurrentThreadId(session.thread_id);
            if (closeAfterSelect) {
              setIsMobileSessionsOpen(false);
            }
          }}
          className="min-w-0 flex-1 text-left"
        >
          {editingThreadId === session.thread_id ? (
            <div className="space-y-2">
              <input
                value={editingTitle}
                onChange={(e) => setEditingTitle(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    void saveRename(session.thread_id);
                  }
                  if (e.key === 'Escape') {
                    e.preventDefault();
                    cancelRenaming();
                  }
                }}
                className={`w-full rounded-xl border px-3 py-2 text-sm font-medium focus:outline-none ${
                  currentThreadId === session.thread_id
                    ? 'border-white/20 bg-white/10 text-white placeholder:text-slate-400'
                    : 'border-slate-900/10 bg-white/90 text-slate-900 placeholder:text-slate-400'
                }`}
                placeholder={t.web_session_rename || 'Rename conversation'}
                autoFocus
              />
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => void saveRename(session.thread_id)}
                  className={`rounded-lg px-2 py-1 text-xs font-medium ${currentThreadId === session.thread_id ? 'bg-white/10 text-white' : 'bg-slate-900 text-white'}`}
                >
                  <span className="flex items-center gap-1">
                    <Check size={12} />
                    {t.web_save || 'Save'}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={cancelRenaming}
                  className={`rounded-lg px-2 py-1 text-xs font-medium ${currentThreadId === session.thread_id ? 'bg-white/10 text-slate-300' : 'bg-slate-900/5 text-slate-600'}`}
                >
                  <span className="flex items-center gap-1">
                    <X size={12} />
                    {t.web_cancel || 'Cancel'}
                  </span>
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="truncate text-sm font-medium">{session.title || t.web_new_chat || 'New Conversation'}</div>
              <div className={`mt-1 max-h-10 overflow-hidden text-xs leading-5 ${currentThreadId === session.thread_id ? 'text-slate-300' : 'text-slate-500'}`}>
                {session.last_message_preview || `${t.web_thread_label || 'Thread'} ${session.thread_id.slice(0, 8)}`}
              </div>
              <div className={`mt-2 text-[10px] uppercase tracking-[0.22em] ${currentThreadId === session.thread_id ? 'text-slate-400' : 'text-slate-400'}`}>
                {formatSessionTimestamp(session.updated_at) || `${t.web_thread_label || 'Thread'} ${session.thread_id.slice(0, 8)}`}
              </div>
            </>
          )}
        </button>
        {editingThreadId !== session.thread_id && (
          <div className="flex shrink-0 items-center gap-1">
            <button
              type="button"
              onClick={() => beginRenaming(session)}
              title={t.web_session_rename || 'Rename conversation'}
              className={`rounded-lg p-2 transition-colors ${currentThreadId === session.thread_id ? 'text-slate-300 hover:bg-white/10 hover:text-white' : 'text-slate-400 hover:bg-slate-900/5 hover:text-slate-700'}`}
            >
              <Pencil size={14} />
            </button>
            <button
              type="button"
              onClick={() => void deleteThread(session.thread_id)}
              title={t.web_session_delete || 'Delete conversation'}
              className={`rounded-lg p-2 transition-colors ${currentThreadId === session.thread_id ? 'text-rose-200 hover:bg-white/10 hover:text-white' : 'text-rose-400 hover:bg-rose-50 hover:text-rose-600'}`}
            >
              <Trash2 size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="app-shell min-h-[100dvh] overflow-hidden p-0 sm:p-3">
      <div className="premium-panel mx-auto flex min-h-[100dvh] w-full max-w-[1500px] overflow-hidden rounded-none border-0 border-white/70 sm:h-[calc(100dvh-1.5rem)] sm:min-h-0 sm:rounded-[2.25rem] sm:border">
        <aside className="hidden w-[320px] flex-col border-r border-slate-900/[0.08] bg-[linear-gradient(180deg,rgba(255,255,255,0.54),rgba(250,244,235,0.68))] md:flex">
          <div className="border-b border-slate-900/[0.08] p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[11px] uppercase tracking-[0.3em] text-slate-500">{t.web_workspace_label || 'VDI workspace'}</p>
                <h2 className="mt-3 font-display text-3xl text-slate-950">{t.web_portal_title || 'Agent Portal'}</h2>
              </div>
              <div className="rounded-2xl bg-slate-950 p-3 text-amber-300 shadow-[0_12px_28px_rgba(15,23,42,0.15)]">
                <Shield size={18} />
              </div>
            </div>
            <button
              onClick={createNewSession}
              className="mt-6 flex w-full items-center justify-center gap-2 rounded-[1.15rem] bg-slate-950 p-3 text-sm font-medium text-white shadow-[0_16px_36px_rgba(15,23,42,0.18)] transition-transform hover:scale-[1.01]"
            >
              <Plus size={18} />
              <span>{t.web_new_chat || 'New Conversation'}</span>
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-4 py-5 scrollbar-thin">
            <div className="mb-4 px-2 text-[11px] uppercase tracking-[0.28em] text-slate-500">
              {t.web_recent_chats || 'Recent Chats'}
            </div>
            <div className="space-y-2">
              {sessions.map((session) => renderSessionCard(session))}
            </div>
          </div>

          <div className="border-t border-slate-900/[0.08] p-4 text-xs text-slate-500">
            <div className="flex items-center justify-between rounded-[1.1rem] border border-slate-900/10 bg-white/70 px-4 py-3">
              <div className="flex items-center gap-2">
                {connectionStatus.icon}
                <span>{connectionStatus.label}</span>
              </div>
              <span className="uppercase tracking-[0.24em] text-slate-400">v1.2.0</span>
            </div>
          </div>
        </aside>

        <section className="flex min-w-0 flex-1 flex-col bg-[linear-gradient(180deg,rgba(255,252,247,0.72),rgba(255,249,241,0.92))]">
          <header className="border-b border-slate-900/[0.08] px-5 py-6 sm:px-8">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex items-center justify-between gap-3 md:hidden">
                <button
                  type="button"
                  onClick={() => setIsMobileSessionsOpen(true)}
                  className="flex min-w-0 flex-1 items-center gap-3 rounded-[1.15rem] border border-white/90 bg-white/80 px-4 py-3 text-left text-slate-900 shadow-[0_10px_24px_rgba(15,23,42,0.06)]"
                >
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-slate-950 text-amber-300">
                    <Menu size={18} />
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-[11px] uppercase tracking-[0.24em] text-slate-500">{t.web_recent_chats || 'Recent Chats'}</span>
                    <span className="mt-1 block truncate font-medium text-slate-900">
                      {sessions.find((session) => session.thread_id === currentThreadId)?.title || t.web_current_session || 'Current Session'}
                    </span>
                  </span>
                </button>
                <LanguageSwitcher compact />
              </div>

              <div>
                <p className="text-[11px] uppercase tracking-[0.3em] text-slate-500">{t.web_conversation_workspace || 'Conversation workspace'}</p>
                <h1 className="mt-3 font-display text-4xl text-slate-950 sm:text-5xl">
                  {sessions.find(s => s.thread_id === currentThreadId)?.title || t.web_current_session || 'Current Session'}
                </h1>
                <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-slate-600">
                  <span className="rounded-full border border-white/80 bg-white/80 px-3 py-1.5 shadow-[0_8px_20px_rgba(15,23,42,0.04)]">{t.web_realtime_assistant || 'Realtime assistant'}</span>
                  <span className="rounded-full border border-white/80 bg-white/80 px-3 py-1.5 shadow-[0_8px_20px_rgba(15,23,42,0.04)]">{t.web_session_memory || 'Session memory'}</span>
                  <span className="rounded-full border border-white/80 bg-white/80 px-3 py-1.5 shadow-[0_8px_20px_rgba(15,23,42,0.04)]">{t.web_audit_friendly_workflow || 'Audit-friendly workflow'}</span>
                </div>
              </div>

              <div className="hidden gap-3 sm:grid-cols-2 md:grid">
                <div className="flex justify-start sm:col-span-2 sm:justify-end">
                  <LanguageSwitcher compact />
                </div>
                <div className="rounded-[1.3rem] border border-white/[0.8] bg-white/[0.78] px-4 py-3 shadow-[0_12px_30px_rgba(15,23,42,0.05)]">
                  <div className="text-[11px] uppercase tracking-[0.26em] text-slate-500">{t.web_thread_id || 'Thread ID'}</div>
                  <div className="mt-2 font-medium text-slate-800">
                    {currentThreadId ? `${currentThreadId.slice(0, 8)}...` : (t.web_not_selected || 'Not selected')}
                  </div>
                </div>
                <div className="rounded-[1.3rem] border border-slate-900/10 bg-slate-950 px-4 py-3 text-stone-100 shadow-[0_14px_36px_rgba(15,23,42,0.15)]">
                  <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.26em] text-stone-500">
                    <Sparkles size={13} className="text-amber-300" />
                    {t.web_assistant_state || 'Assistant state'}
                  </div>
                  <div className="mt-2 flex items-center gap-2 text-sm">
                    {isLoadingHistory && <Loader2 size={15} className="animate-spin text-teal-300" />}
                    <span>{isLoadingHistory ? (t.web_loading_history || 'Loading history') : (t.web_ready_for_prompts || 'Ready for prompts')}</span>
                  </div>
                </div>
              </div>
            </div>
          </header>

          <div ref={messagesContainerRef} className="scrollbar-thin flex-1 overflow-y-auto px-5 py-6 sm:px-8">
            <div className="mx-auto max-w-5xl space-y-8">
              {messages.length === 0 && !isLoadingHistory && (
                <div className="premium-panel rounded-[2rem] px-8 py-12 text-center">
                  <Sparkles className="mx-auto text-[var(--accent)]" size={40} />
                  <p className="mt-4 font-display text-4xl text-slate-950">{t.web_start_convo || 'Start a new conversation to begin managing your VDI environment.'}</p>
                  <p className="mx-auto mt-4 max-w-2xl text-base leading-7 text-slate-600">
                    {t.web_portal_empty_desc || 'This workspace is framed like a product surface: cleaner, lighter, and better suited for long-running operational conversations.'}
                  </p>
                </div>
              )}
              {messages.map((m, idx) => (
                <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`flex max-w-[92%] items-end gap-3 ${m.role === 'user' ? 'flex-row-reverse' : ''}`}>
                    <div
                      className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border shadow-[0_12px_26px_rgba(15,23,42,0.08)] ${
                        m.role === 'user'
                          ? 'border-slate-900/10 bg-white/80 text-slate-700'
                          : 'border-slate-900/10 bg-slate-950 text-amber-300'
                      }`}
                    >
                      {m.role === 'user' ? <User2 size={18} /> : <Bot size={18} />}
                    </div>
                    <div
                      className={`max-w-[86%] rounded-[1.6rem] px-6 py-5 shadow-[0_18px_42px_rgba(15,23,42,0.08)] ${
                        m.role === 'user'
                          ? 'bg-gradient-to-br from-slate-900 to-slate-700 text-white rounded-br-md'
                          : 'border border-white/90 bg-white/[0.9] text-slate-800 rounded-bl-md'
                      }`}
                    >
                      <div className="message-markdown whitespace-pre-wrap text-sm leading-7">{m.content}</div>
                      <div className={`mt-3 text-[10px] uppercase tracking-[0.22em] ${m.role === 'user' ? 'text-slate-300' : 'text-slate-400'}`}>
                        {new Date(m.timestamp).toLocaleTimeString()}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
              {isStreaming && (
                <div className="flex justify-start">
                  <div className="flex items-end gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border border-slate-900/10 bg-slate-950 text-amber-300 shadow-[0_12px_26px_rgba(15,23,42,0.08)]">
                      <Bot size={18} />
                    </div>
                    <div className="flex items-center gap-3 rounded-[1.3rem] border border-white/[0.9] bg-white/[0.82] px-5 py-4 text-slate-600 shadow-[0_12px_30px_rgba(15,23,42,0.06)]">
                      <div className="flex gap-1.5">
                        <span className="h-2 w-2 animate-bounce rounded-full bg-teal-500 [animation-delay:-0.3s]" />
                        <span className="h-2 w-2 animate-bounce rounded-full bg-amber-500 [animation-delay:-0.15s]" />
                        <span className="h-2 w-2 animate-bounce rounded-full bg-teal-500" />
                      </div>
                      <span className="text-xs uppercase tracking-[0.22em]">{t.web_thinking || 'Assistant is thinking...'}</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="border-t border-slate-900/[0.08] bg-white/[0.58] px-5 py-5 sm:px-8">
            <div className="mx-auto max-w-5xl">
              <div className="rounded-[1.7rem] border border-white/[0.9] bg-white/[0.84] p-3 shadow-[0_18px_48px_rgba(15,23,42,0.08)] backdrop-blur-xl">
                <div className="flex flex-col gap-3 md:flex-row md:items-end">
                  <textarea
                    value={inputValue}
                    onChange={(e) => setInputValue(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        handleSend();
                      }
                    }}
                    rows={1}
                    placeholder={isConnected ? (t.web_portal_placeholder || 'Ask anything about your VDI infrastructure...') : (t.web_waiting_connection || 'Waiting for connection...')}
                    disabled={!isConnected}
                    className="min-h-[64px] flex-1 resize-none border-0 bg-transparent px-4 py-3 text-sm leading-7 text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:cursor-not-allowed"
                  />
                  <button
                    onClick={handleSend}
                    disabled={!inputValue.trim() || !isConnected}
                    className="flex h-14 items-center justify-center gap-2 rounded-[1.2rem] bg-slate-950 px-5 text-white transition-transform hover:scale-[1.01] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Send size={18} />
                    <span className="text-sm font-medium">{t.web_send || 'Send'}</span>
                  </button>
                </div>
              </div>
              <p className="mt-3 px-1 text-xs text-slate-500">
                {t.web_tip || 'Tip: You can ask for system health reports, desktop provisioning status, or virtual machine operations.'}
              </p>
            </div>
          </div>
        </section>
      </div>

      {isMobileSessionsOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <button
            type="button"
            aria-label={t.web_close_sessions || 'Close sessions'}
            className="absolute inset-0 bg-slate-950/35 backdrop-blur-[2px]"
            onClick={() => setIsMobileSessionsOpen(false)}
          />
          <div className="relative ml-auto flex h-full w-[min(26rem,100vw)] flex-col border-l border-white/70 bg-[linear-gradient(180deg,rgba(255,255,255,0.94),rgba(250,244,235,0.98))] p-4 shadow-[-20px_0_60px_rgba(15,23,42,0.18)]">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <div className="text-[11px] uppercase tracking-[0.28em] text-slate-500">{t.web_recent_chats || 'Recent Chats'}</div>
                <div className="mt-2 font-display text-2xl text-slate-950">{t.web_session_panel || 'Session Panel'}</div>
              </div>
              <button
                type="button"
                onClick={() => setIsMobileSessionsOpen(false)}
                className="rounded-xl border border-slate-900/10 bg-white/80 p-2 text-slate-500"
              >
                <X size={18} />
              </button>
            </div>

            <button
              onClick={() => {
                void createNewSession();
                setIsMobileSessionsOpen(false);
              }}
              className="mb-4 flex w-full items-center justify-center gap-2 rounded-[1.1rem] bg-slate-950 p-3 text-sm font-medium text-white shadow-[0_16px_36px_rgba(15,23,42,0.18)]"
            >
              <Plus size={18} />
              <span>{t.web_new_chat || 'New Conversation'}</span>
            </button>

            <div className="scrollbar-thin flex-1 space-y-2 overflow-y-auto pr-1">
              {sessions.map((session) => renderSessionCard(session, true))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
