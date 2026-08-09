# Database

Current development uses cloud PostgreSQL + pgvector. The project no longer assumes a local database profile or local init database.

## Required Migrations

Run SQL manually on the cloud database:

```text
database/migrations/006_user_memory.sql
database/migrations/007_langgraph_checkpoint.sql
database/migrations/008_reviews_addresses_orders.sql
database/migrations/009_users_account_nickname.sql
database/migrations/010_address_regions.sql
database/migrations/011_product_faqs_reviews.sql
database/migrations/012_multimodal_product_chunks.sql
database/migrations/013_product_images_vector_index.sql
```

The backend does not auto-migrate production schema on startup.

After `010_address_regions.sql`, run:

```powershell
cd backend
python scripts/seed_address_regions.py --replace
```

This imports pinned `province-city-china@8.5.8` region data into `address_regions`. `--replace` truncates `address_regions` and cascades to `user_addresses`, so use it only during the address-region migration or an intentional reseed.

## Core Tables

- `users`: login accounts. `account` is the credential; `nickname` is the user-visible name.
- `products`: product fact source.
- `product_skus`: SKU and price variants.
- `product_images`: product image URLs and image embeddings used by image-vector recall.
- `product_knowledge_chunks`: RAG text chunks with vector embeddings and optional modality/source metadata; also used by visual-tag text recall.
- `product_faqs`: scalar product FAQ rows for product detail display.
- `chat_sessions`: cloud chat sessions and `current_state`.
- `chat_messages`: user and assistant messages.
- `message_product_refs`: product card snapshots for follow-up references.
- `cart_items`: logged-in user cart.
- `product_reviews`: product review display and rating source. Real user reviews have `user_id`; seed reviews may have `user_id = NULL` and use `nickname`.
- `address_regions`: active province/city/district/street options for address selection.
- `user_addresses`: logged-in user shipping addresses with four-level region codes and names.
- `orders`: pending-payment order headers with address snapshot.
- `order_items`: order product price/name/image snapshots.
- `rag_retrieval_logs`: RAG debug logs.
- `agent_traces`: Agent execution timeline logs.

## Product FAQ And Reviews

`011_product_faqs_reviews.sql` separates product detail display data from RAG indexing data:

- Product detail FAQ display reads `product_faqs`, ordered by `created_at ASC, id ASC`.
- Product detail reviews and rating summaries read `product_reviews`, ordered by `updated_at DESC, id DESC`.
- Seed reviews can store fake nicknames with `user_id = NULL`; real user reviews keep a unique `(user_id, product_id)` relationship.
- `product_knowledge_chunks` remains the RAG index. FAQ/review import scripts should keep scalar tables and RAG chunks synchronized.
- `012_multimodal_product_chunks.sql` adds optional `modality`, `image_url`, and `source_metadata` columns so product title, attributes, reviews, and primary image can be re-indexed as image+text chunks without replacing the existing text recall path.
- `014_product_chunk_retrieval_facets.sql` adds physical retrieval facet columns to `product_knowledge_chunks` (`brand`, `category`, `sub_category`, `source`, `topic`, `sentiment`, `rating`, `price_min`, `price_max`, `trust_level`) and backfills them from chunk metadata plus product, FAQ, review, and review-summary tables.
- `013_product_images_vector_index.sql` adds vector and lookup indexes for `product_images`, allowing image attachments to recall visually similar products through `product_images.embedding` while preserving `product_knowledge_chunks` as the text evidence path.

## Address Tables

`010_address_regions.sql` rebuilds saved-address storage for Mainland China ecommerce-style address selection:

- `address_regions.code` is the stable region code. Province/city/district codes use 6 digits; street/township codes use 12 digits.
- `address_regions.parent_code` models the province -> city -> district -> street hierarchy.
- `address_regions.is_active` controls what Android can select. Seeded summary districts without street children stay inactive.
- `user_addresses` stores both region codes and names, validates phone numbers with `^1[3-9][0-9]{9}$`, requires street selection, and enforces one default address per user.
- `orders.address_snapshot` keeps the checkout-time address copy. Historical orders are not rewritten when saved addresses are deleted or changed.

## User Memory

`user_preferences` stores semantic memory:

- Scoped by `user_id`.
- Unique by `(user_id, key)`.
- Used for stable preferences such as `exclude_term:酒精`, `skin_type`, or `budget_range`.

`agent_memories` stores episodic memory:

- Scoped by `user_id`.
- Optionally linked to `session_id`.
- Uses `HALFVEC(2048)` for optional memory embeddings.

Long-term memory is separate from LangGraph checkpoint tables.

## LangGraph Checkpoint

`007_langgraph_checkpoint.sql` creates the tables expected by `langgraph-checkpoint-postgres`:

- `checkpoint_migrations`
- `checkpoints`
- `checkpoint_blobs`
- `checkpoint_writes`

Runtime rules:

- `thread_id` is the chat `session_id`.
- Checkpoint stores short-term graph thread state.
- `user_preferences/agent_memories` remain the business memory source.
- Use `LANGGRAPH_CHECKPOINT_BACKEND=postgres` only after this SQL has been applied.

## Vector Settings

Current default embedding settings:

```env
EMBEDDING_DIMENSIONS=2048
EMBEDDING_VECTOR_TYPE=halfvec
```

If runtime embedding dimensions do not match the cloud table, RAG returns `EMBEDDING_DIMENSION_MISMATCH` instead of running an invalid vector search.

Product search uses pgvector/RAG as the primary recall path, with catalog fallback for index gaps. Text recall reads `product_knowledge_chunks.embedding`; image-bearing chat requests search `product_images.embedding` with an image-only query embedding and can also turn optional visual-understanding tags into another `product_knowledge_chunks.embedding` recall path. All vector rows merge by `product_id`. After importing or changing products, refresh product chunks and product image embeddings so vector recall remains accurate. If a product exists but chunks or embeddings are missing, chat recommendation can still return it through catalog fallback and Trace will mark `index_gap=true`.

`product_images.is_primary` is used when present to prefer primary images during image-vector recall. Environments without that column safely return `image_is_primary=false` instead of failing the query.

## Security

Never commit cloud database credentials, `.env`, tokens, certificates, dumps, or keystores. Keep sensitive values in private environment files or team secret storage.
