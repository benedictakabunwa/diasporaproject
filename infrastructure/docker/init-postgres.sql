-- ============================================================================
-- Diaspora Project Hub (DPH) - PostgreSQL 18 Initialization Script
-- Enables core extensions required for UUID generation and case-insensitive emails
-- ============================================================================
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "citext";
