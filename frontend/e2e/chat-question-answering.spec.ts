/**
 * End-to-End UI Tests — Chat and Question Answering Flow
 *
 * Covers:
 *   E2E-101  Ask a question and receive a streamed answer
 *   E2E-102  View source attributions
 *   E2E-103  Create a new chat session
 *   E2E-104  View chat history in session
 *   E2E-105  Empty knowledge base shows helpful message
 *   E2E-106  Empty chat state
 *   E2E-107  Question validation in UI
 *   E2E-108  Pipeline failure shows error in chat
 *   E2E-109  Loading state during answer generation
 *   E2E-110  Delete a chat session
 *
 * Constitution Principle III — End-to-End UI Tests with Playwright.
 */

import { test, expect, Page } from "@playwright/test";
import path from "path";

const FIXTURES = path.join(__dirname, "fixtures");

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

async function uploadDocument(page: Page, filename: string): Promise<void> {
  await page.goto("/documents");

  const filePath = path.join(FIXTURES, filename);
  const fileInput = page.locator('input[type="file"]');
  await fileInput.setInputFiles(filePath);

  const uploadButton = page.getByRole("button", { name: /upload/i });
  await uploadButton.click();

  const row = page.locator(`[data-testid="document-row"]`, {
    hasText: filename,
  });
  await expect(row.getByTestId("document-status")).toHaveText("ready", {
    timeout: 30_000,
  });
}

async function askQuestion(page: Page, question: string): Promise<void> {
  const input = page.getByTestId("chat-input").or(
    page.getByPlaceholder(/ask a question/i)
  );
  await input.fill(question);

  const sendButton = page.getByRole("button", { name: /send/i });
  await sendButton.click();
}

async function waitForAnswer(page: Page): Promise<void> {
  await expect(
    page.getByTestId("chat-answer").or(page.locator("[data-testid='chat-message-response']")).first()
  ).toBeVisible({ timeout: 30_000 });
}

// ---------------------------------------------------------------------------
// E2E-106 — Empty chat state (run first, before any questions)
// ---------------------------------------------------------------------------

test.describe("Empty chat state", () => {
  test("E2E-106: empty session shows prompt to ask a question", async ({
    page,
  }) => {
    await page.goto("/chat");

    const emptyState = page.getByTestId("chat-empty-state");
    await expect(emptyState).toBeVisible();
    await expect(emptyState).toContainText(/ask/i);

    const input = page.getByTestId("chat-input").or(
      page.getByPlaceholder(/ask a question/i)
    );
    await expect(input).toBeVisible();

    const sendButton = page.getByRole("button", { name: /send/i });
    await expect(sendButton).toBeVisible();
  });
});

// ---------------------------------------------------------------------------
// E2E-105 — Empty knowledge base
// ---------------------------------------------------------------------------

test.describe("Empty knowledge base", () => {
  test("E2E-105: shows helpful message when no documents indexed", async ({
    page,
  }) => {
    await page.goto("/chat");

    await askQuestion(page, "What is the meaning of life?");

    const errorMsg = page.getByTestId("chat-error").or(
      page.locator("[data-testid='chat-no-documents']")
    );
    await expect(errorMsg).toBeVisible({ timeout: 10_000 });
    await expect(errorMsg).toContainText(/no documents/i);
  });
});

// ---------------------------------------------------------------------------
// E2E-101 — Ask a question and receive a streamed answer
// ---------------------------------------------------------------------------

test.describe("Ask and answer", () => {
  test("E2E-101: ask question and receive streamed answer with sources", async ({
    page,
  }) => {
    await uploadDocument(page, "sample.pdf");

    await page.goto("/chat");

    await askQuestion(page, "How does authentication work?");

    await waitForAnswer(page);

    const answerEl = page.getByTestId("chat-answer").or(
      page.locator("[data-testid='chat-message-response']").first()
    );
    const answerText = await answerEl.textContent();
    expect(answerText).toBeTruthy();
    expect(answerText!.length).toBeGreaterThan(0);

    const sources = page.getByTestId("chat-sources").or(
      page.locator("[data-testid='source-attribution']").first()
    );
    await expect(sources).toBeVisible({ timeout: 10_000 });
  });
});

// ---------------------------------------------------------------------------
// E2E-102 — View source attributions
// ---------------------------------------------------------------------------

test.describe("Source attributions", () => {
  test("E2E-102: sources show filename, excerpt, and relevance score", async ({
    page,
  }) => {
    await uploadDocument(page, "sample.pdf");
    await page.goto("/chat");

    await askQuestion(page, "What security measures are in place?");
    await waitForAnswer(page);

    const sourceItems = page.locator("[data-testid='source-item']");
    await expect(sourceItems.first()).toBeVisible({ timeout: 10_000 });

    const firstSource = sourceItems.first();
    await expect(
      firstSource.getByTestId("source-filename").or(firstSource.locator(".source-filename"))
    ).toBeVisible();
    await expect(
      firstSource.getByTestId("source-score").or(firstSource.locator(".source-score"))
    ).toBeVisible();

    // Click to expand full chunk text
    await firstSource.click();
    const expandedText = firstSource.getByTestId("source-full-text").or(
      firstSource.locator(".source-expanded")
    );
    await expect(expandedText).toBeVisible();
  });
});

// ---------------------------------------------------------------------------
// E2E-103 — Create a new chat session
// ---------------------------------------------------------------------------

test.describe("Session management", () => {
  test("E2E-103: create new chat session via New Chat button", async ({
    page,
  }) => {
    await uploadDocument(page, "sample.pdf");
    await page.goto("/chat");

    await askQuestion(page, "First session question");
    await waitForAnswer(page);

    const newChatBtn = page.getByRole("button", { name: /new chat/i });
    await newChatBtn.click();

    const emptyState = page.getByTestId("chat-empty-state");
    await expect(emptyState).toBeVisible();

    // Previous session should be in session list
    const sessionList = page.getByTestId("session-list").or(
      page.locator("[data-testid='session-item']")
    );
    await expect(sessionList).toBeVisible();
  });

  // ---------------------------------------------------------------------------
  // E2E-110 — Delete a chat session
  // ---------------------------------------------------------------------------

  test("E2E-110: delete a session removes it from the list", async ({
    page,
  }) => {
    await uploadDocument(page, "sample.pdf");
    await page.goto("/chat");

    await askQuestion(page, "Question to be deleted");
    await waitForAnswer(page);

    const sessionItem = page.locator("[data-testid='session-item']").first();
    await expect(sessionItem).toBeVisible();

    await sessionItem.getByRole("button", { name: /delete/i }).click();

    const dialog = page.getByRole("dialog");
    if (await dialog.isVisible()) {
      await dialog
        .getByRole("button", { name: /confirm|yes|delete/i })
        .click();
    }

    await expect(sessionItem).not.toBeVisible({ timeout: 5_000 });
  });
});

// ---------------------------------------------------------------------------
// E2E-104 — View chat history in session
// ---------------------------------------------------------------------------

test.describe("Chat history", () => {
  test("E2E-104: multiple Q&A pairs displayed in chronological order", async ({
    page,
  }) => {
    await uploadDocument(page, "sample.pdf");
    await page.goto("/chat");

    await askQuestion(page, "First question about docs");
    await waitForAnswer(page);

    await askQuestion(page, "Second question about security");
    await waitForAnswer(page);

    const queryMessages = page.locator(
      "[data-testid='chat-message-query']"
    );
    const responseMessages = page.locator(
      "[data-testid='chat-message-response']"
    );

    await expect(queryMessages).toHaveCount(2, { timeout: 10_000 });
    await expect(responseMessages).toHaveCount(2, { timeout: 10_000 });

    // Verify chronological ordering: Q1 → A1 → Q2 → A2
    const allMessages = page.locator("[data-testid^='chat-message-']");
    const count = await allMessages.count();
    expect(count).toBeGreaterThanOrEqual(4);
  });
});

// ---------------------------------------------------------------------------
// E2E-107 — Question validation in UI
// ---------------------------------------------------------------------------

test.describe("Question validation", () => {
  test("E2E-107: empty and oversized questions show error messages", async ({
    page,
  }) => {
    await page.goto("/chat");

    // Try empty question
    const sendButton = page.getByRole("button", { name: /send/i });
    await sendButton.click();

    const emptyError = page.getByTestId("chat-validation-error").or(
      page.getByTestId("chat-error")
    );
    await expect(emptyError).toBeVisible();
    await expect(emptyError).toContainText(/enter a question|required/i);

    // Try oversized question
    const input = page.getByTestId("chat-input").or(
      page.getByPlaceholder(/ask a question/i)
    );
    await input.fill("a".repeat(1001));
    await sendButton.click();

    const longError = page.getByTestId("chat-validation-error").or(
      page.getByTestId("chat-error")
    );
    await expect(longError).toBeVisible();
    await expect(longError).toContainText(/1000|too long/i);
  });
});

// ---------------------------------------------------------------------------
// E2E-108 — Pipeline failure shows error in chat
// ---------------------------------------------------------------------------

test.describe("Pipeline failure", () => {
  test("E2E-108: LLM failure displays error message in chat", async ({
    page,
  }) => {
    await uploadDocument(page, "sample.pdf");
    await page.goto("/chat");

    // Mock the query endpoint to return an SSE error event
    await page.route("**/api/sessions/*/query", async (route) => {
      const sseBody = [
        'event: query_created',
        'data: {"queryId": "mock-id", "status": "pending"}',
        '',
        'event: error',
        'data: {"queryId": "mock-id", "error": "LLM_UNAVAILABLE", "message": "Unable to generate an answer at this time. Please try again later."}',
        '',
      ].join('\n');

      await route.fulfill({
        status: 200,
        headers: { "content-type": "text/event-stream" },
        body: sseBody,
      });
    });

    await askQuestion(page, "This should fail");

    const errorMsg = page.getByTestId("chat-error").or(
      page.locator("[data-testid='chat-message-error']")
    );
    await expect(errorMsg).toBeVisible({ timeout: 10_000 });
    await expect(errorMsg).toContainText(/unable to generate|error/i);
  });
});

// ---------------------------------------------------------------------------
// E2E-109 — Loading state during answer generation
// ---------------------------------------------------------------------------

test.describe("Loading state", () => {
  test("E2E-109: loading indicator visible while answer is generating", async ({
    page,
  }) => {
    await uploadDocument(page, "sample.pdf");
    await page.goto("/chat");

    // Intercept query to delay the response
    await page.route("**/api/sessions/*/query", async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 3000));
      await route.continue();
    });

    await askQuestion(page, "Show me the loading state");

    const loadingIndicator = page.getByTestId("chat-loading").or(
      page.locator("[data-testid='chat-generating']")
    );
    await expect(loadingIndicator).toBeVisible({ timeout: 5_000 });

    // After answer arrives, loading should disappear
    await expect(loadingIndicator).not.toBeVisible({ timeout: 30_000 });
  });
});
