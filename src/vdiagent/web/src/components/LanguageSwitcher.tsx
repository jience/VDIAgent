import { Languages } from 'lucide-react';
import { useI18n } from '../App';

type LanguageSwitcherProps = {
  compact?: boolean;
};

export const LanguageSwitcher = ({ compact = false }: LanguageSwitcherProps) => {
  const t = useI18n();

  return (
    <div className={`inline-flex items-center gap-2 rounded-full border border-white/75 bg-white/[0.78] p-1.5 shadow-[0_12px_28px_rgba(15,23,42,0.08)] backdrop-blur-xl ${compact ? 'text-[11px]' : 'text-xs'}`}>
      <span className="flex items-center gap-2 rounded-full px-2 text-slate-500">
        <Languages size={compact ? 13 : 14} />
        <span className="hidden uppercase tracking-[0.24em] sm:inline">
          {t.web_language_switcher_label || 'Language'}
        </span>
      </span>
      <button
        type="button"
        onClick={() => t.setLang?.('zh_CN')}
        className={`rounded-full px-3 py-1.5 font-medium transition-colors ${t.lang === 'zh_CN' ? 'bg-slate-950 text-white' : 'text-slate-600 hover:bg-slate-900/6 hover:text-slate-950'}`}
      >
        {t.web_language_zh || '中文'}
      </button>
      <button
        type="button"
        onClick={() => t.setLang?.('en_US')}
        className={`rounded-full px-3 py-1.5 font-medium transition-colors ${t.lang === 'en_US' ? 'bg-slate-950 text-white' : 'text-slate-600 hover:bg-slate-900/6 hover:text-slate-950'}`}
      >
        {t.web_language_en || 'English'}
      </button>
    </div>
  );
};
