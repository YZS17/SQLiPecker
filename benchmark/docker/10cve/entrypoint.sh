#!/bin/bash
# Bootstraps MariaDB (first run only imports the ten databases), then hands
# over to supervisord which keeps mariadb + apache2 alive in one container.
set -e

DATADIR=/var/lib/mysql
SOCK=/run/mysqld/mysqld.sock
MARKER=$DATADIR/.lab_imported

mkdir -p /run/mysqld
chown -R mysql:mysql /run/mysqld "$DATADIR" 2>/dev/null || true

if [ ! -d "$DATADIR/mysql" ]; then
    echo "[lab] initialising MariaDB data directory"
    mariadb-install-db --user=mysql --datadir="$DATADIR" \
        --auth-root-authentication-method=normal >/dev/null 2>&1 \
      || mysql_install_db --user=mysql --datadir="$DATADIR" >/dev/null 2>&1 \
      || true
fi

if [ ! -f "$MARKER" ]; then
    echo "[lab] importing ten target databases (first boot, ~9 MB)"
    mysqld_safe --datadir="$DATADIR" --socket="$SOCK" --skip-networking=0 &
    for i in $(seq 1 90); do
        if mysqladmin --socket="$SOCK" ping >/dev/null 2>&1; then break; fi
        sleep 1
    done
    mysql --socket="$SOCK" < /docker-entrypoint-db/init.sql
    mysqladmin --socket="$SOCK" shutdown || true
    for i in $(seq 1 30); do
        [ ! -S "$SOCK" ] && break
        sleep 1
    done
    touch "$MARKER"
    echo "[lab] import finished"
fi

echo "[lab] starting services"
exec /usr/bin/supervisord -c /etc/supervisor/supervisord.conf
