import { AnimatePresence, motion } from "framer-motion";
import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { TopBar } from "./components/TopBar";
import { ToastProvider, useToast } from "./components/Toast";
import { I18nProvider, useI18n } from "./i18n";
import { ThemeProvider } from "./theme";
import { useJob } from "./hooks/useJob";
import { getInfo, getJob } from "./lib/api";
import { listJobs, removeJob, saveJob } from "./lib/history";
import type { HistoryEntry, Job, JobOptions, ServerInfo } from "./lib/types";
import { Landing } from "./pages/Landing";
import { Processing } from "./pages/Processing";
import { History } from "./pages/History";

const Editor = lazy(() => import("./pages/Editor").then((module) => ({ default: module.Editor })));

type View = "studio" | "processing" | "editor" | "history";

function Studio() {
  const { t } = useI18n();
  const { notify } = useToast();
  const [view, setView] = useState<View>("studio");
  const [info, setInfo] = useState<ServerInfo | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [options, setOptions] = useState<JobOptions>({
    model: "small",
    language: "auto",
    task: "transcribe",
    translate_to: "",
    vad_filter: true,
    initial_prompt: "",
    formats: ["srt", "vtt", "json", "txt"],
    burn: false,
    font_size: "",
    output_dir: "",
  });

  useEffect(() => {
    getInfo()
      .then((data) => {
        setInfo(data);
        setOptions((current) => ({ ...current, model: data.default_model }));
      })
      .catch((exc) => notify(String(exc), "error"));
    listJobs().then(setHistory).catch(() => undefined);
  }, [notify]);

  useEffect(() => {
    if (options.formats.length === 0) setOptions((current) => ({ ...current, formats: ["srt"] }));
  }, [options.formats.length]);

  const onFinished = useCallback(
    (job: Job) => {
      if (job.status === "done") {
        setView("editor");
        const filename = String(job.options.filename ?? "media");
        saveJob({
          id: job.id,
          filename,
          createdAt: job.created_at * 1000,
          status: job.status,
          language: job.language,
          cues: job.segments.length,
        })
          .then(() => listJobs().then(setHistory))
          .catch(() => undefined);
        notify(`${filename} — ${t("processing.openEditor")}`, "success");
      } else {
        notify(job.error ?? t("processing.error"), "error");
      }
    },
    [notify, t],
  );

  const { job, error, start, open, reset } = useJob(onFinished);

  useEffect(() => {
    if (job?.status === "queued" || job?.status === "processing") setView("processing");
  }, [job?.status]);

  const handleStart = (file: File) => {
    const form = new FormData();
    form.append("file", file);
    form.append("model", options.model);
    form.append("language", options.language);
    form.append("task", options.task);
    form.append("translate_to", options.translate_to);
    form.append("vad_filter", String(options.vad_filter));
    form.append("initial_prompt", options.initial_prompt);
    form.append("formats", options.formats.join(","));
    form.append("burn", String(options.burn));
    if (options.font_size.trim()) form.append("font_size", options.font_size.trim());
    form.append("output_dir", options.output_dir);
    void start(form);
  };

  const go = (next: View) => {
    if (next === "studio") reset();
    setView(next);
  };

  return (
    <div className="min-h-screen">
      <TopBar
        current={view}
        onNavigate={(next) => go(next)}
      />
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={view}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.22 }}
        >
          {view === "studio" && (
            <Landing
              info={info}
              options={options}
              onOptionsChange={setOptions}
              onStart={handleStart}
              busy={job?.status === "queued" || job?.status === "processing"}
              error={error}
            />
          )}
          {view === "processing" && job && (
            <Processing
              job={job}
              onOpenEditor={() => setView("editor")}
              onReset={() => go("studio")}
            />
          )}
          {view === "editor" && job && (
            <Suspense fallback={<p className="muted p-12 text-center">{t("common.loading")}</p>}>
              <Editor job={job} onBack={() => setView("processing")} />
            </Suspense>
          )}
          {view === "history" && (
            <History
              entries={history}
              onOpen={(id) => {
                // Job files expire on the server (NEXSUB_WEB_JOB_TTL); drop
                // stale history entries instead of showing an empty screen.
                void getJob(id)
                  .then(() => {
                    void open(id);
                    setView("processing");
                  })
                  .catch(() => {
                    void removeJob(id).then(() => listJobs().then(setHistory));
                    notify(t("history.expired"), "error");
                  });
              }}
              onDelete={(id) => {
                void removeJob(id).then(() => listJobs().then(setHistory));
              }}
            />
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <I18nProvider>
        <ToastProvider>
          <Studio />
        </ToastProvider>
      </I18nProvider>
    </ThemeProvider>
  );
}
