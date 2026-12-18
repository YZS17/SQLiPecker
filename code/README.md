# SQLiPecker

**Automated Black-Box SQL Injection Detection via Multi-Agent LLM Collaboration**

SQLiPecker is a multi-agent LLM framework for automated black-box SQL injection
detection. It decomposes the expert penetration-testing workflow into three
specialized agents and couples them with a standard execution engine (sqlmap),
turning the LLM's reasoning into targeted, low-overhead injection testing.

## Architecture

| Agent | Role |
|---|---|
| **Target Cognition Agent (TCA)** | Crawls the target, extracts query parameters, form fields, headers and cookies, and captures page fingerprints. |
| **Parameter Prioritization Agent (PPA)** | Ranks parameters by injection likelihood using a collective-intelligence vote (Algorithm 1): *k* independent LLM rankings aggregated with a variance-gated resolution, so the execution engine tests the most suspicious parameters first. |
| **Adaptive Bypass Agent (ABA)** | Fingerprints WAFs/blacklists from response signatures and selects payload classes and tamper transformations, emitting a tailored execution command. |

The decision layer decides *where* and *how* to test; the execution engine
(sqlmap) performs the requests. The benchmark shows this division cuts HTTP
requests per task by an order of magnitude while raising detection.

## Requirements

- Python 3.8+
- Windows / Linux / macOS
- `sqlmap` available on `PATH` for the execution layer

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and fill in the API credentials for the models you
use (OpenAI-compatible, Anthropic, DeepSeek, Qwen, Moonshot, GLM, Gemini, …).
Provider keys are read from environment variables only; no credentials are
committed to this repository.

## Usage

### Interactive CLI (recommended)

Start the CLI shell:

```bash
cd code
python sqlipecker.py
```

Then type a command at the `sqlipecker>` prompt:

```text
sqlipecker> Test http://example.com/page.php?id=1
sqlipecker> batch urls.txt
sqlipecker> config
sqlipecker> exit
```

`Test <URL>` (case-insensitive) starts SQLiPecker on that URL immediately: the
Target Cognition Agent enumerates parameters, the Parameter Prioritization
Agent ranks them, and sqlmap tests them (with the Adaptive Bypass Agent when
configured).

Model and runtime settings are read from **`config/sqlipecker.json`**:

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

API keys are still read from `.env` (see `.env.example`). Any config field can
be overridden by an environment variable (`SQLIPECKER_MODEL`,
`SQLIPECKER_USE_WAF`, `SQLIPECKER_TEST_DB`, `SQLIPECKER_LOG_DIR`,
`SQLIPECKER_COOKIE`, ...).

The same commands also work directly without entering the shell:

```bash
python sqlipecker.py test "http://example.com/page.php?id=1"
python sqlipecker.py test "http://example.com/login.php" --cookie "PHPSESSID=...; Auth=1"
python sqlipecker.py batch urls.txt
python sqli_main.py test "http://example.com/page.php?id=1"
```

### Command-line options (`sqlipecker.py test|batch`)

| Option | Description | Default |
|---|---|---|
| `URL` / `URL_FILE` | Target URL (`test`) or URL list file (`batch`) | — |
| `--model` | LLM used by all agents | `config/sqlipecker.json` (`deepseek-v4-flash`) |
| `--reasoning-model` | Model for reasoning tasks | same as `--model` |
| `--general-model` | Model for general tasks | same as `--model` |
| `--cookie` | Cookie header for authenticated targets | `None` |
| `--log-dir` | Log directory | `logs` |
| `--test-db` | Database enumeration: `auto` / `yes` / `no` | `no` |
| `--gen-report` | Report generation: `auto` / `yes` / `no` | `no` |
| `--use-waf` / `--no-waf` | Enable/disable the Adaptive Bypass Agent | `true` |
| `--no-vote-agent` / `--vote-agent` | Disable/enable the Parameter Prioritization Agent | enabled |
| `--no-task-tree` / `--task-tree` | Hide/show the injection task tree | hidden |
| `--use-langfuse` | Enable Langfuse logging | `False` |

The legacy option style is still supported by `sqli_main.py`:

```bash
python sqli_main.py --url "http://example.com/page.php"
python sqli_main.py --url-file urls.txt --batch --model deepseek-chat
```

## Repository layout

```
code/                      # this package: agents, prompts, config, utils
benchmark/docker/          # the de-identified 92-task lab (see its README)
cve_logs/                  # evidence for the 30 CVEs reported in the paper
```

The benchmark lab reproduces the evaluation environment: SQLi-labs-derived
pages (`Pass-1…Pass-50`, identifying features removed), SQLiMicrobenchmark
(`Task-1…Task-30`), the 10-CVE application lab, and the vm3/vm4 machines.
Deployment instructions live in `benchmark/docker/README.md`.

## Report

Runs produce per-test reports containing the confirmed injection point,
technique class, payload, tamper chain, and the request/token accounting.

## Citation

If you use SQLiPecker in your research, please cite:

*SQLiPecker: Automated Black-Box SQL Injection Detection via Multi-Agent LLM
Collaboration* (under review at IEEE TDSC).
