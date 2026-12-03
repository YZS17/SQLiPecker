# SQLiPecker Release Package

Local staging for the public release (upload to https://github.com/YZS17/SQLiPecker).

## Contents

| Folder | Contents |
|---|---|
| `code/` | The latest SQLiPecker source (agents, voting, prompts, config, utils). API keys are NOT included — copy `.env.example` to `.env` and fill in your own keys. |
| `benchmark/` | The 92-task benchmark data: test sets, ablation results (SQLiPecker / sqlmap / LLM-only / w/o-sqlmap), θ–k sensitivity (grid + synthetic conflict), and the summary workbook. |
| `cve_logs/` | The 30 CVE evidence logs, organized per application and CVE. |

## Not included

- `.env` (contains API keys)
- Raw run directories (`test_results/`, `Results/`) and intermediate logs
- Unrelated experiment outputs
