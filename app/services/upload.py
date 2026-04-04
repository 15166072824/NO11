import os
from flask import request, jsonify
from werkzeug.utils import secure_filename
from app.config.config import Config

# 确保上传目录存在
if not os.path.exists(Config.UPLOAD_FOLDER):
    os.makedirs(Config.UPLOAD_FOLDER)

def allowed_file(filename):
    """检查文件类型是否允许"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx'}

def upload_file():
    """上传文件"""
    if 'file' not in request.files:
        return jsonify({'message': '缺少文件'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'message': '文件名为空'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        file_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(file_path)
        return jsonify({'message': '文件上传成功', 'filename': filename}), 200
    else:
        return jsonify({'message': '不支持的文件类型'}), 400
