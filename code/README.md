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

Single target:

```bash
python sqli_main.py --url "http://example.com/page.php"
```

Batch mode (one URL per line):

```bash
python sqli_main.py --batch --urls-file urls.txt
```

Full options:

```bash
python sqli_main.py --url "http://example.com/page.php" \
    --model deepseek-chat --use-vote-agent --use-waf --gen-report yes
```

### Command-line options

| Option | Description | Default |
|---|---|---|
| `--url` | Target URL | — |
| `--model` | LLM to use | — |
| `--log-dir` | Log directory | `logs` |
| `--batch` | Batch mode (read URLs from a file) | `False` |
| `--urls-file` | URL list for batch mode | — |
| `--use-vote-agent` | Enable PPA parameter ranking | `True` |
| `--use-waf` | Enable ABA detection/adaptation | `False` |
| `--reasoning-model` | Model for reasoning tasks | same as `--model` |
| `--general-model` | Model for general tasks | same as `--model` |
| `--test-db` | Database enumeration: `auto` / `yes` / `no` | `auto` |
| `--gen-report` | Report generation: `auto` / `yes` / `no` | `auto` |
| `--show-task-tree` | Show the injection task tree | `True` |
| `--muti-pages` | Multi-page mode | `False` |
| `--cookie` | Session cookie for authenticated targets | `None` |
| `--test-id` | Test identifier (resume / API integration) | auto-generated |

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
