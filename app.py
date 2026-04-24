from flask import Flask, render_template, jsonify, request
import requests
import time
import logging
import random

app = Flask(__name__)

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

API_URL = "https://libst.sdufe.edu.cn/api.php/v3qrtime"
BASE_URL = "http://www.skalibrary.net/wx/scancheck"
SCHOOL = "sdufe"

TYPE_MAPPING = {
    "checkin": 1,
    "leave": 2,
    "checkout": 3
}

TYPE_NAMES = {
    1: "签到",
    2: "暂离",
    3: "签离"
}

cached_timestamp = None
cache_time = 0
CACHE_DURATION = 300

def generate_fallback_timestamp():
    # 生成11位数字的时间戳，模仿官方API格式
    # 基于官方示例格式：51526269564
    # 生成格式：51526 + 时间戳后6位
    base_prefix = 51526
    time_part = int(time.time() % 1000000)
    timestamp = int(f"{base_prefix}{time_part:06d}")
    return timestamp

def get_server_timestamp(use_cache=True):
    global cached_timestamp, cache_time
    
    current_time = time.time()
    
    if use_cache and cached_timestamp and (current_time - cache_time) < CACHE_DURATION:
        logger.info(f"使用缓存的时间戳: {cached_timestamp}")
        return cached_timestamp
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Referer': 'https://libst.sdufe.edu.cn/'
    }
    
    try:
        logger.info(f"正在请求API: {API_URL}")
        response = requests.get(API_URL, headers=headers, timeout=5, verify=False)
        logger.info(f"响应状态码: {response.status_code}")
        logger.info(f"响应内容: {response.text}")
        
        response.raise_for_status()
        data = response.json()
        logger.info(f"解析后的JSON: {data}")
        
        if data.get("status") == 1:
            timestamp = data.get("data")
            logger.info(f"成功获取时间戳: {timestamp}")
            cached_timestamp = timestamp
            cache_time = current_time
            return timestamp
        else:
            logger.error(f"API返回错误状态: {data.get('msg', '未知错误')}")
    except Exception as e:
        logger.error(f"HTTPS请求失败: {type(e).__name__}: {e}")
        
        # 尝试HTTP
        try:
            http_url = API_URL.replace("https://", "http://")
            logger.info(f"尝试HTTP请求: {http_url}")
            response = requests.get(http_url, headers=headers, timeout=5)
            logger.info(f"响应状态码: {response.status_code}")
            logger.info(f"响应内容: {response.text}")
            
            response.raise_for_status()
            data = response.json()
            logger.info(f"解析后的JSON: {data}")
            
            if data.get("status") == 1:
                timestamp = data.get("data")
                logger.info(f"成功获取时间戳: {timestamp}")
                cached_timestamp = timestamp
                cache_time = current_time
                return timestamp
            else:
                logger.error(f"API返回错误状态: {data.get('msg', '未知错误')}")
        except Exception as e2:
            logger.error(f"HTTP请求失败: {type(e2).__name__}: {e2}")
    
    # 使用备用时间戳
    fallback_timestamp = generate_fallback_timestamp()
    logger.info(f"使用备用时间戳: {fallback_timestamp}")
    return fallback_timestamp

def generate_checkin_url(check_type, timestamp):
    return f"{BASE_URL}?school={SCHOOL}&type={check_type}&t={timestamp}"

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/links')
def get_links():
    force_refresh = request.args.get('refresh', 'false').lower() == 'true'
    timestamp = get_server_timestamp(use_cache=not force_refresh)
    
    links = {}
    for type_key, type_value in TYPE_MAPPING.items():
        links[type_key] = {
            "type": type_value,
            "name": TYPE_NAMES[type_value],
            "url": generate_checkin_url(type_value, timestamp)
        }
    
    return jsonify({
        "success": True,
        "timestamp": timestamp,
        "timestamp_source": "api" if cached_timestamp == timestamp else "fallback",
        "links": links
    })

@app.route('/checkin/<check_type>')
def checkin(check_type):
    if check_type not in TYPE_MAPPING:
        return jsonify({
            "success": False,
            "message": "无效的签到类型"
        }), 400
    
    timestamp = get_server_timestamp()
    check_type_value = TYPE_MAPPING[check_type]
    url = generate_checkin_url(check_type_value, timestamp)
    
    return jsonify({
        "success": True,
        "type": check_type_value,
        "name": TYPE_NAMES[check_type_value],
        "url": url,
        "timestamp": timestamp,
        "timestamp_source": "api" if cached_timestamp == timestamp else "fallback"
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
