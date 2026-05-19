# SQLiPecker

**Automated Black-Box SQL Injection Detection via Multi-Agent LLM Collaboration**

SQLiPecker is a multi-agent framework that leverages Large Language Models (LLMs) to automate black-box SQL injection vulnerability detection. By orchestrating specialized agents—each responsible for a distinct phase of the testing pipeline—SQLiPecker achieves intelligent, adaptive, and accurate SQL injection detection without requiring access to source code or database schemas.

## Architecture

SQLiPecker employs a collaborative multi-agent design where each agent handles a specific responsibility:

```
┌─────────────────────────────────────────────────────────┐
│                    SQLiPecker Core Engine                │
├─────────────┬─────────────────┬─────────────────────────┤
│  ENV Agent  │   Vote Agent    │      WAF Agent          │
│ (Perception)│  (Validation)   │   (Bypass Strategy)     │
├─────────────┴─────────────────┴─────────────────────────┤
│              LLM API Layer (Multi-Model Support)         │
├─────────────────────────────────────────────────────────┤
│              SQLMap Integration & Execution              │
└─────────────────────────────────────────────────────────┘
```

### Environment Perception Agent (ENV Agent)

- Crawls and analyzes target web page structure
- Identifies candidate injection parameters (URL params, form fields, cookies)
- Builds and maintains the SQL Injection Task Tree (SQLiTT) for structured testing
- Performs preliminary response analysis to detect SQL error signatures

### Vote Agent

- Implements majority-voting mechanisms for robust decision-making
- Ranks candidate parameters by injection likelihood
- Generates and validates SQLMap commands through consensus
- Reduces false positives via multi-round verification

### WAF Bypass Agent

- Detects Web Application Firewall (WAF) presence and type
- Selects appropriate tamper scripts based on WAF characteristics
- Generates encoding and obfuscation strategies for payload delivery
- Supports multiple bypass categories: encoding, comment-based, case variation, symbol replacement, and database-specific techniques

## Features

- **Multi-Agent Collaboration**: Specialized agents work together through a structured pipeline
- **Black-Box Testing**: No source code or schema access required
- **Multi-Model Support**: Compatible with OpenAI GPT, Claude, DeepSeek, Gemini, Qwen, Moonshot, GLM, Llama, Grok, Doubao, Baichuan, SparkDesk, Hunyuan, Ernie, and more
- **SQLMap Integration**: Leverages SQLMap for deep exploitation and verification
- **SQL Injection Task Tree (SQLiTT)**: Structured task tracking with real-time status visualization
- **Adaptive WAF Bypass**: Intelligent tamper script selection based on detected protections
- **Batch Testing**: Process multiple URLs from file input
- **Detailed Reporting**: Automated vulnerability report generation with remediation suggestions
- **Interactive REPL**: Conversational interface with natural language support

## Requirements

- Python 3.10+
- SQLMap (installed via pip or standalone)
- An API key for at least one supported LLM provider

## Installation

```bash
git clone https://github.com/YZS17/SQLiPecker.git
cd SQLiPecker
pip install -r requirements.txt
```

### Configuration

1. Copy the environment template:

```bash
cp .env.example .env
```

2. Edit `.env` and fill in your API credentials:

```env
OPENAI_API_KEY=your_key_here
OPENAI_API_BASE=https://api.openai.com/v1/

# Or use other providers
DEEPSEEK_API_KEY=your_key_here
DEEPSEEK_API_BASE=https://api.deepseek.com/v1/

ANTHROPIC_API_KEY=your_key_here
ANTHROPIC_API_BASE=https://api.anthropic.com/v1/
```

## Usage

### Interactive Mode (Recommended)

```bash
python sqli_repl.py
```

The REPL supports both slash commands and natural language input:

```
SQLiPecker> /url http://example.com/page.php?id=1
SQLiPecker> /model deepseek-chat
SQLiPecker> /test
```

Available commands:

| Command | Description |
|---------|-------------|
| `/url <target>` | Set target URL |
| `/test` | Run SQL injection test |
| `/model [name]` | View or change model |
| `/models` | List available models |
| `/config` | View current configuration |
| `/waf on\|off` | Toggle WAF bypass agent |
| `/vote on\|off` | Toggle vote agent |
| `/status` | Show session status |
| `/help` | Show help |
| `/quit` | Exit |

### Command-Line Mode

Single target:

```bash
python sqli_main.py --url "http://example.com/page.php?id=1" --model deepseek-chat
```

Batch testing:

```bash
python sqli_main.py --batch --urls-file targets.txt --model gpt-4o
```

With WAF bypass enabled:

```bash
python sqli_main.py --url "http://example.com/page.php?id=1" --model deepseek-chat --use-waf
```

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--url` | Target URL | — |
| `--model` | LLM model name | — |
| `--batch` | Enable batch mode | `False` |
| `--urls-file` | File containing target URLs | — |
| `--use-vote-agent` | Enable vote agent | `True` |
| `--use-waf` | Enable WAF bypass agent | `False` |
| `--reasoning-model` | Model for reasoning tasks | same as `--model` |
| `--general-model` | Model for general tasks | same as `--model` |
| `--test-db` | Database enumeration (`auto`/`yes`/`no`) | `auto` |
| `--gen-report` | Report generation (`auto`/`yes`/`no`) | `auto` |
| `--show-task-tree` | Display SQLiTT visualization | `True` |
| `--cookie` | Cookie string for authenticated pages | `None` |
| `--log-dir` | Log output directory | `logs` |

## Supported Models

| Provider | Models |
|----------|--------|
| OpenAI | GPT-4, GPT-4o, GPT-4o-mini, GPT-3.5-Turbo |
| Anthropic | Claude 3.5/3.7 Sonnet, Claude 3 Haiku, Claude Sonnet 4, Claude Haiku 4.5 |
| DeepSeek | DeepSeek-Chat, DeepSeek-R1 |
| Google | Gemini 2.0/2.5 Pro, Gemini 2.0/2.5 Flash |
| Alibaba | Qwen-Plus, Qwen-Max, Qwen3-235B |
| xAI | Grok-3, Grok-3-mini |
| Moonshot | Moonshot-v1-8k |
| Zhipu AI | GLM-4 |
| ByteDance | Doubao-Pro |
| Baichuan | Baichuan2-Turbo |
| iFlytek | SparkDesk-v3.5 |
| Tencent | Hunyuan-Pro |
| Baidu | Ernie-4.0-8K |
| Meta | Llama 3.3-70B (local deployment) |

## Project Structure

```
SQLiPecker/
├── sqli_main.py          # Main entry point (CLI mode)
├── sqli_repl.py          # Interactive REPL entry point
├── env_agent.py          # Environment Perception Agent
├── vote_agent.py         # Vote Agent (majority voting)
├── waf_agent.py          # WAF Bypass Agent
├── core_functions.py     # Core SQLi testing functions
├── config/               # Configuration classes
├── prompts/              # LLM prompt templates
│   ├── prompt_class.py
│   ├── detector_prompt_class.py
│   ├── tamper_prompt_class.py
│   ├── vote_prompt_class.py
│   └── report_prompt_class.py
├── utils/                # Utility modules
│   ├── APIs/             # LLM API adapters
│   ├── sqli_task_tree.py # SQLiTT implementation
│   ├── token_tracker.py  # Token usage tracking
│   └── ...
├── tasks/                # Task-specific modules
├── repl/                 # REPL implementation
├── .env.example          # Environment variable template
└── requirements.txt      # Python dependencies
```

## License

This project is released for academic research purposes.

## Disclaimer

SQLiPecker is designed for authorized security testing and research only. Users are responsible for ensuring they have proper authorization before testing any target. The authors are not responsible for any misuse of this tool.
