import os
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask
from flask_cors import CORS
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

from config import Config


app = Flask(__name__)
app.config.from_object(Config)
db = SQLAlchemy(app)
migrate = Migrate(app, db)
login = LoginManager(app)
login.login_view = "login"
login.login_message_category = "ignore"

CORS(
    app,
    resources={
        r"/static/*": {
            "origins": ["https://pcapital.es"],
            "methods": ["GET"],
            "allow_headers": ["Content-Type"],
        }
    },
)
if not app.debug:
    file_handler = RotatingFileHandler(
        os.path.join(Config.LOGS_DIR, "app.log"),
        maxBytes=10_240,
        backupCount=10,
    )
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]"
        )
    )
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info("App startup")


from app import errors, models, routes
