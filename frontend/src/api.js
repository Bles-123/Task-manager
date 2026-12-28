export async function api(path, method = "GET", body) {
  const token = sessionStorage.getItem("token");
  const res = await fetch("/api" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token && { Authorization: `Bearer ${token}` }),
    },
    body: body && JSON.stringify(body),
  });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (res.ok) return data;
  if (res.status === 401 && token) {
    sessionStorage.clear();
    location.reload();
  }
  const detail = Array.isArray(data.detail)
    ? data.detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(", ")
    : data.detail;
  throw new Error(detail || "Something went wrong. Is the server running?");
}

export const LABELS = { todo: "Todo", in_progress: "In Progress", completed: "Completed" };
export const PRIORITY = { 1: "Low", 2: "Medium", 3: "High" };
export const formData = (e) => Object.fromEntries(new FormData(e.target));
// SQLite stores UTC as "YYYY-MM-DD HH:MM:SS".
export const day = (s) => new Date(s.replace(" ", "T") + "Z")
  .toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
export const isOverdue = (t) =>
  t.status !== "completed" && !!t.due_date && t.due_date < new Date().toLocaleDateString("en-CA");
