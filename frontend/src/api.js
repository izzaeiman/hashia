export class ApiError extends Error {}

async function request(path, options) {
  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new ApiError("network");
  }
  if (response.status === 204) return null;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(typeof body?.detail === "string" ? body.detail : "network");
  }
  return body;
}

export const getHealth = () => request("/health");
export const getDocuments = () => request("/documents");

export const ask = (question, history) =>
  request("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history }),
  });

export function addDocument(file, password) {
  const body = new FormData();
  body.append("file", file);
  return request("/documents", { method: "POST", headers: { "X-Admin-Token": password }, body });
}

export const removeDocument = (id, password) =>
  request(`/documents/${id}`, { method: "DELETE", headers: { "X-Admin-Token": password } });
