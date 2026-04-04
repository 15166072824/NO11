from flask import Flask, request, jsonify, g
from flask_jwt_extended import (JWTManager, create_access_token, 
    create_refresh_token, jwt_required, get_jwt_identity, get_jwt)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from celery import Celery
from functools import wraps
from datetime import datetime, timedelta
import hashlib
import hmac
import uuid
import threading
import time
import json
import re

app = Flask(__name__)
app.config.update(
    SECRET_KEY='supersecretkey',
    JWT_SECRET_KEY='jwtsecretkey',
    JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=30),
    JWT_REFRESH_TOKEN_EXPIRES=timedelta(days=7),
    SQLALCHEMY_DATABASE_URI='sqlite:///app.db',
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    RATELIMIT_DEFAULT='100/minute',
    MAIL_SERVER='smtp.gmail.com',
    MAIL_PORT=587,
    MAIL_USE_TLS=True,
    MAIL_USERNAME='your-email@gmail.com',
    MAIL_PASSWORD='your-password',
    CELERY_BROKER_URL='redis://localhost:6379/0',
    CELERY_RESULT_BACKEND='redis://localhost:6379/0'
)

jwt = JWTManager(app)
db = SQLAlchemy(app)
limiter = Limiter(get_remote_address, app=app)
mail = Mail(app)
celery = Celery(app.name, broker=app.config['CELERY_BROKER_URL'])
celery.conf.update(app.config)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), default='user')
    email = db.Column(db.String(120))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'))
    quantity = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    action = db.Column(db.String(100))
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

ROLES = {
    'admin': ['read', 'write', 'delete', 'manage_users', 'manage_products'],
    'user': ['read', 'write'],
    'guest': ['read']
}

def role_required(permission):
    def decorator(f):
        @wraps(f)
        @jwt_required()
        def decorated_function(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            if not user:
                return jsonify({'msg': 'User not found'}), 404
            if permission not in ROLES.get(user.role, []):
                return jsonify({'msg': 'Permission denied'}), 403
            g.user = user
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def sign_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        data = request.get_json() or {}
        timestamp = request.headers.get('X-Timestamp')
        signature = request.headers.get('X-Signature')
        if not timestamp or not signature:
            return jsonify({'msg': 'Missing signature'}), 401
        if abs(time.time() - float(timestamp)) > 300:
            return jsonify({'msg': 'Signature expired'}), 401
        secret = app.config['SECRET_KEY']
        expected = hmac.new(secret.encode(), json.dumps(data, sort_keys=True).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return jsonify({'msg': 'Invalid signature'}), 401
        return f(*args, **kwargs)
    return decorated_function

def audit_log(action, details=None):
    log = AuditLog(
        user_id=get_jwt_identity() if hasattr(g, 'user') else None,
        action=action,
        details=details,
        ip_address=request.remote_addr
    )
    db.session.add(log)
    db.session.commit()

def mask_sensitive(data):
    if isinstance(data, dict):
        return {k: mask_sensitive(v) for k, v in data.items() if k not in ['password', 'secret']}
    return data

@app.errorhandler(Exception)
def handle_exception(e):
    return jsonify({'msg': str(e)}), 500

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'msg': 'Username exists'}), 400
    user = User(
        username=data['username'],
        password=hashlib.sha256(data['password'].encode()).hexdigest(),
        email=data.get('email'),
        role=data.get('role', 'user')
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({'msg': 'Registered successfully'}), 201

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    user = User.query.filter_by(username=data['username']).first()
    if not user or user.password != hashlib.sha256(data['password'].encode()).hexdigest():
        return jsonify({'msg': 'Invalid credentials'}), 401
    access = create_access_token(identity=user.id)
    refresh = create_refresh_token(identity=user.id)
    audit_log('login', {'username': user.username})
    return jsonify(access_token=access, refresh_token=refresh)

@app.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    user_id = get_jwt_identity()
    return jsonify(access_token=create_access_token(identity=user_id))

@app.route('/users', methods=['GET'])
@jwt_required()
def get_users():
    page = request.args.get('page', 1, type=int)
    size = request.args.get('size', 10, type=int)
    search = request.args.get('search', '')
    query = User.query.filter(User.username.like(f'%{search}%'))
    users = query.paginate(page=page, per_page=size)
    return jsonify({
        'items': [{'id': u.id, 'username': u.username, 'role': u.role} for u in users.items],
        'total': users.total, 'page': page, 'size': size
    })

@app.route('/products', methods=['GET'])
@role_required('read')
def get_products():
    page = request.args.get('page', 1, type=int)
    size = request.args.get('size', 10, type=int)
    query = Product.query
    if request.args.get('min_price'):
        query = query.filter(Product.price >= float(request.args.get('min_price')))
    if request.args.get('max_price'):
        query = query.filter(Product.price <= float(request.args.get('max_price')))
    products = query.paginate(page=page, per_page=size)
    return jsonify({
        'items': [{'id': p.id, 'name': p.name, 'price': p.price, 'stock': p.stock} for p in products.items],
        'total': products.total, 'page': page, 'size': size
    })

@app.route('/products', methods=['POST'])
@role_required('manage_products')
def create_product():
    data = request.get_json()
    product = Product(name=data['name'], price=data['price'], stock=data.get('stock', 0))
    db.session.add(product)
    db.session.commit()
    audit_log('create_product', {'product_id': product.id})
    return jsonify({'msg': 'Created', 'id': product.id}), 201

@app.route('/orders', methods=['POST'])
@role_required('write')
def create_order():
    data = request.get_json()
    product = Product.query.get(data['product_id'])
    if not product or product.stock < data['quantity']:
        return jsonify({'msg': 'Insufficient stock'}), 400
    try:
        product.stock -= data['quantity']
        order = Order(user_id=g.user.id, product_id=data['product_id'], quantity=data['quantity'])
        db.session.add(order)
        db.session.commit()
        audit_log('create_order', {'order_id': order.id})
        return jsonify({'msg': 'Created', 'id': order.id}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'msg': str(e)}), 500

@app.route('/upload', methods=['POST'])
@role_required('write')
def upload_file():
    if 'file' not in request.files:
        return jsonify({'msg': 'No file'}), 400
    file = request.files['file']
    filename = str(uuid.uuid4()) + '.' + file.filename.rsplit('.', 1)[-1]
    file.save(f'uploads/{filename}')
    return jsonify({'msg': 'Uploaded', 'filename': filename})

@celery.task
def send_email_task(to, subject, body):
    msg = Message(subject, recipients=[to], body=body)
    mail.send(msg)

@app.route('/send-email', methods=['POST'])
@role_required('write')
def send_email():
    data = request.get_json()
    send_email_task.delay(data['to'], data['subject'], data['body'])
    return jsonify({'msg': 'Email queued'})

locks = {}

@app.route('/concurrent', methods=['POST'])
def concurrent_operation():
    key = request.get_json().get('key', 'default')
    if key not in locks:
        locks[key] = threading.Lock()
    with locks[key]:
        time.sleep(1)
        return jsonify({'msg': 'Operation completed'})

@app.route('/metrics', methods=['GET'])
def metrics():
    return jsonify({
        'users': User.query.count(),
        'products': Product.query.count(),
        'orders': Order.query.count(),
        'logs': AuditLog.query.count()
    })

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'timestamp': datetime.utcnow()})

@app.after_request
def after_request(response):
    audit_log('request', {'path': request.path, 'method': request.method, 'status': response.status_code})
    return response

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', password=hashlib.sha256('admin123'.encode()).hexdigest(), role='admin')
        db.session.add(admin)
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
