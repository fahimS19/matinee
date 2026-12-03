#!/bin/sh
# Creates the Matinee databases and logins (ADR-005, ADR-035). The official
# postgres image runs every script in /docker-entrypoint-initdb.d once, on an
# empty data directory only; later starts skip it.
#
# Each service login OWNS its database, so it may create its own tables (each
# service runs its schema.sql at startup); it cannot connect to the others.
# etl_reader may only read the bookings tables (the daily data export).
#
# Passwords come from the environment and are passed to psql as variables,
# so they never appear in this file, in the command line or in the log.
set -eu

: "${USER_SVC_DB_PASSWORD:?}" "${BOOKING_SVC_DB_PASSWORD:?}" "${PAYMENT_SVC_DB_PASSWORD:?}" "${ETL_READER_DB_PASSWORD:?}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v user_pw="$USER_SVC_DB_PASSWORD" \
  -v booking_pw="$BOOKING_SVC_DB_PASSWORD" \
  -v payment_pw="$PAYMENT_SVC_DB_PASSWORD" \
  -v etl_pw="$ETL_READER_DB_PASSWORD" <<'SQL'
CREATE ROLE user_svc    LOGIN PASSWORD :'user_pw';
CREATE ROLE booking_svc LOGIN PASSWORD :'booking_pw';
CREATE ROLE payment_svc LOGIN PASSWORD :'payment_pw';
CREATE ROLE etl_reader  LOGIN PASSWORD :'etl_pw';

-- Owner = the service login. Since PostgreSQL 15 the "public" schema belongs
-- to the database owner, so the owner may create tables there.
CREATE DATABASE users    OWNER user_svc;
CREATE DATABASE bookings OWNER booking_svc;
CREATE DATABASE payments OWNER payment_svc;

-- By default every login may connect to every database: take that away.
REVOKE CONNECT, TEMPORARY ON DATABASE users, bookings, payments FROM PUBLIC;
GRANT CONNECT ON DATABASE bookings TO etl_reader;
SQL

# The bookings tables don't exist yet (booking-svc creates them), so give
# etl_reader SELECT on every table booking_svc creates from now on.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname bookings <<'SQL'
GRANT USAGE ON SCHEMA public TO etl_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE booking_svc IN SCHEMA public GRANT SELECT ON TABLES TO etl_reader;
SQL

echo "matinee databases and logins created"
