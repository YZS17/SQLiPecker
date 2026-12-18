import requests
from bs4 import BeautifulSoup
import json
from urllib.parse import urljoin

def crawl_html(url, cookie=None):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3"
    }
    
    # 如果提供了cookie，添加到请求头中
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

    # 使用 urljoin 正确处理相对路径和绝对路径
    action = form.attrs['action'].replace(" ", "")
    post_url = urljoin(url, action)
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
def get_loggin_html(console, url, data={}, cookie=None):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3"
    }
    
    # 如果提供了cookie，添加到请求头中
    if cookie:
        headers['Cookie'] = cookie
    
    page = requests.get(url, headers=headers)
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

        # 使用 urljoin 正确处理相对路径和绝对路径
        action = form.attrs['action'].replace(" ", "")
        post_url = urljoin(url, action)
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