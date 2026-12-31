import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash


from . import db
from .models import CustomerProfile, Role, User

auth = Blueprint("auth", __name__  )
VALID_ROLES = ("Customer", "Staff", "Admin")

def redirect_by_role(role):
    if role == "Admin":
        return redirect("/admin/dashboard")
    if role == "Staff":
        return redirect("/staff/dashboard")
    return redirect("/") #customer dashboard

#deleted duplicate index route 

@auth.route("/")
def index():
    if current_user.is_authenticated:
        if current_user.role_name == "Customer":
            return render_template("base.html", user=current_user)
        return redirect_by_role(current_user.role_name)
    return redirect(url_for("auth.login"))

#edit: changed to username auth instead of email
@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect_by_role(current_user.role_name)

#changing to username auth instead of email 
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        selected_role = request.form.get("role", "").strip()

        if not username or not password or not selected_role:
            flash("Please complete all fields and select your role.", "error")
        elif selected_role not in VALID_ROLES:
            flash("Please select a valid account role.", "error")
        else:
            user = (
                User.query
                .join(Role, User.RoleID == Role.RoleID)
                .filter(db.func.lower(User.Username) == username.lower())
                .first()
            )

            if user is None:
                flash("Account not found. Please check your username.", "error")
            elif user.role_name != selected_role:
                flash("The selected role does not match this account.", "error")
            elif not user.IsActive:
                flash("This account is inactive. Please contact the hotel administrator.", "error")
            else:
                try:
                     password_matches = check_password_hash(user.PasswordHash, password)
                except (ValueError, TypeError):
                     password_matches = False
            
                if not password_matches:
                    flash("Incorrect password. Please try again.", "error")
                else:
                    login_user(user, remember=True)
                    flash("Welcome to GrandVista Hotel!", "success")
                    return redirect_by_role(user.role_name)

    return render_template("login.html", user=current_user)

#deleted duplicate register route

# logic for registrations (+ role selection)
# edit: changed to username auth instead of email
@auth.route("/register", methods=["GET", "POST"])
def register():
     if current_user.is_authenticated:
            return redirect_by_role(current_user.role_name)
    
     username = request.form.get("username", "").strip()
     full_name = request.form.get("full_name", "").strip()
     email = request.form.get("email", "").strip().lower()
     phone = request.form.get("phone", "").strip()
     password1 = request.form.get("password1", "")
     password2 = request.form.get("password2", "")

        #error handling
        #resets the whole page i believe
     errors =[]
     
     if len(username) < 3:
               errors.append("Username must be at least 3 characters long.")
   
     if not re.fullmatch(r"[A-Za-z0-9_.-]+", username):
               errors.append("Username can only contain letters, numbers, dots, underscores and hyphens.")
   
     if len(full_name) < 2:
               errors.append("Please enter your full name.")

   #fixed typo error
     if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
               errors.append("Please enter a valid email address.")
   
     if not phone:
               errors.append("Please enter your phone number.")
   
     if len(password1) < 8:
               errors.append("Password must be at least 8 characters long.")
   
     if password1 != password2:
               errors.append("The passwords do not match.")
   
     if User.query.filter(db.func.lower(User.Username) == username.lower()).first():
               errors.append("This username is already taken. Please choose another.")
     if request.method == "POST":
        
           if CustomerProfile.query.filter(
               db.func.lower(CustomerProfile.Email) == email
           ).first():
               errors.append("An account with this email already exists.")
   
           if errors:
               for message in errors:
                   flash(message, "error")
           else:
               customer_role = Role.query.filter_by(RoleName="Customer").first()
   
               if customer_role is None:
                   flash(
                       "The Customer role was not found. Please run the database seed script.",
                       "error"
                   )
               else:
                   new_user = User(
                       RoleID=customer_role.RoleID,
                       Username=username,
                       PasswordHash=generate_password_hash(password1),
                       IsActive=True,
                   )
   
                   try:
                       db.session.add(new_user)
                       db.session.flush()
   
                       new_profile = CustomerProfile(
                           UserID=new_user.UserID,
                           FullName=full_name,
                           Email=email,
                           Phone=phone,
                       )
                       db.session.add(new_profile)
                       db.session.commit()
   
                       login_user(new_user, remember=True)
                       flash("Your GrandVista Hotel account has been created!", "success")
                       return redirect_by_role("Customer")
   
                   except IntegrityError:
                       db.session.rollback()
                       flash(
                           "Your account could not be created because this username or email is already registered.",
                           "error"
                       )
   
     return render_template(
           "register.html",
           user=current_user,
           username=request.form.get("username", ""),
           full_name=request.form.get("full_name", ""),
           email=request.form.get("email", ""),
           phone=request.form.get("phone", ""),
       )
   

@auth.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
