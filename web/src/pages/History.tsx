import { motion } from "framer-motion";
import { Clock3, History as HistoryIcon, Trash2 } from "lucide-react";
import { useI18n } from "../i18n";
import type { HistoryEntry } from "../lib/types";

interface Props {
  entries: HistoryEntry[];
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
}

export function History({ entries, onOpen, onDelete }: Props) {
  const { t } = useI18n();

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-4xl px-4 py-12 sm:px-6"
    >
      <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{t("history.title")}</h1>
      <p className="muted mt-2 text-sm">{t("history.subtitle")}</p>

      {entries.length === 0 ? (
        <div className="card mt-10 flex flex-col items-center gap-3 px-6 py-16 text-center">
          <HistoryIcon className="h-8 w-8 text-[var(--accent)]" aria-hidden />
          <p className="muted text-sm">{t("history.empty")}</p>
        </div>
      ) : (
        <ul className="mt-8 space-y-3">
          {entries.map((entry) => (
            <motion.li
              key={entry.id}
              layout
              className="card flex flex-wrap items-center gap-3 p-4"
            >
              <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border)] text-[var(--accent)]">
                <Clock3 className="h-4 w-4" aria-hidden />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold">{entry.filename}</p>
                <p className="muted text-xs">
                  {new Date(entry.createdAt).toLocaleString()} · {entry.language ?? "auto"} ·{" "}
                  {entry.cues} {t("history.cues")}
                </p>
              </div>
              <button type="button" onClick={() => onOpen(entry.id)} className="btn-ghost px-3 py-1.5 text-xs">
                {t("history.open")}
              </button>
              <button
                type="button"
                onClick={() => onDelete(entry.id)}
                className="btn-ghost px-2.5 py-1.5 text-xs"
                aria-label={`${t("history.delete")} ${entry.filename}`}
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden />
              </button>
            </motion.li>
          ))}
        </ul>
      )}
    </motion.div>
  );
}
