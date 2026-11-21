import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.ext.automap import automap_base

# Load environment variables from the project's .env file.
load_dotenv()

# ==================================
# DATABASE 1: FORMULA 1
# ==================================

f1_url = URL.create(
    drivername='mysql+pymysql',
    username='root',
    password=os.getenv('MYSQL_PASSWORD'),
    host='localhost',
    port=3306,
    database='formula1'
)

f1_engine = create_engine(f1_url)

F1Base = automap_base()
F1Base.prepare(autoload_with=f1_engine)

f1_tables = F1Base.classes

# ==================================
# DATABASE 2: STARS DATA
# ==================================

stars_url = URL.create(
    drivername='postgresql+psycopg',
    username='postgres',
    password=os.getenv('POSTGRES_PASSWORD'),
    host='localhost',
    port=5432,
    database='astronomy_db'
)

stars_engine = create_engine(stars_url)

StarBase = automap_base()
StarBase.prepare(autoload_with=stars_engine)

stars_tables = StarBase.classes