import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { AudioLines, FileUp, UploadCloud } from "lucide-react";
import { useRef, useState, type DragEvent, type KeyboardEvent } from "react";
import { useI18n } from "../i18n";

interface Props {
  onFiles: (files: File[]) => void;
  disabled?: boolean;
  accept?: string;
}

export function UploadZone({ onFiles, disabled = false, accept }: Props) {
  const { t } = useI18n();
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const reduced = useReducedMotion();

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    const files = Array.from(event.dataTransfer.files);
    if (files.length) onFiles(files);
  };

  const handleKey = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (!disabled) input.current?.click();
    }
  };

  return (
    <motion.div
      role="button"
      tabIndex={disabled ? -1 : 0}
      aria-label={t("upload.drop")}
      aria-disabled={disabled}
      onClick={() => !disabled && input.current?.click()}
      onKeyDown={handleKey}
      onDragEnter={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragOver={(event) => event.preventDefault()}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
      }}
      onDrop={handleDrop}
      animate={reduced ? undefined : { scale: dragging ? 1.008 : 1 }}
      className={`group relative overflow-hidden rounded-3xl border border-dashed px-6 py-12 text-center
        outline-none transition-all duration-300 focus-visible:ring-2 focus-visible:ring-[var(--accent)]
        sm:py-16 ${dragging ? "border-[var(--accent)]" : "border-[var(--border-strong)]"}`}
      style={{
        background: dragging
          ? "color-mix(in srgb, var(--accent) 12%, transparent)"
          : "color-mix(in srgb, var(--text) 2.5%, transparent)",
      }}
    >
      <AnimatePresence>
        {dragging && (
          <motion.div
            className="pointer-events-none absolute inset-0 rounded-3xl"
            style={{
              background:
                "radial-gradient(60% 80% at 50% 0%, color-mix(in srgb, var(--accent) 28%, transparent), transparent 70%)",
            }}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          />
        )}
      </AnimatePresence>

      <input
        ref={input}
        type="file"
        accept={accept ?? ".mp4,.mkv,.mov,.webm,.avi,.m4v,.mp3,.wav,.m4a,.aac,.flac,.ogg,.opus"}
        className="sr-only"
        aria-label={t("upload.browse")}
        disabled={disabled}
        onChange={(event) => {
          const files = Array.from(event.target.files ?? []);
          if (files.length) onFiles(files);
          event.target.value = "";
        }}
      />

      <motion.div
        className="relative mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl border border-[var(--border)]"
        style={{
          background: "linear-gradient(140deg, color-mix(in srgb, var(--accent) 30%, transparent), transparent)",
        }}
        animate={reduced ? undefined : { y: dragging ? -4 : 0, rotate: dragging ? -4 : 0 }}
      >
        {dragging ? (
          <FileUp className="h-7 w-7 text-[var(--accent)]" aria-hidden />
        ) : (
          <UploadCloud className="h-7 w-7 text-[var(--accent)]" aria-hidden />
        )}
      </motion.div>

      <p className="relative text-lg font-semibold tracking-tight sm:text-xl">{t("upload.drop")}</p>
      <p className="muted relative mt-1.5 text-sm">
        {t("upload.browse")} · <span className="hidden sm:inline">{t("upload.hint")}</span>
      </p>
      <div className="relative mt-5 flex flex-wrap items-center justify-center gap-2">
        {["MP4", "MKV", "WEBM", "MP3", "WAV", "M4A"].map((format) => (
          <span key={format} className="chip font-mono">
            <AudioLines className="h-3 w-3" aria-hidden />
            {format}
          </span>
        ))}
      </div>
    </motion.div>
  );
}
