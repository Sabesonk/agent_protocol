-- Enable the pgvector extension for the Aegra vector store.
-- Runs once on first postgres init (idempotent via IF NOT EXISTS).
CREATE EXTENSION IF NOT EXISTS vector;
