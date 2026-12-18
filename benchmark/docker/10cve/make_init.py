"""Regenerate db/init.sql from the per-database dumps.

Edit DBS when a new target is added; everything else is derived.
"""
from __future__ import annotations

import pathlib

DBS = [
    # (database, user, password)
    ("atomcms", "atomcms", "atomcms"),
    ("hms1", "hms1", "123456"),
    ("php_cms", "php_cms", "php_cms"),
    ("blms", "blms", "123456"),
    ("electricks", "electricks", "electricks"),
    ("realestatephp", "realestatephp", "123456"),
    ("hms", "hms", "123456"),
    ("buzz", "buzz", "123456"),
    ("jasmin_db", "jasmin", "123456"),
    ("ofrs", "ofrs", "123456"),
    ("lims", "lims", "123456"),
]

BUILD = pathlib.Path(__file__).resolve().parent
DBDIR = BUILD / "db"


def main() -> None:
    parts = ["-- SQLi target lab: merged dumps\n", "SET NAMES utf8mb4;\nSET FOREIGN_KEY_CHECKS=0;\n"]
    missing = []
    for db, user, pwd in DBS:
        src = DBDIR / f"{db}.sql"
        if not src.exists():
            missing.append(db)
            continue
        parts.append("\n-- ===================== %s =====================\n" % db)
        parts.append("CREATE DATABASE IF NOT EXISTS `%s` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;\n" % db)
        parts.append("USE `%s`;\n" % db)
        parts.append(src.read_text(encoding="utf-8", errors="ignore"))
        parts.append("\n")

    parts.append("\nSET FOREIGN_KEY_CHECKS=1;\n\n-- accounts, identical to the phpstudy setup\n")
    for db, user, pwd in DBS:
        parts.append("CREATE USER IF NOT EXISTS '%s'@'localhost' IDENTIFIED BY '%s';\n" % (user, pwd))
        parts.append("CREATE USER IF NOT EXISTS '%s'@'127.0.0.1' IDENTIFIED BY '%s';\n" % (user, pwd))
        parts.append("GRANT ALL PRIVILEGES ON `%s`.* TO '%s'@'localhost';\n" % (db, user))
        parts.append("GRANT ALL PRIVILEGES ON `%s`.* TO '%s'@'127.0.0.1';\n" % (db, user))
    parts.append("FLUSH PRIVILEGES;\n")

    out = DBDIR / "init.sql"
    out.write_text("".join(parts), encoding="utf-8")
    print("databases : %d" % (len(DBS) - len(missing)))
    if missing:
        print("missing   : %s" % ", ".join(missing))
    print("init.sql  : %.2f MB" % (out.stat().st_size / 1048576))


if __name__ == "__main__":
    main()
