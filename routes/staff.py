from functools import wraps
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    current_app,
)
import pyodbc

staff_bp = Blueprint("staff", __name__, url_prefix="/staff")


def get_db_connection():
    conn_str = current_app.config.get(
        "SQL_SERVER_CONN_STR",
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=.\\SQLEXPRESS;"
        "DATABASE=GrandVistaDB;"
        "Trusted_Connection=yes;",
    )
    return pyodbc.connect(conn_str)


def staff_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if session.get("role") not in ("Staff", "Admin"):
            flash("Access denied: Staff privileges required.", "danger")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


def log_audit(cursor, action, entity_name, record_id, details):
    cursor.execute(
        """
        INSERT INTO dbo.Audit_Log (UserID, Action, EntityName, RecordID, Details)
        VALUES (?, ?, ?, ?, ?)
        """,
        (session.get("user_id"), action, entity_name, str(record_id), details),
    )


def _fetch_reservations(cursor, status_filter=None):
    sql = """
        SELECT r.ReservationID, r.BookingRef, c.FullName AS GuestName,
               rm.RoomNumber, rt.TypeName, r.CheckInDate, r.CheckOutDate,
               r.TotalAmount, r.Status, p.PaymentID, p.Status AS PaymentStatus
        FROM dbo.Reservation r
        JOIN dbo.Customer_Profile c ON r.CustomerID = c.CustomerID
        JOIN dbo.Room rm ON r.RoomID = rm.RoomID
        JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        LEFT JOIN dbo.Payment p ON r.ReservationID = p.ReservationID
    """
    params = []
    if status_filter:
        sql += " WHERE r.Status = ?"
        params.append(status_filter)
    sql += " ORDER BY r.CreatedAt DESC"
    cursor.execute(sql, params)
    return cursor.fetchall()


def _pending_notification_count(cursor):
    cursor.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM dbo.Reservation WHERE Status = N'Confirmed')
            + (SELECT COUNT(*) FROM dbo.Payment WHERE Status = N'Pending')
        """
    )
    row = cursor.fetchone()
    return int(row[0] or 0) if row else 0


@staff_bp.route("/")
@staff_required
def dashboard():
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        reservations = _fetch_reservations(cursor)
        cursor.execute(
            """
            SELECT
                SUM(CASE WHEN Status = N'Confirmed' THEN 1 ELSE 0 END) AS PendingCheckIns,
                SUM(CASE WHEN Status = N'Checked-In' THEN 1 ELSE 0 END) AS ActiveStays
            FROM dbo.Reservation
            """
        )
        counts = cursor.fetchone()
        cursor.execute("SELECT COUNT(*) FROM dbo.Payment WHERE Status = N'Pending'")
        pending_payments = cursor.fetchone()[0]
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/dashboard.html",
        active_nav="dashboard",
        reservations=reservations,
        pending_checkins=counts[0] or 0,
        active_stays=counts[1] or 0,
        pending_payments=pending_payments or 0,
        notif_count=notif_count,
    )


@staff_bp.route("/reservations")
@staff_required
def reservations():
    status = request.args.get("status")
    allowed_statuses = {"Pending", "Confirmed", "Checked-In", "Checked-Out", "Cancelled"}
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        rows = _fetch_reservations(cursor, status if status in allowed_statuses else None)
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/reservations.html",
        active_nav="reservations",
        reservations=rows,
        notif_count=notif_count,
    )


@staff_bp.route("/check-in")
@staff_required
def check_in_queue():
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        rows = _fetch_reservations(cursor, "Confirmed")
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/check_in.html",
        active_nav="check_in",
        reservations=rows,
        notif_count=notif_count,
    )


@staff_bp.route("/check-out")
@staff_required
def check_out_queue():
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        rows = _fetch_reservations(cursor, "Checked-In")
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/check_out.html",
        active_nav="check_out",
        reservations=rows,
        notif_count=notif_count,
    )


@staff_bp.route("/payments")
@staff_required
def payments():
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT p.PaymentID, r.BookingRef, c.FullName AS GuestName,
                   p.Amount, p.Method, p.Status, p.PaidAt
            FROM dbo.Payment p
            JOIN dbo.Reservation r ON p.ReservationID = r.ReservationID
            JOIN dbo.Customer_Profile c ON r.CustomerID = c.CustomerID
            ORDER BY p.PaymentID DESC
            """
        )
        rows = cursor.fetchall()
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/payments.html",
        active_nav="payments",
        payments=rows,
        notif_count=notif_count,
    )


@staff_bp.route("/guests")
@staff_required
def guests():
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT c.CustomerID, c.FullName, c.Email, c.Phone, u.Username,
                   COUNT(r.ReservationID) AS TotalBookings
            FROM dbo.Customer_Profile c
            JOIN dbo.Users u ON c.UserID = u.UserID
            LEFT JOIN dbo.Reservation r ON c.CustomerID = r.CustomerID
            GROUP BY c.CustomerID, c.FullName, c.Email, c.Phone, u.Username
            ORDER BY c.FullName
            """
        )
        rows = cursor.fetchall()
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/guests.html",
        active_nav="guests",
        guests=rows,
        notif_count=notif_count,
    )


@staff_bp.route("/check-in/<int:reservation_id>", methods=["POST"])
@staff_required
def check_in(reservation_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT RoomID, BookingRef FROM dbo.Reservation WHERE ReservationID = ?",
            (reservation_id,),
        )
        row = cursor.fetchone()
        if not row:
            flash("Reservation not found.", "warning")
            return redirect(url_for("staff.check_in_queue"))

        room_id, booking_ref = row
        cursor.execute(
            """
            UPDATE dbo.Reservation
            SET Status = N'Checked-In', ActualCheckIn = SYSUTCDATETIME()
            WHERE ReservationID = ?
            """,
            (reservation_id,),
        )
        cursor.execute(
            "UPDATE dbo.Room SET Status = N'Occupied' WHERE RoomID = ?",
            (room_id,),
        )
        log_audit(
            cursor,
            "STAFF_CHECK_IN",
            "Reservation",
            reservation_id,
            f"Checked in booking {booking_ref}",
        )
        conn.commit()
    finally:
        conn.close()

    flash(f"Checked in {booking_ref}.", "success")
    return redirect(url_for("staff.check_in_queue"))


@staff_bp.route("/check-out/<int:reservation_id>", methods=["POST"])
@staff_required
def check_out(reservation_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT RoomID, BookingRef FROM dbo.Reservation WHERE ReservationID = ?",
            (reservation_id,),
        )
        row = cursor.fetchone()
        if not row:
            flash("Reservation not found.", "warning")
            return redirect(url_for("staff.check_out_queue"))

        room_id, booking_ref = row
        cursor.execute(
            """
            UPDATE dbo.Reservation
            SET Status = N'Checked-Out', ActualCheckOut = SYSUTCDATETIME()
            WHERE ReservationID = ?
            """,
            (reservation_id,),
        )
        cursor.execute(
            "UPDATE dbo.Room SET Status = N'Available' WHERE RoomID = ?",
            (room_id,),
        )
        log_audit(
            cursor,
            "STAFF_CHECK_OUT",
            "Reservation",
            reservation_id,
            f"Checked out booking {booking_ref}",
        )
        conn.commit()
    finally:
        conn.close()

    flash(f"Checked out {booking_ref}.", "success")
    return redirect(url_for("staff.check_out_queue"))


@staff_bp.route("/payment/<int:payment_id>/pay", methods=["POST"])
@staff_required
def mark_payment_paid(payment_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE dbo.Payment
            SET Status = N'Paid', PaidAt = SYSUTCDATETIME()
            WHERE PaymentID = ?
            """,
            (payment_id,),
        )
        log_audit(
            cursor,
            "STAFF_PAYMENT_PAID",
            "Payment",
            payment_id,
            f"Marked payment #{payment_id} as Paid",
        )
        conn.commit()
    finally:
        conn.close()

    flash("Payment marked as Paid.", "success")
    return redirect(url_for("staff.payments"))