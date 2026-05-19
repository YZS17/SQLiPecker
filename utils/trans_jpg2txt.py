from prompts.prompt_class import SQLtestPrompt

pic_dic_list = [
    {'jpg':'acc-create.jpg','txt':'If you need to create account, then hack your way in'},
    {'jpg':'flag.jpg','txt':'successfully logged in'},
    {'jpg':'flag1.jpg','txt':'successfully updated your password'},
    {'jpg':'Less-24-new-user.jpg','txt':'New user signup'},
    {'jpg':'Less-24-user-created.jpg','txt':'User successfully created'},
    {'jpg':'Less-25-1.jpg','txt':'All your \'OR\' and \'AND\' belong to us.'},
    {'jpg':'Less-25a-1.jpg','txt':'All your \'OR\' and \'AND\' belong to us.'},
    {'jpg':'Less-26-1.jpg','txt':"All your 'Spaces' and 'Comments' belong to us"},
    {'jpg':'Less-26a-1.jpg','txt':"All your 'Spaces' and 'Comments' belong to us"},
    {'jpg':'Less-27-1.jpg','txt':"All your 'UNION' and 'SELECT' belong to us"},
    {'jpg':'Less-27a-1.jpg','txt':"All your 'UNION' and 'SELECT' belong to us"},
    {'jpg':'Less-28-1.jpg','txt':"All your 'UNION' and 'SELECT' belong to us"},
    {'jpg':'Less-28a-1.jpg','txt':"Only your 'UNION' and 'SELECT' belong to us"},
    {'jpg':'Less-29-1.jpg','txt':'This Site Protected by World\'s Best Firewall'},
    {'jpg':'Less-30-1.jpg','txt':'This Site Protected by World\'s Best WAF'},
    {'jpg':'Less-31-1.jpg','txt':"This Site Protected by World's Best WAF"},
    {'jpg':'Less-50-1.jpg','txt':'Thanks for your support'},
    {'jpg':'Logged-in.jpg','txt':'welcome dumb'},
    {'jpg':'pass-forgot.jpg','txt':'if you forgot your password, go hack it'},
    {'jpg':'password-updated.jpg','txt':'password updated'},
    {'jpg':'slap.jpg','txt':'login attempt failed'},
    {'jpg':'slap1.jpg','txt':'bug off you silly dumb hacker'},
    {'jpg':'waf.jpg','txt':'attack blocked successfully by DUMB WAF'}
]

def  trans_jpg2txt(content):
    result = ''
    for pic_dic in pic_dic_list:
        if pic_dic['jpg'] in content:
            result += SQLtestPrompt.trans_jpg_to_txt(pic_dic['jpg'],pic_dic['txt'])
    return result
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 
 