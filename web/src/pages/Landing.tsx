import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, Check, Cpu, LoaderCircle, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useI18n } from "../i18n";
import type { JobOptions, ServerInfo } from "../lib/types";
import { SettingsPanel } from "../components/SettingsPanel";
import { UploadZone } from "../components/UploadZone";

interface Props {
  info: ServerInfo | null;
  options: JobOptions;
  onOptionsChange: (options: JobOptions) => void;
  onStart: (file: File) => void;
  busy: boolean;
  error: string | null;
}

export function Landing({ info, options, onOptionsChange, onStart, busy, error }: Props) {
  const { t } = useI18n();
  const reduced = useReducedMotion();
  const [file, setFile] = useState<File | null>(null);

  const reveal = (delay: number) => ({
    initial: reduced ? { opacity: 1 } : { opacity: 0, y: 16 },
    animate: { opacity: 1, y: 0 },
    transition: { duration: reduced ? 0 : 0.5, delay: reduced ? 0 : delay, ease: "easeOut" as const },
  });

  return (
    <div className="relative isolate overflow-hidden">
      <div
        className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[520px]"
        style={{
          background:
            "radial-gradient(55% 60% at 50% -10%, color-mix(in srgb, var(--accent) 24%, transparent), transparent 70%)",
        }}
        aria-hidden
      />
      <div className="mx-auto max-w-5xl px-4 pb-20 pt-14 sm:px-6 sm:pt-20">
        <motion.div {...reveal(0)} className="text-center">
          <span className="chip mx-auto mb-6 border-[var(--accent)]/40 text-[var(--accent)]">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
            {t("upload.badge")}
          </span>
          <h1 className="gradient-text text-4xl font-semibold leading-[1.08] tracking-[-0.04em] sm:text-6xl">
            {t("upload.title")}
          </h1>
          <p className="muted mx-auto mt-5 max-w-2xl text-base leading-relaxed sm:text-lg">
            {t("upload.subtitle")}
          </p>
        </motion.div>

        <motion.div {...reveal(0.1)} className="mx-auto mt-10 max-w-3xl">
          <UploadZone
            disabled={busy}
            onFiles={(files) => setFile(files[0] ?? null)}
          />
          {file && (
            <motion.div
              initial={reduced ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="mt-3 flex items-center gap-2 text-sm"
              role="status"
            >
              <Check className="h-4 w-4 text-emerald-400" aria-hidden />
              <span className="font-medium">{t("upload.fileSelected")}:</span>
              <span className="muted truncate">{file.name}</span>
              <span className="muted ml-auto shrink-0">
                {(file.size / 1024 / 1024).toFixed(1)} MB
              </span>
            </motion.div>
          )}
          {error && (
            <p className="mt-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-300" role="alert">
              {t("upload.error")}: {error}
            </p>
          )}
        </motion.div>

        <motion.div {...reveal(0.18)} className="mx-auto mt-5 max-w-3xl">
          <SettingsPanel
            options={options}
            onChange={onOptionsChange}
            models={info?.models ?? ["tiny", "base", "small", "medium", "large-v3"]}
            formats={info?.formats ?? ["srt", "vtt", "txt", "json"]}
          />
        </motion.div>

        <motion.div {...reveal(0.24)} className="mx-auto mt-6 flex max-w-3xl flex-col items-center gap-4 sm:flex-row">
          <button
            type="button"
            disabled={!file || busy}
            onClick={() => file && onStart(file)}
            className="btn-primary w-full px-6 py-3 text-base sm:w-auto"
          >
            {busy ? (
              <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden />
            ) : (
              <ArrowRight className="h-4 w-4" aria-hidden />
            )}
            {busy ? t("upload.generating") : t("upload.generate")}
          </button>
          <div className="flex flex-wrap items-center justify-center gap-2">
            {info && (
              <>
                <span className="chip">
                  <Cpu className="h-3.5 w-3.5" aria-hidden />
                  {info.device} · {info.compute_type}
                </span>
                <span className="chip">v{info.version}</span>
                <span className="chip">{t("common.private")}</span>
              </>
            )}
          </div>
        </motion.div>

        <motion.div {...reveal(0.3)} className="mx-auto mt-12 grid max-w-5xl gap-4 md:grid-cols-2">
          <section className="card p-5" aria-label={t("guide.title")}>
            <h2 className="text-sm font-semibold">{t("guide.title")}</h2>
            <p className="muted mt-2 text-sm leading-relaxed">{t("guide.text")}</p>
          </section>
          <section className="card p-5" aria-label={t("examples.title")}>
            <h2 className="text-sm font-semibold">{t("examples.title")}</h2>
            <p className="muted mt-2 text-sm leading-relaxed">{t("examples.text")}</p>
          </section>
        </motion.div>
      </div>
    </div>
  );
}
