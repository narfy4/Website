from app import db, login_manager
from app import bcrypt
from flask_login import UserMixin

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# User class for modeling the User db table
class User(db.Model, UserMixin):
    __bind_key__ = "stars"
    __tablename__ = "Users"

    # User attributes
    id = db.Column(db.Integer(), primary_key=True)
    first_name = db.Column(db.String(length=15))
    last_name = db.Column(db.String(length=15))
    username = db.Column(db.String(length=15), nullable = False, unique= True)
    email_address = db.Column(db.String(length=50), nullable=False, unique=True)
    password_hash = db.Column(db.String(length=60), nullable=False)

    # dunder for readable object printing
    def __repr__(self):
        return f'User: [ID: {self.id} Username: {self.username}]'

    # create property named password for hashing convenience 
    @property
    def password(self):
        raise AttributeError("Password is write-only.")

    # setter for password
    # lets us use user.password = plaintext to automatically hash before storage
    @password.setter
    def password(self, plaintext_password):
        self.password_hash = bcrypt.generate_password_hash(plaintext_password).decode('utf-8')

    # checks provided password against stored hash for authentication
    def check_password(self, attempted_password):
        return bcrypt.check_password_hash(self.password_hash, attempted_password)