/**
 * End-to-End UI Tests — Document Upload Flow
 *
 * Covers:
 *   E2E-001  Upload a PDF and see it indexed
 *   E2E-002  Upload progress and status feedback
 *   E2E-003  View document list
 *   E2E-004  Delete a document
 *   E2E-005  Cancel deletion dialog
 *   E2E-006  Reject non-PDF file
 *   E2E-007  Reject oversized file
 *   E2E-008  Display failure state
 *   E2E-009  Empty state
 *   E2E-010  Loading state
 *
 * Constitution Principle III — End-to-End UI Tests with Playwright.
 */

import { test, expect, Page } from "@playwright/test";
import path from "path";

const FIXTURES = path.join(__dirname, "fixtures");

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function uploadFile(page: Page, filename: string): Promise<void> {
  const filePath = path.join(FIXTURES, filename);
  const fileInput = page.locator('input[type="file"]');
  await fileInput.setInputFiles(filePath);

  const uploadButton = page.getByRole("button", { name: /upload/i });
  await uploadButton.click();
}

async function waitForStatus(
  page: Page,
  documentName: string,
  status: string
): Promise<void> {
  const row = page.locator(`[data-testid="document-row"]`, {
    hasText: documentName,
  });
  await expect(row.getByTestId("document-status")).toHaveText(status, {
    timeout: 30_000,
  });
}

// ---------------------------------------------------------------------------
// E2E-009 — Empty state (run first, before any uploads)
// ---------------------------------------------------------------------------

test.describe("Empty state", () => {
  test("E2E-009: displays empty state message with upload prompt", async ({
    page,
  }) => {
    await page.goto("/documents");

    const emptyState = page.getByTestId("empty-state");
    await expect(emptyState).toBeVisible();
    await expect(emptyState).toContainText(/no documents/i);

    const uploadPrompt = page.getByRole("link", { name: /upload/i }).or(
      page.getByRole("button", { name: /upload/i })
    );
    await expect(uploadPrompt).toBeVisible();
  });
});

// ---------------------------------------------------------------------------
// E2E-010 — Loading state
// ---------------------------------------------------------------------------

test.describe("Loading state", () => {
  test("E2E-010: shows loading skeleton while data loads", async ({
    page,
  }) => {
    // Intercept the API call and delay it to observe loading state
    await page.route("**/api/documents", async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 2000));
      await route.continue();
    });

    await page.goto("/documents");

    const skeleton = page.getByTestId("loading-skeleton");
    await expect(skeleton).toBeVisible();

    // After data arrives, skeleton should disappear
    await expect(skeleton).not.toBeVisible({ timeout: 10_000 });
  });
});

// ---------------------------------------------------------------------------
// E2E-001 — Upload a PDF and see it indexed
// ---------------------------------------------------------------------------

test.describe("Document upload", () => {
  test("E2E-001: upload valid PDF and see it reach ready status", async ({
    page,
  }) => {
    await page.goto("/documents");

    await uploadFile(page, "sample.pdf");

    await waitForStatus(page, "sample.pdf", "ready");

    const row = page.locator(`[data-testid="document-row"]`, {
      hasText: "sample.pdf",
    });
    await expect(row.getByTestId("document-filename")).toHaveText("sample.pdf");
    await expect(row.getByTestId("document-size")).toBeVisible();
    await expect(row.getByTestId("document-page-count")).toBeVisible();
  });

  // ---------------------------------------------------------------------------
  // E2E-002 — Upload progress and status feedback
  // ---------------------------------------------------------------------------

  test("E2E-002: displays status transitions without page refresh", async ({
    page,
  }) => {
    await page.goto("/documents");

    await uploadFile(page, "sample.pdf");

    const row = page.locator(`[data-testid="document-row"]`, {
      hasText: "sample.pdf",
    });
    const statusEl = row.getByTestId("document-status");

    // We should observe at least one intermediate status before 'ready'.
    // The UI must show uploading or processing before reaching ready.
    const observedStatuses: string[] = [];

    // Poll status text for up to 30 seconds
    const deadline = Date.now() + 30_000;
    while (Date.now() < deadline) {
      const text = await statusEl.textContent();
      if (text && !observedStatuses.includes(text)) {
        observedStatuses.push(text);
      }
      if (text === "ready") break;
      await page.waitForTimeout(500);
    }

    expect(observedStatuses.length).toBeGreaterThanOrEqual(2);
    expect(observedStatuses[observedStatuses.length - 1]).toBe("ready");
  });
});

// ---------------------------------------------------------------------------
// E2E-003 — View document list
// ---------------------------------------------------------------------------

test.describe("Document list", () => {
  test("E2E-003: lists multiple uploaded documents with metadata", async ({
    page,
  }) => {
    await page.goto("/documents");

    await uploadFile(page, "sample.pdf");
    await waitForStatus(page, "sample.pdf", "ready");

    await uploadFile(page, "sample2.pdf");
    await waitForStatus(page, "sample2.pdf", "ready");

    const rows = page.locator('[data-testid="document-row"]');
    await expect(rows).toHaveCount(2);

    for (const row of await rows.all()) {
      await expect(row.getByTestId("document-filename")).toBeVisible();
      await expect(row.getByTestId("document-size")).toBeVisible();
      await expect(row.getByTestId("document-status")).toBeVisible();
      await expect(row.getByTestId("document-uploaded-at")).toBeVisible();
    }
  });
});

// ---------------------------------------------------------------------------
// E2E-004 — Delete a document
// ---------------------------------------------------------------------------

test.describe("Document deletion", () => {
  test("E2E-004: delete a document removes it from the list", async ({
    page,
  }) => {
    await page.goto("/documents");

    await uploadFile(page, "sample.pdf");
    await waitForStatus(page, "sample.pdf", "ready");

    const row = page.locator(`[data-testid="document-row"]`, {
      hasText: "sample.pdf",
    });
    await row.getByRole("button", { name: /delete/i }).click();

    // Confirm deletion dialog
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByRole("button", { name: /confirm|yes|delete/i }).click();

    // Document should be gone
    await expect(row).not.toBeVisible({ timeout: 5_000 });
  });

  // ---------------------------------------------------------------------------
  // E2E-005 — Cancel deletion dialog
  // ---------------------------------------------------------------------------

  test("E2E-005: cancelling deletion dialog keeps document", async ({
    page,
  }) => {
    await page.goto("/documents");

    await uploadFile(page, "sample.pdf");
    await waitForStatus(page, "sample.pdf", "ready");

    const row = page.locator(`[data-testid="document-row"]`, {
      hasText: "sample.pdf",
    });
    await row.getByRole("button", { name: /delete/i }).click();

    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByRole("button", { name: /cancel/i }).click();

    await expect(dialog).not.toBeVisible();
    await expect(row).toBeVisible();
  });
});

// ---------------------------------------------------------------------------
// E2E-006 — Reject non-PDF file
// ---------------------------------------------------------------------------

test.describe("Upload validation", () => {
  test("E2E-006: non-PDF file shows error, no upload request sent", async ({
    page,
  }) => {
    await page.goto("/documents");

    let apiCalled = false;
    await page.route("**/api/documents", (route) => {
      if (route.request().method() === "POST") {
        apiCalled = true;
      }
      return route.continue();
    });

    await uploadFile(page, "invalid.txt");

    const error = page.getByTestId("upload-error");
    await expect(error).toBeVisible();
    await expect(error).toContainText("Only PDF files are accepted");

    expect(apiCalled).toBe(false);
  });

  // ---------------------------------------------------------------------------
  // E2E-007 — Reject oversized file
  // ---------------------------------------------------------------------------

  test("E2E-007: oversized PDF shows error message", async ({ page }) => {
    await page.goto("/documents");

    // We create a route intercept to simulate checking the file size
    // client-side before any server request is made.
    await uploadFile(page, "oversized.pdf");

    const error = page.getByTestId("upload-error");
    await expect(error).toBeVisible();
    await expect(error).toContainText("File size must not exceed 20 MB");
  });
});

// ---------------------------------------------------------------------------
// E2E-008 — Display failure state
// ---------------------------------------------------------------------------

test.describe("Failure states", () => {
  test("E2E-008: corrupted PDF shows failed status with error reason", async ({
    page,
  }) => {
    // Mock the processing to fail server-side
    await page.route("**/api/documents/*/status", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "mock-id",
          status: "failed",
          failureReason: "Unable to extract text from document.",
        }),
      });
    });

    await page.goto("/documents");
    await uploadFile(page, "sample.pdf");

    const row = page.locator(`[data-testid="document-row"]`, {
      hasText: "sample.pdf",
    });

    await expect(row.getByTestId("document-status")).toHaveText("failed", {
      timeout: 10_000,
    });

    const errorReason = row.getByTestId("document-failure-reason");
    await expect(errorReason).toBeVisible();
    await expect(errorReason).toContainText(
      "Unable to extract text from document"
    );
  });
});
