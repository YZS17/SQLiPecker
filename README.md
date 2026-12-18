# SQLiPecker

**Automated Black-Box SQL Injection Detection via Multi-Agent LLM Collaboration**

SQLiPecker is a multi-agent LLM framework for automated black-box SQL injection
detection. It decomposes the expert penetration-testing workflow into three
specialized agents and couples them with sqlmap as the execution engine:

| Agent | Role |
|---|---|
| **Target Cognition Agent (TCA)** | Crawls the target, extracts query parameters, form fields, headers and cookies, and captures page fingerprints. |
| **Parameter Prioritization Agent (PPA)** | Ranks parameters by injection likelihood using collective-intelligence voting, so the execution engine tests the most suspicious parameters first. |
| **Adaptive Bypass Agent (ABA)** | Fingerprints defenses from response signatures and selects payload/tamper transformations to bypass them. |

## Quick Start

```bash
cd code
pip install -r requirements.txt

# 1) Configure API credentials
cp .env.example .env          # then fill in your API keys
# 2) Configure model and runtime options (optional, sensible defaults are shipped)
#    -> config/sqlipecker.json

# 3) Start the interactive CLI
python sqlipecker.py
```

At the `sqlipecker>` prompt, enter `Test <URL>` to start testing immediately:

```text
sqlipecker> Test http://example.com/page.php?id=1
```

SQLiPecker automatically extracts candidate parameters, ranks them, and runs
sqlmap (with the Adaptive Bypass Agent when needed). Other shell commands:
`batch <urls.txt>`, `config`, `help`, `exit`.

The same actions are available directly:

```bash
python sqlipecker.py test "http://example.com/page.php?id=1"
python sqlipecker.py batch urls.txt
python sqli_main.py test "http://example.com/page.php?id=1"
```

### Configuration

Model and runtime options are read from **`code/config/sqlipecker.json`**:

```json
{
  "model": "deepseek-v4-flash",
  "reasoning_model": null,
  "general_model": null,
  "cookie": null,
  "log_dir": "logs",
  "test_db": "no",
  "gen_report": "no",
  "use_waf": true,
  "use_vote_agent": true,
  "show_task_tree": false,
  "use_langfuse": false
}
```

API keys are read from `.env` (see `code/.env.example`). Any JSON field can be
overridden with a `SQLIPECKER_*` environment variable (e.g.
`SQLIPECKER_MODEL`, `SQLIPECKER_USE_WAF`, `SQLIPECKER_TEST_DB`,
`SQLIPECKER_LOG_DIR`, `SQLIPECKER_COOKIE`).

See [`code/README.md`](code/README.md) for architecture details and the full
option list.

## Repository Layout

| Path | Contents |
|---|---|
| `code/` | SQLiPecker source code: agents, prompts, CLI, configuration, utilities. |
| `benchmark/docker/` | Docker benchmark lab for the 92 tasks: de-identified sqli-labs (`Pass-1`..`Pass-50`), SQLiMicroBenchmark (`Task-1`..`Task-30`), and the 10-CVE application lab. See [`benchmark/docker/README.md`](benchmark/docker/README.md). |
| `cve_logs/` | Evidence logs for the 30 CVEs reported in the paper, organized per application and CVE. |

### Benchmark Lab

```bash
cd benchmark/docker
docker compose up -d
```

The sqli-labs-derived 50-task benchmark (`Pass-1`..`Pass-50`) has been
de-identified per the paper's contamination controls: titles, hints, banners,
and lesson identifiers are removed; the `id` parameter is renamed to `item`;
the database is renamed (`security` -> `webapp`), tables and columns are
renamed, and stored data is regenerated. SQL error output is intentionally
preserved because it is the vulnerability signal.

## Not Included

- `.env` files or API keys
- Raw run directories (`test_results/`, `Results/`) and intermediate logs
- Runtime benchmark artifacts (`result.txt`, `request_log.txt`, `request_count.txt`)

## Citation

If you use SQLiPecker in your research, please cite:

*SQLiPecker: Automated Black-Box SQL Injection Detection via Multi-Agent LLM
Collaboration.*
