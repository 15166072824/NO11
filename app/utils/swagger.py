from flasgger import Swagger
from app import app

# 配置Swagger
template = {
    "swagger": "2.0",
    "info": {
        "title": "Flask Microservice API",
        "description": "基于Flask的后端微服务API系统",
        "version": "1.0.0"
    },
    "securityDefinitions": {
        "Bearer": {
            "type": "apiKey",
            "name": "Authorization",
            "in": "header",
            "description": "JWT Token格式: Bearer {token}"
        }
    },
    "security": [
        {
            "Bearer": []
        }
    ]
}

swagger = Swagger(app, template=template)
