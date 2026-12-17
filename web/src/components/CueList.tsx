import { motion, useReducedMotion } from "framer-motion";
import { useI18n } from "../i18n";
import { timestamp } from "../lib/format";
import type { Segment } from "../lib/types";

interface Props {
  segments: Segment[];
  activeId: number | null;
  onSeek: (cue: Segment) => void;
  onChange: (index: number, cue: Segment) => void;
}

export function CueList({ segments, activeId, onSeek, onChange }: Props) {
  const { t } = useI18n();
  const reduced = useReducedMotion();

  return (
    <ul className="space-y-2" aria-label={t("processing.streaming")}>
      {segments.map((cue, index) => {
        const active = cue.id === activeId;
        return (
          <motion.li
            key={`${cue.id}-${index}`}
            initial={reduced ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduced ? 0 : 0.2, delay: reduced ? 0 : Math.min(index * 0.012, 0.25) }}
            aria-current={active ? "true" : undefined}
            className={`rounded-xl border p-3 transition-colors ${
              active ? "border-[var(--accent)]" : "border-[var(--border)]"
            }`}
            style={{
              background: active
                ? "color-mix(in srgb, var(--accent) 9%, transparent)"
                : "color-mix(in srgb, var(--text) 2.5%, transparent)",
            }}
          >
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => onSeek(cue)}
                className="rounded-md font-mono text-[11px] font-semibold text-[var(--accent)] outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
                aria-label={`${t("editor.cue")} ${index + 1}: ${timestamp(cue.start, ".")} — seek`}
              >
                {String(index + 1).padStart(2, "0")} · {timestamp(cue.start, ".")}
              </button>
              <span className="muted ml-auto font-mono text-[11px]">{timestamp(cue.end, ".")}</span>
            </div>
            <input
              className="input mt-2"
              value={cue.text}
              aria-label={`${t("editor.cue")} ${index + 1} ${t("editor.text")}`}
              onChange={(event) => onChange(index, { ...cue, text: event.target.value })}
            />
            <div className="mt-2 flex gap-2">
              <label className="flex flex-1 items-center gap-2 text-[11px] text-[var(--muted)]">
                {t("editor.start")}
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  value={Number(cue.start.toFixed(3))}
                  className="input flex-1 py-1 font-mono text-xs"
                  aria-label={`${t("editor.cue")} ${index + 1} ${t("editor.start")}`}
                  onChange={(event) =>
                    onChange(index, {
                      ...cue,
                      start: Math.max(0, Number(event.target.value) || 0),
                      end: Math.max(cue.end, Number(event.target.value) || 0),
                    })
                  }
                />
              </label>
              <label className="flex flex-1 items-center gap-2 text-[11px] text-[var(--muted)]">
                {t("editor.end")}
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  value={Number(cue.end.toFixed(3))}
                  className="input flex-1 py-1 font-mono text-xs"
                  aria-label={`${t("editor.cue")} ${index + 1} ${t("editor.end")}`}
                  onChange={(event) =>
                    onChange(index, {
                      ...cue,
                      end: Math.max(cue.start, Number(event.target.value) || 0),
                    })
                  }
                />
              </label>
            </div>
          </motion.li>
        );
      })}
    </ul>
  );
}
