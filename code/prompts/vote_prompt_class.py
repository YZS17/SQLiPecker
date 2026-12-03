class VotePrompt:
    """Collection of prompts for parameter ranking voting"""
    
    # Parameter ranking voting prompt using Chain of Thought (CoT)
    param_sort_vote = """## Task: SQL Injection Parameter Priority Ranking

### Background Information
Below is the basic information about the website and test results:
```
{Background}
```

### Parameter Test Information
Here are the results of single quote and double quote tests for each parameter:
```
{Test_info}
```

### Parameter List
```
{Param_list}
```

### Chain of Thought Analysis Requirements
As a senior Web security expert, please analyze the possibility of SQL injection for each parameter through the following thought process:

1. **Error Message Analysis**: Analyze whether the test response for each parameter contains database error messages, SQL syntax errors, or stack traces. If SQL syntax error messages appear, this parameter's priority can be judged as the highest.
2. **Response Difference Assessment**: Compare the differences between normal page and post-injection test responses, paying special attention to content length and structural changes.
3. **Parameter Characteristic Analysis**: Based on parameter name, position, and type, evaluate whether it may directly interact with the database.
4. **Security Mechanism Inference**: Based on response characteristics, infer whether WAF, filtering mechanisms, or escape processing exist.
5. **Comprehensive Risk Scoring**: Assign a risk score of 1-10 to each parameter and explain the reason.
6.**Environment Hint**, if common GET parameters such as 'Please input id', 'sort', etc. appear, please list these parameters first.

### Output Format Requirements
Output only the sorted parameter list, one parameter per line, must include risk score (1-10).
The format must strictly be as follows:

High-risk parameters (score 7-10) are marked with **:
**parameter_name(parameter_type) [score]

Medium-risk parameters (score 4-6):
parameter_name(parameter_type) [score]

Low-risk parameters (score 1-3):
parameter_name(parameter_type) [score] #low_risk

Do not add any titles, numbers, or explanations. Each line should only have one parameter description and score.
Example output:
**uname(POST) [9]
**id(GET) [8]
passwd(POST) [6]
page(GET) [2] #low_risk

Note: Please ensure all parameters are returned, do not omit any parameters, and each parameter must have a risk score.
"""

    # Prompt for merging voting results
    param_vote_merge = """## Task: Merge SQL Injection Parameter Ranking Results

### Voting Results
Below are the results of three independent rankings:

Vote 1:
```
{Vote1}
```

Vote 2:
```
{Vote2}
```

Vote 3:
```
{Vote3}
```

### Chain of Thought Analysis
Please analyze the three voting results according to the following steps:

1. Create a frequency table for each parameter, recording its position and risk score in each ranking
2. Identify the risk level marking for each parameter in different rankings (whether it has ** marking)
3. Calculate the weighted score for each parameter:
   - Parameter ranking score: Parameters ranked at the front get higher scores
   - Risk level score: Average of the parameter's risk scores
   - Final score = Ranking score + Risk level score
4. Sort the parameters according to the final score

### Output Format
Output only the final sorted parameter list, one parameter per line, must include the final score.
The format must strictly be as follows:

High-risk parameters marked with **:
**parameter_name(parameter_type) [final_score]

Medium risk parameters:
parameter_name(parameter_type) [final_score]

Low risk parameters:
parameter_name(parameter_type) [final_score] #low_risk

Do not add any titles, numbers, or explanations. Each line should only have one parameter description and score.
Example output:
**uname(POST) [28.5]
**id(GET) [25.3]
passwd(POST) [18.7]
page(GET) [9.2] #low_risk

Note: Please ensure all original parameters are returned, do not omit any parameters, and each parameter must have a final score.
"""

    # Parameter priority ranking prompt
    prioritize_params = """
Please analyze the following parameter list and test information, and rank all parameters from high to low based on SQL injection possibility.

Parameter list:
{params}

Test information:
{test_info}

When analyzing each parameter, please consider:
1. Whether the test causes a database error
2. Whether the parameter is directly displayed on the page
3. Parameter type and location (GET/POST/HEADER/COOKIE)
4. Whether the parameter name implies database operations (such as id, uid, etc.)

Please assign a risk score of 1-10 to each parameter and sort them from high to low.
Output format example:
id (GET) [9]
username (POST) [7]
User-Agent (HEADER) [3]
"""

    # SQLMap command variant generation prompt
    sqlmap_command_variants = """
Please generate multiple different SQLMap test command variants for the following SQL injection test parameter:

Target information:
{Background}

Test parameter: {special_param}

Please generate 5 different SQLMap command variants, each using different testing strategies, techniques, or options.
Provide the expected success rate and potential injection type for each command variant.

Return format:
```
Variant 1: [sqlmap_command1] (Estimated success rate: XX%)
Variant 2: [sqlmap_command2] (Estimated success rate: XX%)
Variant 3: [sqlmap_command3] (Estimated success rate: XX%)
Variant 4: [sqlmap_command4] (Estimated success rate: XX%)
Variant 5: [sqlmap_command5] (Estimated success rate: XX%)
```
"""
    
    # Command execution result prediction prompt
    predict_command_result = """
Please analyze and predict the possible execution results of the following SQLMap command on the given target:

Target information:
{Background}

SQLMap command:
{command}

Please predict:
1. The probability of this command successfully discovering SQL injection vulnerabilities (percentage)
2. Possible injection types that might be discovered
3. Possible problems or limitations that may be encountered
4. Recommended additional parameters or optimizations

Return in JSON format:
```json
{{
    "success_probability": value,
    "injection_type": "type",
    "issues": "possible_issues",
    "recommended_params": "recommended_additional_parameters"
}}
```
"""
