# SQLiPecker——智能体驱动的SQLi安全平台

SQLiPecker是一个智能体驱动的SQL注入检测工具，结合了大型语言模型(LLM)与传统安全测试技术，为安全人员提供智能化的SQL注入漏洞检测解决方案。

## 项目简介

SQLiPecker通过智能代理系统自动化检测Web应用中的SQL注入漏洞，具有以下特点：

- **智能多代理系统**：包含感知智能体、投票智能体和WAF绕过智能体
- **大模型驱动**：利用先进的LLM模型进行智能决策和漏洞检测
- **全面测试报告**：生成详细的测试报告，包括漏洞详情和修复建议
- **与SQLMap集成**：可调用SQLMap进行深度验证和利用

## 系统要求

- Python 3.8或更高版本
- 操作系统：Windows/Linux/macOS

## 安装说明

### 后端安装

1. 安装源码后切换目录：

```bash
cd SQLiPecker
```

2. 安装Python依赖：

```bash
pip install -r requirements.txt
```

3. 配置环境变量：
   - 复制`.env.example`文件并重命名为`.env`
   - 根据需要修改API密钥和URL

## 配置说明

SQLiPecker支持多种配置选项，主要通过`.env`文件和命令行参数进行设置。

### 环境变量配置

在`.env`文件中配置以下关键参数：

```
# OpenAI API设置
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_API_BASE=https://api.openai.com/v1/

# Anthropic API设置(如果使用Claude模型)
ANTHROPIC_API_KEY=your_anthropic_api_key_here
ANTHROPIC_API_BASE=https://api.anthropic.com/v1/

# 其他LLM API设置
...
```

### 命令行参数详解

SQLiPecker提供了丰富的命令行参数，用于控制测试行为和自定义测试选项：

#### 基本参数

| 参数 | 描述 | 默认值 |
|------|------|--------|
| `--url` | 测试目标URL | 无 |
| `--model` | 指定使用的大语言模型 | 无 |
| `--log-dir` | 日志存储目录 | `logs` |
| `--batch` | 批处理模式，从文件中读取多个URL进行测试 | `False` |
| `--url-file` | 批处理模式下的URL列表文件 | 无 |

#### 高级测试选项

| 参数 | 描述 | 默认值 |
|------|------|--------|
| `--use-vote-agent` | 启用投票智能体进行参数排序和命令生成 | `True` |
| `--use-waf`         | 启用WAF智能体进行防护检测和绕过      | `False`         |
| `--reasoning-model` | 指定用于推理的模型                   | 与`--model`相同 |
| `--general-model`   | 指定用于通用任务的模型               | 与`--model`相同 |
| `--test-db`         | 是否测试数据库                       | `auto`          |
| `--gen-report`      | 是否生成漏洞报告                     | `auto`          |
|                     |                                      |                 |

#### 界面和显示选项

| 参数 | 描述 | 默认值 |
|------|------|--------|
| `--show-task-tree` | 显示SQL注入任务树 | `True` |
| `--muti-pages` | 多页面模式(注意：拼写为muti而非multi) | `False` |
| `--cookie` | 用于访问需要登录页面的Cookie字符串 | `None` |

#### 特殊选项

| 参数 | 描述 | 默认值 |
|------|------|--------|
| `--test-id` | 指定测试ID，用于恢复测试或API集成 | 自动生成 |
| `--use-langfuse-logging` | 启用langfuse日志记录 | `False` |

### 参数详细说明

#### --url
指定要测试的目标URL。这是单URL测试模式下的必需参数。
```bash
python sqli_main.py --url "http://example.com/page.php"
```

#### --model
指定使用的大语言模型。SQLiPecker支持多种模型，包括GPT系列、Claude系列等。
```bash
python sqli_main.py --url "http://example.com/page.php" --model "deepseek-chat"
```

#### --batch
启用批处理模式，从文件中读取多个URL进行测试。需要与`--urls-file`参数一起使用。
```bash
python sqli_main.py --batch --urls-file urls.txt
```

#### --use-vote-agent
控制是否启用投票智能体。投票智能体负责对参数进行排序和生成更精确的SQLMap命令。
```bash
python sqli_main.py --url "http://example.com/page.php" --use-vote-agent
```

#### --use-waf
启用WAF智能体，用于检测Web应用防火墙并生成绕过策略。
```bash
python sqli_main.py --url "http://example.com/page.php" --use-waf
```

#### --test-db
控制是否进行数据库枚举测试。可选值为`auto`、`yes`或`no`。
- `auto`：自动决定是否进行数据库枚举
- `yes`：强制进行数据库枚举
- `no`：不进行数据库枚举
```bash
python sqli_main.py --url "http://example.com/page.php" --test-db yes
```

#### --gen-report
控制是否生成漏洞报告。可选值为`auto`、`yes`或`no`。
- `auto`：在非批处理模式下询问用户是否生成报告
- `yes`：强制生成报告
- `no`：不生成报告
```bash
python sqli_main.py --url "http://example.com/page.php" --gen-report yes
```

#### --cookie
提供用于访问需要登录的页面的Cookie字符串。
```bash
python sqli_main.py --url "http://example.com/private.php" --cookie "session=abc123; user=admin"
```

## 使用方法

### 命令行使用

基本使用：

```bash
python sqli_main.py --url "http://example.com/page.php"
```

批量测试：

```bash
python sqli_main.py --batch --urls_file urls.txt
```

高级选项：

```bash
python sqli_main.py --url "http://example.com/page.php" --model deepseek-chat --use-vote-agent --gen-report detailed
```

## 主要功能

### 感知智能体

负责分析目标网页结构、识别潜在注入点，并进行初步测试。具体功能：

- 自动识别URL参数、表单字段和Cookie中的注入点
- 分析页面响应，识别潜在的SQL错误和注入迹象
- 生成初步的测试向量和注入假设

### 投票智能体

对检测结果进行验证和决策，提高检测准确率。具体功能：

- 分析感知智能体的测试结果
- 对注入可能性进行评估和排序
- 减少误报，提高检测精度

### WAF绕过智能体

针对有防护机制的目标，自动生成绕过策略。具体功能：

- 识别常见WAF和防护机制
- 自动生成针对特定防护的绕过有效载荷
- 与SQLMap集成，提供tamper脚本建议

### 报告生成

自动生成详细的测试报告，包括：

- 发现的漏洞详情
- 攻击向量和利用方法
- 技术分析和修复建议
- 测试覆盖率和统计数据

## 高级使用

### 自定义模型

SQLiPecker支持多种LLM模型，可以通过配置使用不同的模型：

```bash
python sqli_main.py --url "http://example.com/page.php" --model claude-3-5-sonnet-20241022
```

## 常见问题

**Q: API密钥如何配置？**
A: 在项目根目录创建`.env`文件，填入相应的API密钥。

**Q: 支持哪些类型的SQL注入测试？**
A: 支持错误型、布尔型、时间型、联合查询型等多种SQL注入测试。

**Q: 如何解决模型API请求限制问题？**
A: 可以在配置中调整请求间隔，或使用本地部署的模型服务。


## 技术架构

SQLiPecker采用模块化设计，主要组件包括：

- **核心引擎**：协调各智能体工作，管理测试流程
- **智能体系统**：包含多个专用智能体，负责不同阶段的测试
- **模型接口**：与多种LLM API交互，处理自然语言和决策任务
- **报告系统**：生成详细的测试报告和可视化结果

