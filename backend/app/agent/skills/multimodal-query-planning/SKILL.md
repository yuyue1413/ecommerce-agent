---
name: multimodal-query-planning
description: Plan product retrieval when the user provides image attachments together with text.
---

# Multimodal Query Planning

Use image attachments as recall inputs, not as product facts.

Rules:
- Keep the user's text need as the main query whenever it contains a product category, budget, usage, or exclusion.
- Put concrete recall words into `query_expansion_terms`; these are not hard filters.
- Put image attachment URLs into `image_refs` so the retrieval tool can run multimodal vector recall.
- Extract hard filters only from explicit user text, such as budget, brand, category, size, and exclusions.
- When image embedding is unavailable, continue with text retrieval and explain only from returned product data.
- Never infer price, stock, brand, material, or exact product identity from the image unless a tool result confirms it.
