from flask import Flask, render_template, request, redirect, url_for, session, flash
import pyodbc
from werkzeug.security import check_password_hash
from routes.staff import staff_bp

app = Flask(__name__)
app.secret_key = "dev-secret-change-in-prod"
app.config["SQL_SERVER_CONN_STR"] = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=.\\SQLEXPRESS;"
    "DATABASE=GrandVistaDB;"
    "Trusted_Connection=yes;"
)
app.register_blueprint(staff_bp)


def get_db_connection():
    return pyodbc.connect(app.config["SQL_SERVER_CONN_STR"])


@app.route("/")
def dashboard():
    return render_template("base.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT TOP 1 u.UserID, u.Username, u.PasswordHash, r.RoleName
                FROM dbo.Users u
                JOIN dbo.Roles r ON u.RoleID = r.RoleID
                LEFT JOIN dbo.Customer_Profile c ON u.UserID = c.UserID
                WHERE u.Username = ? OR c.Email = ?
                """,
                (identifier, identifier),
            )
            user = cursor.fetchone()
        finally:
            conn.close()

        valid = False
        if user:
            stored_hash = user.PasswordHash
            # Supports real Werkzeug hashes OR local dev placeholder strings from 02_seed.sql
            if stored_hash.startswith(("scrypt:", "pbkdf2:")):
                valid = check_password_hash(stored_hash, password)
            else:
                valid = (password == stored_hash)

        if not valid:
            flash("Invalid username/email or password.", "danger")
            return redirect(url_for("login"))

        session.clear()
        session["user_id"] = user.UserID
        session["username"] = user.Username
        session["role"] = user.RoleName

        if user.RoleName in ("Staff", "Admin"):
            return redirect(url_for("staff.dashboard"))
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/register")
def register():
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return render_template("logout.html")


if __name__ == "__main__":
    app.run(debug=True)
