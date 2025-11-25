-- Initialize local PostgreSQL databases for the contacts app.
-- This script is mounted into the official postgres image via
-- docker-compose and executed on first container start.

CREATE DATABASE contacts_db;
CREATE DATABASE contacts_test;


