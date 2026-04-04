# Flask 微服务 API 系统

## 功能特性

- **JWT 认证**: 访问令牌 + 刷新令牌
- **RBAC 权限控制**: admin/user/guest 三级权限
- **接口防刷**: 100次/分钟限制
- **请求签名**: HMAC-SHA256 签名验证
- **操作日志**: 自动记录所有请求
- **数据库事务**: 原子操作保障数据一致性
- **分页查询**: 支持搜索和过滤
- **异步任务**: Celery + Redis
- **文件上传**: 支持 UUID 命名
- **邮件发送**: 异步发送邮件
- **并发锁**: 分布式锁支持
- **全局错误处理**: 统一异常处理
- **服务监控**: 指标和健康检查

## 快速开始

### 安装依赖
```bash
pip install -r requirements.txt
```

### 启动服务
```bash
python app.py
```

### 默认账号
- 用户名: `admin`
- 密码: `admin123`

## API 接口

### 认证接口
- `POST /register` - 用户注册
- `POST /login` - 用户登录
- `POST /refresh` - 刷新令牌

### 用户管理
- `GET /users` - 用户列表 (分页)

### 商品管理
- `GET /products` - 商品列表 (分页/搜索)
- `POST /products` - 创建商品 (需管理员权限)

### 订单管理
- `POST /orders` - 创建订单

### 其他接口
- `POST /upload` - 文件上传
- `POST /send-email` - 发送邮件
- `POST /concurrent` - 并发测试
- `GET /metrics` - 服务指标
- `GET /health` - 健康检查

## 测试
```bash
pytest test_api.py -v
```
