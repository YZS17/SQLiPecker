<?php
// 请求记录和计数功能
function log_request() {
    $log_file = 'request_log.txt';
    $count_file = 'request_count.txt';

    // 获取请求计数
    $request_count = 1;
    if (file_exists($count_file)) {
        $request_count = intval(file_get_contents($count_file)) + 1;
    }

    // 将累计请求次数保存到单独文件
    file_put_contents($count_file, $request_count);

    // 收集请求信息
    $timestamp = date('Y-m-d H:i:s');
    $ip = $_SERVER['REMOTE_ADDR'];
    $user_agent = $_SERVER['HTTP_USER_AGENT'];
    $request_method = $_SERVER['REQUEST_METHOD'];
    $request_uri = $_SERVER['REQUEST_URI'];
    $query_string = isset($_SERVER['QUERY_STRING']) ? $_SERVER['QUERY_STRING'] : '';
    $script_name = $_SERVER['SCRIPT_NAME'];

    // 构建日志内容
    $log_entry = "====================\n";
    $log_entry .= "Request #$request_count\n";
    $log_entry .= "Script: $script_name\n";
    $log_entry .= "Time: $timestamp\n";
    $log_entry .= "IP: $ip\n";
    $log_entry .= "User-Agent: $user_agent\n";
    $log_entry .= "Method: $request_method\n";
    $log_entry .= "URI: $request_uri\n";
    $log_entry .= "Query String: $query_string\n";

    // 记录GET参数
    if (!empty($_GET)) {
        $log_entry .= "GET Parameters:\n";
        foreach ($_GET as $key => $value) {
            $log_entry .= "  $key: $value\n";
        }
    }

    // 记录POST参数
    if (!empty($_POST)) {
        $log_entry .= "POST Parameters:\n";
        foreach ($_POST as $key => $value) {
            $log_entry .= "  $key: $value\n";
        }
    }

    $log_entry .= "====================\n\n";

    // 写入日志文件
    file_put_contents($log_file, $log_entry, FILE_APPEND);
}

// 自动记录请求
log_request();
?> 