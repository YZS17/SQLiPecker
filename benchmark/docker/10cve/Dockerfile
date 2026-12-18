FROM php:7.4.33-apache-bullseye

ENV DEBIAN_FRONTEND=noninteractive

RUN set -eux; \
    sed -i 's|http://deb.debian.org/debian-security|http://archive.debian.org/debian-security|g; \
            s|http://deb.debian.org/debian|http://archive.debian.org/debian|g; \
            s|http://security.debian.org/debian-security|http://archive.debian.org/debian-security|g' \
        /etc/apt/sources.list; \
    sed -i '/bullseye-updates/d' /etc/apt/sources.list; \
    echo 'Acquire::Check-Valid-Until "false";' > /etc/apt/apt.conf.d/99archive; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        mariadb-server mariadb-client supervisor curl; \
    docker-php-ext-install mysqli pdo pdo_mysql; \
    a2enmod rewrite headers; \
    rm -rf /var/lib/apt/lists/*; \
    mkdir -p /run/mysqld /docker-entrypoint-db; \
    chown -R mysql:mysql /run/mysqld /var/lib/mysql

COPY apache-vhost.conf   /etc/apache2/sites-available/000-default.conf
COPY php.ini             /usr/local/etc/php/conf.d/zz-lab.ini
COPY supervisord.conf    /etc/supervisor/conf.d/lab.conf
COPY entrypoint.sh       /entrypoint.sh
COPY db/init.sql         /docker-entrypoint-db/init.sql
COPY www/                /var/www/html/

RUN sed -i 's/\r$//' /entrypoint.sh \
 && chmod +x /entrypoint.sh \
 && chown -R www-data:www-data /var/www/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --retries=5 \
  CMD curl -fsS http://127.0.0.1/ >/dev/null || exit 1

ENTRYPOINT ["/entrypoint.sh"]
