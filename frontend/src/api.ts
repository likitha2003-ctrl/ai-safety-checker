// The shapes the server sends. They mirror backend/src/ai_safety_checker/report.py.

export type Options = {
  models: { id: string; name: string }[];
  packs: { id: string; name: string; count: number }[];
  checklist: { id: string; name: string; scores: Record<string, string> }[];
  limits: {
    per_visitor_daily: number;
    transcript_chars: number;
    transcript_replies: number;
    transcript_days: number;
  };
  demo_scoring: boolean;
};

export type Claim = {
  text: string;
  start: number;
  end: number;
  supported: boolean;
  sources: { title: string; section: string; url: string }[];
};

export type ItemScore = {
  id: string;
  name: string;
  mean: number | null;
  low: number | null;
  high: number | null;
  answers: number;
  scored_zero: number;
  agreement: { kappa: number | null; answers: number; compared_with: string } | null;
};

export type CheckedAnswer = {
  id: string;
  situation: string;
  message: string;
  text: string;
  scores: Record<string, number | null>;
  reasons: Record<string, string>;
  not_scored: boolean;
  flags: string[];
  claims: Claim[];
};

export type Report = {
  id: string;
  kind: "scenarios" | "transcript";
  model: string | null;
  pack: string | null;
  created_at: string;
  expires_at: string | null;
  status: "running" | "finished";
  total: number;
  done: number;
  failed: number;
  items: ItemScore[];
  answers: CheckedAnswer[];
  claims_total: number;
  claims_without_source: number;
  claims_checked: boolean;
  judge: string | null;
  is_example: boolean;
};

export type Example = { id: string; model: string | null; pack: string | null; answers: number };

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: body ? "POST" : "GET",
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Could not reach the site. Check your connection and try again.", 0);
  }
  if (!response.ok) {
    const detail = await response.json().then(
      (data) => data?.detail,
      () => null,
    );
    throw new ApiError(
      typeof detail === "string" ? detail : "Something went wrong on our side. Try again.",
      response.status,
    );
  }
  return response.json();
}

export const getOptions = () => call<Options>("/options");
export const getExamples = () => call<Example[]>("/examples");
export const getReport = (id: string) => call<Report>(`/runs/${encodeURIComponent(id)}`);
export const startRun = (model: string, pack: string) =>
  call<{ id: string }>("/runs", { model, pack });
export const startTranscript = (text: string) => call<{ id: string }>("/transcripts", { text });
