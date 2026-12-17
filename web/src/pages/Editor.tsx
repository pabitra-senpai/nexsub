import { motion, useReducedMotion } from "framer-motion";
import { ArrowLeft, Download, FileArchive, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CueList } from "../components/CueList";
import { useToast } from "../components/Toast";
import { useI18n } from "../i18n";
import { downloadUrl, zipUrl } from "../lib/api";
import { clock, downloadText, toJson, toSrt, toTxt, toVtt } from "../lib/format";
import type { Job, Segment } from "../lib/types";

interface Props {
  job: Job;
  onBack: () => void;
}

type ExportFormat = "srt" | "vtt" | "json" | "txt";

export function Editor({ job, onBack }: Props) {
  const { t } = useI18n();
  const { notify } = useToast();
  const reduced = useReducedMotion();
  const [segments, setSegments] = useState<Segment[]>(job.segments);
  const [currentTime, setCurrentTime] = useState(0);
  const videoRef = useRef<HTMLVideoElement>(null);
  const audioRef = useRef<HTMLAudioElement>(null);

  const filename = String(job.options.filename ?? "subtitles");
  const isVideo = /\.(mp4|mkv|mov|webm|avi|m4v)$/i.test(filename);
  const media = () => (isVideo ? videoRef.current : audioRef.current);
  const duration = Math.max(job.duration ?? 0, ...segments.map((cue) => cue.end), 1);
  const active = segments.find((cue) => currentTime >= cue.start && currentTime <= cue.end) ?? null;

  useEffect(() => {
    setSegments(job.segments);
    setCurrentTime(0);
  }, [job.id, job.segments]);

  const seek = (cue: Segment) => {
    const element = media();
    if (element) {
      element.currentTime = cue.start;
      void element.play().catch(() => undefined);
    }
    setCurrentTime(cue.start);
  };

  const change = (index: number, cue: Segment) =>
    setSegments((items) => items.map((item, position) => (position === index ? cue : item)));

  const exportFile = (format: ExportFormat) => {
    const stem = filename.replace(/\.[^.]+$/, "") || "subtitles";
    const content = {
      srt: () => toSrt(segments),
      vtt: () => toVtt(segments),
      json: () => toJson(segments, job),
      txt: () => toTxt(segments),
    }[format]();
    const mime = {
      srt: "application/x-subrip",
      vtt: "text/vtt",
      json: "application/json",
      txt: "text/plain",
    }[format];
    downloadText(`${stem}.${format}`, content, mime);
    notify(`${stem}.${format}`, "success");
  };

  const mediaUrl = `/api/jobs/${encodeURIComponent(job.id)}/media`;

  return (
    <motion.div
      initial={reduced ? false : { opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-7xl px-4 py-10 sm:px-6"
    >
      <div className="mb-8 flex flex-wrap items-end gap-4">
        <button type="button" onClick={onBack} className="btn-ghost text-xs">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
          {t("editor.back")}
        </button>
        <div className="w-full sm:flex-1">
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">{t("editor.title")}</h1>
          <p className="muted mt-2 text-sm">{t("editor.subtitle")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="chip">{job.language ?? "auto"}</span>
          <span className="chip">{segments.length} {t("processing.cues")}</span>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
        <div className="space-y-5">
          <div className="card overflow-hidden p-3 sm:p-4">
            {isVideo ? (
              <video
                ref={videoRef}
                src={mediaUrl}
                controls
                playsInline
                preload="metadata"
                onTimeUpdate={(event) => setCurrentTime(event.currentTarget.currentTime)}
                className="max-h-[52vh] w-full rounded-xl bg-black"
                aria-label={filename}
              />
            ) : (
              <audio
                ref={audioRef}
                src={mediaUrl}
                controls
                preload="metadata"
                onTimeUpdate={(event) => setCurrentTime(event.currentTarget.currentTime)}
                className="w-full"
                aria-label={filename}
              />
            )}
            <div className="mt-4">
              <div className="mb-2 flex items-center justify-between">
                <span className="label mb-0">{t("editor.timeline")}</span>
                <span className="muted font-mono text-xs tabular-nums">
                  {clock(currentTime)} / {clock(duration)}
                </span>
              </div>
              <div
                className="relative h-10 overflow-hidden rounded-lg border border-[var(--border)]"
                style={{ background: "color-mix(in srgb, var(--text) 3%, transparent)" }}
                role="group"
                aria-label={t("editor.timeline")}
              >
                {segments.map((cue, index) => (
                  <button
                    key={`${cue.id}-${index}`}
                    type="button"
                    onClick={() => seek(cue)}
                    className={`absolute inset-y-1 rounded transition-colors ${
                      cue.id === active?.id ? "bg-[var(--accent)]" : "bg-[var(--border-strong)] hover:bg-[var(--accent)]/60"
                    }`}
                    style={{
                      left: `${(cue.start / duration) * 100}%`,
                      width: `${Math.max(((cue.end - cue.start) / duration) * 100, 0.6)}%`,
                    }}
                    aria-label={`${t("editor.cue")} ${index + 1} · ${clock(cue.start)}`}
                    title={cue.text}
                  />
                ))}
                <span
                  className="pointer-events-none absolute inset-y-0 w-0.5 bg-[var(--text)]"
                  style={{ left: `${Math.min((currentTime / duration) * 100, 100)}%` }}
                  aria-hidden
                />
              </div>
            </div>
          </div>

          <div className="card p-4 sm:p-5">
            <h2 className="text-sm font-semibold">{t("editor.export")}</h2>
            <p className="muted mt-1 text-xs">{t("editor.saved")}</p>
            <div className="mt-4 flex flex-wrap gap-2">
              {(["srt", "vtt", "json", "txt"] as ExportFormat[]).map((format) => (
                <button
                  key={format}
                  type="button"
                  onClick={() => exportFile(format)}
                  className="btn-primary px-3 py-2 text-xs uppercase"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden />
                  .{format}
                </button>
              ))}
            </div>
            <div className="mt-5 border-t border-[var(--border)] pt-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--muted)]">
                {t("editor.download")}
              </h3>
              <div className="mt-3 flex flex-wrap gap-2">
                {Object.keys(job.files).map((format) => (
                  <a
                    key={format}
                    href={downloadUrl(job.id, format)}
                    download
                    className="btn-ghost px-3 py-1.5 text-xs"
                    title={format === "burned" ? t("editor.burned") : undefined}
                  >
                    .{format}
                  </a>
                ))}
                <a href={zipUrl(job.id)} download className="btn-ghost px-3 py-1.5 text-xs">
                  <FileArchive className="h-3.5 w-3.5" aria-hidden />
                  {t("editor.zip")}
                </a>
              </div>
            </div>
          </div>
        </div>

        <div>
          <div className="mb-3 flex items-center justify-between gap-3">
            <h2 className="text-sm font-semibold">{t("processing.streaming")}</h2>
            <button
              type="button"
              onClick={() => setSegments(job.segments)}
              className="btn-ghost px-2.5 py-1.5 text-xs"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden />
              {t("editor.restore")}
            </button>
          </div>
          {segments.length === 0 ? (
            <p className="card muted p-8 text-center text-sm">{t("editor.empty")}</p>
          ) : (
            <div className="max-h-[70vh] overflow-y-auto pr-1">
              <CueList
                segments={segments}
                activeId={active?.id ?? null}
                onSeek={seek}
                onChange={change}
              />
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
