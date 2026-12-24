import { useEffect, useState } from "react";
import { getReport, type Report } from "./api";

/** Loads a report and keeps it fresh while the test runs. */
export function useReport(id: string | null): { report: Report | null; error: string | null } {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setReport(null);
    setError(null);
    if (!id) return;
    let stopped = false;
    let events: EventSource | undefined;

    const load = async () => {
      try {
        const latest = await getReport(id);
        if (stopped) return;
        setReport(latest);
        setError(null);
        if (latest.status === "finished") events?.close();
        return latest;
      } catch (problem) {
        if (!stopped) setError((problem as Error).message);
      }
    };

    void load().then((first) => {
      if (stopped || first?.status !== "running") return;
      // The browser reconnects by itself if the line drops.
      events = new EventSource(`/api/runs/${encodeURIComponent(id)}/events`);
      events.onmessage = () => void load();
    });
    return () => {
      stopped = true;
      events?.close();
    };
  }, [id]);

  return { report, error };
}
