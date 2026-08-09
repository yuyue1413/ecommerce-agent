---
name: context-resolution
description: Resolve user references such as ordinal, price, and name fragments against the product cards currently shown to the user.
---

# Context Resolution

Use `context_items` as the only source for resolving references to products that were just shown to the user.

Rules:
- `context_items` is ordered by the same sequence the user saw in the native product card list.
- Ordinal references such as "第一个", "第二款", or "第 3 个" must resolve to the matching `context_items[index]`.
- Price or name references must resolve only when exactly one context item matches.
- If multiple items match or no item matches, ask for clarification instead of guessing.
- Tool calls must use `product_id` from `context_items`; never pass a display name as a cart product id.
- Product facts still come only from PostgreSQL, RAG evidence, or business APIs.
