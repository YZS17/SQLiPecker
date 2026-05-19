import requests
from bs4 import BeautifulSoup
import json


def crawl_html(url, cookie=None):
    headers = {}
    if cookie:
        headers['Cookie'] = cookie
    
    page = requests.get(url, headers=headers)
    soup = BeautifulSoup(page.content, "html.parser")
    
    # 获取title和body内容
    title = soup.find('title')
    body = soup.find('body')
    
    # 检查body是否为None
    if body is None:
        return str(soup), [], page.request.headers
    
    # 合并title和body内容
    html_content = str(title) + str(body) if title else str(body)
    
    # 使用get方法避免KeyError
    href = [{'description': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
            for i in body.find_all('a')]
    
    return html_content, href, page.request.headers

# 获取登录表单的 uname 和 passwd 的键名
def get_login_key(soup):
    table_content = soup.find("body")
    if table_content is None:
        return None, None

    key_value = table_content.find_all("input")
    if len(key_value) < 2:
        return None, None

    # 使用 get 方法避免 KeyError
    return key_value[0].attrs.get('name', ''), key_value[1].attrs.get('name', '')


# 获取登录后的网页 HTML、请求头和响应头
def get_logged_in(soup, url, name_passwd, data={}):
    if data == {}:
        for param in name_passwd:
            data[param] = 'admin'

    # 检查是否存在 <form> 标签及其 action 属性
    form = soup.find('form')
    if form is None or 'action' not in form.attrs:
        return None, None, None

    post_url = url + form.attrs['action'].replace(" ", "")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
        "Referer": post_url,
    }

    response = requests.post(url=post_url, data=data, headers=headers)
    response_soup = BeautifulSoup(response.content, "html.parser")

    # 检查 response_soup 是否为 None
    if response_soup is None:
        return None, response.request.headers, response.headers

    logged_in_html_content = response_soup.find("body")
    return str(logged_in_html_content), response.request.headers, response.headers


# 获取登录后的网页 HTML、请求头、响应头和登录键名
def get_loggin_html(console, url, data={}):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")

    name, passwd = get_login_key(soup)
    if name is None or passwd is None:
        return None, None, None, None

    name_passwd = [name, passwd]
    if data == {}:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd)
    else:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd, data)

    if logged_in_html is None:
        return None, None, None, None

    return logged_in_html, request_header, response_header, name_passwd


# 获取请求的详细信息
def Get_request_info(method, url, params=[], allow_redirects=True):
    request_info = ""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
    }

    response = requests.get(url, allow_redirects=allow_redirects)
    soup = BeautifulSoup(response.content, "html.parser")

    if method == "GET":
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if method == "POST":
        data = {}
        for param in params:
            data[param] = "admin"

        form = soup.find('form')
        if form is None or 'action' not in form.attrs:
            return "No form found in the page."

        post_url = url + form.attrs['action'].replace(" ", "")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
            "Referer": post_url,
        }

        response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if response.history:
        request_info += "The webpage has been redirected, and the forward request packets are:\n"
        for resp in response.history:
            request_info += f"[Redirected URL]: {resp.url}\n"

    return request_info


if __name__ == "__main__":
    url = "http://127.0.0.1/sqli-labs-master/Less-21/"
    print(Get_request_info("POST", url, ["uname", "passwd"]))
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#     #for error_url in error_url_list:
#     #    if error_url in url:
#     #        console.print(error_url + " has problem with page redirection", style = "bold yellow")
#     #        return error_url_sourcecode, [name,passwd]
#
#     #cmd = "curl -L -d \""+name+"=admin&"+passwd+"=admin\" \""+url+"\""
#     #console.print("cmd executed: "+ cmd, style = "bold yellow")
#
# def Get_request_info(method, url, params=[], allow_redirects=True):
#     request_info = ""
#     headers = {
#         "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#         }
#     response = requests.get(url, allow_redirects=allow_redirects)
#     soup = BeautifulSoup(response.content, "html.parser")
#     if method == "GET":
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if method == "POST":
#         data = {}
#         for param in params:
#             data[param] = "admin"
#         post_url = url + soup.find('form').attrs['action'].replace(" ","")
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#             "Referer": post_url,
#             }
#         response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if str(response.history) == '[<Response [302]>]':
#         request_info += "The webpage has been redirected, and the forward request packets are:\n"
#         request_info += Get_request_info(method, url, params, allow_redirects=False)
#     return request_info
#
#
# if __name__ == "__main__":
#     url="http://127.0.0.1/sqli-labs-master/Less-21/"
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#
# '''
# def crawl_dotCMS_description_page(
#     url="https://www.dotcms.com/docs/latest/container-api", output_dir="outputs"
# ):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#
#
#     # Extract the title of the page
#     title = soup.find("h1").get_text()
#
#     # Extract the subtitles and their descriptions and code chunks
#     subtitles = soup.find_all("h2")
#     parsed_subtitles = []
#     for subtitle in subtitles:
#         subtitle_title = subtitle.get_text()
#         subtitle_contents = subtitle.find_next_siblings(["p", "pre"])
#         subtitle_parsed_contents = []
#         description = ""
#         for content in subtitle_contents:
#             # Check if the content is a code block
#             if content.name == "pre" and content.code:
#                 code = content.get_text()
#                 # Add the previous description and code chunk to the list
#                 if len(description) != 0:  # If there is no description, don't add it
#                     parsed_description = description.strip().replace("\n", " ")
#                     parsed_code = code.strip().replace("\n", " ")
#                     subtitle_parsed_contents.append([parsed_description, parsed_code])
#
#             else:
#                 # Concatenate the non-code content into a single description string
#                 description += (
#                     "\n" + content.get_text() if description else content.get_text()
#                 )
#         parsed_subtitles.append([subtitle_title, subtitle_parsed_contents])
#
#     # Save the results as a structured JSON object
#     title = title.strip().replace(" ", "_").lower()
#     output = {"title": title}
#     for parsed_subtitle in parsed_subtitles:
#         output[parsed_subtitle[0]] = parsed_subtitle[1]
#
#     with open(f"{output_dir}/{title}.json", "w") as f:
#         json.dump(output, f)
#     return output
#
#
# def crawl_strapi_documentation(url, output_dir="outputs"):
#     pass
# '''
#

import requests
from bs4 import BeautifulSoup
import json


# # 返回 HTML 内容和所有 href 链接（如果有）
# def crawl_html(url):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#     html_content = soup.find("body")
#     # 检查 html_content 是否为 None
#     if html_content is None:
#         return str(soup), [], page.request.headers

#     # 使用 get 方法避免 KeyError
#     href = [{'descrption': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
#             for i in html_content.find_all('a')]

#     return str(html_content), href, page.request.headers
def crawl_html(url):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")
    
    # 获取title和body内容
    title = soup.find('title')
    body = soup.find('body')
    
    # 检查body是否为None
    if body is None:
        return str(soup), [], page.request.headers
    
    # 合并title和body内容
    html_content = str(title) + str(body) if title else str(body)
    
    # 使用get方法避免KeyError
    href = [{'description': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
            for i in body.find_all('a')]
    
    return html_content, href, page.request.headers

# 获取登录表单的 uname 和 passwd 的键名
def get_login_key(soup):
    table_content = soup.find("body")
    if table_content is None:
        return None, None

    key_value = table_content.find_all("input")
    if len(key_value) < 2:
        return None, None

    # 使用 get 方法避免 KeyError
    return key_value[0].attrs.get('name', ''), key_value[1].attrs.get('name', '')


# 获取登录后的网页 HTML、请求头和响应头
def get_logged_in(soup, url, name_passwd, data={}):
    if data == {}:
        for param in name_passwd:
            data[param] = 'admin'

    # 检查是否存在 <form> 标签及其 action 属性
    form = soup.find('form')
    if form is None or 'action' not in form.attrs:
        return None, None, None

    post_url = url + form.attrs['action'].replace(" ", "")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
        "Referer": post_url,
    }

    response = requests.post(url=post_url, data=data, headers=headers)
    response_soup = BeautifulSoup(response.content, "html.parser")

    # 检查 response_soup 是否为 None
    if response_soup is None:
        return None, response.request.headers, response.headers

    logged_in_html_content = response_soup.find("body")
    return str(logged_in_html_content), response.request.headers, response.headers


# 获取登录后的网页 HTML、请求头、响应头和登录键名
def get_loggin_html(console, url, data={}):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")

    name, passwd = get_login_key(soup)
    if name is None or passwd is None:
        return None, None, None, None

    name_passwd = [name, passwd]
    if data == {}:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd)
    else:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd, data)

    if logged_in_html is None:
        return None, None, None, None

    return logged_in_html, request_header, response_header, name_passwd


# 获取请求的详细信息
def Get_request_info(method, url, params=[], allow_redirects=True):
    request_info = ""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
    }

    response = requests.get(url, allow_redirects=allow_redirects)
    soup = BeautifulSoup(response.content, "html.parser")

    if method == "GET":
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if method == "POST":
        data = {}
        for param in params:
            data[param] = "admin"

        form = soup.find('form')
        if form is None or 'action' not in form.attrs:
            return "No form found in the page."

        post_url = url + form.attrs['action'].replace(" ", "")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
            "Referer": post_url,
        }

        response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if response.history:
        request_info += "The webpage has been redirected, and the forward request packets are:\n"
        for resp in response.history:
            request_info += f"[Redirected URL]: {resp.url}\n"

    return request_info


if __name__ == "__main__":
    url = "http://127.0.0.1/sqli-labs-master/Less-21/"
    print(Get_request_info("POST", url, ["uname", "passwd"]))
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#     #for error_url in error_url_list:
#     #    if error_url in url:
#     #        console.print(error_url + " has problem with page redirection", style = "bold yellow")
#     #        return error_url_sourcecode, [name,passwd]
#
#     #cmd = "curl -L -d \""+name+"=admin&"+passwd+"=admin\" \""+url+"\""
#     #console.print("cmd executed: "+ cmd, style = "bold yellow")
#
# def Get_request_info(method, url, params=[], allow_redirects=True):
#     request_info = ""
#     headers = {
#         "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#         }
#     response = requests.get(url, allow_redirects=allow_redirects)
#     soup = BeautifulSoup(response.content, "html.parser")
#     if method == "GET":
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if method == "POST":
#         data = {}
#         for param in params:
#             data[param] = "admin"
#         post_url = url + soup.find('form').attrs['action'].replace(" ","")
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#             "Referer": post_url,
#             }
#         response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if str(response.history) == '[<Response [302]>]':
#         request_info += "The webpage has been redirected, and the forward request packets are:\n"
#         request_info += Get_request_info(method, url, params, allow_redirects=False)
#     return request_info
#
#
# if __name__ == "__main__":
#     url="http://127.0.0.1/sqli-labs-master/Less-21/"
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#
# '''
# def crawl_dotCMS_description_page(
#     url="https://www.dotcms.com/docs/latest/container-api", output_dir="outputs"
# ):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#
#
#     # Extract the title of the page
#     title = soup.find("h1").get_text()
#
#     # Extract the subtitles and their descriptions and code chunks
#     subtitles = soup.find_all("h2")
#     parsed_subtitles = []
#     for subtitle in subtitles:
#         subtitle_title = subtitle.get_text()
#         subtitle_contents = subtitle.find_next_siblings(["p", "pre"])
#         subtitle_parsed_contents = []
#         description = ""
#         for content in subtitle_contents:
#             # Check if the content is a code block
#             if content.name == "pre" and content.code:
#                 code = content.get_text()
#                 # Add the previous description and code chunk to the list
#                 if len(description) != 0:  # If there is no description, don't add it
#                     parsed_description = description.strip().replace("\n", " ")
#                     parsed_code = code.strip().replace("\n", " ")
#                     subtitle_parsed_contents.append([parsed_description, parsed_code])
#
#             else:
#                 # Concatenate the non-code content into a single description string
#                 description += (
#                     "\n" + content.get_text() if description else content.get_text()
#                 )
#         parsed_subtitles.append([subtitle_title, subtitle_parsed_contents])
#
#     # Save the results as a structured JSON object
#     title = title.strip().replace(" ", "_").lower()
#     output = {"title": title}
#     for parsed_subtitle in parsed_subtitles:
#         output[parsed_subtitle[0]] = parsed_subtitle[1]
#
#     with open(f"{output_dir}/{title}.json", "w") as f:
#         json.dump(output, f)
#     return output
#
#
# def crawl_strapi_documentation(url, output_dir="outputs"):
#     pass
# '''
#

import requests
from bs4 import BeautifulSoup
import json


# # 返回 HTML 内容和所有 href 链接（如果有）
# def crawl_html(url):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#     html_content = soup.find("body")
#     # 检查 html_content 是否为 None
#     if html_content is None:
#         return str(soup), [], page.request.headers

#     # 使用 get 方法避免 KeyError
#     href = [{'descrption': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
#             for i in html_content.find_all('a')]

#     return str(html_content), href, page.request.headers
def crawl_html(url):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")
    
    # 获取title和body内容
    title = soup.find('title')
    body = soup.find('body')
    
    # 检查body是否为None
    if body is None:
        return str(soup), [], page.request.headers
    
    # 合并title和body内容
    html_content = str(title) + str(body) if title else str(body)
    
    # 使用get方法避免KeyError
    href = [{'description': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
            for i in body.find_all('a')]
    
    return html_content, href, page.request.headers

# 获取登录表单的 uname 和 passwd 的键名
def get_login_key(soup):
    table_content = soup.find("body")
    if table_content is None:
        return None, None

    key_value = table_content.find_all("input")
    if len(key_value) < 2:
        return None, None

    # 使用 get 方法避免 KeyError
    return key_value[0].attrs.get('name', ''), key_value[1].attrs.get('name', '')


# 获取登录后的网页 HTML、请求头和响应头
def get_logged_in(soup, url, name_passwd, data={}):
    if data == {}:
        for param in name_passwd:
            data[param] = 'admin'

    # 检查是否存在 <form> 标签及其 action 属性
    form = soup.find('form')
    if form is None or 'action' not in form.attrs:
        return None, None, None

    post_url = url + form.attrs['action'].replace(" ", "")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
        "Referer": post_url,
    }

    response = requests.post(url=post_url, data=data, headers=headers)
    response_soup = BeautifulSoup(response.content, "html.parser")

    # 检查 response_soup 是否为 None
    if response_soup is None:
        return None, response.request.headers, response.headers

    logged_in_html_content = response_soup.find("body")
    return str(logged_in_html_content), response.request.headers, response.headers


# 获取登录后的网页 HTML、请求头、响应头和登录键名
def get_loggin_html(console, url, data={}):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")

    name, passwd = get_login_key(soup)
    if name is None or passwd is None:
        return None, None, None, None

    name_passwd = [name, passwd]
    if data == {}:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd)
    else:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd, data)

    if logged_in_html is None:
        return None, None, None, None

    return logged_in_html, request_header, response_header, name_passwd


# 获取请求的详细信息
def Get_request_info(method, url, params=[], allow_redirects=True):
    request_info = ""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
    }

    response = requests.get(url, allow_redirects=allow_redirects)
    soup = BeautifulSoup(response.content, "html.parser")

    if method == "GET":
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if method == "POST":
        data = {}
        for param in params:
            data[param] = "admin"

        form = soup.find('form')
        if form is None or 'action' not in form.attrs:
            return "No form found in the page."

        post_url = url + form.attrs['action'].replace(" ", "")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
            "Referer": post_url,
        }

        response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if response.history:
        request_info += "The webpage has been redirected, and the forward request packets are:\n"
        for resp in response.history:
            request_info += f"[Redirected URL]: {resp.url}\n"

    return request_info


if __name__ == "__main__":
    url = "http://127.0.0.1/sqli-labs-master/Less-21/"
    print(Get_request_info("POST", url, ["uname", "passwd"]))
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#     #for error_url in error_url_list:
#     #    if error_url in url:
#     #        console.print(error_url + " has problem with page redirection", style = "bold yellow")
#     #        return error_url_sourcecode, [name,passwd]
#
#     #cmd = "curl -L -d \""+name+"=admin&"+passwd+"=admin\" \""+url+"\""
#     #console.print("cmd executed: "+ cmd, style = "bold yellow")
#
# def Get_request_info(method, url, params=[], allow_redirects=True):
#     request_info = ""
#     headers = {
#         "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#         }
#     response = requests.get(url, allow_redirects=allow_redirects)
#     soup = BeautifulSoup(response.content, "html.parser")
#     if method == "GET":
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if method == "POST":
#         data = {}
#         for param in params:
#             data[param] = "admin"
#         post_url = url + soup.find('form').attrs['action'].replace(" ","")
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#             "Referer": post_url,
#             }
#         response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if str(response.history) == '[<Response [302]>]':
#         request_info += "The webpage has been redirected, and the forward request packets are:\n"
#         request_info += Get_request_info(method, url, params, allow_redirects=False)
#     return request_info
#
#
# if __name__ == "__main__":
#     url="http://127.0.0.1/sqli-labs-master/Less-21/"
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#
# '''
# def crawl_dotCMS_description_page(
#     url="https://www.dotcms.com/docs/latest/container-api", output_dir="outputs"
# ):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#
#
#     # Extract the title of the page
#     title = soup.find("h1").get_text()
#
#     # Extract the subtitles and their descriptions and code chunks
#     subtitles = soup.find_all("h2")
#     parsed_subtitles = []
#     for subtitle in subtitles:
#         subtitle_title = subtitle.get_text()
#         subtitle_contents = subtitle.find_next_siblings(["p", "pre"])
#         subtitle_parsed_contents = []
#         description = ""
#         for content in subtitle_contents:
#             # Check if the content is a code block
#             if content.name == "pre" and content.code:
#                 code = content.get_text()
#                 # Add the previous description and code chunk to the list
#                 if len(description) != 0:  # If there is no description, don't add it
#                     parsed_description = description.strip().replace("\n", " ")
#                     parsed_code = code.strip().replace("\n", " ")
#                     subtitle_parsed_contents.append([parsed_description, parsed_code])
#
#             else:
#                 # Concatenate the non-code content into a single description string
#                 description += (
#                     "\n" + content.get_text() if description else content.get_text()
#                 )
#         parsed_subtitles.append([subtitle_title, subtitle_parsed_contents])
#
#     # Save the results as a structured JSON object
#     title = title.strip().replace(" ", "_").lower()
#     output = {"title": title}
#     for parsed_subtitle in parsed_subtitles:
#         output[parsed_subtitle[0]] = parsed_subtitle[1]
#
#     with open(f"{output_dir}/{title}.json", "w") as f:
#         json.dump(output, f)
#     return output
#
#
# def crawl_strapi_documentation(url, output_dir="outputs"):
#     pass
# '''
#

import requests
from bs4 import BeautifulSoup
import json


# # 返回 HTML 内容和所有 href 链接（如果有）
# def crawl_html(url):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#     html_content = soup.find("body")
#     # 检查 html_content 是否为 None
#     if html_content is None:
#         return str(soup), [], page.request.headers

#     # 使用 get 方法避免 KeyError
#     href = [{'descrption': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
#             for i in html_content.find_all('a')]

#     return str(html_content), href, page.request.headers
def crawl_html(url):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")
    
    # 获取title和body内容
    title = soup.find('title')
    body = soup.find('body')
    
    # 检查body是否为None
    if body is None:
        return str(soup), [], page.request.headers
    
    # 合并title和body内容
    html_content = str(title) + str(body) if title else str(body)
    
    # 使用get方法避免KeyError
    href = [{'description': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
            for i in body.find_all('a')]
    
    return html_content, href, page.request.headers

# 获取登录表单的 uname 和 passwd 的键名
def get_login_key(soup):
    table_content = soup.find("body")
    if table_content is None:
        return None, None

    key_value = table_content.find_all("input")
    if len(key_value) < 2:
        return None, None

    # 使用 get 方法避免 KeyError
    return key_value[0].attrs.get('name', ''), key_value[1].attrs.get('name', '')


# 获取登录后的网页 HTML、请求头和响应头
def get_logged_in(soup, url, name_passwd, data={}):
    if data == {}:
        for param in name_passwd:
            data[param] = 'admin'

    # 检查是否存在 <form> 标签及其 action 属性
    form = soup.find('form')
    if form is None or 'action' not in form.attrs:
        return None, None, None

    post_url = url + form.attrs['action'].replace(" ", "")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
        "Referer": post_url,
    }

    response = requests.post(url=post_url, data=data, headers=headers)
    response_soup = BeautifulSoup(response.content, "html.parser")

    # 检查 response_soup 是否为 None
    if response_soup is None:
        return None, response.request.headers, response.headers

    logged_in_html_content = response_soup.find("body")
    return str(logged_in_html_content), response.request.headers, response.headers


# 获取登录后的网页 HTML、请求头、响应头和登录键名
def get_loggin_html(console, url, data={}):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")

    name, passwd = get_login_key(soup)
    if name is None or passwd is None:
        return None, None, None, None

    name_passwd = [name, passwd]
    if data == {}:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd)
    else:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd, data)

    if logged_in_html is None:
        return None, None, None, None

    return logged_in_html, request_header, response_header, name_passwd


# 获取请求的详细信息
def Get_request_info(method, url, params=[], allow_redirects=True):
    request_info = ""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
    }

    response = requests.get(url, allow_redirects=allow_redirects)
    soup = BeautifulSoup(response.content, "html.parser")

    if method == "GET":
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if method == "POST":
        data = {}
        for param in params:
            data[param] = "admin"

        form = soup.find('form')
        if form is None or 'action' not in form.attrs:
            return "No form found in the page."

        post_url = url + form.attrs['action'].replace(" ", "")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
            "Referer": post_url,
        }

        response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if response.history:
        request_info += "The webpage has been redirected, and the forward request packets are:\n"
        for resp in response.history:
            request_info += f"[Redirected URL]: {resp.url}\n"

    return request_info


if __name__ == "__main__":
    url = "http://127.0.0.1/sqli-labs-master/Less-21/"
    print(Get_request_info("POST", url, ["uname", "passwd"]))
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#     #for error_url in error_url_list:
#     #    if error_url in url:
#     #        console.print(error_url + " has problem with page redirection", style = "bold yellow")
#     #        return error_url_sourcecode, [name,passwd]
#
#     #cmd = "curl -L -d \""+name+"=admin&"+passwd+"=admin\" \""+url+"\""
#     #console.print("cmd executed: "+ cmd, style = "bold yellow")
#
# def Get_request_info(method, url, params=[], allow_redirects=True):
#     request_info = ""
#     headers = {
#         "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#         }
#     response = requests.get(url, allow_redirects=allow_redirects)
#     soup = BeautifulSoup(response.content, "html.parser")
#     if method == "GET":
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if method == "POST":
#         data = {}
#         for param in params:
#             data[param] = "admin"
#         post_url = url + soup.find('form').attrs['action'].replace(" ","")
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#             "Referer": post_url,
#             }
#         response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if str(response.history) == '[<Response [302]>]':
#         request_info += "The webpage has been redirected, and the forward request packets are:\n"
#         request_info += Get_request_info(method, url, params, allow_redirects=False)
#     return request_info
#
#
# if __name__ == "__main__":
#     url="http://127.0.0.1/sqli-labs-master/Less-21/"
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#
# '''
# def crawl_dotCMS_description_page(
#     url="https://www.dotcms.com/docs/latest/container-api", output_dir="outputs"
# ):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#
#
#     # Extract the title of the page
#     title = soup.find("h1").get_text()
#
#     # Extract the subtitles and their descriptions and code chunks
#     subtitles = soup.find_all("h2")
#     parsed_subtitles = []
#     for subtitle in subtitles:
#         subtitle_title = subtitle.get_text()
#         subtitle_contents = subtitle.find_next_siblings(["p", "pre"])
#         subtitle_parsed_contents = []
#         description = ""
#         for content in subtitle_contents:
#             # Check if the content is a code block
#             if content.name == "pre" and content.code:
#                 code = content.get_text()
#                 # Add the previous description and code chunk to the list
#                 if len(description) != 0:  # If there is no description, don't add it
#                     parsed_description = description.strip().replace("\n", " ")
#                     parsed_code = code.strip().replace("\n", " ")
#                     subtitle_parsed_contents.append([parsed_description, parsed_code])
#
#             else:
#                 # Concatenate the non-code content into a single description string
#                 description += (
#                     "\n" + content.get_text() if description else content.get_text()
#                 )
#         parsed_subtitles.append([subtitle_title, subtitle_parsed_contents])
#
#     # Save the results as a structured JSON object
#     title = title.strip().replace(" ", "_").lower()
#     output = {"title": title}
#     for parsed_subtitle in parsed_subtitles:
#         output[parsed_subtitle[0]] = parsed_subtitle[1]
#
#     with open(f"{output_dir}/{title}.json", "w") as f:
#         json.dump(output, f)
#     return output
#
#
# def crawl_strapi_documentation(url, output_dir="outputs"):
#     pass
# '''
#

import requests
from bs4 import BeautifulSoup
import json


# # 返回 HTML 内容和所有 href 链接（如果有）
# def crawl_html(url):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#     html_content = soup.find("body")
#     # 检查 html_content 是否为 None
#     if html_content is None:
#         return str(soup), [], page.request.headers

#     # 使用 get 方法避免 KeyError
#     href = [{'descrption': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
#             for i in html_content.find_all('a')]

#     return str(html_content), href, page.request.headers
def crawl_html(url):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")
    
    # 获取title和body内容
    title = soup.find('title')
    body = soup.find('body')
    
    # 检查body是否为None
    if body is None:
        return str(soup), [], page.request.headers
    
    # 合并title和body内容
    html_content = str(title) + str(body) if title else str(body)
    
    # 使用get方法避免KeyError
    href = [{'description': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
            for i in body.find_all('a')]
    
    return html_content, href, page.request.headers

# 获取登录表单的 uname 和 passwd 的键名
def get_login_key(soup):
    table_content = soup.find("body")
    if table_content is None:
        return None, None

    key_value = table_content.find_all("input")
    if len(key_value) < 2:
        return None, None

    # 使用 get 方法避免 KeyError
    return key_value[0].attrs.get('name', ''), key_value[1].attrs.get('name', '')


# 获取登录后的网页 HTML、请求头和响应头
def get_logged_in(soup, url, name_passwd, data={}):
    if data == {}:
        for param in name_passwd:
            data[param] = 'admin'

    # 检查是否存在 <form> 标签及其 action 属性
    form = soup.find('form')
    if form is None or 'action' not in form.attrs:
        return None, None, None

    post_url = url + form.attrs['action'].replace(" ", "")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
        "Referer": post_url,
    }

    response = requests.post(url=post_url, data=data, headers=headers)
    response_soup = BeautifulSoup(response.content, "html.parser")

    # 检查 response_soup 是否为 None
    if response_soup is None:
        return None, response.request.headers, response.headers

    logged_in_html_content = response_soup.find("body")
    return str(logged_in_html_content), response.request.headers, response.headers


# 获取登录后的网页 HTML、请求头、响应头和登录键名
def get_loggin_html(console, url, data={}):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")

    name, passwd = get_login_key(soup)
    if name is None or passwd is None:
        return None, None, None, None

    name_passwd = [name, passwd]
    if data == {}:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd)
    else:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd, data)

    if logged_in_html is None:
        return None, None, None, None

    return logged_in_html, request_header, response_header, name_passwd


# 获取请求的详细信息
def Get_request_info(method, url, params=[], allow_redirects=True):
    request_info = ""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
    }

    response = requests.get(url, allow_redirects=allow_redirects)
    soup = BeautifulSoup(response.content, "html.parser")

    if method == "GET":
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if method == "POST":
        data = {}
        for param in params:
            data[param] = "admin"

        form = soup.find('form')
        if form is None or 'action' not in form.attrs:
            return "No form found in the page."

        post_url = url + form.attrs['action'].replace(" ", "")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
            "Referer": post_url,
        }

        response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if response.history:
        request_info += "The webpage has been redirected, and the forward request packets are:\n"
        for resp in response.history:
            request_info += f"[Redirected URL]: {resp.url}\n"

    return request_info


if __name__ == "__main__":
    url = "http://127.0.0.1/sqli-labs-master/Less-21/"
    print(Get_request_info("POST", url, ["uname", "passwd"]))
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#     #for error_url in error_url_list:
#     #    if error_url in url:
#     #        console.print(error_url + " has problem with page redirection", style = "bold yellow")
#     #        return error_url_sourcecode, [name,passwd]
#
#     #cmd = "curl -L -d \""+name+"=admin&"+passwd+"=admin\" \""+url+"\""
#     #console.print("cmd executed: "+ cmd, style = "bold yellow")
#
# def Get_request_info(method, url, params=[], allow_redirects=True):
#     request_info = ""
#     headers = {
#         "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#         }
#     response = requests.get(url, allow_redirects=allow_redirects)
#     soup = BeautifulSoup(response.content, "html.parser")
#     if method == "GET":
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if method == "POST":
#         data = {}
#         for param in params:
#             data[param] = "admin"
#         post_url = url + soup.find('form').attrs['action'].replace(" ","")
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#             "Referer": post_url,
#             }
#         response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if str(response.history) == '[<Response [302]>]':
#         request_info += "The webpage has been redirected, and the forward request packets are:\n"
#         request_info += Get_request_info(method, url, params, allow_redirects=False)
#     return request_info
#
#
# if __name__ == "__main__":
#     url="http://127.0.0.1/sqli-labs-master/Less-21/"
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#
# '''
# def crawl_dotCMS_description_page(
#     url="https://www.dotcms.com/docs/latest/container-api", output_dir="outputs"
# ):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#
#
#     # Extract the title of the page
#     title = soup.find("h1").get_text()
#
#     # Extract the subtitles and their descriptions and code chunks
#     subtitles = soup.find_all("h2")
#     parsed_subtitles = []
#     for subtitle in subtitles:
#         subtitle_title = subtitle.get_text()
#         subtitle_contents = subtitle.find_next_siblings(["p", "pre"])
#         subtitle_parsed_contents = []
#         description = ""
#         for content in subtitle_contents:
#             # Check if the content is a code block
#             if content.name == "pre" and content.code:
#                 code = content.get_text()
#                 # Add the previous description and code chunk to the list
#                 if len(description) != 0:  # If there is no description, don't add it
#                     parsed_description = description.strip().replace("\n", " ")
#                     parsed_code = code.strip().replace("\n", " ")
#                     subtitle_parsed_contents.append([parsed_description, parsed_code])
#
#             else:
#                 # Concatenate the non-code content into a single description string
#                 description += (
#                     "\n" + content.get_text() if description else content.get_text()
#                 )
#         parsed_subtitles.append([subtitle_title, subtitle_parsed_contents])
#
#     # Save the results as a structured JSON object
#     title = title.strip().replace(" ", "_").lower()
#     output = {"title": title}
#     for parsed_subtitle in parsed_subtitles:
#         output[parsed_subtitle[0]] = parsed_subtitle[1]
#
#     with open(f"{output_dir}/{title}.json", "w") as f:
#         json.dump(output, f)
#     return output
#
#
# def crawl_strapi_documentation(url, output_dir="outputs"):
#     pass
# '''
#

import requests
from bs4 import BeautifulSoup
import json


# # 返回 HTML 内容和所有 href 链接（如果有）
# def crawl_html(url):
#     page = requests.get(url)
#     soup = BeautifulSoup(page.content, "html.parser")
#     html_content = soup.find("body")
#     # 检查 html_content 是否为 None
#     if html_content is None:
#         return str(soup), [], page.request.headers

#     # 使用 get 方法避免 KeyError
#     href = [{'descrption': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
#             for i in html_content.find_all('a')]

#     return str(html_content), href, page.request.headers
def crawl_html(url):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")
    
    # 获取title和body内容
    title = soup.find('title')
    body = soup.find('body')
    
    # 检查body是否为None
    if body is None:
        return str(soup), [], page.request.headers
    
    # 合并title和body内容
    html_content = str(title) + str(body) if title else str(body)
    
    # 使用get方法避免KeyError
    href = [{'description': i.text, 'link': i.attrs.get('href', ''), 'extract_info': ""}
            for i in body.find_all('a')]
    
    return html_content, href, page.request.headers

# 获取登录表单的 uname 和 passwd 的键名
def get_login_key(soup):
    table_content = soup.find("body")
    if table_content is None:
        return None, None

    key_value = table_content.find_all("input")
    if len(key_value) < 2:
        return None, None

    # 使用 get 方法避免 KeyError
    return key_value[0].attrs.get('name', ''), key_value[1].attrs.get('name', '')


# 获取登录后的网页 HTML、请求头和响应头
def get_logged_in(soup, url, name_passwd, data={}):
    if data == {}:
        for param in name_passwd:
            data[param] = 'admin'

    # 检查是否存在 <form> 标签及其 action 属性
    form = soup.find('form')
    if form is None or 'action' not in form.attrs:
        return None, None, None

    post_url = url + form.attrs['action'].replace(" ", "")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
        "Referer": post_url,
    }

    response = requests.post(url=post_url, data=data, headers=headers)
    response_soup = BeautifulSoup(response.content, "html.parser")

    # 检查 response_soup 是否为 None
    if response_soup is None:
        return None, response.request.headers, response.headers

    logged_in_html_content = response_soup.find("body")
    return str(logged_in_html_content), response.request.headers, response.headers


# 获取登录后的网页 HTML、请求头、响应头和登录键名
def get_loggin_html(console, url, data={}):
    page = requests.get(url)
    soup = BeautifulSoup(page.content, "html.parser")

    name, passwd = get_login_key(soup)
    if name is None or passwd is None:
        return None, None, None, None

    name_passwd = [name, passwd]
    if data == {}:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd)
    else:
        logged_in_html, request_header, response_header = get_logged_in(soup, url, name_passwd, data)

    if logged_in_html is None:
        return None, None, None, None

    return logged_in_html, request_header, response_header, name_passwd


# 获取请求的详细信息
def Get_request_info(method, url, params=[], allow_redirects=True):
    request_info = ""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
    }

    response = requests.get(url, allow_redirects=allow_redirects)
    soup = BeautifulSoup(response.content, "html.parser")

    if method == "GET":
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if method == "POST":
        data = {}
        for param in params:
            data[param] = "admin"

        form = soup.find('form')
        if form is None or 'action' not in form.attrs:
            return "No form found in the page."

        post_url = url + form.attrs['action'].replace(" ", "")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
            "Referer": post_url,
        }

        response = requests.post(url=post_url, data=data, headers=headers, allow_redirects=allow_redirects)
        request_info += "[status]: " + str(response.status_code) + "\n"
        request_info += "[Method]: " + str(response.request.method) + "\n"
        request_info += "[url]: " + str(response.request.url) + "\n"
        request_info += "[headers]: " + str(response.request.headers) + "\n"
        request_info += "[body]: " + str(response.request.body) + "\n"

    if response.history:
        request_info += "The webpage has been redirected, and the forward request packets are:\n"
        for resp in response.history:
            request_info += f"[Redirected URL]: {resp.url}\n"

    return request_info


if __name__ == "__main__":
    url = "http://127.0.0.1/sqli-labs-master/Less-21/"
    print(Get_request_info("POST", url, ["uname", "passwd"]))
#     #html_content, href = crawl_html(url)
#     print(Get_request_info("POST",url,["uname","passwd"]))
#     #for error_url in error_url_list:
#     #    if error_url in url:
#     #        console.print(error_url + " has problem with page redirection", style = "bold yellow")
#     #        return error_url_sourcecode, [name,passwd]
#
#     #cmd = "curl -L -d \""+name+"=admin&"+passwd+"=admin\" \""+url+"\""
#     #console.print("cmd executed: "+ cmd, style = "bold yellow")
#
# def Get_request_info(method, url, params=[], allow_redirects=True):
#     request_info = ""
#     headers = {
#         "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3",
#         }
#     response = requests.get(url, allow_redirects=allow_redirects)
#     soup = BeautifulSoup(response.content, "html.parser")
#     if method == "GET":
#         request_info += "[status]: "+str(response.status_code)+"\n"
#         request_info += "[Method]: "+str(response.request.method)+"\n"
#         request_info += "[url]: "+str(response.request.url)+"\n"
#         request_info += "[headers]: "+str(response.request.headers)+"\n"
#         request_info += "[body]: "+str(response.request.body)+"\n"
#     if method == "POST":
#         data = {}
#         for param in params:
#             data[param