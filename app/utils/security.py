import hashlib
import time
import redis
from flask import request, jsonify
from functools import wraps
from app.config.config import Config

# 初始化Redis
redis_client = redis.from_url(Config.REDIS_URL)

# 接口防刷装饰器
def rate_limit(limit=10, period=60):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            ip = request.remote_addr
            key = f'rate_limit:{ip}:{request.path}'
            
            current = redis_client.get(key)
            if current:
                if int(current) >= limit:
                    return jsonify({'message': '请求过于频繁，请稍后再试'}), 429
                redis_client.incr(key)
            else:
                redis_client.set(key, 1, ex=period)
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# 请求签名校验
def verify_signature():
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            signature = request.headers.get('X-Signature')
            timestamp = request.headers.get('X-Timestamp')
            
            if not signature or not timestamp:
                return jsonify({'message': '缺少签名信息'}), 400
            
            # 检查时间戳是否在有效范围内（5分钟）
            try:
                ts = int(timestamp)
                if abs(time.time() - ts) > 300:
                    return jsonify({'message': '签名已过期'}), 400
            except ValueError:
                return jsonify({'message': '无效的时间戳'}), 400
            
            # 生成签名
            data = request.get_data()
            sign_str = f'{timestamp}{data.decode()}{Config.SECRET_KEY}'
            expected_signature = hashlib.md5(sign_str.encode()).hexdigest()
            
            if signature != expected_signature:
                return jsonify({'message': '签名校验失败'}), 401
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# 敏感数据隐藏
def mask_sensitive_data(data, fields=['password', 'token', 'secret']):
    if isinstance(data, dict):
        for field in fields:
            if field in data:
                data[field] = '******'
    elif isinstance(data, list):
        for item in data:
            mask_sensitive_data(item, fields)
    return data
