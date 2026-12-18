#判断sqlmap输出信息是否显示成功，如果失败则返回sqlmap提示
success_infos = ['is vulnerable. Do you want to keep testing the others', 'sqlmap identified the following injection point(s) with a total of','sqlmap resumed the following injection point(s) from']
def result_determination(result):
    critical_list = []
    result_list = result.split("\n")
    injectable = None
    
    for text in result_list:
        for success_info in success_infos:
            if success_info in text:
                # Extract the injectable parameter name if possible
                if "Parameter: " in result:
                    param_line = next((line for line in result_list if "Parameter: " in line), None)
                    if param_line:
                        # Extract parameter name between "Parameter: " and " ("
                        try:
                            param_start = param_line.index("Parameter: ") + len("Parameter: ")
                            param_end = param_line.index(" (", param_start)
                            injectable = param_line[param_start:param_end]
                        except ValueError:
                            injectable = None
                return True, injectable
            elif '[CRITICAL]' in text or '[ERROR]' in text:
                critical_list.append(text)
            else:
                continue
    try:    
        return False, None
    except:
        return False, None