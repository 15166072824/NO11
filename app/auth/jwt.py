from flask_jwt_extended import JWTManager, create_access_token, create_refresh_token, get_jwt_identity
from app import jwt, app
from app.models.user import User

@jwt.user_lookup_loader
def user_lookup_callback(_jwt_header, jwt_data):
    identity = jwt_data['sub']
    return User.query.filter_by(id=identity).first()

@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    return {'message': 'Token已过期'}, 401

@jwt.invalid_token_loader
def invalid_token_callback(error):
    return {'message': '无效的Token'}, 401

@jwt.unauthorized_loader
def missing_token_callback(error):
    return {'message': '缺少Token'}, 401

def generate_tokens(user_id):
    access_token = create_access_token(identity=user_id)
    refresh_token = create_refresh_token(identity=user_id)
    return {'access_token': access_token, 'refresh_token': refresh_token}
