# RAG Retrieval Facets and Agent Interaction

Fast retrieval uses a planning-driven degradation order. Each stage can run text chunk recall, visual text recall, image vector recall, keyword catalog recall, exact title/tag recall, attribute recall, low-weight expansion recall, and same-category catalog fallback. `visual_text_recall` and `image_recall` are fused into the same candidate pool as dense text rows, so their raw and valid hits affect final metadata and ranking. `RAG_STAGE_TIMEOUT_SECONDS` bounds vector recall; timeout or image-branch failure is recorded in metadata and degrades to catalog fallback or the next stage without letting the LLM invent product facts.

## Database

Migration `014_product_chunk_retrieval_facets.sql` adds retrieval facet columns to `product_knowledge_chunks`:

- `brand`, `category`, `sub_category`, `source`
- `topic`, `sentiment`, `rating`, `trust_level`
- `price_min`, `price_max`

The migration backfills these columns from `source_metadata`, `products`, `product_faqs`, `product_reviews`, and `product_review_summaries`. It does not rebuild embeddings.

## Retrieval

`search_products` uses this default staged fallback chain:

`strict -> drop_soft -> expansion -> same_category_catalog -> drop_subcategory`

`relax_price` only runs when `search_policy.allow_price_relaxation=true`. Price is hard by default, so no-result copy may suggest keeping budget and relaxing soft preferences instead of returning over-budget product cards.

Recall channels:

- `structured_filter`: category, subcategory, brand, price, attributes, and excluded terms.
- `dense_primary_recall`: pgvector recall from `query + recall_terms + boost_terms`.
- `visual_text_recall`: pgvector recall from `query + visual_terms + visual_soft_attributes`, used for image-text and visual-style requests.
- `image_recall`: product image vector recall from multimodal query embeddings against `product_images.embedding`.
- `bm25_keyword_recall`: keyword/catalog recall over product text, tags, summaries, chunks, and SKU properties.
- `exact_title_tag_recall`: near-exact title, category, subcategory, and tag recall.
- `attribute_recall`: attribute and preference terms such as `控油`, `清爽`, `敏感肌`, `抗皱`, `拍照`, and `续航`.
- `expansion_recall`: only planning-provided `query_expansion_terms`, with low weight.
- `catalog_same_category_recall`: category/subcategory/price fallback when previous recall returns no products; query terms rank results but are not required text filters.

Vector recall now uses a hybrid score:

`embedding similarity + chunk weight + question_type weight + metadata/topic/sentiment match`

Supported internal `question_type` values:

- `recommendation`
- `suitability_risk`
- `sku_value`
- `review_feedback`
- `ingredient_effect`
- `product_intro`

Structured filters for price, brand, category, SKU properties, SKU price, unit price, and best-value SKU remain SQL-backed. The LLM may explain these facts but must not invent them.

Image-derived visual attributes are soft by default. Packaging, color, bottle shape, pump/cap/lid, material, pattern, and visual style hints are carried as `visual_terms`, `visual_soft_attributes`, `boost_terms`, or `ranking_hints`; they should not become hard `attributes` unless the user text explicitly asks for a structured product constraint with known catalog coverage.

## Cards

The SSE event remains `cards`; the schema is backward compatible. Card items may include optional fields:

- `highlights`
- `risks`
- `best_sku`
- `price_range`
- `review_summary`

Older clients can ignore these fields. Android native DTO/domain/history models should preserve them when available.

## Trace

Search trace metadata may include:

- `recall_channels`
- `catalog_query_mode`
- `catalog_filters`
- `catalog_rank_terms`
- `question_type`
- `retrieval_focus`
- `chunk_weight_profile`
- `chunk_type_counts`
- `metadata_filters`
- `structured_sku_filters`
- `hybrid_score_breakdown`
- `image_vector_recall_enabled`
- `image_vector_recall_used`
- `image_vector_recall_error`
- `image_embedding_dimension`
- `product_image_embedding_coverage`
- `image_recall_raw_hits`
- `image_recall_valid_hits`
- `visual_text_recall_raw_hits`
- `visual_text_recall_valid_hits`
