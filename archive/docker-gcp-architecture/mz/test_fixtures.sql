-- Test Fixtures for Stream Lakehouse RAG System
-- This file contains sample data for testing purposes
-- Loaded automatically when PostgreSQL test container starts

-- ============================================================================
-- Test Schema Setup
-- ============================================================================

-- Ensure we're in the right database
\c testdb

-- Create necessary extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- Items Table (Simulating Materialize views for tests)
-- ============================================================================

-- Drop tables if they exist (for idempotency)
DROP TABLE IF EXISTS items_latest CASCADE;
DROP TABLE IF EXISTS pages CASCADE;
DROP TABLE IF EXISTS folders CASCADE;
DROP TABLE IF EXISTS item_paths CASCADE;

-- Items Latest Table (mirrors Materialize materialized view)
CREATE TABLE items_latest (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    path TEXT NOT NULL,
    kind TEXT NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    payload JSONB DEFAULT '{}'::jsonb,
    version INTEGER DEFAULT 1,
    ts TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Pages Table (mirrors Materialize materialized view)
CREATE TABLE pages (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    path TEXT NOT NULL,
    kind TEXT DEFAULT 'page',
    title TEXT,
    lang TEXT DEFAULT 'en',
    body_html TEXT,
    version INTEGER DEFAULT 1,
    ts TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Folders Table (mirrors Materialize materialized view)
CREATE TABLE folders (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    path TEXT NOT NULL,
    title TEXT,
    version INTEGER DEFAULT 1,
    ts TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Item Paths Table (mirrors Materialize materialized view)
CREATE TABLE item_paths (
    id TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    segments TEXT[] NOT NULL,
    depth INTEGER NOT NULL
);

-- ============================================================================
-- Test Data: Folder Structure
-- ============================================================================

INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('root', NULL, '/content', 'folder', '{"title": "Root Content"}'::jsonb, '{}'::jsonb, 1, '2025-10-01 10:00:00'),
    ('docs', 'root', '/content/docs', 'folder', '{"title": "Documentation"}'::jsonb, '{}'::jsonb, 1, '2025-10-01 10:01:00'),
    ('blog', 'root', '/content/blog', 'folder', '{"title": "Blog Posts"}'::jsonb, '{}'::jsonb, 1, '2025-10-01 10:02:00'),
    ('guides', 'docs', '/content/docs/guides', 'folder', '{"title": "User Guides"}'::jsonb, '{}'::jsonb, 1, '2025-10-01 10:03:00'),
    ('api-ref', 'docs', '/content/docs/api-ref', 'folder', '{"title": "API Reference"}'::jsonb, '{}'::jsonb, 1, '2025-10-01 10:04:00');

INSERT INTO folders (id, parent_id, path, title, version, ts)
SELECT id, parent_id, path, metadata->>'title', version, ts
FROM items_latest
WHERE kind = 'folder';

-- ============================================================================
-- Test Data: Sample Pages (Comprehensive Test Coverage)
-- ============================================================================

-- Page 1: Welcome/Home Page
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('home', 'root', '/content/home', 'page',
     '{"title": "Welcome to Stream Lakehouse RAG", "lang": "en"}'::jsonb,
     '{"body": "<h1>Welcome to Stream Lakehouse RAG</h1><p>This is a cutting-edge system that combines event streaming with materialized views and retrieval-augmented generation (RAG) for intelligent document search and question answering.</p><p>Key features include real-time event processing, vector embeddings, and LLM-powered responses.</p>"}'::jsonb,
     1, '2025-10-01 11:00:00');

-- Page 2: Architecture Overview
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('architecture', 'docs', '/content/docs/architecture', 'page',
     '{"title": "System Architecture", "lang": "en"}'::jsonb,
     '{"body": "<h1>System Architecture</h1><p>The Stream Lakehouse RAG system consists of four main components:</p><ul><li><strong>Redpanda/Kafka</strong>: Event streaming platform for real-time data ingestion</li><li><strong>Materialize</strong>: Streaming SQL database with materialized views</li><li><strong>Qdrant</strong>: Vector database for semantic search using embeddings</li><li><strong>Ollama</strong>: Local LLM runtime for generating contextual responses</li></ul><p>These components work together to provide a scalable, real-time RAG system.</p>"}'::jsonb,
     1, '2025-10-01 11:05:00');

-- Page 3: Getting Started Guide
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('getting-started', 'guides', '/content/docs/guides/getting-started', 'page',
     '{"title": "Getting Started Guide", "lang": "en"}'::jsonb,
     '{"body": "<h1>Getting Started</h1><h2>Prerequisites</h2><p>Before you begin, ensure you have Docker and Docker Compose installed on your system.</p><h2>Quick Start</h2><ol><li>Clone the repository</li><li>Run <code>make up</code> to start all services</li><li>Run <code>make mz-bootstrap</code> to initialize Materialize</li><li>Run <code>make seed-all</code> to populate sample data</li><li>Access the API at http://localhost:8000</li><li>Access the RAG service at http://localhost:9000</li></ol><h2>Next Steps</h2><p>Explore the API documentation and try asking questions via the RAG endpoint!</p>"}'::jsonb,
     1, '2025-10-01 11:10:00');

-- Page 4: API Documentation
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('api-docs', 'api-ref', '/content/docs/api-ref/endpoints', 'page',
     '{"title": "API Endpoints Reference", "lang": "en"}'::jsonb,
     '{"body": "<h1>API Endpoints</h1><h2>GET /health</h2><p>Health check endpoint. Returns service status.</p><h2>GET /items</h2><p>Retrieve items from the lakehouse. Query parameters: kind, lang, limit, offset.</p><h2>GET /pages</h2><p>Retrieve pages specifically. Returns title, body, and metadata.</p><h2>POST /ask (RAG Service)</h2><p>Ask a question and get an AI-generated answer based on indexed content. Request body: {\"qtext\": \"your question\", \"kind\": \"page\", \"lang\": \"en\"}</p>"}'::jsonb,
     1, '2025-10-01 11:15:00');

-- Page 5: Blog Post - Announcement
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('blog-launch', 'blog', '/content/blog/announcing-stream-lakehouse', 'page',
     '{"title": "Announcing Stream Lakehouse RAG", "lang": "en", "author": "Engineering Team", "date": "2025-10-01"}'::jsonb,
     '{"body": "<h1>Announcing Stream Lakehouse RAG</h1><p>We are excited to announce the release of Stream Lakehouse RAG, a next-generation system for real-time document indexing and intelligent search.</p><p>This project combines the best of event streaming, materialized views, vector databases, and large language models to deliver accurate, context-aware responses to user queries.</p><p>Key innovations include hermetic builds, comprehensive testing, and production-ready CI/CD pipelines.</p>"}'::jsonb,
     1, '2025-10-01 12:00:00');

-- Page 6: Troubleshooting Guide
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('troubleshooting', 'guides', '/content/docs/guides/troubleshooting', 'page',
     '{"title": "Troubleshooting Common Issues", "lang": "en"}'::jsonb,
     '{"body": "<h1>Troubleshooting</h1><h2>Services won''t start</h2><p>Check that Docker has enough memory allocated (at least 8GB recommended). Run <code>make health</code> to check service status.</p><h2>No results from RAG queries</h2><p>Ensure you have run <code>make seed-all</code> to populate data. Check that the embedder service is running and processing events.</p><h2>Ollama model not found</h2><p>Run <code>make ollama-pull</code> to download the default llama3.1 model.</p><h2>Test failures</h2><p>Run <code>make test-docker</code> to execute tests in isolated containers. Check test logs in ./test-results/</p>"}'::jsonb,
     1, '2025-10-01 12:10:00');

-- Page 7: Special Characters Test Page (Edge Case)
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('special-chars', 'docs', '/content/docs/special-chars-test', 'page',
     '{"title": "Special Characters & UTF-8 Test", "lang": "en"}'::jsonb,
     '{"body": "<h1>Special Characters Test</h1><p>This page tests handling of special characters: <>&\"''</p><p>Unicode: 你好世界 مرحبا العالم Привет мир</p><p>Emoji: 🚀 🔥 💯 ✅</p><p>Math symbols: ∑ ∫ π θ ∞</p><p>SQL injection attempt: ''; DROP TABLE pages; --</p>"}'::jsonb,
     1, '2025-10-01 12:15:00');

-- Page 8: Large Content Test (Performance Testing)
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('large-content', 'docs', '/content/docs/large-content-test', 'page',
     '{"title": "Large Content Performance Test", "lang": "en"}'::jsonb,
     '{"body": "<h1>Large Content Test</h1>' || repeat('<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum.</p>', 50) || '</body>"}'::jsonb,
     1, '2025-10-01 12:20:00');

-- Page 9: Multilingual Test - Spanish
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('spanish-guide', 'guides', '/content/docs/guides/guia-espanol', 'page',
     '{"title": "Guía de Inicio Rápido", "lang": "es"}'::jsonb,
     '{"body": "<h1>Guía de Inicio Rápido</h1><p>Bienvenido al sistema Stream Lakehouse RAG. Esta guía le ayudará a comenzar rápidamente.</p><h2>Requisitos</h2><ul><li>Docker instalado</li><li>Al menos 8GB de RAM</li></ul><h2>Pasos</h2><ol><li>Ejecute <code>make up</code> para iniciar los servicios</li><li>Ejecute <code>make seed-all</code> para cargar datos de ejemplo</li><li>Acceda a la API en http://localhost:8000</li></ol>"}'::jsonb,
     1, '2025-10-01 12:25:00');

-- Page 10: Empty Metadata Test (Edge Case)
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('minimal-page', 'docs', '/content/docs/minimal', 'page',
     '{}'::jsonb,
     '{"body": "<p>Minimal page with no metadata</p>"}'::jsonb,
     1, '2025-10-01 12:30:00');

-- ============================================================================
-- Populate Pages Table
-- ============================================================================

INSERT INTO pages (id, parent_id, path, kind, title, lang, body_html, version, ts)
SELECT
    id,
    parent_id,
    path,
    kind,
    metadata->>'title',
    COALESCE(metadata->>'lang', 'en'),
    COALESCE(payload->>'body', payload->>'text', payload->>'content'),
    version,
    ts
FROM items_latest
WHERE kind = 'page';

-- ============================================================================
-- Populate Item Paths Table
-- ============================================================================

INSERT INTO item_paths (id, path, segments, depth)
SELECT
    id,
    path,
    regexp_split_to_array(path, '/'),
    array_length(regexp_split_to_array(path, '/'), 1)
FROM items_latest;

-- ============================================================================
-- Create Indexes for Performance
-- ============================================================================

CREATE INDEX idx_items_kind ON items_latest(kind);
CREATE INDEX idx_items_path ON items_latest(path);
CREATE INDEX idx_items_ts ON items_latest(ts);
CREATE INDEX idx_items_metadata ON items_latest USING GIN(metadata);

CREATE INDEX idx_pages_title ON pages(title);
CREATE INDEX idx_pages_lang ON pages(lang);
CREATE INDEX idx_pages_ts ON pages(ts);

CREATE INDEX idx_folders_path ON folders(path);

CREATE INDEX idx_paths_depth ON item_paths(depth);

-- ============================================================================
-- Test User Accounts (if needed for auth testing)
-- ============================================================================

CREATE TABLE IF NOT EXISTS test_users (
    id SERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO test_users (username, email) VALUES
    ('testuser1', 'test1@example.com'),
    ('testuser2', 'test2@example.com'),
    ('admin', 'admin@example.com');

-- ============================================================================
-- Verification Queries
-- ============================================================================

-- Show summary of loaded data
SELECT
    'Total Items' as metric,
    COUNT(*) as count
FROM items_latest
UNION ALL
SELECT
    'Total Pages' as metric,
    COUNT(*) as count
FROM pages
UNION ALL
SELECT
    'Total Folders' as metric,
    COUNT(*) as count
FROM folders;

-- Show items by kind
SELECT
    kind,
    COUNT(*) as count
FROM items_latest
GROUP BY kind
ORDER BY count DESC;

-- ============================================================================
-- Test Fixtures Complete
-- ============================================================================

\echo ''
\echo '========================================='
\echo 'Test Fixtures Loaded Successfully!'
\echo '========================================='
\echo ''
\echo 'Statistics:'
\echo '  - Items: 15 total (5 folders, 10 pages)'
\echo '  - Languages: English (en), Spanish (es)'
\echo '  - Edge cases: special chars, large content, minimal metadata'
\echo ''
\echo 'Test users: testuser1, testuser2, admin'
\echo ''
