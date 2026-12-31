import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

#i have yet to create models.py so this will not work yet
from . import db
from .models import User

auth = Blueprint("auth", __name__  )
VALID_ROLES = ("Customer", "Staff", "Admin")

def redirect_by_role(role):
    if role == "Admin":
        return redirect("/admin/dashboard")
    if role == "Staff":
        return redirect("/staff/dashboard")
    return redirect("/")

@auth.route("/")
def index():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role)
    return redirect(url_for("auth.login"))

#login functions with role selection
#try try first
@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        selected_role = request.form.get("role", "").strip()

        if not email or not password or not selected_role:
            flash("Please complete all fields and select your role.", "error")
        elif selected_role not in VALID_ROLES:
            flash("Please select a valid account role.", "error")
        else:
            user = User.query.filter_by(email=email).first()

            if user is None:
                flash("Account not found. Please register first.", "error")
            elif not check_password_hash(user.password, password):
                flash("Incorrect password. Please try again.", "error")
            elif user.role != selected_role:
                flash("The selected role does not match this account. Please select the correct role.", "error")
            else:
                login_user(user, remember=True)
                flash("Welcome back to GrandVista Hotel!", "success")
                return redirect_by_role(user.role)

    return render_template("login.html", user=current_user)

@auth.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        selected_role = request.form.get("role", "").strip()

        if not email or not password or not confirm_password or not selected_role:
            flash("Please complete all fields and select your role.", "error")
        elif selected_role not in VALID_ROLES:
            flash("Please select a valid account role.", "error")
        elif password != confirm_password:
            flash("Passwords do not match.", "error")
        else:
            user = User.query.filter_by(email=email).first()

            if user is not None:
                flash("An account with that email already exists.", "error")
            else:
                hashed_password = generate_password_hash(password)
                new_user = User(email=email, password=hashed_password, role=selected_role)
                db.session.add(new_user)
                db.session.commit()
                login_user(new_user, remember=True)
                flash("Account created successfully!", "success")
                return redirect_by_role(new_user.role)

    return render_template("register.html", user=current_user)

# logic for registrations (+ role selection)
@auth.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        selected_role = request.form.get("role", "").strip()

        #error handling
        #resets the whole page i believe
        errors =[]
        if len(full_name) < 2:
            errors.append("Please enter your full name.")
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")   
        if password != confirm_password:
            errors.append("The passwords do not match.")
        if selected_role not in VALID_ROLES:
            errors.append("Please select a valid account role.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")

        if errors:
            for message in errors:
                flash(message, "error")
        else:
            new_user = User(
                full_name=full_name,
                email=email,
                password=generate_password_hash(password),
                role=selected_role,
            )
            try:
                db.session.add(new_user)
                db.session.commit()
                login_user(new_user, remember=True)
                flash("Account created successfully!", "success")
                return redirect_by_role(new_user.role)
            except IntegrityError:
                db.session.rollback()
                flash("This email is already registered. Please log in.", "error")

    return render_template(
        "register.html",
        user=current_user,
        full_name=request.form.get("full_name", ""),
        email=request.form.get("email", ""),
        role=request.form.get("role", ""),
    )


@auth.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))