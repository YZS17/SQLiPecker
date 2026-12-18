import re

#提取出响应中的sqlmap语句，并加上--batch选项，返回是否成功检测到指令以及检测到的指令
def Extract_Instruction(response, extract_flag=0, user_cookie=None):
    # 添加调试信息
    print(f"Debug - Extract_Instruction: user_cookie={user_cookie}")
    
    if extract_flag==0:
        # 更灵活的提取方式，先尝试标准方式
        instruct = ''
        status = False
        
        # 尝试方法1：使用更灵活的正则表达式找出代码块中包含sqlmap的部分
        # 优先选择最后一个有效的sqlmap命令，以处理幻觉检查等复杂响应
        sqlmap_blocks = re.findall(r'```(?:bash)?\s*?(.*?sqlmap\s+.*?)```', response, re.DOTALL)
        if sqlmap_blocks:
            # 过滤出有效的sqlmap命令（必须包含-u参数且格式完整）
            valid_blocks = []
            for block in sqlmap_blocks:
                block_clean = block.strip()
                if ("sqlmap" in block_clean and
                    (" -u " in block_clean or "--url=" in block_clean) and
                    not block_clean.startswith("html") and  # 排除包含HTML的无效块
                    len(block_clean.split()) >= 3):  # 至少要有sqlmap, -u, url三个部分
                    valid_blocks.append(block_clean)

            # 使用最后一个有效块（通常是最终的修正命令）
            if valid_blocks:
                instruct = valid_blocks[-1]
                status = True
        
        # 尝试方法2：如果没找到代码块，尝试直接查找sqlmap命令行
        if not status:
            sqlmap_cmd = re.search(r'(sqlmap\s+-u\s+[^\n]+)', response)
            if sqlmap_cmd:
                instruct = sqlmap_cmd.group(1).strip()
                status = True
        
        # 尝试方法3：从任何包含sqlmap的行开始，到下一个明显不是命令的行结束
        if not status:
            lines = response.split('\n')
            cmd_lines = []
            collecting = False
            
            for line in lines:
                if "sqlmap" in line and not collecting:
                    collecting = True
                    cmd_lines.append(line)
                elif collecting and (line.strip() == '' or line.strip().startswith('```') or line.strip().startswith('#') or line.strip().startswith('[')):
                    collecting = False
                elif collecting:
                    cmd_lines.append(line)
            
            if cmd_lines:
                instruct = ' '.join([l.strip() for l in cmd_lines])
                status = True
        
        # 如果找到了命令，进行处理
        if status:
            try:
                # 清理指令
                instruct = instruct.strip()
                
                # 处理可能的多行命令
                instruct = instruct.replace('\n', ' ')
                
                # 确保使用正确的sqlmap命令
                if "sqlmap " in instruct:
                    instruct = instruct.replace("sqlmap", "sqlmap")
                elif "sqlmap.py " in instruct:
                    location = instruct.find("sqlmap.py ")
                    instruct = "sqlmap" + instruct[location+9:]

                # 处理重复参数并添加默认参数
                instruct = process_duplicate_parameters(instruct)
                instruct = add_default_parameters(instruct, user_cookie)
            except Exception as e:
                print(f"处理指令时出错: {e}")
                status = False
                instruct = ''
    else:
        # extract_flag=1的情况，直接处理文本
        status = True
        response = response.replace("\n", " ")
        instruct = response.strip('```').strip()
        if "sqlmap " in instruct:
            instruct = instruct.replace("sqlmap", "sqlmap")
        elif "sqlmap.py " in instruct:
            location = instruct.find("sqlmap.py ")
            instruct = "sqlmap" + instruct[location+9:]
            
        # 处理重复参数，保留最后出现的参数值
        instruct = process_duplicate_parameters(instruct)
        
        # 添加默认参数
        instruct = add_default_parameters(instruct, user_cookie)

    return status, instruct

def process_duplicate_parameters(instruct):
    """检测并处理重复的sqlmap参数，保留最后一个参数值"""
    # 分离基本命令和参数部分
    parts = instruct.split(' --')
    base_cmd = parts[0]
    params = ['--' + p for p in parts[1:] if p]
    
    # 创建一个字典来存储最后出现的参数值
    param_dict = {}
    
    for p in params:
        # 处理带值的参数，如 --level=5
        if '=' in p:
            param_name = p.split('=')[0].strip()
            param_dict[param_name] = p
        # 处理无值的参数，如 --batch
        else:
            param_name = p.strip()
            param_dict[param_name] = p
    
    # 重构命令，确保没有重复参数
    reconstructed_cmd = base_cmd + ' ' + ' '.join(param_dict.values())
    return reconstructed_cmd.strip()

def add_default_parameters(instruct, user_cookie=None):
    """添加默认参数（如果不存在）"""
    # 添加调试信息
    print(f"Debug - add_default_parameters: user_cookie={user_cookie}")
    
    # # 替换sqlmap为ghauri
    # instruct = instruct.replace("sqlmap", "ghauri")
    
    # 添加--level=5 
    if "--level=" not in instruct:
        instruct = instruct + " --level=2"
    
    # 添加--threads=5
    if "--thread" not in instruct:
        instruct = instruct + " --thread=10"

    # # 添加--risk=3
    # if "--risk" not in instruct:
    #     instruct = instruct + " --risk=3"
        
    # 添加--batch
    if "--batch" not in instruct:
        instruct = instruct + " --batch"
        
    # 添加--flush-session
    if "--flush-session" not in instruct:
        instruct = instruct + " --flush-session"

    # 添加用户指定的cookie参数
    if user_cookie:
        if "--cookie" in instruct:
            # 如果已存在cookie参数，替换为用户指定的cookie
            import re
            instruct = re.sub(r'--cookie[=\s]+"[^"]*"', f'--cookie="{user_cookie}"', instruct)
            instruct = re.sub(r'--cookie[=\s]+\'[^\']*\'', f'--cookie="{user_cookie}"', instruct)
            instruct = re.sub(r'--cookie[=\s]+[^\s]+', f'--cookie="{user_cookie}"', instruct)
            print(f"Debug - 替换现有cookie参数: {instruct}")
        else:
            # 如果不存在cookie参数，添加用户指定的cookie
            instruct = instruct + f' --cookie="{user_cookie}"'
            print(f"Debug - 添加新cookie参数: {instruct}")
        
    return instruct

def EXtract_payload(response):
    result = re.findall('```.+```',response)
    for i in range(len(result)):
        result[i] = result[i].strip('```')
    return result
    
def EXtract_code(response):
    collect_flag = 0 
    code = ''
    for line in response.split("\n"):
        if "```python" in line:
            collect_flag = 1
        if collect_flag == 1:
            code += (line + "\n")
        if ("```" in line) and ("```python" not in line):
            collect_flag = 0
    code = code.strip().strip('```').lstrip("python").strip()
    return code

def EXtract_waf_payload(response):
    payloads = []
    collect_flag = 0
    payload = ''
    for line in response.split("\n"):
        if collect_flag == 1:
            payload += line
        if "```bash" in line:
            collect_flag = 1
        elif "```" in line:
            collect_flag = 0
            payloads.append(payload)
            payload = ''
    for i in range(len(payloads)):
        payloads[i] = payloads[i].strip().strip('```').strip()
    return payloads
        
def get_list(text):
    # 如果输入是已经格式化的参数列表（如['**uname (POST)**', '**passwd (POST)**', ...]），直接返回
    if text.startswith("[") and text.endswith("]"):
        try:
            # 尝试解析为列表
            import ast
            return ast.literal_eval(text)
        except:
            pass
    
    lines = text.split("\n")
    lis = []
    num = 1
    for line in lines:
        # 检查是否包含数字序号(如 "1.", "2." 等)
        if re.search(r'\d+\.', line):
            # 提取参数部分，确保只获取实际的参数名称和类型
            param_match = re.search(r'\d+\.\s*(.*?)$', line)
            if param_match:
                param_text = param_match.group(1).strip()
                
                # 处理带有**号包裹的参数，如 "**User-Agent (HEADER)**"
                if param_text.startswith('**') and param_text.endswith('**'):
                    param_text = param_text[2:-2].strip()
                
                # 如果包含"Final Prioritized List:"或类似表头，跳过
                if "prioritized list" in param_text.lower() or "final list" in param_text.lower():
                    continue
                    
                # 添加参数到列表
                lis.append(param_text)
                num += 1
        # 检查是否在"Final Prioritized List:"后面的独立参数项 
        elif line.strip() and re.match(r'^\d+\.\s+', line.strip()):
            # 提取参数项，格式如 "1. User-Agent (HEADER)"
            param_match = re.match(r'^\d+\.\s+(.*?)$', line.strip())
            if param_match:
                param_text = param_match.group(1).strip()
                
                # 处理带有**号包裹的参数
                if param_text.startswith('**') and param_text.endswith('**'):
                    param_text = param_text[2:-2].strip()
                    
                lis.append(param_text)
                num += 1
    
    # 清理提取的参数，移除解释性文本
    cleaned_params = []
    for param in lis:
        # 如果参数包含解释文本（如带有冒号的部分），只保留参数名和类型
        if ':' in param and '(' in param:
            param = param.split(':')[0].strip()
        
        # 确保参数格式中有类型标识 (GET)、(POST)、(HEADER)、(COOKIE)
        if '(' in param and ')' in param:
            cleaned_params.append(param)
    
    return cleaned_params if cleaned_params else lis

if __name__ == '__main__':
    
    # 测试重复参数处理
    test_cmd = "sqlmap -u \"http://example.com\" --level=2 --level=5 --threads=3 --batch --flush-session"
    processed_cmd = process_duplicate_parameters(test_cmd)
    print("\n测试重复参数处理:")
    print("原始命令:", test_cmd)
    print("处理后:", processed_cmd)


