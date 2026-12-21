#!/bin/bash
# ─────────────────────────────────────────────────────────────
# MySQL first-boot bootstrap: creates the read-only query user.
#
# Runs from /docker-entrypoint-initdb.d on an empty data volume only.
# The official image already creates MYSQL_USER with full rights on
# MYSQL_DATABASE, so that account is not touched here. The read-only
# user gets the nlquery_reader role; 99-grants.sql gives that role
# SELECT on the business tables only.
#
# The entrypoint may source this file instead of executing it, so it
# avoids `exit`, `set -e` and leaking variables into the caller.
# ─────────────────────────────────────────────────────────────

nlq_bootstrap_readonly_user() {
  local ro_user="${MYSQL_READONLY_USER:-}"
  local ro_pass="${MYSQL_READONLY_PASSWORD:-}"

  if [ -z "$ro_user" ] || [ -z "$ro_pass" ]; then
    echo "[00-users] MYSQL_READONLY_USER and MYSQL_READONLY_PASSWORD must be set" >&2
    return 1
  fi

  # Account names are interpolated into SQL, so keep them to a safe charset.
  case "$ro_user" in
    *[!A-Za-z0-9_]* )
      echo "[00-users] MYSQL_READONLY_USER may only contain letters, digits and underscores" >&2
      return 1
      ;;
  esac
  if [ "${#ro_user}" -gt 32 ]; then
    echo "[00-users] MYSQL_READONLY_USER is longer than 32 characters" >&2
    return 1
  fi
  if [ "$ro_user" = "root" ] || [ "$ro_user" = "${MYSQL_USER:-}" ]; then
    echo "[00-users] MYSQL_READONLY_USER must differ from root and MYSQL_USER" >&2
    return 1
  fi

  # Escape the password for a single-quoted SQL string literal.
  local ro_pass_sql
  ro_pass_sql=$(printf '%s' "$ro_pass" | sed -e 's/\\/\\\\/g' -e "s/'/''/g")

  # Password goes through the environment, never on the command line.
  # During init the server only listens on its local socket.
  MYSQL_PWD="${MYSQL_ROOT_PASSWORD}" mysql --protocol=socket ${SOCKET:+--socket="$SOCKET"} -uroot <<SQL
CREATE USER IF NOT EXISTS '${ro_user}'@'%' IDENTIFIED BY '${ro_pass_sql}';
ALTER USER '${ro_user}'@'%' IDENTIFIED BY '${ro_pass_sql}';
CREATE ROLE IF NOT EXISTS 'nlquery_reader';
GRANT 'nlquery_reader' TO '${ro_user}'@'%';
SET DEFAULT ROLE 'nlquery_reader' TO '${ro_user}'@'%';
SQL
  local rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "[00-users] failed to create read-only user (mysql exit $rc)" >&2
    return "$rc"
  fi

  echo "[00-users] read-only user '${ro_user}' is ready (role nlquery_reader, granted by 99-grants.sql)"
}

nlq_users_rc=0
nlq_bootstrap_readonly_user || nlq_users_rc=$?
unset -f nlq_bootstrap_readonly_user
# Last status decides the outcome whether executed or sourced (the
# entrypoint runs with `set -e`, so a failure stops initialisation).
[ "$nlq_users_rc" -eq 0 ]
