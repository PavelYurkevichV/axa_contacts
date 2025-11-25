const API_BASE = import.meta.env.VITE_API_BASE || "/api";

export async function uploadContactsCsv(file) {
  const formData = new FormData();
  formData.append("file", file);

  const resp = await fetch(`${API_BASE}/upload`, {
    method: "POST",
    body: formData,
  });

  const data = await resp.json();
  if (!resp.ok) {
    const msg = data.detail || "Upload failed.";
    throw new Error(msg);
  }
  return data;
}

export async function fetchContacts({ page, pageSize, query }) {
  const params = new URLSearchParams();
  params.set("page", String(page));
  params.set("page_size", String(pageSize));
  if (query && query.trim()) {
    params.set("q", query.trim());
  }

  const resp = await fetch(`${API_BASE}/contacts?${params.toString()}`);
  const data = await resp.json();
  if (!resp.ok) {
    const msg = data.detail || "Failed to load contacts.";
    throw new Error(msg);
  }
  return data;
}


