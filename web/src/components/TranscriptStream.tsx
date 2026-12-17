import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useRef } from "react";
import { useI18n } from "../i18n";
import { timestamp } from "../lib/format";
import type { Segment } from "../lib/types";

interface Props {
  segments: Segment[];
  waiting?: boolean;
  className?: string;
}

export function TranscriptStream({ segments, waiting = false, className = "" }: Props) {
  const { t } = useI18n();
  const reduced = useReducedMotion();
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: reduced ? "auto" : "smooth", block: "nearest" });
  }, [segments.length, reduced]);

  return (
    <div
      className={`overflow-y-auto rounded-2xl border border-[var(--border)] p-4 ${className}`}
      style={{ background: "color-mix(in srgb, var(--text) 2.5%, transparent)" }}
      role="log"
      aria-live="polite"
      aria-label={t("processing.streaming")}
    >
      {segments.length === 0 && (
        <p className="muted py-8 text-center text-sm">{t("processing.waiting")}</p>
      )}
      <motion.ol className="space-y-2" initial={false}>
        <AnimatePresence initial={false}>
          {segments.map((cue, index) => (
            <motion.li
              key={`${cue.id ?? index}-${index}`}
              initial={reduced ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: reduced ? 0 : 0.22, delay: reduced ? 0 : Math.min(index * 0.015, 0.2) }}
              className="flex gap-3 rounded-xl border border-[var(--border)] px-3 py-2.5 text-sm"
              style={{ background: "color-mix(in srgb, var(--text) 3%, transparent)" }}
            >
              <span className="mt-0.5 shrink-0 font-mono text-[11px] text-[var(--accent)]">
                {timestamp(cue.start, ".")}
              </span>
              <span className="leading-relaxed">{cue.text}</span>
            </motion.li>
          ))}
        </AnimatePresence>
      </motion.ol>
      {waiting && !segments.length && (
        <motion.div
          className="mx-auto mt-2 h-1 w-24 overflow-hidden rounded-full"
          style={{ background: "var(--border)" }}
          aria-hidden
        >
          <motion.div
            className="h-full rounded-full"
            style={{ background: "linear-gradient(90deg, #818cf8, #22d3ee)" }}
            animate={reduced ? undefined : { x: ["-100%", "200%"] }}
            transition={{ duration: 1.4, repeat: Infinity, ease: "linear" }}
          />
        </motion.div>
      )}
      <div ref={endRef} />
    </div>
  );
}
