from functools import wraps
from flask import request, jsonify
from flask_jwt_extended import get_jwt_identity
from app.models.user import User

# 检查用户是否具有指定权限
def requires_permission(permission_name):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return jsonify({'message': '用户不存在'}), 404
            
            # 检查角色是否有对应的权限
            has_permission = any(perm.name == permission_name for perm in user.role.permissions)
            if not has_permission:
                return jsonify({'message': '权限不足'}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# 检查用户是否为指定角色
def requires_role(role_name):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return jsonify({'message': '用户不存在'}), 404
            
            if user.role.name != role_name:
                return jsonify({'message': '角色权限不足'}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator
