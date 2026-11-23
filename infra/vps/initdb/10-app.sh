#!/bin/bash
set -e
psql -v ON_ERROR_STOP=1 -U postgres -v pw="$APP_DB_PASSWORD" <<'S'
CREATE ROLE ecocity LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'pw';
ALTER ROLE ecocity SET statement_timeout='60s';
ALTER ROLE ecocity SET idle_in_transaction_session_timeout='60s';
CREATE DATABASE ecocity OWNER ecocity;
REVOKE ALL ON DATABASE ecocity FROM PUBLIC;
\c ecocity
CREATE EXTENSION postgis; CREATE EXTENSION btree_gist; CREATE EXTENSION pg_stat_statements;
ALTER SCHEMA public OWNER TO ecocity;
S
