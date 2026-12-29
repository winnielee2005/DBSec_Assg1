from flask import Flask, render_template
from routes.staff import staff_bp

app = Flask(__name__)
app.secret_key = "dev-secret-change-in-prod"
app.register_blueprint(staff_bp)


@app.route("/")
def dashboard():
    return render_template("base.html")


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/register")
def register():
    return render_template("register.html")


@app.route("/logout")
def logout():
    return render_template("logout.html")


if __name__ == "__main__":
    app.run(debug=True)
