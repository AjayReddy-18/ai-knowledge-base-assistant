from __future__ import annotations


class PromptBuilder:
    def __init__(self, context_token_budget: int = 4000) -> None:
        self._context_token_budget = context_token_budget

    def build(self, question: str, context_chunks: list[dict]) -> str:
        sections: list[str] = []

        sections.append(
            "You are a helpful assistant. Answer the user's question "
            "based on the provided context. If the context does not contain "
            "enough information, say so honestly."
        )

        sorted_chunks = sorted(context_chunks, key=lambda c: c["rank"])

        if not sorted_chunks:
            sections.append("Note: No relevant context found.")
        else:
            context_lines: list[str] = []
            tokens_used = 0
            for chunk in sorted_chunks:
                chunk_tokens = chunk.get("token_count") or len(chunk["chunk_text"].split())
                if tokens_used + chunk_tokens > self._context_token_budget:
                    break
                header = f"[Source: {chunk['document_filename']}, Chunk {chunk['chunk_index']}]"
                context_lines.append(f"{header}\n{chunk['chunk_text']}")
                tokens_used += chunk_tokens
            sections.append("Context:\n" + "\n\n".join(context_lines))

        sections.append(f"Question: {question}")

        return "\n\n".join(sections)
