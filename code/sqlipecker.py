#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SQLiPecker command-line interface.

Two ways to use it:

1. Interactive shell (start with no arguments, or `shell`):

       $ python sqlipecker.py
       sqlipecker> test http://example.com/item.php?id=1
       sqlipecker> batch urls.txt
       sqlipecker> exit

   Settings (model, WAF switch, log dir, cookie, ...) are loaded from
   `config/sqlipecker.json` (created from the defaults if absent) and can be
   overridden with `SQLIPECKER_*` environment variables.

2. Direct subcommand:

       $ python sqlipecker.py test "http://example.com/item.php?id=1"
       $ python sqlipecker.py batch urls.txt
"""

import argparse
import json
import os
import shlex
import sys

# Make sibling modules importable when invoked from any working directory.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from sqli_main import SQLi, batch_test_urls  # noqa: E402

DEFAULT_CONFIG = {
    "model": "deepseek-v4-flash",
    "reasoning_model": None,
    "general_model": None,
    "cookie": None,
    "log_dir": "logs",
    "test_db": "no",
    "gen_report": "no",
    "use_waf": True,
    "use_vote_agent": True,
    "show_task_tree": False,
    "use_langfuse": False,
}

# Environment overrides: SQLIPECKER_<KEY> overrides the config file.
_ENV_KEYS = {
    "model": ("SQLIPECKER_MODEL", "str"),
    "reasoning_model": ("SQLIPECKER_REASONING_MODEL", "str"),
    "general_model": ("SQLIPECKER_GENERAL_MODEL", "str"),
    "cookie": ("SQLIPECKER_COOKIE", "str"),
    "log_dir": ("SQLIPECKER_LOG_DIR", "str"),
    "test_db": ("SQLIPECKER_TEST_DB", "str"),
    "gen_report": ("SQLIPECKER_GEN_REPORT", "str"),
    "use_waf": ("SQLIPECKER_USE_WAF", "bool"),
    "use_vote_agent": ("SQLIPECKER_USE_VOTE_AGENT", "bool"),
    "show_task_tree": ("SQLIPECKER_SHOW_TASK_TREE", "bool"),
    "use_langfuse": ("SQLIPECKER_USE_LANGFUSE", "bool"),
}


def _to_bool(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def config_path():
    """Return the config file path (cwd/config takes precedence over code/config)."""
    candidates = [
        os.path.join(os.getcwd(), "config", "sqlipecker.json"),
        os.path.join(_HERE, "config", "sqlipecker.json"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[-1]


def load_config():
    """Load defaults <- config/sqlipecker.json <- SQLIPECKER_* env vars."""
    cfg = dict(DEFAULT_CONFIG)
    path = config_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in data.items():
                    if k in cfg and v is not None:
                        cfg[k] = v
        except Exception as exc:
            print("[sqlipecker] warning: could not read %s: %s" % (path, exc), file=sys.stderr)
    for key, (env_name, typ) in _ENV_KEYS.items():
        val = os.environ.get(env_name)
        if val is None or val == "":
            continue
        cfg[key] = _to_bool(val) if typ == "bool" else val
    return cfg


def _add_common_options(parser, cfg):
    parser.add_argument(
        "--model",
        default=cfg["model"],
        help="LLM used for all agents (default from config: %s)" % cfg["model"],
    )
    parser.add_argument("--reasoning-model", default=cfg["reasoning_model"],
                        help="Optional model for reasoning tasks (default: --model)")
    parser.add_argument("--general-model", default=cfg["general_model"],
                        help="Optional model for general tasks (default: --model)")
    parser.add_argument("--cookie", default=cfg["cookie"],
                        help="Cookie string for targets requiring an authenticated session")
    parser.add_argument("--log-dir", default=cfg["log_dir"], help="Log directory")
    parser.add_argument("--test-db", choices=["auto", "yes", "no"], default=cfg["test_db"],
                        help="Database enumeration after detection: auto/yes/no")
    parser.add_argument("--gen-report", choices=["auto", "yes", "no"], default=cfg["gen_report"],
                        help="Generate a report after the test: auto/yes/no")
    parser.add_argument("--use-langfuse", action="store_true",
                        default=bool(cfg["use_langfuse"]), help="Enable Langfuse logging")
    parser.add_argument("--use-waf", dest="use_waf", action="store_true",
                        default=bool(cfg["use_waf"]),
                        help="Enable the Adaptive Bypass Agent")
    parser.add_argument("--no-waf", dest="use_waf", action="store_false",
                        default=argparse.SUPPRESS, help="Disable the Adaptive Bypass Agent")
    parser.add_argument("--no-vote-agent", dest="no_vote_agent", action="store_true",
                        default=not bool(cfg["use_vote_agent"]),
                        help="Disable the Parameter Prioritization Agent (vote ranking)")
    parser.add_argument("--vote-agent", dest="no_vote_agent", action="store_false",
                        default=argparse.SUPPRESS, help="Enable the Parameter Prioritization Agent")
    parser.add_argument("--no-task-tree", dest="no_task_tree", action="store_true",
                        default=not bool(cfg["show_task_tree"]),
                        help="Do not render the injection task tree")
    parser.add_argument("--task-tree", dest="no_task_tree", action="store_false",
                        default=argparse.SUPPRESS,
                        help="Render the injection task tree while testing")


def build_parser(cfg):
    epilog = (
        "Interactive shell (start without arguments):\n"
        "  python sqlipecker.py\n"
        "  sqlipecker> test http://example.com/item.php?id=1\n"
        "  sqlipecker> batch urls.txt\n"
        "  sqlipecker> exit\n\n"
        "Direct commands:\n"
        "  python sqlipecker.py test http://example.com/item.php?id=1\n"
        "  python sqlipecker.py batch urls.txt\n"
        "  python sqlipecker.py shell\n"
    )
    parser = argparse.ArgumentParser(
        prog="sqlipecker",
        description="SQLiPecker - automated black-box SQL injection detection",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    p_test = sub.add_parser("test", help="Test a single target URL")
    p_test.add_argument("url", help="Target URL to test, e.g. http://example.com/page.php?id=1")
    _add_common_options(p_test, cfg)

    p_batch = sub.add_parser("batch", help="Test a list of URLs (one per line) from a file")
    p_batch.add_argument("url_file", help="Text file with one target URL per line")
    _add_common_options(p_batch, cfg)

    sub.add_parser("shell", help="Start the interactive CLI shell")

    return parser


def _normalize_url(url):
    if not (url.startswith("http://") or url.startswith("https://")):
        url = "http://" + url
    return url


def cmd_test(args):
    url = _normalize_url(args.url)
    sqli = SQLi(
        url=url,
        log_dir=args.log_dir,
        model=args.model,
        reasoning_model=args.reasoning_model,
        general_model=args.general_model,
        batch=True,
        use_langfuse_logging=args.use_langfuse,
        test_db=args.test_db,
        gen_report=args.gen_report,
        show_task_tree=not args.no_task_tree,
        use_vote_agent=not args.no_vote_agent,
        use_waf=args.use_waf,
        cookie=args.cookie,
    )
    sqli.start_testing()
    if hasattr(sqli.console, "close_log"):
        sqli.console.close_log()
    return 0


def cmd_batch(args):
    if not os.path.isfile(args.url_file):
        print("[sqlipecker] URL file not found: %s" % args.url_file, file=sys.stderr)
        return 2
    # batch_test_urls expects the legacy argparse namespace fields.
    if not hasattr(args, "url"):
        args.url = None
    batch_test_urls(args.url_file, args)
    return 0


def _run_argv(argv, cfg=None):
    """Run one subcommand line; returns exit code without killing the shell."""
    if cfg is None:
        cfg = load_config()
    parser = build_parser(cfg)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1
    if args.command == "test":
        return cmd_test(args)
    if args.command == "batch":
        return cmd_batch(args)
    if args.command == "shell":
        return interactive(cfg)
    parser.print_help()
    return 1


HELP_TEXT = """Commands:
  test <URL>        Start SQLiPecker on one target URL (e.g. Test http://127.0.0.1:8007/Pass-24/)
  batch <FILE>      Test URLs listed in FILE (one per line)
  config            Show the effective configuration
  help              Show this help
  exit / quit       Exit the shell

Settings (model, WAF, log dir, cookie, ...) come from config/sqlipecker.json
and can be overridden by SQLIPECKER_* environment variables."""


def interactive(cfg=None):
    """Interactive prompt: type commands such as `Test <URL>` to start testing."""
    if cfg is None:
        cfg = load_config()
    print("=" * 68)
    print(" SQLiPecker CLI")
    print(" model: %s | waf: %s | vote: %s | config: %s" % (
        cfg["model"], cfg["use_waf"], cfg["use_vote_agent"], config_path()))
    print(" Type `Test <URL>` to start testing, `help` for commands, `exit` to quit.")
    print("=" * 68)
    while True:
        try:
            line = input("sqlipecker> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        line = line.strip()
        if not line:
            continue
        try:
            tokens = shlex.split(line)
        except ValueError as exc:
            print("[sqlipecker] parse error: %s" % exc)
            continue
        if not tokens:
            continue
        cmd = tokens[0].lower()
        if cmd in ("exit", "quit", "q"):
            return 0
        if cmd in ("help", "?", "h"):
            print(HELP_TEXT)
            continue
        if cmd in ("config", "show", "conf"):
            shown = dict(cfg)
            print(json.dumps(shown, indent=2, ensure_ascii=False))
            continue
        if cmd == "scan":
            tokens[0] = "test"
            cmd = "test"
        if cmd in ("test", "batch"):
            cfg = load_config()  # pick up config edits between commands
            tokens[0] = cmd  # accept `Test URL` / `BATCH file` case-insensitively
            _run_argv(tokens, cfg)
            continue
        if tokens[0].startswith(("http://", "https://")):
            cfg = load_config()
            _run_argv(["test"] + tokens, cfg)
            continue
        print("[sqlipecker] unknown command: %s (type `help`)" % tokens[0])


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cfg = load_config()
    if not argv:
        return interactive(cfg)
    return _run_argv(argv, cfg)


if __name__ == "__main__":
    sys.exit(main())
