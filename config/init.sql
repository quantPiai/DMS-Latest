-- PostgreSQL Initialization Script for Invoice DMS

-- Create pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create invoices table with vector support
CREATE TABLE IF NOT EXISTS invoices (
    id SERIAL PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    invoice_number VARCHAR(100) NOT NULL UNIQUE,
    invoice_date TIMESTAMP NOT NULL,
    vendor_name VARCHAR(255) NOT NULL,
    vendor_address TEXT,
    vendor_email VARCHAR(255),
    vendor_phone VARCHAR(20),
    total_amount FLOAT,
    currency VARCHAR(10) DEFAULT 'USD',
    line_items JSONB,
    extracted_text TEXT,
    metadata JSONB,
    text_embedding vector(384),
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_invoices_number ON invoices(invoice_number);
CREATE INDEX IF NOT EXISTS idx_invoices_vendor ON invoices(vendor_name);
CREATE INDEX IF NOT EXISTS idx_invoices_date ON invoices(invoice_date);
CREATE INDEX IF NOT EXISTS idx_invoices_amount ON invoices(total_amount);
CREATE INDEX IF NOT EXISTS idx_invoices_uploaded ON invoices(uploaded_at);
CREATE INDEX IF NOT EXISTS idx_invoices_embedding ON invoices USING ivfflat (text_embedding vector_cosine_ops) WITH (lists = 100);

-- Create full-text search index
CREATE INDEX IF NOT EXISTS idx_invoices_fts ON invoices USING GIN (to_tsvector('english', extracted_text));

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO dms_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO dms_user;
