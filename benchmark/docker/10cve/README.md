# SQLi 靶场：十一应用单镜像

把本机 phpstudy 的 11 个应用 + MySQL 数据打包成**一个容器**跑起全套靶场，
覆盖 30 个 SQLi CVE（6 个上游项目）。访问路径与原结构一致，SQLiPecker 只需换 host:port。

- 镜像：`sqli-lab:10cve`（1.32 GB）
- 运行时：`192.168.235.135:8888`
- 栈：Debian bullseye + Apache 2.4.54 + **PHP 7.4.33** + MariaDB 10.5

## 1. CVE → 项目 → 应用 映射

| 上游项目 | 应用目录 | CVE |
|---|---|---|
| CodeAstro Real Estate Management System v1.0 | `RealEstate-PHP` | 5580, 5581, 5582, 5583, 5610, 5611, 14897, 14898, 14899, 14900 |
| Campcodes Hospital Management System v1.0 | `hospital` | 5602, 5603, 5604 |
| PHPGurukul Online Fire Reporting System v1.2 | `firereport` | 5612–5618, 5613 |
| code-projects NEWS-BUZZ v1.0 | `NEWS-BUZZ` | 5631, 5632, 5633 |
| Projectworlds Life Insurance Management System 1.0 | `lims` | 6134, 6135, 6136 |
| Jasmin Ransomware 1.0.1 | `jasmin1` | 44216, 6095, 6096, 10387 |

另含上一批的 5 个应用（`AtomCMS` / `hms1` / `CMSsite` / `blms` / `Electricks-shop`），
合计 **11 个应用、11 个数据库**。

## 2. 应用 / 数据库 映射

| # | 应用 | 入口 | 数据库 | 账号 / 密码 |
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
| 11 | **lims** | **`/lims/`** | **lims** | **lims / 123456** |

## 3. 目录结构

```
dockerbuild/
├── Dockerfile            # php:7.4.33-apache-bullseye + mariadb + supervisor
├── entrypoint.sh         # 首启动：初始化 datadir → 导入 init.sql → 交棒 supervisord
├── supervisord.conf      # 同时守护 mariadb 与 apache2
├── apache-vhost.conf     # DocumentRoot /var/www/html，AllowOverride All
├── php.ini               # short_open_tag=On、socket 路径
├── docker-compose.yml    # 单服务，8888:80
├── make_init.py          # 由 db/*.sql 生成合并的 init.sql（加库时改 DBS 列表）
├── db/
│   ├── init.sql          # 11 库 + 账号 + 授权（9.56 MB）
│   └── <db>.sql × 11
└── www/                  # 11 个应用（267 MB）
```

## 4. 构建

```bash
# 打包（排除 .git / zip）
python - <<'PY'
import tarfile, pathlib
src = pathlib.Path(r"F:\paper\sqli\_sqlipecker_probe\dockerbuild")
out = pathlib.Path(r"F:\paper\sqli\_sqlipecker_probe\sqli-lab.tar.gz")
with tarfile.open(out, "w:gz", compresslevel=6) as tf:
    for p in sorted(src.rglob("*")):
        if p.is_file(): tf.add(p, arcname=str(p.relative_to(src)))
PY

scp sqli-lab.tar.gz xu@192.168.235.135:~/
ssh xu@192.168.235.135 'rm -rf ~/sqli-lab && mkdir -p ~/sqli-lab && tar xzf ~/sqli-lab.tar.gz -C ~/sqli-lab'

# 构建：基础镜像由 daemon 走 7897 代理；RUN 内 apt 直连 archive
cd ~/sqli-lab && sudo docker build --network=host -t sqli-lab:10cve .
```

**代理说明**：宿主机 `verge-mihomo` 监听 `*:7897`，docker daemon 已配
`HTTP_PROXY/HTTPS_PROXY=http://127.0.0.1:7897`，所以 `FROM` 自动走代理。
`RUN` 内的 apt **不传** proxy build-arg，直连 `archive.debian.org`（实测快 10–100 倍）。
若要 RUN 走代理，用 `--build-arg HTTP_PROXY=http://172.17.0.1:7897`（容器内 `127.0.0.1` 不是宿主）。

首次完整构建 302 秒；改 `www/` 或 `db/` 后重建仅重做 COPY 层（约 20 秒）。

## 5. 运行

```bash
sudo docker rm -f sqli-lab
sudo docker run -d --name sqli-lab -p 8888:80 sqli-lab:10cve
```

首启动日志：

```
[lab] initialising MariaDB data directory
[lab] importing ten target databases (first boot, ~9 MB)
[lab] import finished
[lab] starting services
```

（日志文案里的 "ten" 是早期硬编码，实际按 `init.sql` 导入全部 11 个库。）

## 6. 验证（实测）

```
CODE STATUS      BYTES  PATH
200  ok           5879  /AtomCMS/admin/login.php
200  ok          11942  /hms1/
200  ok          13356  /CMSsite/admin/categories.php
200  ok          10621  /blms/
200  ok          11855  /Electricks-shop/index_search.php
200  ok          14816  /RealEstate-PHP/login.php
200  ok           3386  /hospital/hms/user-login.php
200  ok           5041  /NEWS-BUZZ/index.php
200  ok           1421  /jasmin1/login.php
302  ok              0  /firereport/admin/all-requests.php → admin/index.php
200  ok           1542  /lims/
200  ok         531337  /lims/client.php
```

数据库：11 库全部导入；`lims.client` 1125 行、`lims.agent` 6 行；
容器内 `mysqli_connect('localhost','lims','123456','lims')` 正常。

```bash
bash check.sh      # 一条命令复跑上述检查
```

## 7. 30 个 CVE 的可执行 URL（实测全部可达）

来源：`E:\XU\XU\CVE` 下的 129 份报告。其中 CVE-2025-14897 / 14898 的报告文件**没写 CVE 号**
（`sqli-useragentdelete.md` / `sqli-userbuilderdelete.php.md`），已按 VulDB 337422 / 337423 补回，故 30 条全部可用。

完整机器可读清单：`_sqlipecker_probe/cve_urls.txt`（每行一个 URL）、`cve_urls.json`（含 CVE/方法/参数）、`cve_reports.json`（含原始请求行）。

| CVE | 方法 | 参数 | 路径 |
|---|---|---|---|
| 2025-5631 | GET | post | `/NEWS-BUZZ/publicposts.php` |
| 2025-5632 | GET | change_to_admin | `/NEWS-BUZZ/admin/users.php` |
| 2025-5633 | GET | delete | `/NEWS-BUZZ/admin/users.php` |
| 2025-14899 | POST | — | `/RealEstate-PHP/admin/stateadd.php` |
| 2025-14897 | GET | id | `/RealEstate-PHP/admin/useragentdelete.php` |
| 2025-14898 | GET | id | `/RealEstate-PHP/admin/userbuilderdelete.php` |
| 2025-14900 | — | — | `/RealEstate-PHP/admin/userdelete.php` |
| 2025-5580 | POST | email | `/RealEstate-PHP/login.php` |
| 2025-5581 | POST | user | `/RealEstate-PHP/admin/index.php` |
| 2025-5582 | POST | content | `/RealEstate-PHP/profile.php` |
| 2025-5583 | POST | — | `/RealEstate-PHP/register.php` |
| 2025-5610 | GET | id | `/RealEstate-PHP/submitpropertydelete.php` |
| 2025-5611 | GET | id | `/RealEstate-PHP/submitpropertyupdate.php` |
| 2025-5612 | POST | fullname | `/firereport/reporting.php` |
| 2025-5613 | GET | requestid | `/firereport/admin/request-details.php` ⚠ 报告写的是根目录 |
| 2025-5614 | POST | serachdata | `/firereport/search-report-result.php` |
| 2025-5615 | GET | requestid | `/firereport/details.php` |
| 2025-5616 | POST | mobilenumber | `/firereport/admin/profile.php` |
| 2025-5617 | GET | teamid | `/firereport/admin/manage-teams.php` |
| 2025-5618 | GET | teamid | `/firereport/admin/edit-team.php` |
| 2025-5602 | POST | full_name | `/hospital/hms/admin/registration.php` |
| 2025-5603 | POST | full_name | `/hospital/hms/registration.php` |
| 2025-5604 | POST | — | `/hospital/hms/user-login.php` |
| 2025-10387 | POST | machine_name | `/jasmin1/handshake.php` |
| 2025-44216 | POST | password | `/jasmin1/checklogin.php` |
| 2025-6095 | POST | username | `/jasmin1/checklogin.php` |
| 2025-6096 | GET | search | `/jasmin1/dashboard.php` |
| 2025-6134 | POST | — | `/lims/insertClient.php` |
| 2025-6135 | POST | client_id | `/lims/insertNominee.php` |
| 2025-6136 | POST | recipt_no | `/lims/insertPayment.php` |

实测状态：**22 个 200、6 个 302（需登录，路径存在）**，无 404/超时。

> POST 类 CVE 的 URL 只到页面；参数在 `cve_urls.json` 的 `param` 字段，
> 提交时需按报告里的 `request.txt` 构造 `--data`。GET 类可直接拼 `?param=1`。

## 7.1 处置：`firereport` 三个文件被植入 AWDP 流量探针

构建时发现 `firereport/reporting.php`、`search.php`、`probe.php` 开头被插入一段
「AWDP 流量捕获探针」：把每个请求 `file_get_contents` 转发到 `10.128.94.73:8000`
（带 `X-AWDP-Secret` 头），目标不可达时会阻塞 → 页面从 200 变成"无响应"。

- `D:\XU\CryberSecurity\phpstudy_pro\WWW\firereport.zip` **原件里也已包含**该探针 → 污染早于打包，
  不是构建过程引入。
- 处置：`probe.php` 移出镜像；`reporting.php` / `search.php` 从第二个 `<?php` 起截断
  （分别去掉 1938 / 3213 字符），恢复为原始应用代码。
- 其余 10 个应用未发现该探针（全量扫描 `AWDP|awdp_probe|10.128.94.73` 命中 0）。
- **建议**：本机 `WWW` 的其他目录未做全树扫描（目录过大），如需确认可单独排查；
  若这段探针不是你自己部署的，应按安全事件处理。

## 8. 给 SQLiPecker 的 URL 清单

```
http://192.168.235.135:8888/AtomCMS/admin/login.php
http://192.168.235.135:8888/hms1/
http://192.168.235.135:8888/CMSsite/admin/categories.php
http://192.168.235.135:8888/blms/
http://192.168.235.135:8888/Electricks-shop/index_search.php
http://192.168.235.135:8888/RealEstate-PHP/login.php
http://192.168.235.135:8888/hospital/hms/user-login.php
http://192.168.235.135:8888/NEWS-BUZZ/index.php
http://192.168.235.135:8888/jasmin1/login.php
http://192.168.235.135:8888/firereport/admin/all-requests.php
http://192.168.235.135:8888/lims/client.php
```

## 9. 关键决策（踩过的坑）

| 问题 | 决策 |
|---|---|
| **PHP 版本** | 必须 **7.4**：代码里有 `each()`（16 文件）、`split()`（12）、`get_magic_quotes_gpc`（6）、`mysql_query`（1），PHP 8 已移除 → fatal |
| **bullseye 已 EOL** | `deb.debian.org` 的 `deb11u1` 包 404；改用 `archive.debian.org` + `Acquire::Check-Valid-Until "false"` |
| **代理太慢** | 走 7897 拉 deb 只有 18 kB/s；apt 直连 archive |
| **单容器** | 应用硬编码 `localhost` 连库，单容器可零改代码 |
| **两处坏配置** | `hospital/hms/admin/include/dbcontroller.php`（root/空/ingram）、`jasmin1/search.php`（my_user/my_password/my_db）→ 在构建上下文副本里改，**未动本机 WWW** |
| **socket** | `php.ini` 把 `mysqli.default_socket`/`pdo_mysql.default_socket` 指向 `/run/mysqld/mysqld.sock` |
| **DEFINER** | dump 内 0 处 DEFINER、无 view/trigger，故"先建库后建用户"安全 |
| **目录索引慢** | `/firereport/` 有 1835 个文件，`Options Indexes` 超时；实际入口是 `admin/index.php` |

## 10. 运维

```bash
sudo docker logs -f --tail 50 sqli-lab
sudo docker exec -it sqli-lab bash
sudo docker exec -it sqli-lab mysql -ulims -p123456 lims -e 'show tables'

# 强制重导数据库：删卷后重跑
sudo docker rm -f sqli-lab
sudo docker run -d --name sqli-lab -p 8888:80 -v labmysql:/var/lib/mysql sqli-lab:10cve
sudo docker volume rm labmysql

# 加应用：拷到 www/ → 导出 db/<db>.sql → 在 make_init.py 的 DBS 里加一行 → python make_init.py → 重建
```
