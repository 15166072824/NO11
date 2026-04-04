import pytest
from app import app, db

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.drop_all()

def test_register(client):
    resp = client.post('/register', json={'username': 'test', 'password': 'test123'})
    assert resp.status_code == 201

def test_login(client):
    client.post('/register', json={'username': 'test', 'password': 'test123'})
    resp = client.post('/login', json={'username': 'test', 'password': 'test123'})
    assert resp.status_code == 200
    assert 'access_token' in resp.json

def test_protected_route(client):
    resp = client.post('/login', json={'username': 'admin', 'password': 'admin123'})
    token = resp.json['access_token']
    resp = client.get('/products', headers={'Authorization': f'Bearer {token}'})
    assert resp.status_code == 200

def test_health(client):
    resp = client.get('/health')
    assert resp.status_code == 200
    assert resp.json['status'] == 'healthy'
