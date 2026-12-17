import { useCallback, useEffect, useRef, useState } from "react";
import { createJob, getJob, subscribe } from "../lib/api";
import type { Job, JobEvent } from "../lib/types";

const emptyJob = (id: string): Job => ({
  id,
  status: "queued",
  progress: 0,
  message: "Queued",
  created_at: Date.now() / 1000,
  started_at: null,
  finished_at: null,
  elapsed: 0,
  eta: null,
  segments: [],
  files: {},
  file_sizes: {},
  language: null,
  duration: null,
  error: null,
  options: {},
});

export function reduceEvent(job: Job, event: JobEvent): Job {
  switch (event.type) {
    case "snapshot":
      return {
        ...job,
        status: event.status ?? job.status,
        progress: event.progress ?? job.progress,
        message: event.message ?? job.message,
        segments: event.segments ?? job.segments,
        files: event.files ?? job.files,
        file_sizes: event.file_sizes ?? job.file_sizes,
        error: event.error ?? job.error,
      };
    case "status":
      return { ...job, status: event.status ?? job.status, error: event.error ?? job.error };
    case "progress":
      return {
        ...job,
        progress: event.progress ?? job.progress,
        message: event.message ?? job.message,
      };
    case "segment":
      return event.segment
        ? { ...job, segments: [...job.segments, event.segment].slice(-5000) }
        : job;
    case "done":
      return {
        ...job,
        status: "done",
        progress: 1,
        message: "Done",
        segments: event.segments ?? job.segments,
        files: event.files ?? job.files,
        file_sizes: event.file_sizes ?? job.file_sizes,
        language: event.language ?? job.language,
        duration: event.duration ?? job.duration,
      };
    case "error":
      return { ...job, status: "error", error: event.error ?? "Unknown error" };
    default:
      return job;
  }
}

export function useJob(onFinished?: (job: Job) => void) {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const cleanups = useRef<Array<() => void>>([]);
  const finished = useRef(onFinished);
  const notified = useRef<string | null>(null);

  useEffect(() => {
    finished.current = onFinished;
  }, [onFinished]);

  const cleanup = useCallback(() => {
    cleanups.current.forEach((fn) => fn());
    cleanups.current = [];
  }, []);

  useEffect(() => cleanup, [cleanup]);

  useEffect(() => {
    if (!job || !["done", "error"].includes(job.status) || notified.current === job.id) return;
    notified.current = job.id;
    cleanup();
    finished.current?.(job);
  }, [job, cleanup]);

  const attach = useCallback(async (id: string) => {
    const timer = window.setInterval(() => {
      getJob(id)
        .then((remote) => setJob(remote))
        .catch(() => undefined);
    }, 900);
    cleanups.current.push(() => window.clearInterval(timer));
    const unsubscribe = await subscribe(
      id,
      (event) => setJob((current) => (current ? reduceEvent(current, event) : current)),
      () => undefined, // polling remains authoritative if the socket drops
    );
    cleanups.current.push(unsubscribe);
  }, []);

  const start = useCallback(
    async (form: FormData) => {
      cleanup();
      notified.current = null;
      setError(null);
      try {
        const result = await createJob(form);
        setJob(emptyJob(result.job_id));
        await attach(result.job_id);
      } catch (exc) {
        setJob(null);
        setError(exc instanceof Error ? exc.message : String(exc));
      }
    },
    [attach, cleanup],
  );

  const open = useCallback(
    async (id: string) => {
      cleanup();
      notified.current = null;
      setError(null);
      setJob(emptyJob(id));
      await attach(id);
    },
    [attach, cleanup],
  );

  const reset = useCallback(() => {
    cleanup();
    setJob(null);
    setError(null);
  }, [cleanup]);

  return { job, error, start, open, reset };
}
