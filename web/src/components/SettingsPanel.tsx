import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ChevronDown, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { useI18n } from "../i18n";
import type { JobOptions } from "../lib/types";

interface Props {
  options: JobOptions;
  onChange: (options: JobOptions) => void;
  models: string[];
  formats: string[];
}

export function SettingsPanel({ options, onChange, models, formats }: Props) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const reduced = useReducedMotion();
  const update = <K extends keyof JobOptions>(key: K, value: JobOptions[K]) =>
    onChange({ ...options, [key]: value });

  return (
    <div className="card overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-controls="advanced-settings"
        className="flex w-full items-center gap-3 px-4 py-3.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--accent)]"
      >
        <SlidersHorizontal className="h-4 w-4 text-[var(--accent)]" aria-hidden />
        <span className="flex-1 text-sm font-semibold">{t("upload.settings")}</span>
        <span className="muted hidden text-xs sm:inline">{t("upload.settingsHint")}</span>
        <motion.span animate={reduced ? undefined : { rotate: open ? 180 : 0 }}>
          <ChevronDown className="h-4 w-4" aria-hidden />
        </motion.span>
      </button>

      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            id="advanced-settings"
            key="settings"
            initial={reduced ? { height: "auto" } : { height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={reduced ? { height: 0 } : { height: 0, opacity: 0 }}
            transition={{ duration: reduced ? 0 : 0.28, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="grid gap-4 border-t border-[var(--border)] p-4 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <label className="label" htmlFor="setting-model">
                  {t("upload.model")}
                </label>
                <select
                  id="setting-model"
                  className="input"
                  value={options.model}
                  onChange={(event) => update("model", event.target.value)}
                >
                  {[...new Set([options.model, ...models])].map((model) => (
                    <option key={model} value={model}>
                      {model}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="label" htmlFor="setting-language">
                  {t("upload.language")}
                </label>
                <input
                  id="setting-language"
                  className="input"
                  value={options.language}
                  placeholder="auto"
                  onChange={(event) => update("language", event.target.value)}
                />
              </div>

              <div>
                <label className="label" htmlFor="setting-task">
                  {t("upload.task")}
                </label>
                <select
                  id="setting-task"
                  className="input"
                  value={options.task}
                  onChange={(event) => update("task", event.target.value as JobOptions["task"])}
                >
                  <option value="transcribe">{t("upload.transcribe")}</option>
                  <option value="translate">{t("upload.translateTask")}</option>
                </select>
              </div>

              <div>
                <label className="label" htmlFor="setting-target">
                  {t("upload.target")}
                </label>
                <input
                  id="setting-target"
                  className="input"
                  value={options.translate_to}
                  placeholder={t("upload.targetHint")}
                  onChange={(event) => update("translate_to", event.target.value)}
                />
              </div>

              <div className="sm:col-span-2">
                <label className="label" htmlFor="setting-prompt">
                  {t("upload.prompt")}
                </label>
                <input
                  id="setting-prompt"
                  className="input"
                  value={options.initial_prompt}
                  placeholder={t("upload.promptPlaceholder")}
                  onChange={(event) => update("initial_prompt", event.target.value)}
                />
              </div>

              <div className="flex items-center gap-3">
                <input
                  id="setting-vad"
                  type="checkbox"
                  checked={options.vad_filter}
                  onChange={(event) => update("vad_filter", event.target.checked)}
                  className="h-4 w-4 rounded border-[var(--border-strong)] accent-[var(--accent)]"
                />
                <label htmlFor="setting-vad" className="text-sm">
                  {t("upload.vad")}
                </label>
              </div>

              <fieldset className="sm:col-span-2 lg:col-span-3">
                <legend className="label">{t("upload.formats")}</legend>
                <div className="flex flex-wrap gap-2">
                  {formats.map((format) => {
                    const active = options.formats.includes(format);
                    return (
                      <button
                        key={format}
                        type="button"
                        aria-pressed={active}
                        onClick={() =>
                          update(
                            "formats",
                            active
                              ? options.formats.filter((item) => item !== format)
                              : [...options.formats, format].sort(),
                          )
                        }
                        className={`rounded-lg border px-3 py-1.5 font-mono text-xs transition ${
                          active
                            ? "border-[var(--accent)] text-[var(--accent)]"
                            : "border-[var(--border)] text-[var(--muted)] hover:text-[var(--text)]"
                        }`}
                      >
                        .{format}
                      </button>
                    );
                  })}
                </div>
              </fieldset>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
