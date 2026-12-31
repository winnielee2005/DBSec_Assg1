
from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user
from sqlalchemy import text

from . import db

admin = Blueprint("admin", __name__, url_prefix="/admin")


# Protect every Admin page
@admin.before_request
@login_required
def check_admin_access():
    if current_user.role_name != "Admin":
        abort(403)


# Shared information for Admin templates
def admin_context():
    return {
        "role": "Admin",
        "current_user_name": current_user.Username,
        "user": current_user
    }


@admin.route("/dashboard")
def dashboard():

    stats = db.session.execute(text("""
        SELECT
            (SELECT COUNT(*) FROM dbo.Room) AS total_rooms,
            (SELECT COUNT(*) FROM dbo.Room
             WHERE Status = 'Available') AS available_rooms,
            (SELECT COUNT(*) FROM dbo.Room
             WHERE Status = 'Occupied') AS occupied_rooms,
            (SELECT COUNT(*) FROM dbo.Reservation) AS total_reservations,
            (SELECT COUNT(*) FROM dbo.Reservation
             WHERE Status = 'Pending') AS pending_reservations,
            (SELECT COUNT(*) FROM dbo.Reservation
             WHERE Status = 'Confirmed') AS confirmed_reservations,
            (SELECT COUNT(*) FROM dbo.Reservation
             WHERE Status = 'Cancelled') AS cancelled_reservations,
            (SELECT COUNT(*) FROM dbo.Customer_Profile) AS total_customers,
            (SELECT COUNT(*) FROM dbo.Staff_Profile) AS total_staff
    """)).mappings().one()

    recent_activities = db.session.execute(text("""
        SELECT TOP 5
            u.Username,
            a.Action,
            a.EntityName,
            a.Details,
            a.CreatedAt
        FROM dbo.Audit_Log a
        LEFT JOIN dbo.Users u ON a.UserID = u.UserID
        ORDER BY a.CreatedAt DESC
    """)).mappings().all()

    return render_template(
        "admin_dashboard.html",
        **admin_context(),
        stats=stats,
        recent_activities=recent_activities
    )


@admin.route("/rooms")
def rooms():
    return render_template("admin_rooms.html", **admin_context())


@admin.route("/reservations")
def reservations():
    return render_template(
        "admin_reservations.html",
        **admin_context()
    )


@admin.route("/customers")
@admin.route("/users")
def users():
    return render_template("admin_users.html", **admin_context())


@admin.route("/reports")
def reports():
    return render_template("admin_reports.html", **admin_context())


@admin.route("/audit-logs")
def audit_logs():
    return render_template(
        "admin_audit_logs.html",
        **admin_context()
    )


@admin.route("/profile")
def profile():
    return render_template("admin_profile.html", **admin_context())


@admin.route("/notifications")
def notifications():
    return render_template(
        "admin_notifications.html",
        **admin_context()
    )
