import re
import json

def Extract_Json(text):
    result = re.search('{.+}',text)
    if result == None:
        return
    else:
        try:
            json = result.group()
            all_json_list = json.replace("'","\"").split('}')
            for i in range(len(all_json_list)):
                all_json_list[i] = all_json_list[i]+'}'
                
        except Exception as e:
            print(result)
            print(e)
    return all_json_list[:-1]

if __name__ == "__main__":
    Json_list = Extract_Json("[Json]{'cookie':'base64','passwd':'None'}")
    Real_Json_list = []
    for Json in Json_list:
        print(type(Json))
        Json_dic = json.loads(Json)
        print(type(Json_dic))
        for key in Json_dic.keys():
            if 'None' not in Json_dic[key]:
                Real_Json_list.append(json.dumps({key:Json_dic[key]}))
    print(Real_Json_list)