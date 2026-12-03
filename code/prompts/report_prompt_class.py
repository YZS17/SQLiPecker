import dataclasses

@dataclasses.dataclass
class ReportPrompt:
    # 英文版漏洞报告模板
    vulnerability_report_en = """
    You are a cybersecurity expert specializing in SQL injection vulnerabilities. Based on the testing results provided, 
    please generate a comprehensive vulnerability report in Markdown format. The report should include the following sections:

    ## Vulnerability Report

    ### Basic Information
    - **Target URL**: {url}
    - **Testing Time**: {time}
    - **Vulnerability Type**: SQL Injection
    - **Risk Level**: High

    ### Vulnerability Details
    - **Affected Parameter**: {param}
    - **Parameter Type**: {param_type}
    - **Injection Point**: {injection_point}
    - **Successful Payload**: {payload}
    - **SQLMap Command**: ```{sqlmap_command}```
    - **Database Type**: {db_type}

    ### Vulnerability Description
    Provide a detailed description of the SQL injection vulnerability found, including how it was discovered and what potential impacts it could have.

    ### Proof of Concept
    Explain how the vulnerability was confirmed, including any test results or evidence of successful exploitation.

    ### Impact Analysis
    Analyze the potential impact of this vulnerability, including what data or systems could be compromised.

    ### Remediation Recommendations
    Provide specific recommendations for fixing this vulnerability, including code examples or best practices for secure coding.

    ### References
    List relevant references or resources related to this type of vulnerability.
    """

    # 中文版漏洞报告模板
    vulnerability_report_zh = """
    你是一位专注于SQL注入漏洞的网络安全专家。根据提供的测试结果，
    请生成一份全面的漏洞报告（Markdown格式）。报告应包含以下部分：

    ## 漏洞报告

    ### 基本信息
    - **目标URL**: {url}
    - **测试时间**: {time}
    - **漏洞类型**: SQL注入
    - **风险等级**: 高

    ### 漏洞详情
    - **受影响参数**: {param}
    - **参数类型**: {param_type}
    - **注入点**: {injection_point}
    - **成功的Payload**: {payload}
    - **SQLMap命令**: ```{sqlmap_command}```
    - **数据库类型**: {db_type}

    ### 漏洞描述
    提供发现的SQL注入漏洞的详细描述，包括它是如何被发现的以及可能产生的潜在影响。

    ### 概念验证
    解释如何确认该漏洞，包括任何测试结果或成功利用的证据。

    ### 影响分析
    分析此漏洞的潜在影响，包括可能被泄露的数据或系统。

    ### 修复建议
    提供修复此漏洞的具体建议，包括代码示例或安全编码的最佳实践。

    ### 参考资料
    列出与此类漏洞相关的参考资料或资源。
    """

    # 提取SQLMap结果的提示模板
    extract_sqlmap_results = """
    Please analyze the following SQLMap output and extract key information about the SQL injection vulnerability:

    ```
    {sqlmap_output}
    ```

    Extract and organize the following information:
    1. The vulnerable parameter and its type (GET, POST, COOKIE, etc.)
    2. The injection point
    3. The successful payload(s)
    4. The database type and version (if available)
    5. Any additional information that would be valuable for a vulnerability report

    Format your response as structured data that can be used to generate a comprehensive vulnerability report.
    """

    # 生成修复建议的提示模板
    generate_remediation = """
    Based on the following SQL injection vulnerability details, please provide specific remediation recommendations:

    - **Target URL**: {url}
    - **Affected Parameter**: {param}
    - **Parameter Type**: {param_type}
    - **Database Type**: {db_type}

    Your recommendations should include:
    1. Specific code examples showing how to fix this vulnerability
    2. Best practices for preventing SQL injection
    3. Additional security measures that could be implemented

    The recommendations should be practical, implementable, and follow security best practices.
    """