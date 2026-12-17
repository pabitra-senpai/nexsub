import { motion, useReducedMotion } from "framer-motion";
import { AlertTriangle, ArrowLeft, ArrowRight, Clock3, FileArchive, Type } from "lucide-react";
import { useI18n } from "../i18n";
import { zipUrl } from "../lib/api";
import { clock } from "../lib/format";
import type { Job } from "../lib/types";
import { ProgressRing } from "../components/ProgressRing";
import { TranscriptStream } from "../components/TranscriptStream";

interface Props {
  job: Job;
  onOpenEditor: () => void;
  onReset: () => void;
}

export function Processing({ job, onOpenEditor, onReset }: Props) {
  const { t } = useI18n();
  const reduced = useReducedMotion();

  return (
    <motion.div
      initial={reduced ? false : { opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-5xl px-4 py-10 sm:px-6 sm:py-14"
    >
      <button type="button" onClick={onReset} className="btn-ghost mb-6 text-xs">
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
        {t("processing.back")}
      </button>

      <div className="mb-8 text-center">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{t("processing.title")}</h1>
        <p className="muted mt-2 text-sm">{t("processing.subtitle")}</p>
      </div>

      <div className="grid gap-5 md:grid-cols-[auto_1fr]">
        <div className="card flex flex-col items-center justify-center gap-5 p-6">
          <ProgressRing value={job.progress} label={t("processing.title")} />
          <div className="flex gap-4 text-center">
            <div>
              <div className="label flex items-center justify-center gap-1">
                <Clock3 className="h-3 w-3" aria-hidden />
                {t("processing.elapsed")}
              </div>
              <p className="font-mono text-lg tabular-nums">{clock(job.elapsed)}</p>
            </div>
            <div>
              <div className="label flex items-center justify-center gap-1">
                <Clock3 className="h-3 w-3" aria-hidden />
                {t("processing.eta")}
              </div>
              <p className="font-mono text-lg tabular-nums">{clock(job.eta)}</p>
            </div>
          </div>
          <p className="muted max-w-[14rem] text-center text-xs" role="status">
            {job.message}
          </p>
          {job.status === "error" && (
            <p className="flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300" role="alert">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
              {job.error ?? t("processing.error")}
            </p>
          )}
          {job.status === "done" && (
            <>
              <button type="button" onClick={onOpenEditor} className="btn-primary w-full">
                {t("processing.openEditor")}
                <ArrowRight className="h-4 w-4" aria-hidden />
              </button>
              <a href={zipUrl(job.id)} download className="btn-ghost w-full text-xs">
                <FileArchive className="h-3.5 w-3.5" aria-hidden />
                {t("editor.zip")}
              </a>
              <div className="w-full space-y-1 text-left" aria-label="Output files">
                {Object.entries(job.files).map(([format, name]) => (
                  <p key={format} className="muted truncate text-[11px]">
                    {name}
                    {job.file_sizes?.[format] ? ` · ${(job.file_sizes[format] / 1024).toFixed(1)} KB` : ""}
                  </p>
                ))}
              </div>
            </>
          )}
        </div>

        <div className="flex min-h-[22rem] flex-col">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold">{t("processing.streaming")}</h2>
            <span className="chip">
              <Type className="h-3.5 w-3.5" aria-hidden />
              {job.segments.length} {t("processing.cues")}
            </span>
          </div>
          <TranscriptStream
            segments={job.segments}
            waiting={job.status === "processing" || job.status === "queued"}
            className="max-h-[32rem] flex-1"
          />
        </div>
      </div>
    </motion.div>
  );
}
