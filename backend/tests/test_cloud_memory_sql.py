from pathlib import Path
from unittest import TestCase


class CloudMemorySqlTest(TestCase):
    def test_memory_migration_contains_cloud_tables_and_indexes(self):
        sql = Path("../database/migrations/006_user_memory.sql").read_text(encoding="utf-8")

        self.assertIn("CREATE TABLE IF NOT EXISTS user_preferences", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS agent_memories", sql)
        self.assertIn("UNIQUE (user_id, key)", sql)
        self.assertIn("HALFVEC(2048)", sql)
        self.assertIn("idx_agent_memories_embedding", sql)

    def test_langgraph_checkpoint_migration_contains_checkpoint_tables(self):
        sql = Path("../database/migrations/007_langgraph_checkpoint.sql").read_text(encoding="utf-8")

        self.assertIn("CREATE TABLE IF NOT EXISTS checkpoint_migrations", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS checkpoints", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS checkpoint_blobs", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS checkpoint_writes", sql)
        self.assertIn("checkpoints_thread_id_idx", sql)
