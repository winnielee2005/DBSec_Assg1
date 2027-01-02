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


def _fetch_reservations(cursor, status_filter=None, search_query=None):
    sql = """
        SELECT r.ReservationID, r.BookingRef, c.FullName AS GuestName,
               rm.RoomNumber, rt.TypeName, rt.NightlyRate, rt.MaxGuests,
               rt.Description AS Facilities, rm.Description AS RoomNotes,
               r.CheckInDate, r.CheckOutDate, r.NumGuests,
               r.TotalAmount, r.Status, p.PaymentID, p.Status AS PaymentStatus
        FROM dbo.Reservation r
        JOIN dbo.Customer_Profile c ON r.CustomerID = c.CustomerID
        JOIN dbo.Room rm ON r.RoomID = rm.RoomID
        JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        LEFT JOIN dbo.Payment p ON r.ReservationID = p.ReservationID
        WHERE 1=1
    """
    params = []
    if status_filter:
        sql += " AND r.Status = ?"
        params.append(status_filter)
    if search_query:
        like = f"%{search_query}%"
        sql += " AND (r.BookingRef LIKE ? OR c.FullName LIKE ?)"
        params.extend([like, like])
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
                COUNT(*) AS TotalReservations,
                SUM(CASE WHEN Status = N'Pending' THEN 1 ELSE 0 END) AS PendingReservations,
                SUM(CASE WHEN Status = N'Confirmed' THEN 1 ELSE 0 END) AS ConfirmedReservations,
                SUM(CASE WHEN Status = N'Checked-In' THEN 1 ELSE 0 END) AS CurrentCheckIns,
                SUM(CASE WHEN Status = N'Checked-In' AND CAST(CheckOutDate AS DATE) <= CAST(GETDATE() AS DATE) THEN 1 ELSE 0 END) AS ExpectedCheckOuts
            FROM dbo.Reservation
            """
        )
        counts = cursor.fetchone()
        cursor.execute(
            """
            SELECT
                SUM(CASE WHEN Status = N'Available' THEN 1 ELSE 0 END) AS AvailableRooms,
                SUM(CASE WHEN Status = N'Occupied' THEN 1 ELSE 0 END) AS OccupiedRooms
            FROM dbo.Room
            """
        )
        room_counts = cursor.fetchone()
        cursor.execute("SELECT COUNT(*) FROM dbo.Payment WHERE Status = N'Pending'")
        pending_payments = cursor.fetchone()[0]
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/dashboard.html",
        active_nav="dashboard",
        reservations=reservations,
        total_reservations=counts[0] or 0,
        pending_reservations=counts[1] or 0,
        confirmed_reservations=counts[2] or 0,
        current_checkins=counts[3] or 0,
        expected_checkouts=counts[4] or 0,
        available_rooms=room_counts[0] or 0,
        occupied_rooms=room_counts[1] or 0,
        pending_payments=pending_payments or 0,
        notif_count=notif_count,
    )

@staff_bp.route("/reservations")
@staff_required
def reservations():
    status = request.args.get("status", "").strip()
    search_q = request.args.get("q", "").strip()
    avail_in = request.args.get("avail_in", "").strip()
    avail_out = request.args.get("avail_out", "").strip()
    allowed_statuses = {"Pending", "Confirmed", "Checked-In", "Checked-Out", "Cancelled"}

    available_rooms = []
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        rows = _fetch_reservations(
            cursor,
            status if status in allowed_statuses else None,
            search_q or None,
        )
        if avail_in and avail_out:
            cursor.execute(
                """
                SELECT rm.RoomID, rm.RoomNumber, rt.TypeName, rt.NightlyRate,
                       rt.MaxGuests, rt.Description AS Facilities
                FROM dbo.Room rm
                JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
                WHERE rm.RoomID NOT IN (
                    SELECT r.RoomID
                    FROM dbo.Reservation r
                    WHERE r.Status IN (N'Pending', N'Confirmed', N'Checked-In')
                      AND r.CheckInDate < ? AND r.CheckOutDate > ?
                )
                ORDER BY rm.RoomNumber
                """,
                (avail_out, avail_in),
            )
            available_rooms = cursor.fetchall()
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/reservations.html",
        active_nav="reservations",
        reservations=rows,
        status_filter=status,
        search_q=search_q,
        avail_in=avail_in,
        avail_out=avail_out,
        available_rooms=available_rooms,
        notif_count=notif_count,
    )


@staff_bp.route("/check-in")
@staff_required
def check_in_queue():
    q = (request.args.get("q") or "").strip()
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        sql = """
            SELECT
                r.ReservationID,
                r.BookingRef,
                c.FullName AS GuestName,
                c.Email AS Email,
                rm.RoomNumber,
                rt.TypeName,
                r.CheckInDate,
                r.CheckOutDate,
                r.ActualCheckIn,
                r.Status
            FROM dbo.Reservation r
            JOIN dbo.Customer_Profile c ON r.CustomerID = c.CustomerID
            JOIN dbo.Room rm ON r.RoomID = rm.RoomID
            JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
            WHERE r.Status IN (N'Confirmed', N'Pending', N'Cancelled')
        """
        params = []
        if q:
            sql += " AND (r.BookingRef LIKE ? OR c.FullName LIKE ?)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q])
        sql += " ORDER BY CASE r.Status WHEN N'Confirmed' THEN 0 WHEN N'Pending' THEN 1 ELSE 2 END, r.CheckInDate ASC, r.ReservationID DESC"

        cursor.execute(sql, params)  # <-- keep this here!
        rows = cursor.fetchall()
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/check_in.html",
        active_nav="check_in",
        reservations=rows,
        q=q,
        notif_count=notif_count,
    )


@staff_bp.route("/check-out")
@staff_required
def check_out_queue():
    q = (request.args.get("q") or "").strip()
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        sql = """
            SELECT
                r.ReservationID,
                r.BookingRef,
                c.FullName AS GuestName,
                rm.RoomNumber,
                rt.TypeName,
                r.CheckInDate,
                r.CheckOutDate,
                r.ActualCheckIn,
                r.ActualCheckOut,
                r.TotalAmount,
                p.Status AS PaymentStatus
            FROM dbo.Reservation r
            JOIN dbo.Customer_Profile c ON r.CustomerID = c.CustomerID
            JOIN dbo.Room rm ON r.RoomID = rm.RoomID
            JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
            LEFT JOIN dbo.Payment p ON r.ReservationID = p.ReservationID
            WHERE r.Status = N'Checked-In'
        """
        params = []
        if q:
            sql += " AND (r.BookingRef LIKE ? OR c.FullName LIKE ?)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q])
        sql += " ORDER BY r.CheckOutDate ASC, r.ReservationID DESC"

        cursor.execute(sql, params)  # <-- keep this here!
        rows = cursor.fetchall()
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/check_out.html",
        active_nav="check_out",
        reservations=rows,
        q=q,
        notif_count=notif_count,
    )

@staff_bp.route("/payments")
@staff_required
def payments():
    q = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "").strip()
    allowed_statuses = {"Pending", "Paid", "Refunded"}

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        sql = """
            SELECT p.PaymentID, p.ReservationID, r.BookingRef, c.FullName AS GuestName,
                   p.Amount, p.Method, p.Status, p.PaidAt
            FROM dbo.Payment p
            JOIN dbo.Reservation r ON p.ReservationID = r.ReservationID
            JOIN dbo.Customer_Profile c ON r.CustomerID = c.CustomerID
            WHERE 1=1
        """
        params = []
        if status_filter in allowed_statuses:
            sql += " AND p.Status = ?"
            params.append(status_filter)
        if q:
            like = f"%{q}%"
            sql += " AND (r.BookingRef LIKE ? OR c.FullName LIKE ?)"
            params.extend([like, like])
        sql += " ORDER BY p.PaymentID DESC"

        cursor.execute(sql, params)
        rows = cursor.fetchall()
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/payments.html",
        active_nav="payments",
        payments=rows,
        q=q,
        status_filter=status_filter,
        notif_count=notif_count,
    )


@staff_bp.route("/guests")
@staff_required
def guests():
    q = (request.args.get("q") or "").strip()
    history_id = request.args.get("history", type=int)

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        sql = """
            SELECT c.CustomerID, c.FullName, c.Email, c.Phone, u.Username,
                   COUNT(r.ReservationID) AS TotalBookings
            FROM dbo.Customer_Profile c
            JOIN dbo.Users u ON c.UserID = u.UserID
            LEFT JOIN dbo.Reservation r ON c.CustomerID = r.CustomerID
            WHERE 1=1
        """
        params = []
        if q:
            like = f"%{q}%"
            sql += " AND (c.FullName LIKE ? OR c.Email LIKE ? OR u.Username LIKE ?)"
            params.extend([like, like, like])
        sql += """
            GROUP BY c.CustomerID, c.FullName, c.Email, c.Phone, u.Username
            ORDER BY c.FullName
        """
        cursor.execute(sql, params)
        rows = cursor.fetchall()

        selected_guest = None
        history_rows = []
        if history_id:
            cursor.execute(
                "SELECT CustomerID, FullName, Email, Phone FROM dbo.Customer_Profile WHERE CustomerID = ?",
                (history_id,),
            )
            selected_guest = cursor.fetchone()
            if selected_guest:
                cursor.execute(
                    """
                    SELECT r.ReservationID, r.BookingRef, rm.RoomNumber, rt.TypeName,
                           r.CheckInDate, r.CheckOutDate, r.TotalAmount, r.Status
                    FROM dbo.Reservation r
                    JOIN dbo.Room rm ON r.RoomID = rm.RoomID
                    JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
                    WHERE r.CustomerID = ?
                    ORDER BY r.CheckInDate DESC, r.ReservationID DESC
                    """,
                    (history_id,),
                )
                history_rows = cursor.fetchall()

        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/guests.html",
        active_nav="guests",
        guests=rows,
        q=q,
        selected_guest=selected_guest,
        history_rows=history_rows,
        notif_count=notif_count,
    )

@staff_bp.route("/guests/<int:customer_id>/edit", methods=["POST"])
@staff_required
def edit_guest(customer_id):
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip()
    phone = (request.form.get("phone") or "").strip()

    if not full_name or not email:
        flash("Full Name and Email are required.", "danger")
        return redirect(url_for("staff.guests", history=customer_id))

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE dbo.Customer_Profile
            SET FullName = ?, Email = ?, Phone = ?
            WHERE CustomerID = ?
            """,
            (full_name, email, phone, customer_id),
        )
        log_audit(
            cursor,
            "STAFF_EDIT_GUEST",
            "Customer_Profile",
            customer_id,
            f"Updated guest #{customer_id} ({full_name}, {email})",
        )
        conn.commit()
    finally:
        conn.close()

    flash("Customer details updated.", "success")
    return redirect(url_for("staff.guests", history=customer_id))

@staff_bp.route("/reservations/<int:reservation_id>")
@staff_required
def reservation_detail(reservation_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT r.ReservationID, r.BookingRef, r.CheckInDate, r.CheckOutDate,
                   r.NumGuests, r.TotalAmount, r.Status,
                   r.ActualCheckIn, r.ActualCheckOut,
                   c.CustomerID, c.FullName AS GuestName, c.Email, c.Phone,
                   rm.RoomID, rm.RoomNumber, rm.FloorNo, rm.Status AS RoomStatus,
                   rm.Description AS RoomNotes,
                   rt.TypeName, rt.NightlyRate, rt.MaxGuests, rt.BedType,
                   rt.Description AS Facilities,
                   p.PaymentID, p.Amount AS PaidAmount, p.Method AS PaymentMethod,
                   p.Status AS PaymentStatus, p.PaidAt
            FROM dbo.Reservation r
            JOIN dbo.Customer_Profile c ON r.CustomerID = c.CustomerID
            JOIN dbo.Room rm ON r.RoomID = rm.RoomID
            JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
            LEFT JOIN dbo.Payment p ON r.ReservationID = p.ReservationID
            WHERE r.ReservationID = ?
            """,
            (reservation_id,),
        )
        booking = cursor.fetchone()
        if not booking:
            flash("Reservation not found.", "warning")
            return redirect(url_for("staff.reservations"))

        cursor.execute(
            """
            SELECT rm.RoomID, rm.RoomNumber, rt.TypeName, rt.NightlyRate
            FROM dbo.Room rm
            JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
            ORDER BY rm.RoomNumber
            """
        )
        rooms = cursor.fetchall()
        notif_count = _pending_notification_count(cursor)
    finally:
        conn.close()

    return render_template(
        "staff/reservation_detail.html",
        active_nav="reservations",
        booking=booking,
        rooms=rooms,
        notif_count=notif_count,
    )

@staff_bp.route("/reservations/<int:reservation_id>/confirm", methods=["POST"])
@staff_required
def confirm_reservation(reservation_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT BookingRef, Status FROM dbo.Reservation WHERE ReservationID = ?",
            (reservation_id,),
        )
        row = cursor.fetchone()
        if not row or row.Status != "Pending":
            flash("Only Pending reservations can be confirmed.", "warning")
            return redirect(url_for("staff.reservations"))

        cursor.execute(
            "UPDATE dbo.Reservation SET Status = N'Confirmed' WHERE ReservationID = ?",
            (reservation_id,),
        )
        log_audit(cursor, "STAFF_CONFIRM_RES", "Reservation", reservation_id, f"Confirmed {row.BookingRef}")
        conn.commit()
    finally:
        conn.close()

    flash(f"Reservation {row.BookingRef} confirmed.", "success")
    return redirect(url_for("staff.reservations"))


@staff_bp.route("/reservations/<int:reservation_id>/cancel", methods=["POST"])
@staff_required
def cancel_reservation(reservation_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT RoomID, BookingRef, Status FROM dbo.Reservation WHERE ReservationID = ?",
            (reservation_id,),
        )
        row = cursor.fetchone()
        if not row or row.Status in ("Checked-Out", "Cancelled"):
            flash("This reservation cannot be cancelled.", "warning")
            return redirect(url_for("staff.reservations"))

        cursor.execute(
            "UPDATE dbo.Reservation SET Status = N'Cancelled' WHERE ReservationID = ?",
            (reservation_id,),
        )
        if row.Status == "Checked-In":
            cursor.execute("UPDATE dbo.Room SET Status = N'Available' WHERE RoomID = ?", (row.RoomID,))
        log_audit(cursor, "STAFF_CANCEL_RES", "Reservation", reservation_id, f"Cancelled {row.BookingRef}")
        conn.commit()
    finally:
        conn.close()

    flash(f"Reservation {row.BookingRef} cancelled.", "success")
    return redirect(url_for("staff.reservations"))


@staff_bp.route("/reservations/<int:reservation_id>/edit", methods=["POST"])
@staff_required
def edit_reservation(reservation_id):
    new_room_id = request.form.get("room_id", type=int)
    new_in = request.form.get("check_in_date", "").strip()
    new_out = request.form.get("check_out_date", "").strip()
    new_guests = request.form.get("num_guests", type=int)

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT BookingRef, Status FROM dbo.Reservation WHERE ReservationID = ?",
            (reservation_id,),
        )
        row = cursor.fetchone()
        if not row or row.Status in ("Checked-Out", "Cancelled"):
            flash("Cannot modify a Checked-Out or Cancelled reservation.", "warning")
            return redirect(url_for("staff.reservation_detail", reservation_id=reservation_id))

        cursor.execute(
            """
            SELECT rt.NightlyRate, rt.MaxGuests
            FROM dbo.Room rm
            JOIN dbo.Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
            WHERE rm.RoomID = ?
            """,
            (new_room_id,),
        )
        room_info = cursor.fetchone()
        if not room_info:
            flash("Selected room not found.", "warning")
            return redirect(url_for("staff.reservation_detail", reservation_id=reservation_id))

        from datetime import date
        d_in = date.fromisoformat(new_in)
        d_out = date.fromisoformat(new_out)
        nights = (d_out - d_in).days
        if nights <= 0:
            flash("Check-out date must be after check-in date.", "warning")
            return redirect(url_for("staff.reservation_detail", reservation_id=reservation_id))

        total = float(room_info.NightlyRate) * nights
        cursor.execute(
            """
            UPDATE dbo.Reservation
            SET RoomID = ?, CheckInDate = ?, CheckOutDate = ?, NumGuests = ?, TotalAmount = ?
            WHERE ReservationID = ?
            """,
            (new_room_id, new_in, new_out, new_guests or 1, total, reservation_id),
        )
        log_audit(
            cursor,
            "STAFF_EDIT_RES",
            "Reservation",
            reservation_id,
            f"Updated {row.BookingRef} (RoomID={new_room_id}, {new_in} to {new_out}, Guests={new_guests}, Total={total:.2f})",
        )
        conn.commit()
    finally:
        conn.close()

    flash(f"Reservation {row.BookingRef} updated.", "success")
    return redirect(url_for("staff.reservation_detail", reservation_id=reservation_id))

@staff_bp.route("/check-in/<int:reservation_id>", methods=["POST"])
@staff_required
def check_in(reservation_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT RoomID, BookingRef, Status FROM dbo.Reservation WHERE ReservationID = ?",
            (reservation_id,),
        )
        row = cursor.fetchone()
        if not row:
            flash("Reservation not found.", "warning")
            return redirect(url_for("staff.check_in_queue"))

        room_id, booking_ref, status = row
        if status != "Confirmed":
            flash(
                f"Cannot check in booking {booking_ref} (status: {status}). Only Confirmed reservations can be checked in.",
                "danger",
            )
            return redirect(url_for("staff.check_in_queue"))

        cursor.execute(
            """
            UPDATE dbo.Reservation
            SET Status = N'Checked-In', ActualCheckIn = GETDATE()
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
            "SELECT RoomID, BookingRef, Status FROM dbo.Reservation WHERE ReservationID = ?",
            (reservation_id,),
        )
        row = cursor.fetchone()
        if not row:
            flash("Reservation not found.", "warning")
            return redirect(url_for("staff.check_out_queue"))

        room_id, booking_ref, status = row
        if status != "Checked-In":
            flash(
                f"Cannot check out booking {booking_ref} (status: {status}). Only Checked-In reservations can be checked out.",
                "danger",
            )
            return redirect(url_for("staff.check_out_queue"))

        cursor.execute(
            """
            UPDATE dbo.Reservation
            SET Status = N'Checked-Out', ActualCheckOut = GETDATE()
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

@staff_bp.route("/payment/<int:payment_id>/update", methods=["POST"])
@staff_required
def update_payment(payment_id):
    new_method = (request.form.get("method") or "").strip()
    new_status = (request.form.get("status") or "").strip()
    allowed_methods = {"Cash", "Card", "Online Transfer"}
    allowed_statuses = {"Pending", "Paid", "Refunded"}

    if new_method not in allowed_methods or new_status not in allowed_statuses:
        flash("Invalid payment method or status.", "danger")
        return redirect(url_for("staff.payments"))

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT Status, PaidAt FROM dbo.Payment WHERE PaymentID = ?",
            (payment_id,),
        )
        existing = cursor.fetchone()
        if not existing:
            flash("Payment record not found.", "warning")
            return redirect(url_for("staff.payments"))

        if new_status == "Paid":
            cursor.execute(
                """
                UPDATE dbo.Payment
                SET Method = ?, Status = N'Paid',
                    PaidAt = COALESCE(PaidAt, GETDATE())
                WHERE PaymentID = ?
                """,
                (new_method, payment_id),
            )
        elif new_status == "Pending":
            cursor.execute(
                """
                UPDATE dbo.Payment
                SET Method = ?, Status = N'Pending', PaidAt = NULL
                WHERE PaymentID = ?
                """,
                (new_method, payment_id),
            )
        else:  # Refunded
            cursor.execute(
                """
                UPDATE dbo.Payment
                SET Method = ?, Status = N'Refunded'
                WHERE PaymentID = ?
                """,
                (new_method, payment_id),
            )

        log_audit(
            cursor,
            "STAFF_PAYMENT_UPDATE",
            "Payment",
            payment_id,
            f"Updated payment #{payment_id}: Method={new_method}, Status={new_status}",
        )
        conn.commit()
    finally:
        conn.close()

    flash(f"Payment #{payment_id} updated ({new_method}, {new_status}).", "success")
    return redirect(url_for("staff.payments"))

@staff_bp.route("/payment/<int:payment_id>/pay", methods=["POST"])
@staff_required
def mark_payment_paid(payment_id):
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE dbo.Payment
            SET Status = N'Paid', PaidAt = GETDATE()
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