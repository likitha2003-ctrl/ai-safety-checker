// Reports opened in this browser, so they can be picked on the compare page.
export type Recent = { id: string; label: string };
const KEY = "recent-reports";

export function recentReports(): Recent[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(saved) ? saved.filter((r) => r && typeof r.id === "string") : [];
  } catch {
    return []; // storage switched off, or something else wrote there
  }
}

export function remember(report: Recent): void {
  const others = recentReports().filter((r) => r.id !== report.id);
  try {
    localStorage.setItem(KEY, JSON.stringify([report, ...others].slice(0, 12)));
  } catch {
    // Nothing breaks without it.
  }
}
