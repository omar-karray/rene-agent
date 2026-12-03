-- Runs once on first start of the shared postgres container.
-- DB "copilot" is created by POSTGRES_DB.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE DATABASE prefect;
