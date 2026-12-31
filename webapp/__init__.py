
import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from sqlalchemy.engine import URL


# Initialise SQLAlchemy
db = SQLAlchemy()


def create_app():
    # help look for templates and static files in the parent directory
    app = Flask(
    __name__,
    template_folder="../templates",
    static_folder="../static"
)
    # Flask configuration
    app.config["SECRET_KEY"] = os.environ.get(
        "FLASK_SECRET_KEY",
        "change-this-secret-key"
    )

    # SQL Server connection
    odbc_connection = os.environ.get(
        "SQLSERVER_ODBC_CONNECTION_STRING"
    )

#currently raises this prob bec i dont have odbc connection yet
    if not odbc_connection:
        raise RuntimeError(
            "SQLSERVER_ODBC_CONNECTION_STRING is not configured."
        )

    app.config["SQLALCHEMY_DATABASE_URI"] = URL.create(
        "mssql+pyodbc",
        query={"odbc_connect": odbc_connection}
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # Connect database to Flask
    db.init_app(app)

    # Register authentication blueprint
    from .auth import auth
    app.register_blueprint(auth)

    # to register admin blueprint
    from .admin import admin
    app.register_blueprint(admin)
    
    # Import database models
    from .models import User

    # Configure Flask-Login
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access this page."

    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    return app
