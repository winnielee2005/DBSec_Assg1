from getpass import getpass
from werkzeug.security import generate_password_hash

from webapp import create_app, db
from webapp.models import User, Role

app = create_app()

with app.app_context():
    username = input("Admin username: ").strip()
    password = getpass("Admin password: ")

    if len(username) < 3:
        print("Username must be at least 3 characters.")
    elif len(password) < 8:
        print("Password must be at least 8 characters.")
    elif User.query.filter_by(Username=username).first():
        print("This username already exists.")
    else:
        admin_role = Role.query.filter_by(RoleName="Admin").first()

        if admin_role is None:
            print("Admin role not found in the database.")
        else:
            new_admin = User(
                RoleID=admin_role.RoleID,
                Username=username,
                PasswordHash=generate_password_hash(password),
                IsActive=True
            )

            db.session.add(new_admin)
            db.session.commit()

            print("Admin account created successfully!")