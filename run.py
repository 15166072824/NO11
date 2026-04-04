from app import app, db
from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission

if __name__ == '__main__':
    # 创建数据库表
    with app.app_context():
        db.create_all()
        
        # 检查是否已有角色和权限数据
        if Role.query.count() == 0:
            # 创建默认权限
            permissions = [
                Permission(name='user:read', description='读取用户信息'),
                Permission(name='user:create', description='创建用户'),
                Permission(name='user:update', description='更新用户信息'),
                Permission(name='user:delete', description='删除用户'),
                Permission(name='role:read', description='读取角色信息'),
                Permission(name='role:create', description='创建角色'),
                Permission(name='role:update', description='更新角色信息'),
                Permission(name='role:delete', description='删除角色'),
                Permission(name='permission:read', description='读取权限信息'),
                Permission(name='permission:create', description='创建权限'),
                Permission(name='permission:update', description='更新权限信息'),
                Permission(name='permission:delete', description='删除权限')
            ]
            db.session.add_all(permissions)
            db.session.commit()
            
            # 创建默认角色
            admin_role = Role(name='admin', description='管理员')
            user_role = Role(name='user', description='普通用户')
            
            # 为管理员角色分配所有权限
            for perm in permissions:
                admin_role.permissions.append(perm)
            
            # 为普通用户分配基本权限
            user_role.permissions.append(permissions[0])  # user:read
            
            db.session.add(admin_role)
            db.session.add(user_role)
            db.session.commit()
            
            # 创建默认管理员用户
            admin_user = User(
                username='admin',
                email='admin@example.com',
                role_id=admin_role.id
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            db.session.commit()
            
            print('初始化数据成功')
    
    app.run(debug=True, host='0.0.0.0', port=5000)
