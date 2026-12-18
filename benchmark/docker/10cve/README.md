# The 10-CVE Application Lab

A single-container lab that reproduces the vulnerable applications used for the
CVE discoveries in the paper. The container bundles eleven PHP applications and
their MySQL/MariaDB databases, exposing the same paths as the original
deployments, so SQLiPecker only needs a different `host:port`.

- Image: `sqli-lab:10cve`
- Runtime endpoint: `:8888`
- Stack: Debian bullseye + Apache 2.4 + PHP 7.4.33 + MariaDB 10.5

## 1. CVE → project → application mapping

| Upstream project | App directory | CVEs |
|---|---|---|
| CodeAstro Real Estate Management System v1.0 | `RealEstate-PHP` | 5580, 5581, 5582, 5583, 5610, 5611, 14897, 14898, 14899, 14900 |
| Campcodes Hospital Management System v1.0 | `hospital` | 5602, 5603, 5604 |
| PHPGurukul Online Fire Reporting System v1.2 | `firereport` | 5612–5618 |
| code-projects NEWS-BUZZ v1.0 | `NEWS-BUZZ` | 5631, 5632, 5633 |
| Projectworlds Life Insurance Management System 1.0 | `lims` | 6134, 6135, 6136 |
| Jasmin Ransomware 1.0.1 | `jasmin1` | 44216, 6095, 6096, 10387 |

Also included: the five applications from the earlier batch
(`AtomCMS`, `hms1`, `CMSsite`, `blms`, `Electricks-shop`) — eleven applications
and eleven databases in total.

## 2. Application / database mapping

| # | Application | Entry point | Database | User / password |
|---|---|---|---|---|
| 1 | AtomCMS | `/AtomCMS/admin/login.php` | atomcms | atomcms / atomcms |
| 2 | hms1 | `/hms1/` | hms1 | hms1 / 123456 |
| 3 | CMSsite | `/CMSsite/admin/categories.php` | php_cms | php_cms / php_cms |
| 4 | blms | `/blms/` | blms | blms / 123456 |
| 5 | Electricks-shop | `/Electricks-shop/index_search.php` | electricks | electricks / electricks |
| 6 | RealEstate-PHP | `/RealEstate-PHP/login.php` | realestatephp | realestatephp / 123456 |
| 7 | hospital | `/hospital/hms/user-login.php` | hms | hms / 123456 |
| 8 | NEWS-BUZZ | `/NEWS-BUZZ/index.php` | buzz | buzz / 123456 |
| 9 | jasmin1 | `/jasmin1/login.php` | jasmin_db | jasmin / 123456 |
| 10 | firereport | `/firereport/admin/all-requests.php` | ofrs | ofrs / 123456 |
| 11 | lims | `/lims/` | lims | lims / 123456 |

## 3. Directory structure

```
10cve/
├── Dockerfile            # php:7.4.33-apache-bullseye + mariadb + supervisor
├── entrypoint.sh         # first boot: init datadir -> import init.sql -> supervisord
├── supervisord.conf      # keeps mariadb and apache2 running
├── apache-vhost.conf     # DocumentRoot /var/www/html, AllowOverride All
├── php.ini               # short_open_tag=On, socket paths
├── docker-compose.yml    # single service, 8888:80
├── make_init.py          # builds the merged init.sql from db/*.sql
├── db/
│   ├── init.sql          # 11 databases + accounts (pre-built)
│   └── <db>.sql × 11
└── www/                  # the eleven applications
```

## 4. Build and run

```bash
# build the image
docker compose build

# start the lab
docker compose up -d

# verify
curl -I http://127.0.0.1:8888/lims/
```

The container initializes its database on first boot (imports `db/init.sql`),
then serves all eleven applications behind Apache.

## 5. Notes

- The applications intentionally retain their original vulnerabilities; this is
  an isolated, offline lab used for evaluation only.
- Credentials above are the lab defaults embedded in the packaged databases; no
  external network access is required.
- The companion benchmark (SQLi-labs-derived pages, micro-benchmark, vm3/vm4)
  is orchestrated by the parent `docker-compose.yaml` in this directory tree.
