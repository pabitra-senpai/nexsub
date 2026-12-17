import { motion } from "framer-motion";
import { Download } from "lucide-react";
import { useI18n } from "../i18n";
import { downloadUrl } from "../lib/api";
import type { Job } from "../lib/types";

interface Props {
  job: Job;
  onBack: () => void;
}

/** Placeholder until the full editor lands; keeps the route buildable. */
export function Editor({ job, onBack }: Props) {
  const { t } = useI18n();
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-4xl px-4 py-12 sm:px-6"
    >
      <button type="button" onClick={onBack} className="btn-ghost mb-6 text-xs">
        {t("editor.back")}
      </button>
      <h1 className="text-3xl font-semibold tracking-tight">{t("editor.title")}</h1>
      <p className="muted mt-2 text-sm">{t("editor.subtitle")}</p>
      <div className="card mt-8 flex flex-wrap gap-3 p-6">
        {Object.keys(job.files).map((format) => (
          <a
            key={format}
            className="btn-ghost"
            href={downloadUrl(job.id, format)}
            download
          >
            <Download className="h-4 w-4" aria-hidden />
            .{format}
          </a>
        ))}
      </div>
    </motion.div>
  );
}
