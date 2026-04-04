from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from flask_migrate import Migrate
from app.config.config import Config

app = Flask(__name__)
app.config.from_object(Config)

# 初始化扩展
db = SQLAlchemy(app)
migrate = Migrate(app, db)
jwt = JWTManager(app)
CORS(app)

# 导入路由和模型
from app.api.routes import api
from app.models import user, role, permission

# 注册蓝图
app.register_blueprint(api, url_prefix='/api')

# 导入错误处理
from app.utils import error_handler

# 导入Swagger
from app.utils.swagger import swagger
