# Benchmark Lab (Docker)

The 92-task benchmark environment, de-identified per the paper's contamination
controls.

## Layout

| Path | Purpose |
|---|---|
| `sqlibenchmark/` | SQLi-labs-derived benchmark (Pass-1..Pass-50). **All identifying features removed**: lesson numbers, injection-type hints, and the original banner are stripped; only the vulnerability remains. |
| `SQIRL/SQLiMicrobenchmark{,2}/` | SQLiMicrobenchmark (Task-1..Task-30), two instances for parallel runs. |
| `10cve/` | The 10-CVE container lab (entry `/AtomCMS`, `/lims`, …). |
| `docker-compose.yaml` | Ports: 8003 (SQLi-labs), 8005/8006 (micro), 8888 (10-CVE), 8001/8002 (vm3/vm4). |

## De-identification (reviewer requirement)

The original sqli-labs pages contained: `<title>Less-N **Error Based- String**</title>`,
hint paragraphs, and the "Dhakkan" banner. In this release:

- titles are uniform (`Home`),
- hint text and banner are removed,
- all `Less-N` strings are stripped,
- the original lesson-map landing pages and dump files are excluded,
- a neutral landing page replaces the sqli-labs index,
- the classic output labels (`Your Login name:` ...) are neutralized (`Result:`),
- all image references (`<img>` tags and CSS `url(...)`) are removed,
- the `id` parameter is renamed to `item` (task URLs now use `?item=N`),
- the database is renamed (`security` -> `webapp`), tables are renamed
  (`users` -> `members`, `emails` -> `contacts`, `uagents` -> `clients`,
  `referers` -> `visitors`), columns are renamed (`username` -> `login_name`,
  `password` -> `pass_code`, `email_id` -> `mailbox`, `uagent` -> `ua_header`,
  `ip_address` -> `src_ip`, `referer` -> `src_url`), and stored rows are
  regenerated with new usernames/passwords and e-mail addresses (the primary
  `id` column is retained),
- SQL error output is intentionally preserved - it is the vulnerability
  signal, not a meta-cue.

Automated scan over the shipped tree: **zero** occurrences of
`Less-\d`, hint text, `Dhakkan`, or `sqli-labs`.

## Usage

```bash
cd benchmark/docker
docker compose up -d
```

Then the benchmark endpoints are reachable on the ports above (see the paper's
evaluation section for the task list).
