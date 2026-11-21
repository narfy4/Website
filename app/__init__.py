import os

from dotenv import load_dotenv
from sqlalchemy.engine import URL

from flask import Flask

from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager

load_dotenv()

app = Flask(__name__)

# ==================================
# DATABASE 1: FORMULA 1 (MYSQL)
# ==================================

app.config['SQLALCHEMY_DATABASE_URI'] = URL.create(
    drivername='mysql+pymysql',
    username='root',
    password=os.getenv('MYSQL_PASSWORD'),
    host='localhost',
    port=3306,
    database='formula1'
)

# ==================================
# DATABASE 2: ASTRONOMY (POSTGRESQL)
# ==================================

app.config['SQLALCHEMY_BINDS'] = {
    'stars': URL.create(
        drivername='postgresql+psycopg',
        username='postgres',
        password=os.getenv('POSTGRES_PASSWORD'),
        host='localhost',
        port=5432,
        database='astronomy_db'
    )
}

# ==================================
# FLASK CONFIGURATION
# ==================================

app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET_KEY')

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)

from app import routes