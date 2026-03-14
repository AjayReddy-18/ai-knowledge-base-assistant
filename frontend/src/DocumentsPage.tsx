import { useCallback, useEffect, useRef, useState } from "react";
import {
  type DocumentDTO,
  fetchDocuments,
  uploadDocument,
  fetchDocumentStatus,
  fetchDocument,
  deleteDocument,
} from "./api.ts";

const MAX_FILE_SIZE = 20 * 1024 * 1024;

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString();
}

export function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentDTO[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<DocumentDTO | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const pollingRef = useRef<Map<string, number>>(new Map());

  const loadDocuments = useCallback(async () => {
    try {
      if (import.meta.env.VITE_E2E) {
        await fetch("/api/test/reset", { method: "POST" });
      }
      const docs = await fetchDocuments();
      setDocuments(docs);
    } catch {
      /* loading state handles it */
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
    return () => {
      pollingRef.current.forEach((id) => clearInterval(id));
    };
  }, [loadDocuments]);

  const startPolling = useCallback((docId: string) => {
    if (pollingRef.current.has(docId)) return;

    const interval = window.setInterval(async () => {
      try {
        const status = await fetchDocumentStatus(docId);

        setDocuments((prev) =>
          prev.map((d) =>
            d.id === docId
              ? { ...d, status: status.status, failureReason: status.failureReason }
              : d
          )
        );

        if (status.status === "ready" || status.status === "failed") {
          clearInterval(interval);
          pollingRef.current.delete(docId);
          if (status.status === "ready") {
            const full = await fetchDocument(docId);
            setDocuments((prev) =>
              prev.map((d) => (d.id === docId ? full : d))
            );
          }
        }
      } catch {
        clearInterval(interval);
        pollingRef.current.delete(docId);
      }
    }, 1000);

    pollingRef.current.set(docId, interval);
  }, []);

  const handleUpload = async () => {
    setUploadError(null);
    const file = fileInputRef.current?.files?.[0];
    if (!file) return;

    if (
      !file.name.toLowerCase().endsWith(".pdf") ||
      file.type !== "application/pdf"
    ) {
      setUploadError("Only PDF files are accepted.");
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setUploadError("File size must not exceed 20 MB.");
      return;
    }

    try {
      const doc = await uploadDocument(file);
      setDocuments((prev) => [...prev, doc]);
      if (fileInputRef.current) fileInputRef.current.value = "";
      if (doc.status === "uploading" || doc.status === "processing") {
        startPolling(doc.id);
      }
    } catch (err: unknown) {
      setUploadError(err instanceof Error ? err.message : "Upload failed");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await deleteDocument(deleteTarget.id);
      setDocuments((prev) => prev.filter((d) => d.id !== deleteTarget.id));
    } catch {
      /* ignore */
    }
    setDeleteTarget(null);
  };

  if (loading) {
    return (
      <div className="app">
        <h1>Documents</h1>
        <div data-testid="loading-skeleton" className="skeleton">
          <div className="skeleton-row" />
          <div className="skeleton-row" />
          <div className="skeleton-row" />
        </div>
      </div>
    );
  }

  return (
    <div className="app">
      <h1>Documents</h1>

      <div className="upload-section">
        <input type="file" ref={fileInputRef} accept=".pdf,application/pdf" />
        <button className="btn btn-primary" onClick={handleUpload}>
          Upload
        </button>
      </div>

      {uploadError && (
        <div data-testid="upload-error" className="error-banner">
          {uploadError}
        </div>
      )}

      {documents.length === 0 ? (
        <div data-testid="empty-state" className="empty-state">
          <p>No documents uploaded yet.</p>
        </div>
      ) : (
        <table className="table">
          <thead>
            <tr>
              <th>Filename</th>
              <th>Size</th>
              <th>Pages</th>
              <th>Status</th>
              <th>Uploaded</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => (
              <tr key={doc.id} data-testid="document-row">
                <td data-testid="document-filename">{doc.filename}</td>
                <td data-testid="document-size">{formatBytes(doc.fileSize)}</td>
                <td data-testid="document-page-count">
                  {doc.pageCount ?? "—"}
                </td>
                <td>
                  <span
                    data-testid="document-status"
                    className={`status-badge status-${doc.status}`}
                  >
                    {doc.status}
                  </span>
                  {doc.status === "failed" && doc.failureReason && (
                    <div
                      data-testid="document-failure-reason"
                      className="failure-reason"
                    >
                      {doc.failureReason}
                    </div>
                  )}
                </td>
                <td data-testid="document-uploaded-at">
                  {formatDate(doc.uploadedAt)}
                </td>
                <td>
                  <button
                    className="btn btn-danger"
                    onClick={() => setDeleteTarget(doc)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {deleteTarget && (
        <div className="dialog-overlay">
          <div className="dialog" role="dialog" aria-modal="true">
            <h2>Delete Document</h2>
            <p>
              Are you sure you want to delete &quot;{deleteTarget.filename}
              &quot;? This action cannot be undone.
            </p>
            <div className="dialog-actions">
              <button
                className="btn btn-secondary"
                onClick={() => setDeleteTarget(null)}
              >
                Cancel
              </button>
              <button className="btn btn-danger" onClick={handleDelete}>
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
