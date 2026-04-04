import unittest
from app import app, db
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission

class APITestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app = app.test_client()
        
        with app.app_context():
            db.create_all()
            
            # 创建测试权限
            permissions = [
                Permission(name='user:read', description='读取用户信息'),
                Permission(name='user:create', description='创建用户')
            ]
            db.session.add_all(permissions)
            db.session.commit()
            
            # 创建测试角色
            admin_role = Role(name='admin', description='管理员')
            for perm in permissions:
                admin_role.permissions.append(perm)
            db.session.add(admin_role)
            db.session.commit()
            
            # 创建测试用户
            test_user = User(
                username='test',
                email='test@example.com',
                role_id=admin_role.id
            )
            test_user.set_password('test123')
            db.session.add(test_user)
            db.session.commit()
    
    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()
    
    def test_login(self):
        response = self.app.post('/api/login', json={
            'username': 'test',
            'password': 'test123'
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('access_token', response.json)
    
    def test_get_current_user(self):
        # 先登录获取token
        login_response = self.app.post('/api/login', json={
            'username': 'test',
            'password': 'test123'
        })
        token = login_response.json['access_token']
        
        # 使用token获取用户信息
        response = self.app.get('/api/user/me', headers={
            'Authorization': f'Bearer {token}'
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['username'], 'test')
    
    def test_get_users(self):
        # 先登录获取token
        login_response = self.app.post('/api/login', json={
            'username': 'test',
            'password': 'test123'
        })
        token = login_response.json['access_token']
        
        # 使用token获取用户列表
        response = self.app.get('/api/users', headers={
            'Authorization': f'Bearer {token}'
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn('users', response.json)

if __name__ == '__main__':
    unittest.main()
