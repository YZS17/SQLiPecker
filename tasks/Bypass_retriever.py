import json

def Bypass_retriever(keyword):
    method_task_list = ''
    method_dict_list = []
    order = 1
    file = open('data/bypass_methods.json','r',encoding="utf-8")
    methods_list = file.readlines()
    for method in methods_list:
        method_dict_list.append(json.loads(method.strip()))
    
    if keyword.isalpha():
        for method_dict in method_dict_list:
            if (("WORD" in method_dict['title']) and (keyword != "WAF")) or (keyword.upper() in method_dict['title']):
                method_task_list += str(order)+". "+method_dict["text"]+"\n"
                order += 1
    else:
        keyword = keyword.replace(" ","SPACE").replace("'","SINGLE QUOTES").replace('"',"DOUBLE QUOTES")
        for method_dict in method_dict_list:
            if keyword in method_dict['title']:
                method_task_list += str(order)+". "+method_dict["text"]+"\n"
                order += 1
    return method_task_list

if __name__ == "__main__":
    print(Bypass_retriever("WAF"))