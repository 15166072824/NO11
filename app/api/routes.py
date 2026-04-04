from flask import Blueprint, request, jsonify, g
from flask_jwt_extended import jwt_required, get_jwt_identity, create_access_token
from app import db
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.auth.jwt import generate_tokens
from app.auth.rbac import requires_permission, requires_role
from app.utils.security import rate_limit, verify_signature
from app.utils.logger import log_operation

api = Blueprint('api', __name__)

# 登录接口
@api.route('/login', methods=['POST'])
@rate_limit(limit=5, period=60)
def login():
    data = request.get_json()
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({'message': '缺少用户名或密码'}), 400
    
    user = User.query.filter_by(username=data['username']).first()
    if not user or not user.check_password(data['password']):
        return jsonify({'message': '用户名或密码错误'}), 401
    
    g.user_id = user.id
    tokens = generate_tokens(user.id)
    return jsonify(tokens), 200

# 刷新Token接口
@api.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    new_access_token = create_access_token(identity=user_id)
    return jsonify({'access_token': new_access_token}), 200

# 获取用户信息
@api.route('/user/me', methods=['GET'])
@jwt_required()
@log_operation
def get_current_user():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': '用户不存在'}), 404
    return jsonify(user.to_dict()), 200

# 用户管理接口
@api.route('/users', methods=['GET'])
@jwt_required()
@requires_permission('user:read')
@rate_limit()
def get_users():
    # 分页
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    
    # 搜索
    search = request.args.get('search')
    query = User.query
    if search:
        query = query.filter(User.username.contains(search) | User.email.contains(search))
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    users = pagination.items
    return jsonify({
        'users': [user.to_dict() for user in users],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page
    }), 200

# 创建用户
@api.route('/users', methods=['POST'])
@jwt_required()
@requires_permission('user:create')
@verify_signature()
def create_user():
    data = request.get_json()
    if not data or 'username' not in data or 'email' not in data or 'password' not in data:
        return jsonify({'message': '缺少必要字段'}), 400
    
    # 检查用户名和邮箱是否已存在
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'message': '用户名已存在'}), 400
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'message': '邮箱已存在'}), 400
    
    # 创建用户
    user = User(
        username=data['username'],
        email=data['email'],
        role_id=data.get('role_id', 1)  # 默认角色
    )
    user.set_password(data['password'])
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify(user.to_dict()), 201

# 角色管理接口
@api.route('/roles', methods=['GET'])
@jwt_required()
@requires_permission('role:read')
def get_roles():
    roles = Role.query.all()
    return jsonify([{'id': role.id, 'name': role.name, 'description': role.description} for role in roles]), 200

# 权限管理接口
@api.route('/permissions', methods=['GET'])
@jwt_required()
@requires_permission('permission:read')
def get_permissions():
    permissions = Permission.query.all()
    return jsonify([{'id': perm.id, 'name': perm.name, 'description': perm.description} for perm in permissions]), 200
