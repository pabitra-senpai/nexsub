import { motion } from "framer-motion";
import { Github, Languages, Moon, Sparkles, Sun } from "lucide-react";
import { useI18n } from "../i18n";
import { useTheme } from "../theme";

interface Props {
  onNavigate: (view: "studio" | "history") => void;
  current: "studio" | "history" | "processing" | "editor";
}

export function TopBar({ onNavigate, current }: Props) {
  const { theme, toggle } = useTheme();
  const { lang, setLang, t } = useI18n();

  return (
    <motion.header
      initial={{ opacity: 0, y: -12 }}
      animate={{ opacity: 1, y: 0 }}
      className="sticky top-0 z-40 border-b border-[var(--border)] backdrop-blur-xl"
      style={{ background: "color-mix(in srgb, var(--bg) 78%, transparent)" }}
    >
      <div className="mx-auto flex h-16 max-w-6xl items-center gap-3 px-4 sm:px-6">
        <button
          type="button"
          onClick={() => onNavigate("studio")}
          className="flex items-center gap-2.5 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
          aria-label="nexsub home"
        >
          <span
            className="flex h-8 w-8 items-center justify-center rounded-xl text-white"
            style={{ background: "linear-gradient(135deg, #4f46e5, #06b6d4)" }}
          >
            <Sparkles className="h-4 w-4" aria-hidden />
          </span>
          <span className="text-base font-bold tracking-tight">nexsub</span>
        </button>

        <nav className="ml-4 hidden items-center gap-1 sm:flex" aria-label="Main">
          {(["studio", "history"] as const).map((view) => (
            <button
              key={view}
              type="button"
              onClick={() => onNavigate(view)}
              aria-current={current === view ? "page" : undefined}
              className={`rounded-lg px-3 py-1.5 text-sm transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] ${
                current === view ? "text-[var(--text)]" : "muted hover:text-[var(--text)]"
              }`}
              style={current === view ? { background: "color-mix(in srgb, var(--text) 7%, transparent)" } : undefined}
            >
              {t(view === "studio" ? "nav.studio" : "nav.history")}
            </button>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setLang(lang === "en" ? "bn" : "en")}
            className="btn-ghost h-9 px-2.5 text-xs"
            aria-label={t("lang.label")}
            title={t("lang.label")}
          >
            <Languages className="h-4 w-4" aria-hidden />
            {lang === "en" ? "EN" : "বাং"}
          </button>
          <button
            type="button"
            onClick={toggle}
            className="btn-ghost h-9 w-9 p-0"
            aria-label={t("theme.toggle")}
            title={t("theme.toggle")}
          >
            {theme === "dark" ? (
              <Sun className="h-4 w-4" aria-hidden />
            ) : (
              <Moon className="h-4 w-4" aria-hidden />
            )}
          </button>
          <a
            href="https://github.com/pabitra-senpai/nexsub"
            target="_blank"
            rel="noreferrer"
            className="btn-ghost hidden h-9 w-9 p-0 sm:inline-flex"
            aria-label={t("nav.github")}
          >
            <Github className="h-4 w-4" aria-hidden />
          </a>
        </div>
      </div>
      <div className="flex justify-center border-t border-[var(--border)] py-1.5 sm:hidden">
        <div className="flex gap-1">
          {(["studio", "history"] as const).map((view) => (
            <button
              key={view}
              type="button"
              onClick={() => onNavigate(view)}
              className={`rounded-md px-3 py-1 text-xs ${current === view ? "text-[var(--accent)]" : "muted"}`}
            >
              {t(view === "studio" ? "nav.studio" : "nav.history")}
            </button>
          ))}
        </div>
      </div>
    </motion.header>
  );
}
