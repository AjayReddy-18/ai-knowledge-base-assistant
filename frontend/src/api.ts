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

// ---------------------------------------------------------------------------
// Chat Sessions
// ---------------------------------------------------------------------------

export interface SessionDTO {
  id: string;
  title: string | null;
  messageCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface SourceDTO {
  documentFilename: string;
  chunkExcerpt: string;
  relevanceScore: number;
  rank: number;
}

export interface MessageDTO {
  type: "query" | "response";
  id: string;
  questionText?: string;
  status?: string;
  answerText?: string;
  sources?: SourceDTO[];
  modelId?: string;
  createdAt: string;
}

interface SessionDetailDTO extends SessionDTO {
  messages: MessageDTO[];
}

interface SessionListDTO {
  sessions: SessionDTO[];
  total: number;
}

export async function createSession(): Promise<SessionDTO> {
  const res = await fetch(`${BASE}/sessions`, { method: "POST" });
  if (!res.ok) throw new Error("Failed to create session");
  return res.json();
}

export async function fetchSessions(): Promise<SessionDTO[]> {
  const res = await fetch(`${BASE}/sessions`);
  if (!res.ok) throw new Error("Failed to fetch sessions");
  const data: SessionListDTO = await res.json();
  return data.sessions;
}

export async function fetchSessionDetail(
  id: string,
): Promise<SessionDetailDTO> {
  const res = await fetch(`${BASE}/sessions/${id}`);
  if (!res.ok) throw new Error("Failed to fetch session");
  return res.json();
}

export async function deleteSession(id: string): Promise<void> {
  const res = await fetch(`${BASE}/sessions/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete session");
}

export async function submitQuery(
  sessionId: string,
  question: string,
): Promise<Response> {
  return fetch(`${BASE}/sessions/${sessionId}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
}
