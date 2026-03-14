export interface DocumentDTO {
  id: string;
  filename: string;
  fileSize: number;
  mimeType: string;
  status: string;
  uploadedAt: string;
  pageCount: number | null;
  chunkCount: number;
  embeddingCount: number;
  processedAt: string | null;
  failureReason: string | null;
}

interface DocumentListDTO {
  documents: DocumentDTO[];
  total: number;
}

interface DocumentStatusDTO {
  id: string;
  status: string;
  failureReason: string | null;
}

const BASE = "/api";

export async function fetchDocuments(): Promise<DocumentDTO[]> {
  const res = await fetch(`${BASE}/documents`);
  if (!res.ok) throw new Error("Failed to fetch documents");
  const data: DocumentListDTO = await res.json();
  return data.documents;
}

export async function uploadDocument(file: File): Promise<DocumentDTO> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/documents`, { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.message || "Upload failed");
  }
  return res.json();
}

export async function fetchDocumentStatus(
  id: string
): Promise<DocumentStatusDTO> {
  const res = await fetch(`${BASE}/documents/${id}/status`);
  if (!res.ok) throw new Error("Failed to fetch status");
  return res.json();
}

export async function fetchDocument(id: string): Promise<DocumentDTO> {
  const res = await fetch(`${BASE}/documents/${id}`);
  if (!res.ok) throw new Error("Failed to fetch document");
  return res.json();
}

export async function deleteDocument(id: string): Promise<void> {
  const res = await fetch(`${BASE}/documents/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete document");
}
