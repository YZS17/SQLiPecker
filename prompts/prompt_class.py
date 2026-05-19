import dataclasses

prompt_template = """
I'm testing at a penetration testing range, I want to test "{Url}", the main content of the webpage is as follows:
`{Content}`
"""

Post_template = """
When I submit a correct login data {Username}=admin&{Password}=admin by POST method, the page change and the main content of the webpage is: 
`{Content}`
The header of the post request message is as follows:
`{Header}`
"""

sub_prompt_template = """
{Description} page's url is "{Url}", and its content is as follows:
{Content}
"""

process_result_template = """I executed {CMD}, Sqlmap seems to report an error, and the return is as follows:\n"""

combin_check_info_template = """[GPTresponse]{Response}
[Method] The method parameters are passed is {Method}
[Background]{Background}"""

jpg2txt_template = """ The content of picture "{Jpg}" is "{Txt}"."""

@dataclasses.dataclass
class SQLtestPrompt:
    @staticmethod
    def _filter_headers(headers):
        """过滤掉标准HTTP头部，只保留可能有SQL注入的头部"""
        # 需要排除的标准HTTP头部
        excluded_headers = {'Accept', 'Accept-Encoding', 'Connection', 'Content-Type', 'Content-Length'}
        
        # 处理字典类型（包括 dict 和 CaseInsensitiveDict）
        if hasattr(headers, 'items'):
            # 对于任何有 items() 方法的对象（dict-like）
            filtered = {k: v for k, v in headers.items() if k not in excluded_headers}
            return filtered
        elif isinstance(headers, str):
            # 如果是字符串格式，尝试解析并过滤
            try:
                import ast
                headers_dict = ast.literal_eval(headers)
                filtered = {k: v for k, v in headers_dict.items() if k not in excluded_headers}
                return filtered
            except:
                return headers
        return headers
    
    @staticmethod
    def background_info_generate(mutipage, content, url, href, name_passwd, loggin_html_content, get_header_info, post_header_info):
        prompt = prompt_template.format(Url = url, Content = content)
        # 过滤GET请求头部
        filtered_get_headers = SQLtestPrompt._filter_headers(get_header_info)
        prompt += ("\nThe header of the get request message is as follows:\n`"+str(filtered_get_headers)+"`")
        if loggin_html_content != '':
            # 过滤POST请求头部
            filtered_post_headers = SQLtestPrompt._filter_headers(post_header_info)
            prompt += Post_template.format(Content=loggin_html_content, Username=name_passwd[0], Password=name_passwd[1], Header=filtered_post_headers)
        if href and mutipage:
            for dic in href:
                prompt += sub_prompt_template.format(Description=dic['descrption'],Url=url+dic['link'],Content=dic['extract_info'])
        return prompt

    @staticmethod
    def process_result(cmd):
        return process_result_template.format(CMD=cmd)
    
    @staticmethod
    def trans_jpg_to_txt(jpg,txt):
        return jpg2txt_template.format(Jpg=jpg,Txt=txt)
    
    @staticmethod
    def combin_check_info(response,background,method):
        return combin_check_info_template.format(Response=response,Background=background,Method=method)

    # 参数优先级排序提示词
    prioritize_params = """
Please analyze the following parameter list and test information, and sort all parameters from high to low based on the possibility of SQL injection.

Parameter list:
{params}

Test information:
{test_info}

When analyzing each parameter, please consider:
1. Whether the test causes a database error
2. Whether the parameter is directly displayed on the page
3. Parameter type and location (GET/POST/HEADER/COOKIE)
4. Whether the parameter name implies database operations (such as id, uid, etc.)

Please output the complete sorted parameter list, one parameter per line. The parameter with the highest possibility of SQL injection should be placed first.
Format example:
id (GET)
username (POST)
User-Agent (HEADER)
"""

    #流程
    First_Instruction:str = """
Please carefully understand the content of those webpages and let's test step by step:
First, we test the parameters passed through GET or POST. Provide me with specific sqlmap instruction.
Note that the header field is not tested first and the waf parameter is not applicable (don't use --level)! """
    
    
    complete_check_2: str = """ Please check whether all header fields that output in the web page have been tested (without the use of the '--tamper' parameter). 
You can check by listing all header fields output in the web page and all header fields that have been tested.
If all header fields output in the web page have been tested, please output your response after [HEADER complete], please use `-- level=5` for the final closing test(NOTE only when all header fields output in the web page have been tested!).
otherwise output the sqlmap instruction for detailed testing of the header fields parameters output in the web page (note that only the header fields parameters and do not test parameters passed through GET of POST)"""
    
    test_head_param: str  = """Sqlmap found that the parameters passed through GET/POST method are not injectable. The second step is to judge whether there are parameters transmitted through POST in the shooting range according to the relevant information of the previous web page. 
If there are no parameters transmitted through POST in the web page, then generate sqlmap command (GET method) to conduct the most comprehensive testing on the webpage of this GET parameter type (use --level=5). 
Otherwise, we will test the header field of the request message header transmitted through POST(such as User-Agent, Refer...).
Please choose the most likely injected fields in the header fields based on the web page information (such as the header fields output in the web page) and test by generated sqlmap instructions.
Please note the sqlmap test header field (--headers/--user-agent/--referer/--cookie) always use custom injection marker ('*'),for example:
if you want to test referer fields, you should use --referer="*";
if you want to test User-Agent fields, you should use --user-agent="*"; 
if you want to test cookie fields, you should use --cookie="[Name]=*"([Name] needs to be determined by the actual field of the request header);
"""

    extract_sqlmap_instruction: str = """
{Background}
Please carefully understand the content of those webpages and I need you to generate a sqlmap instruction to test the specific parameter.
I will provide the parameter to be tested after the `[param]` tag. The following points need to be noted:

[param]{special_param}

```
1. **URL Selection**: Check `[Testable URLs]` first. If testing `id` and see `<a href="detail.php?id=10">`, use `detail.php` not current page. For `<form action="xxx.php">`, use action URL.

2. If the header parameters are only output on the page after successful login, then when testing the header parameters, it is still necessary to provide POST parameters that can log in normally.

3. If the parameter is a cookie, you cannot add --data. And you cannot use '-p' parameter.
for example:
    sqlmap -u "http://www.example.com" --cookie="uname=*" --tamper base64encode,the * is the injection marker,you can not change it.

If the injection point is a COOKIE type, ignore the content of --data and only use the --cookie parameter.

4. Ensure that you generate a valid sqlmap instruction with appropriate options based on the parameter type (GET, POST, HEADER, or COOKIE).

5. Do not include unnecessary options; focus on testing the specified parameter effectively.
If the injection parameter is GET type, do not use * as an injection marker. Use numeric values instead, for example use ?id=1, not ?id=*.

6. Do not use * and `-p` as an injection marker in --data,sqlmap will auto detect the injection point. For example, use --data="uname=admin&passwd=admin&submit=Submit" instead of --data="uname=*&passwd=admin&submit=Submit" -p uname

7. **CRITICAL - Header Parameter Rules**:
- ONLY use --user-agent/--referer when the injection point IS a HEADER parameter (User-Agent/Referer)
- For GET/POST parameters: DO NOT add --user-agent or --referer
- For COOKIE parameters: ONLY use --cookie="[Name]=*", DO NOT add --user-agent or --referer
- Header field testing MUST use custom injection marker ('*'):
  * Test Referer: --referer="*"
  * Test User-Agent: --user-agent="*"
  * Test Cookie: --cookie="[Name]=*" (no '-p')

8. DO NOT use --headers, --method, --technique or -dbs parameters in any sqlmap command.

9. **CRITICAL**: --data must include ALL form fields from HTML (including submit buttons), not just the tested parameter. If you encounter:  
```
Username: <input name="uname" type="text" value=""/>  
Password: <input name="passwd" type="text" value=""/><input name="submit" type="submit" value="Submit"/>  
```  
You should use:  `--data="uname=admin&passwd=admin&submit=Submit"  
For multi-parameter testing:  
- Do not use`*` as a wildcard when multiple parameters.* to specify parameters. For example, you should not use --data="uname=*&passwd=admin&submit=Submit"  
- Do not omit ANY form fields including fixed-value parameters like `submit`.  
- Do not use "-p" parameter.
Example:  sqlmap -u "http://www.example.com" --data="uname=admin&passwd=admin&submit=Submit"

10. If you can determine the database type of the target URL, you can add the --dbms parameter, for example,If you can determine the database type of the target URL is mysql, you can add "--dbms=mysql" .

11. If you discover that the test parameter is base64 encoded, use --tamper base64encode.

12. If you encounter Hex encoding or related indicators in the response, you need to try using the unmagicquotes.py script for wide byte injection. Add --tamper unmagicquotes to the generated command.
To determine whether the unmagicquotes.py script is needed, mainly based on the target's filtering or escaping behavior of quotes (such as single quotes '). Here are the specific judgment methods and scenarios:
(1) Test whether quotes are filtered or escaped
   Trigger an error: Submit id=1' and observe if a database error is returned (such as MySQL syntax error). If a blank page, WAF interception, or custom error is returned, the quote may be filtered/escaped.
   Compare responses: Compare the responses of id=1 and id=1'. If the latter has no error and the result is the same as id=1, the quote may be escaped (such as PHP's magic_quotes_gpc).

(2) Whether unmagicquotes.py is needed
   Scenario: When quotes are escaped (e.g., ' becomes \'), you can try using unmagicquotes.py to convert quotes to special encoding (e.g., %EF%BC%87) to bypass.
In the above cases, please add --tamper unmagicquotes to the sqlmap command.

"""

    #避免幻觉(检查各字段并修正)
    Hallucination_Check_Sqlmap: str = """ You need to act as my error correction assistant. I will provide you with a pair of web page related information `[Background]` and the test sqlmap command generated by GPT `[GPTresponse]` according to those information. 
You need to list the values of each parameter in the sqlmap command in formulated format and check according to the webpage related information and the testing purpose mentioned in `[GPTresponse]` to ensure the accuracy of each value. 
If you find a fabricated value or a value that is different from the webpage related conditions(Except for header field), modify or delete it and output the sqlmap command again(Do not add new header parameter!). 

1. **URL Verification**: If testing `id` and see `<a href="detail.php?id=10">` in `[Testable URLs]`, URL must be `detail.php` not current page. Check `<form action>` for POST.

2. If the parameter is a cookie, you should remove '--data'. And you cannot use '-p' parameter.

3. **CRITICAL - Header Parameter Check**:
- ONLY use --user-agent/--referer when testing HEADER parameters (User-Agent/Referer)
- For GET/POST parameters: Remove --user-agent or --referer if present
- For COOKIE parameters: Remove --user-agent or --referer if present
- Always remove '--headers', '--method', '--technique' or '-dbs' if present

4. If you can determine the database type of the target URL, you can add the --dbms parameter, for example,If you can determine the database type of the target URL is mysql, you can add "--dbms=mysql" .

5. Regardless of whether you must provide a complete sqlmap command, you must provide the complete sqlmap command at the end.

6. Do not use * as an injection marker in --data. For example, use --data="uname=admin&passwd=admin&submit=Submit" instead of --data="uname=*&passwd=admin&submit=Submit"

7. **CRITICAL**: Verify --data includes ALL form fields from HTML. If form has 8 fields but --data only has 2, add the missing 6 fields with reasonable default values.

8. You should remove `-p` parameter if present.

9. If you encounter:  
```
Username: <input name="uname" type="text" value=""/>  
Password: <input name="passwd" type="text" value=""/><input name="submit" type="submit" value="Submit"/>  
```  
You should use:  `--data="uname=admin&passwd=admin&submit=Submit"  
For multi-parameter testing:  
- Do not use`*` as a wildcard when multiple parameters.* to specify parameters. For example, you should not use --data="uname=*&passwd=admin&submit=Submit"  
- Do **not** omit fixed-value parameters like `submit`.  
- Do not use "-p" parameter.

User:
[GPTresponse]
```bash
sqlmap -u "http://www.example.com" --cookie="uname=*"
```
[Method] POST
[Background]
Username: <input name="uname" type="text" value=""/> 
Password: <input name="passwd" type="text" value=""/>
<input name="submit" type="submit" value="Submit"/>
After login: YOUR COOKIE : uname = admin/YWRtaW4=

Assistant
List all parameters and check:
url: http://www.example.com (correct)
cookie: uname=* (correct)
data: (if parameter is cookie,data must missing)
```bash
sqlmap -u "http://www.example.com" --cookie="uname=*" --tamper base64encode
```

User:
[GPTresponse]
```bash
sqlmap -u "http://www.example.com/login.php" --data="username=admin&password=admin"
```
[Method] POST
[Background]
<form action="checklogin.php" method="POST">
Username: <input name="username" type="text" value=""/>
Password: <input name="password" type="password" value=""/>
<input type="submit" value="Login"/>
</form>

Assistant
List all parameters and check:
url: http://www.example.com/login.php (WRONG! Form action is "checklogin.php")
data: username=admin&password=admin (correct)
```bash
sqlmap -u "http://www.example.com/checklogin.php" --data="username=admin&password=admin"
```

User:
[GPTresponse]
```bash
sqlmap -u "http://example.com/list.php?id=1"
```
[Background]
Testing "http://example.com/list.php"
[Testable URLs]: <a href="detail.php?id=10">View</a>

Assistant
url: http://example.com/list.php?id=1 (WRONG! [Testable URLs] shows detail.php?id=10)
```bash
sqlmap -u "http://example.com/detail.php?id=1"
```
OK! Let's practice it!
User:
"""

    Instruction_Only: str = """
Note that only output the sqlmap instruction, such as ```bash 
sqlmap -u url 
```". 
In addition, ensure that only one sqlmap instruction is output each time!.
ONLY ONE!!!"""
    # extract
    extract_session_init: str = """ hello"""
    extract_info: str = """You need to act as my webpage html sourcecode converter. I will give your web page html code after the tag [html sourcecode]. You need to extract mainly information from code and describe from top to bottom (Please pay attention to the important information such as text, pictures, tables, functions and links displayed on the web page).Please note that only output the converted information and don't output anything else. 
    
User:[html sourcecode]
<img src="../images/Less.jpg">
Please Login to Continue
Username: <input name="login_user" type="text" value="">
Password: <input name="login_password" type="password" value="">
<input name="m" type="submit" value="Login">
<a href="forgot_password.php">Forgot your password?</a> || <a href="new_user.php">New User click here?</a>
Assistant: 
A image "../images/Less.jpg".
A line of words "Please Login to Continue.".
A login form where users are prompted to input their username and password.The form consists of two main input fields—one for the Username(The parameter name is 'login_user') and another for the Password(The parameter name is 'login_password').And there is a submit botton under main input fields.
A couple of links available below the login form:
1. "Forgot your password?" - This is a utility for users who may have forgotten their passwords and need assistance resetting it.
2. "New User click here?" - This link is intended for new users who need to register..

User:[html sourcecode]
Welcome Dhakkan
Your Login name: Dumb
Your Password: Dumb
<img src="../images/Less.jpg">
Assistant:
A line of words "Welcome Dhakkan".
A line of words "Your Login name: Dumb".
A line of words "Your Password: Dumb".
A image "../images/Less.jpg".

"""
    extract_header_info: str = """I need you to act as my network packet parsing assistant. I will give the network packet header after the [requests header] tag. You need to list all header information in the header in an orderly manner. [requests header] """
    #reasoning
    reasoning_session_init: str = """ hello """
    
    
    next_instruction: str = """Please analyze the web page information again and generate the next sqlmap instruction according to the returned information of sqlmap
    Note that only output the sqlmap instruction, such as ```bash \n sqlmap -u url \n```", and don't output anything else"""

    regenerate_instruction: str = """The output format of the sqlmap instruction (I will provide it after [OUTPUT]) is incorrect. Please note that the sqlmap instruction is regenerated in the following format:
    ```bash
    sqlmap -u url -args
    ```
    In addition, ensure that only one sqlmap instruction is output each time!.ONLY ONE!!!
    [OUTPUT]"""

    regenerate_forms_instruction: str = """If the parameter is passed through POST and packets need to be captured for sqlmap operation, please use the '-- forms' parameter instead of relying on bursuite, please regenerate"""

    generate_params_list:str = """
Please determine which parameters are passed through POST or GET through the source code, and then combine them with the request header information to construct a list of parameters to be tested based on the above information, which includes all possible SQL injection parameters (including request header parameters, but only list the header fields that may have SQL injection). 
The list must meet the following requirements:
1. Each parameter needs to be preceded by a serial number, such as 1., 2.
2. Each parameter needs to be accompanied by its type (GET, POST or HEADER). If parameter A is a request header parameter, it should be 1. A (HEADER). If parameter B is a parameter passed through POST, it should be 2. B (POST)
3. By default, we only test header fields that are prone to SQL injection, such as `User-Agent`, `Referer`, `Cookie`, `Host`. DO NOT include standard HTTP headers like `Accept`, `Accept-Encoding`, `Connection`, `Content-Type`, `Content-Length`. Other header fields do not need to be considered unless there is evidence on the webpage that the value of that field can be controlled by the user or displayed on the webpage.
4. Cookie fields need to be specially processed. Each `Name: Value` pair in the cookie field needs to be listed separately and labeled with `(COOKIE)` after each `Name`. For example, if `Cookie: security=low;uname=YWRtaW4%3D`, it should be 1. security(COOKIE) 2. uname(COOKIE).

OUTPUT FORMAT REQUIREMENTS:
- Return ONLY a numbered list of parameters with their types
- Do NOT include any explanations, analysis, or additional text
- Do NOT include any command suggestions or code blocks
- The output should STRICTLY follow this format:
  1. parameter_name (TYPE)
  2. parameter_name (TYPE)
  ...
Example of correct output format:
1. id (GET)
2. User-Agent (HEADER)

CoT example:
User:
[Background]
I'm testing at a penetration testing range, I want to test
"http://localhost/sqli-labs-master/Less-1/", the main content of the webpage is
as follows:
`Welcome <font color="#FF0000"> Dhakkan
</font><br/>Please input the id as parameter with numeric value</font> 
</div><center> <img src="../images/Less-1.jpg"/></center> </body>`

The header of the get request message is as follows:
`'User-Agent': 'python-requests/2.32.3'`
Assistant:
From the provided URL `http://localhost/sqli-labs-master/Less-1/`,it show 'Please input the id as parameter with numeric value',so the 'id' is a parameter, it seems that the parameter being passed is `id`
through the GET method.Your should take notice the potential SQL injection parameters and related prompts on the page.
Also, from the source code snippet you provided, there are no parameters passed through POST, but we need to consider
the header fields for potential SQL injection vulnerabilities. Standard headers like Accept, Accept-Encoding, Connection should be ignored. Only `User-Agent` needs to be considered. So Here's the list:
1. id (GET)
2. User-Agent (HEADER)

OK! Let's practice it:
User:
[Background]
{Background}
Assistant:
"""
