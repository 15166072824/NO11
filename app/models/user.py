from app import db
from passlib.hash import pbkdf2_sha256

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey('role.id'), nullable=False)
    
    def set_password(self, password):
        self.password_hash = pbkdf2_sha256.hash(password)
    
    def check_password(self, password):
        return pbkdf2_sha256.verify(password, self.password_hash)
    
    def to_dict(self, hide_sensitive=True):
        data = {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role_id': self.role_id
        }
        if not hide_sensitive:
            data['password_hash'] = self.password_hash
        return data
