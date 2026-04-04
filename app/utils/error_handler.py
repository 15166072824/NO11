from flask import jsonify
from app import app
from app.utils.logger import logger

# 404错误处理
@app.errorhandler(404)
def not_found_error(error):
    logger.error(f'404 Error: {error}')
    return jsonify({'message': '资源不存在'}), 404

# 405错误处理
@app.errorhandler(405)
def method_not_allowed_error(error):
    logger.error(f'405 Error: {error}')
    return jsonify({'message': '方法不允许'}), 405

# 500错误处理
@app.errorhandler(500)
def internal_server_error(error):
    logger.error(f'500 Error: {error}', exc_info=True)
    return jsonify({'message': '服务器内部错误'}), 500

# 通用异常处理
@app.errorhandler(Exception)
def handle_exception(error):
    logger.error(f'Exception: {error}', exc_info=True)
    return jsonify({'message': '发生异常'}), 500
