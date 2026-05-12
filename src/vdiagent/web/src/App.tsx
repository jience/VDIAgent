import React, { createContext, useContext, useEffect, useState } from 'react';
import { Activity, ArrowUpRight, Bot, MessagesSquare, Orbit, ShieldCheck, Sparkles } from 'lucide-react';
import { ChatPortal } from './components/ChatPortal';
import { ChatWidget } from './components/ChatWidget';
import { LanguageSwitcher } from './components/LanguageSwitcher';

type SupportedLanguage = 'zh_CN' | 'en_US';

type I18nContextValue = Record<string, any> & {
  lang: SupportedLanguage;
  setLang: (lang: SupportedLanguage) => void;
};

const DEFAULT_LANGUAGE: SupportedLanguage = 'zh_CN';
const LANGUAGE_STORAGE_KEY = 'vdiagent-web-lang';

export const I18nContext = createContext<I18nContextValue>({
  lang: DEFAULT_LANGUAGE,
  setLang: () => undefined,
});

export const useI18n = () => useContext(I18nContext);

function App() {
  const [translations, setTranslations] = useState<any>({});
  const [token, setToken] = useState<string | null>(null);
  const [tokenPresent, setTokenPresent] = useState(false);
  const [pathname, setPathname] = useState('/web');
  const [lang, setLang] = useState<SupportedLanguage>(DEFAULT_LANGUAGE);

  const normalizeLang = (value: string | null): SupportedLanguage | null => {
    if (!value) return null;
    const normalized = value.replace('-', '_');
    if (normalized.startsWith('zh')) return 'zh_CN';
    if (normalized.startsWith('en')) return 'en_US';
    return null;
  };

  useEffect(() => {
    const storedLang = normalizeLang(window.localStorage.getItem(LANGUAGE_STORAGE_KEY));
    const browserLang = normalizeLang(window.navigator.language);
    setLang(storedLang || browserLang || DEFAULT_LANGUAGE);
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const urlToken = params.get('token');
    setToken(urlToken);
    setTokenPresent(Boolean(urlToken));
    setPathname(window.location.pathname);
  }, []);

  useEffect(() => {
    let cancelled = false;

    fetch(`/api/v1/i18n?lang=${encodeURIComponent(lang)}`)
      .then((res) => res.json())
      .then((data) => {
        if (!cancelled) {
          setTranslations(data);
        }
      })
      .catch((err) => console.error('Failed to fetch translations:', err));

    window.localStorage.setItem(LANGUAGE_STORAGE_KEY, lang);

    return () => {
      cancelled = true;
    };
  }, [lang]);

  const highlights = [
    {
      icon: Orbit,
      label: translations.web_feature_stream || 'Streaming replies',
      description: translations.web_feature_stream_desc || 'Realtime assistant output for long-running VDI actions.',
    },
    {
      icon: ShieldCheck,
      label: translations.web_feature_approval || 'Approval gates',
      description: translations.web_feature_approval_desc || 'Sensitive operations stay protected by review flows.',
    },
    {
      icon: Activity,
      label: translations.web_feature_observe || 'Ops visibility',
      description: translations.web_feature_observe_desc || 'Health reports, alerts, and session history stay accessible.',
    },
  ];

  const metrics = [
    { label: translations.web_metric_realtime_label || 'Realtime sessions', value: translations.web_metric_realtime_value || 'Web + IM' },
    { label: translations.web_metric_approval_label || 'Approval-aware flows', value: translations.web_metric_approval_value || 'Built in' },
    { label: translations.web_metric_memory_label || 'Conversation memory', value: translations.web_metric_memory_value || 'Persistent' },
  ];

  const isFullChatMode = pathname.endsWith('/web/chat') || pathname.endsWith('/chat');
  const fullChatHref = token ? `/web/chat?token=${encodeURIComponent(token)}` : '/web/chat';
  const fullChatLabel = token ? '/web/chat?token=••••' : '/web/chat';
  const i18nValue = { ...translations, lang, setLang };

  if (isFullChatMode) {
    if (!token) {
      return (
        <I18nContext.Provider value={i18nValue}>
          <div className="app-shell flex min-h-screen items-center justify-center px-5 py-8">
            <div className="premium-panel max-w-2xl rounded-[2rem] p-8 text-center sm:p-10">
              <div className="mb-6 flex justify-end">
                <LanguageSwitcher />
              </div>
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-950 text-amber-300 shadow-[0_14px_32px_rgba(15,23,42,0.16)]">
                <Bot size={24} />
              </div>
              <p className="mt-5 font-display text-4xl text-slate-950">{translations.web_full_chat_auth_title || 'Full-page chat requires authentication'}</p>
              <p className="mx-auto mt-4 max-w-xl text-base leading-7 text-slate-600">
                {translations.web_full_chat_auth_desc || 'Open `/web/chat?token=...` with a valid JWT so the full-screen workspace can create sessions, load history, and connect to the chat socket.'}
              </p>
              <div className="mt-6 flex flex-wrap items-center justify-center gap-3 text-sm">
                <a
                  href="/web"
                  className="rounded-full border border-slate-900/10 bg-white/80 px-5 py-3 text-slate-700 shadow-[0_12px_28px_rgba(15,23,42,0.05)]"
                >
                  {translations.web_back_to_widget || 'Back to widget mode'}
                </a>
                <code className="rounded-full bg-slate-950 px-5 py-3 text-[13px] text-stone-100">
                  /web/chat?token=your_jwt
                </code>
              </div>
            </div>
          </div>
        </I18nContext.Provider>
      );
    }

    return (
      <I18nContext.Provider value={i18nValue}>
        <ChatPortal token={token} />
      </I18nContext.Provider>
    );
  }

  return (
    <I18nContext.Provider value={i18nValue}>
      <div className="app-shell">
        <div className="soft-grid absolute inset-0 opacity-40" />

        <main className="relative mx-auto flex min-h-screen w-full max-w-7xl flex-col justify-between px-5 py-6 sm:px-8 lg:px-10">
          <section className="premium-panel relative overflow-hidden rounded-[2.25rem] px-6 py-7 sm:px-10 sm:py-10 lg:px-12">
            <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(20,184,166,0.1),transparent_28%),radial-gradient(circle_at_bottom_left,rgba(192,107,23,0.1),transparent_30%)]" />
            <div className="absolute right-5 top-5 z-10 flex items-center gap-3">
              <LanguageSwitcher compact />
              <div className="hidden rounded-full border border-white/70 bg-white/70 px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.28em] text-slate-700 sm:block">
                {translations.web_product_badge || 'Product-grade operator experience'}
              </div>
            </div>

            <div className="relative grid gap-10 lg:grid-cols-[1.2fr_0.8fr] lg:items-start">
              <div className="space-y-9">
                <div className="flex flex-wrap items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.26em] text-slate-600">
                  <span className="rounded-full border border-slate-900/10 bg-white/60 px-3 py-2">FastAPI</span>
                  <span className="rounded-full border border-slate-900/10 bg-white/60 px-3 py-2">LangGraph</span>
                  <span className="rounded-full border border-slate-900/10 bg-white/60 px-3 py-2">{translations.web_embed_experience || 'Embedded Web Experience'}</span>
                </div>

                <div className="max-w-3xl space-y-5">
                  <p className="font-display text-sm uppercase tracking-[0.35em] text-slate-500">
                    {translations.web_hero_kicker || 'A premium conversational surface for desktop operations'}
                  </p>
                  <h1 className="font-display text-5xl leading-[0.92] text-slate-950 sm:text-6xl lg:text-[5.4rem]">
                    VDIAgent
                    <span className="ml-3 inline-block align-top text-[var(--accent)]">{translations.web_hero_title_suffix || 'Studio'}</span>
                  </h1>
                  <p className="max-w-2xl text-base leading-7 text-slate-600 sm:text-lg">
                    {translations.web_hero_description || 'Designed like a product, not a default admin page: cleaner hierarchy, stronger narrative framing, and a more polished entry into operational chat, approval handling, and session memory.'}
                  </p>
                </div>

                <div className="flex flex-wrap gap-3">
                  <div className="inline-flex items-center gap-2 rounded-full bg-slate-950 px-5 py-3 text-sm text-white shadow-[0_16px_36px_rgba(15,23,42,0.18)]">
                    <Sparkles size={16} className="text-amber-300" />
                    {translations.web_mode_widget || 'Embedded widget mode'}
                  </div>
                  <div className="inline-flex items-center gap-2 rounded-full border border-slate-900/10 bg-white/70 px-5 py-3 text-sm text-slate-700">
                    <ArrowUpRight size={15} className="text-teal-600" />
                    {translations.web_mode_fullpage || 'Full-page workspace available'}
                  </div>
                </div>

                <div className="grid gap-4 md:grid-cols-3">
                  {metrics.map((metric) => (
                    <div key={metric.label} className="rounded-[1.4rem] border border-white/70 bg-white/70 p-4 shadow-[0_16px_36px_rgba(15,23,42,0.06)]">
                      <div className="text-[11px] uppercase tracking-[0.26em] text-slate-500">{metric.label}</div>
                      <div className="mt-3 font-display text-3xl text-slate-950">{metric.value}</div>
                    </div>
                  ))}
                </div>

                <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
                  <div className="rounded-[1.65rem] border border-white/75 bg-white/75 p-5 shadow-[0_16px_36px_rgba(15,23,42,0.06)]">
                    <div className="text-[11px] uppercase tracking-[0.28em] text-slate-500">{translations.web_mode1_label || 'Mode 1'}</div>
                    <h3 className="mt-3 font-display text-3xl text-slate-950">{translations.web_mode1_title || 'Embedded chat widget'}</h3>
                    <p className="mt-3 text-sm leading-7 text-slate-600">
                      {translations.web_mode1_desc || 'Use `/web` when this interface is embedded into another portal and the assistant should stay as a floating chat surface.'}
                    </p>
                    <div className="mt-4 rounded-[1.2rem] bg-slate-950 px-4 py-3 text-sm text-stone-100">
                      http://127.0.0.1:8000/web
                    </div>
                  </div>

                  <div className="rounded-[1.65rem] border border-white/75 bg-slate-950 p-5 text-stone-100 shadow-[0_18px_40px_rgba(15,23,42,0.18)]">
                    <div className="text-[11px] uppercase tracking-[0.28em] text-stone-500">{translations.web_mode2_label || 'Mode 2'}</div>
                    <h3 className="mt-3 font-display text-3xl text-stone-50">{translations.web_mode2_title || 'Full-page chat workspace'}</h3>
                    <p className="mt-3 text-sm leading-7 text-stone-300">
                      {translations.web_mode2_desc || 'Use `/web/chat` for a dedicated full-screen conversation experience, closer to tools like OpenClaw, with persistent threads and a complete chat surface.'}
                    </p>
                    <div className="mt-4 flex flex-wrap items-center gap-3">
                      <a
                        href={fullChatHref}
                        className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-3 text-sm font-medium text-slate-950"
                      >
                        {translations.web_open_full_chat || 'Open full chat'}
                        <ArrowUpRight size={15} />
                      </a>
                      <code className="rounded-full border border-white/10 bg-white/5 px-4 py-3 text-[12px] text-stone-200">
                        {fullChatLabel}
                      </code>
                    </div>
                  </div>
                </div>

                <div className="grid gap-4 md:grid-cols-3">
                  {highlights.map(({ icon: Icon, label, description }) => (
                    <div key={label} className="rounded-[1.5rem] border border-white/[0.75] bg-white/[0.72] p-5 shadow-[0_14px_38px_rgba(15,23,42,0.07)]">
                      <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-2xl bg-slate-950 text-amber-400">
                        <Icon size={18} />
                      </div>
                      <div className="text-sm font-semibold text-slate-900">{label}</div>
                      <p className="mt-2 text-sm leading-6 text-slate-600">{description}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="relative overflow-hidden rounded-[1.9rem] border border-slate-900/10 bg-slate-950 p-6 text-stone-50 shadow-[0_28px_72px_rgba(15,23,42,0.22)]">
                <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(20,184,166,0.22),transparent_32%),linear-gradient(180deg,rgba(255,255,255,0.06),transparent)]" />
                <div className="relative flex items-center justify-between">
                  <div>
                    <p className="text-[11px] uppercase tracking-[0.28em] text-stone-400">{translations.web_launch_panel || 'Launch panel'}</p>
                    <h2 className="mt-3 font-display text-3xl text-stone-50">{translations.web_launch_panel_title || 'A refined path into live chat'}</h2>
                  </div>
                  <div className="rounded-2xl border border-white/10 bg-white/5 p-3 text-amber-300">
                    <Bot size={22} />
                  </div>
                </div>

                <div className="relative mt-6 space-y-4">
                  <div className="rounded-[1.4rem] border border-white/10 bg-white/5 p-4">
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-stone-300">{translations.web_authentication || 'Authentication'}</span>
                      <span className={`status-dot inline-flex h-3 w-3 rounded-full ${tokenPresent ? 'bg-emerald-400 text-emerald-400' : 'bg-rose-400 text-rose-400'}`} />
                    </div>
                    <p className="mt-3 text-sm leading-6 text-stone-300">
                      {tokenPresent
                        ? (translations.web_auth_detected || 'JWT token detected in the URL. Web sessions can be created immediately.')
                        : (translations.web_auth_missing || 'Append `?token=...` to unlock authenticated chat sessions and history.')}
                    </p>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-[1.25rem] border border-white/10 bg-white/5 p-4">
                      <ShieldCheck size={18} className="text-amber-300" />
                      <p className="mt-3 text-sm font-medium text-stone-100">{translations.web_approval_first_actions || 'Approval-first actions'}</p>
                      <p className="mt-2 text-sm leading-6 text-stone-400">{translations.web_approval_first_actions_desc || 'Sensitive actions remain controlled without breaking the conversation flow.'}</p>
                    </div>
                    <div className="rounded-[1.25rem] border border-white/10 bg-white/5 p-4">
                      <MessagesSquare size={18} className="text-teal-300" />
                      <p className="mt-3 text-sm font-medium text-stone-100">{translations.web_persistent_threads || 'Persistent threads'}</p>
                      <p className="mt-2 text-sm leading-6 text-stone-400">{translations.web_persistent_threads_desc || 'Resume structured VDI work with context already attached to the session.'}</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <section className="grid gap-4 py-6 text-sm text-slate-600 md:grid-cols-3">
            <div className="rounded-[1.5rem] border border-white/70 bg-white/[0.62] p-5 shadow-[0_14px_34px_rgba(15,23,42,0.05)] backdrop-blur-xl">
              <div className="text-[11px] uppercase tracking-[0.28em] text-slate-500">{translations.web_presentation || 'Presentation'}</div>
              <p className="mt-3 leading-6">{translations.web_presentation_desc || 'The page now reads like a product surface first, while still opening directly into operational chat.'}</p>
            </div>
            <div className="rounded-[1.5rem] border border-white/70 bg-white/[0.62] p-5 shadow-[0_14px_34px_rgba(15,23,42,0.05)] backdrop-blur-xl">
              <div className="text-[11px] uppercase tracking-[0.28em] text-slate-500">{translations.web_interaction_model || 'Interaction model'}</div>
              <p className="mt-3 leading-6">{translations.web_interaction_model_desc || 'The floating assistant remains the primary action, but the surrounding layout now sells clarity and confidence.'}</p>
            </div>
            <div className="rounded-[1.5rem] border border-white/70 bg-white/[0.62] p-5 shadow-[0_14px_34px_rgba(15,23,42,0.05)] backdrop-blur-xl">
              <div className="text-[11px] uppercase tracking-[0.28em] text-slate-500">{translations.web_recommended_entry || 'Recommended entry'}</div>
              <p className="mt-3 leading-6">{translations.web_recommended_entry_desc || 'Use `/web` for embedded widget scenarios and `/web/chat` when you want the assistant to own the whole page.'}</p>
            </div>
          </section>
        </main>

        <div className="pointer-events-none fixed inset-x-0 bottom-0 h-24 bg-gradient-to-t from-[#efe4d0]/80 to-transparent" />
        <div className="pointer-events-auto">
          <ChatWidget />
        </div>
      </div>
    </I18nContext.Provider>
  );
}

export default App;
