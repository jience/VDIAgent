import React, { useState, useEffect, useRef } from 'react';
import { Bot, ChevronRight, MessageCircle, Send, Sparkles, User2, Wifi, WifiOff, X } from 'lucide-react';
import { useChat } from '../hooks/useChat';
import { useI18n } from '../App';

export const ChatWidget = ({ token: initialToken }: { token?: string }) => {
  const t = useI18n();
  const [isOpen, setIsOpen] = useState(false);
  const [inputValue, setInputValue] = useState('');
  const [threadId, setThreadId] = useState<string | null>(null);
  const [token, setToken] = useState<string | null>(initialToken || null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const { messages, sendMessage, isStreaming, isConnected, loadHistory, connectionState } = useChat(threadId, token);

  const connectionStatus = (() => {
    if (connectionState === 'connected') {
      return {
        dotClassName: 'bg-emerald-400 text-emerald-400',
        icon: <Wifi size={14} className="text-emerald-500" />,
        label: t.web_connected || 'Connected',
        realtimeLabel: t.web_realtime_link_active || 'Realtime link active',
      };
    }
    if (connectionState === 'recovered') {
      return {
        dotClassName: 'bg-emerald-400 text-emerald-400',
        icon: <Wifi size={14} className="text-emerald-500" />,
        label: t.web_connection_restored || 'Connection restored',
        realtimeLabel: t.web_connection_restored || 'Connection restored',
      };
    }
    if (connectionState === 'connecting') {
      return {
        dotClassName: 'bg-amber-400 text-amber-400',
        icon: <WifiOff size={14} className="text-amber-500" />,
        label: t.web_connecting || 'Connecting...',
        realtimeLabel: t.web_connecting || 'Connecting...',
      };
    }
    if (connectionState === 'reconnecting') {
      return {
        dotClassName: 'bg-amber-400 text-amber-400',
        icon: <WifiOff size={14} className="text-amber-500" />,
        label: t.web_reconnecting || 'Reconnecting',
        realtimeLabel: t.web_reconnecting_socket || 'Reconnecting socket',
      };
    }
    return {
      dotClassName: 'bg-rose-400 text-rose-400',
      icon: <WifiOff size={14} className="text-rose-500" />,
      label: t.web_offline || 'Offline',
      realtimeLabel: t.web_offline || 'Offline',
    };
  })();

  // Extract token from URL if not provided via props
  useEffect(() => {
    if (!token) {
      const urlParams = new URLSearchParams(window.location.search);
      const urlToken = urlParams.get('token');
      if (urlToken) setToken(urlToken);
    }
  }, [token]);

  // Initial session setup
  useEffect(() => {
    if (isOpen && token && !threadId) {
      initializeSession();
    }
  }, [isOpen, token, threadId]);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isStreaming]);

  const initializeSession = async () => {
    try {
      // Try to get existing sessions first
      const res = await fetch('/api/v1/sessions', {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        if (data.length > 0) {
          setThreadId(data[0].thread_id);
          // History will be loaded by useChat's effect or manual call
          return;
        }
      }

      // If no session, create one
      const createRes = await fetch('/api/v1/sessions', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` }
      });
      if (createRes.ok) {
        const { thread_id } = await createRes.json();
        setThreadId(thread_id);
      }
    } catch (e) {
      console.error('Failed to initialize session:', e);
    }
  };

  useEffect(() => {
    if (threadId) {
      loadHistory();
    }
  }, [threadId]);

  const handleSend = () => {
    if (inputValue.trim() && isConnected) {
      sendMessage(inputValue);
      setInputValue('');
    }
  };

  if (!token) {
    return (
      <div className="fixed bottom-4 right-4 z-50 w-[min(24rem,calc(100vw-1.5rem))]">
        <div className="glass-panel rounded-[1.5rem] border border-amber-200/60 p-4 text-sm text-amber-900 shadow-[0_22px_50px_rgba(120,53,15,0.14)]">
          <p className="font-display text-xl">{t.web_auth_required || 'Authentication Required'}</p>
          <p className="mt-2 leading-6 text-amber-900/80">
            {t.web_token_instruction || 'Please provide a token in the URL query string.'}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed bottom-4 right-4 z-50">
      {isOpen ? (
        <div className="premium-panel flex h-[min(42rem,calc(100vh-1rem))] w-[min(27rem,calc(100vw-1rem))] flex-col overflow-hidden rounded-[1.9rem] text-slate-900 transition-all duration-300 ease-in-out">
          <div className="relative overflow-hidden border-b border-slate-900/10 px-5 pb-5 pt-4">
            <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(20,184,166,0.12),transparent_32%),radial-gradient(circle_at_top_left,rgba(192,107,23,0.1),transparent_26%),linear-gradient(180deg,rgba(255,255,255,0.4),transparent)]" />
            <div className="relative flex items-start justify-between gap-4">
              <div className="space-y-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-slate-950 text-amber-300 shadow-[0_12px_24px_rgba(15,23,42,0.14)]">
                    <Bot size={20} />
                  </div>
                  <div>
                    <div className="font-display text-[2rem] leading-none">{t.web_assistant_title || 'VDI Assistant'}</div>
                    <div className="mt-2 flex items-center gap-2 text-[10px] uppercase tracking-[0.26em] text-slate-500">
                      <span className={`status-dot inline-flex h-2.5 w-2.5 rounded-full ${connectionStatus.dotClassName}`} />
                      {connectionStatus.label}
                    </div>
                  </div>
                </div>

                <p className="max-w-sm text-sm leading-6 text-slate-600">
                  {t.web_tip || 'Ask for health reports, provisioning status, or approval-sensitive operations.'}
                </p>
              </div>

              <button
                onClick={() => setIsOpen(false)}
                className="rounded-xl border border-slate-900/10 bg-white/70 p-2 text-slate-500 transition-colors hover:bg-white hover:text-slate-900"
              >
                <X size={20} />
              </button>
            </div>
          </div>

          <div className="scrollbar-thin flex-1 overflow-y-auto bg-[linear-gradient(180deg,rgba(255,255,255,0.42),rgba(255,250,242,0.12))] px-4 py-4">
            <div className="space-y-4">
              {messages.length === 0 && (
                <div className="rounded-[1.5rem] border border-white/[0.8] bg-white/[0.72] px-5 py-8 text-center text-slate-700 shadow-[0_12px_32px_rgba(15,23,42,0.06)]">
                  <Sparkles className="mx-auto mb-3 text-[var(--accent)]" size={34} />
                  <p className="font-display text-2xl text-slate-950">{t.web_how_can_i_help || 'How can I help you today?'}</p>
                  <p className="mx-auto mt-3 max-w-xs text-sm leading-6 text-slate-500">
                    {t.web_widget_empty_desc || 'Start with desktop provisioning, storage health, or approval follow-up.'}
                  </p>
                </div>
              )}
              {messages.map((m, idx) => (
                <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`flex max-w-[92%] items-end gap-2.5 ${m.role === 'user' ? 'flex-row-reverse' : ''}`}>
                    <div
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl border shadow-[0_10px_22px_rgba(15,23,42,0.08)] ${
                        m.role === 'user'
                          ? 'border-slate-900/10 bg-white/80 text-slate-700'
                          : 'border-slate-900/10 bg-slate-950 text-amber-300'
                      }`}
                    >
                      {m.role === 'user' ? <User2 size={15} /> : <Bot size={15} />}
                    </div>
                    <div
                      className={`max-w-[88%] rounded-[1.35rem] px-4 py-3 text-sm leading-6 shadow-[0_16px_40px_rgba(0,0,0,0.12)] ${
                        m.role === 'user'
                          ? 'bg-gradient-to-br from-slate-900 to-slate-700 text-white rounded-br-md'
                          : 'border border-white/90 bg-white/80 text-slate-800 rounded-bl-md shadow-[0_12px_28px_rgba(15,23,42,0.06)]'
                      }`}
                    >
                      <div className="message-markdown whitespace-pre-wrap">{m.content}</div>
                      <div className={`mt-2 text-[10px] uppercase tracking-[0.2em] ${m.role === 'user' ? 'text-slate-300' : 'text-slate-400'}`}>
                        {new Date(m.timestamp).toLocaleTimeString()}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
              {isStreaming && (
                <div className="flex justify-start">
                  <div className="flex items-end gap-2.5">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl border border-slate-900/10 bg-slate-950 text-amber-300 shadow-[0_10px_22px_rgba(15,23,42,0.08)]">
                      <Bot size={15} />
                    </div>
                    <div className="flex items-center gap-3 rounded-[1.2rem] border border-white/[0.9] bg-white/[0.78] px-4 py-3 text-slate-600 shadow-[0_12px_28px_rgba(15,23,42,0.06)]">
                      <div className="flex gap-1.5">
                        <span className="h-2 w-2 animate-bounce rounded-full bg-teal-500 [animation-delay:-0.3s]" />
                        <span className="h-2 w-2 animate-bounce rounded-full bg-amber-500 [animation-delay:-0.15s]" />
                        <span className="h-2 w-2 animate-bounce rounded-full bg-teal-500" />
                      </div>
                      <span className="text-xs uppercase tracking-[0.22em]">{t.web_processing || 'Processing...'}</span>
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>

          <div className="border-t border-slate-900/10 bg-white/45 p-4">
            <div className="mb-3 flex items-center justify-between px-1 text-[11px] uppercase tracking-[0.24em] text-slate-500">
              <div className="flex items-center gap-2">
                {connectionStatus.icon}
                <span>{connectionStatus.realtimeLabel}</span>
              </div>
              <div className="flex items-center gap-1 text-[var(--accent)]">
                <span>{t.web_shift_workload || 'Shift workload'}</span>
                <ChevronRight size={13} />
              </div>
            </div>

            <div className="rounded-[1.35rem] border border-white/90 bg-white/80 p-2 shadow-[0_12px_30px_rgba(15,23,42,0.06)]">
              <div className="flex items-end gap-2">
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
                  placeholder={isConnected ? (t.web_placeholder || 'Type a message...') : (t.web_connecting || 'Connecting...')}
                  disabled={!isConnected}
                  className="max-h-32 min-h-[52px] flex-1 resize-none border-0 bg-transparent px-3 py-3 text-sm leading-6 text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:cursor-not-allowed"
                />
                <button
                  onClick={handleSend}
                  disabled={!inputValue.trim() || !isConnected}
                  className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-950 text-white transition-transform hover:scale-[1.03] disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Send size={18} />
                </button>
              </div>
            </div>

            <div className="mt-3 flex items-center justify-between px-1 text-[10px] uppercase tracking-[0.24em] text-slate-500">
              <span>{t.web_powered_by || 'Powered by VDIAgent'}</span>
              <span>{t.web_enter_to_send || 'Enter to send'}</span>
            </div>
          </div>
        </div>
      ) : (
        <div className="flex flex-col items-end gap-3">
          <div className="hidden rounded-full border border-slate-900/10 bg-white/70 px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.24em] text-slate-700 shadow-[0_12px_30px_rgba(15,23,42,0.08)] backdrop-blur-xl sm:block">
            {isConnected ? (t.web_widget_ready || 'Realtime assistant ready') : (t.web_widget_standby || 'Assistant standby')}
          </div>
          <button
            onClick={() => setIsOpen(true)}
            className="group relative overflow-hidden rounded-full border border-white/[0.8] bg-white/[0.78] px-5 py-4 text-slate-950 shadow-[0_18px_40px_rgba(15,23,42,0.12)] transition-all hover:-translate-y-1"
          >
            <span className="absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(20,184,166,0.16),transparent_40%),linear-gradient(135deg,rgba(192,107,23,0.14),transparent_55%)] opacity-90 transition-opacity group-hover:opacity-100" />
            <span className="relative flex items-center gap-3">
              <span className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-950 text-white">
                <MessageCircle size={22} />
              </span>
              <span className="text-left">
                <span className="block font-display text-2xl leading-none">{t.web_assistant_title || 'VDI Assistant'}</span>
                <span className="mt-1 flex items-center gap-2 text-[10px] uppercase tracking-[0.26em] text-slate-500">
                  <span className="status-dot inline-flex h-2.5 w-2.5 rounded-full bg-emerald-400 text-emerald-400" />
                  {t.web_open_chat || 'Open chat'}
                </span>
              </span>
            </span>
          </button>
        </div>
      )}
    </div>
  );
};
