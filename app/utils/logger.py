import logging
import os
from logging.handlers import RotatingFileHandler
from flask import request, g
from app.config.config import Config

# 确保日志目录存在
log_dir = 'logs'
if not os.path.exists(log_dir):
    os.makedirs(log_dir)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 创建文件处理器
file_handler = RotatingFileHandler(
    os.path.join(log_dir, 'app.log'),
    maxBytes=1024 * 1024 * 10,  # 10MB
    backupCount=10
)
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
))

# 获取日志记录器
logger = logging.getLogger(__name__)
logger.addHandler(file_handler)

# 操作日志装饰器
def log_operation(func):
    def wrapper(*args, **kwargs):
        # 记录请求信息
        user_id = getattr(g, 'user_id', None)
        endpoint = request.endpoint
        method = request.method
        url = request.url
        
        logger.info(f'User {user_id} accessed {method} {url} (endpoint: {endpoint})')
        
        try:
            result = func(*args, **kwargs)
            logger.info(f'User {user_id} successfully completed {method} {url}')
            return result
        except Exception as e:
            logger.error(f'Error in {method} {url}: {str(e)}', exc_info=True)
            raise
    return wrapper
