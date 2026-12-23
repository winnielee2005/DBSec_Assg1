import uuid
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db_connection

app = Flask(__name__)
app.secret_key = "change-this-to-a-strong-random-secret-key"

# --- Security Helper: Login Required ---
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "customer_id" not in session:
            flash("Please log in to access this page.", "danger")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

# --- Authentication ---
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        email = request.form["email"].strip().lower()
        phone = request.form["phone"].strip()
        password = request.form["password"]

        if not full_name or not email or not phone or len(password) < 6:
            flash("All fields are required and password must be at least 6 characters.", "danger")
            return redirect(url_for("register"))

        pw_hash = generate_password_hash(password)
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO Customer (FullName, Email, Phone, PasswordHash) VALUES (?, ?, ?, ?)",
                (full_name, email, phone, pw_hash)
            )
            conn.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except Exception:
            flash("Email is already registered or an error occurred.", "danger")
        finally:
            conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT CustomerID, FullName, PasswordHash, Role FROM Customer WHERE Email = ?",
            (email,)
        )
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user.PasswordHash, password):
            session["customer_id"] = user.CustomerID
            session["customer_name"] = user.FullName
            session["role"] = user.Role
            flash(f"Welcome back, {user.FullName}!", "success")
            return redirect(url_for("home"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

# --- 1. Home Page ---
@app.route("/")
@login_required
def home():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM Room_Type")
    room_types = cursor.fetchall()

    cursor.execute("""
        SELECT TOP 3 r.BookingRef, rm.RoomNumber, rt.TypeName, r.CheckInDate, r.CheckOutDate, r.Status
        FROM Reservation r
        JOIN Room rm ON r.RoomID = rm.RoomID
        JOIN Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        WHERE r.CustomerID = ? AND r.CheckInDate >= CAST(GETDATE() AS DATE) AND r.Status <> 'Cancelled'
        ORDER BY r.CheckInDate ASC
    """, (session["customer_id"],))
    upcoming = cursor.fetchall()
    conn.close()
    return render_template("home.html", room_types=room_types, upcoming=upcoming)

# --- 2. Room Browsing ---
@app.route("/rooms")
@login_required
def rooms():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT rm.RoomID, rm.RoomNumber, rm.Floor, rm.RoomStatus,
               rt.TypeName, rt.PricePerNight, rt.MaxGuests, rt.BedType,
               rt.Facilities, rt.Description, rt.ImageURL
        FROM Room rm
        JOIN Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        WHERE rm.RoomStatus <> 'Maintenance'
    """)
    room_list = cursor.fetchall()
    conn.close()
    return render_template("rooms.html", rooms=room_list)

# --- 3. Room Details ---
@app.route("/room/<int:room_id>")
@login_required
def room_details(room_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT rm.RoomID, rm.RoomNumber, rm.Floor, rm.RoomStatus,
               rt.TypeName, rt.PricePerNight, rt.MaxGuests, rt.BedType,
               rt.Facilities, rt.Description, rt.ImageURL
        FROM Room rm
        JOIN Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        WHERE rm.RoomID = ?
    """, (room_id,))
    room = cursor.fetchone()
    conn.close()
    if not room:
        flash("Room not found.", "danger")
        return redirect(url_for("rooms"))
    return render_template("room_details.html", room=room)

# --- 4. Booking Page ---
@app.route("/book/<int:room_id>", methods=["GET", "POST"])
@login_required
def book(room_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT rm.RoomID, rm.RoomNumber, rt.TypeName, rt.PricePerNight, rt.MaxGuests
        FROM Room rm
        JOIN Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        WHERE rm.RoomID = ?
    """, (room_id,))
    room = cursor.fetchone()

    if not room:
        conn.close()
        flash("Room not found.", "danger")
        return redirect(url_for("rooms"))

    if request.method == "POST":
        check_in_str = request.form["check_in"]
        check_out_str = request.form["check_out"]
        num_guests = int(request.form["num_guests"])

        check_in = datetime.strptime(check_in_str, "%Y-%m-%d").date()
        check_out = datetime.strptime(check_out_str, "%Y-%m-%d").date()

        # Validation: Dates & Guest Capacity
        if check_in >= check_out:
            flash("Invalid booking: Check-out date must be after check-in date.", "danger")
            conn.close()
            return redirect(url_for("book", room_id=room_id))

        if num_guests < 1 or num_guests > room.MaxGuests:
            flash(f"Invalid booking: Maximum guest capacity is {room.MaxGuests}.", "danger")
            conn.close()
            return redirect(url_for("book", room_id=room_id))

        # Validation: Prevent Overlapping Reservations
        cursor.execute("""
            SELECT COUNT(*) FROM Reservation
            WHERE RoomID = ? AND Status <> 'Cancelled'
              AND (? < CheckOutDate AND ? > CheckInDate)
        """, (room_id, check_in_str, check_out_str))
        overlap_count = cursor.fetchone()[0]

        if overlap_count > 0:
            flash("Invalid booking: This room is already booked for the selected dates.", "danger")
            conn.close()
            return redirect(url_for("book", room_id=room_id))

        num_nights = (check_out - check_in).days
        total_price = num_nights * float(room.PricePerNight)
        booking_ref = "GV-" + uuid.uuid4().hex[:6].upper()

        cursor.execute("""
            INSERT INTO Reservation
            (BookingRef, CustomerID, RoomID, CheckInDate, CheckOutDate, NumGuests, NumNights, TotalPrice, Status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
        """, (booking_ref, session["customer_id"], room_id, check_in_str, check_out_str, num_guests, num_nights, total_price))
        conn.commit()
        conn.close()
        return redirect(url_for("confirmation", booking_ref=booking_ref))

    conn.close()
    return render_template("book.html", room=room)

# --- 5. Booking Confirmation ---
@app.route("/confirmation/<booking_ref>")
@login_required
def confirmation(booking_ref):
    conn = get_db_connection()
    cursor = conn.cursor()
    # Ownership check: Customer can ONLY access their own booking
    cursor.execute("""
        SELECT r.*, rm.RoomNumber, rt.TypeName, c.FullName, c.Email, c.Phone
        FROM Reservation r
        JOIN Room rm ON r.RoomID = rm.RoomID
        JOIN Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        JOIN Customer c ON r.CustomerID = c.CustomerID
        WHERE r.BookingRef = ? AND r.CustomerID = ?
    """, (booking_ref, session["customer_id"]))
    booking = cursor.fetchone()
    conn.close()

    if not booking:
        flash("Access denied: You can only view your own reservations.", "danger")
        return redirect(url_for("my_reservations"))
    return render_template("confirmation.html", booking=booking)

# --- 6. My Reservations ---
@app.route("/my-reservations")
@login_required
def my_reservations():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT r.ReservationID, r.BookingRef, rm.RoomNumber, rt.TypeName,
               r.CheckInDate, r.CheckOutDate, r.TotalPrice, r.Status
        FROM Reservation r
        JOIN Room rm ON r.RoomID = rm.RoomID
        JOIN Room_Type rt ON rm.RoomTypeID = rt.RoomTypeID
        WHERE r.CustomerID = ?
        ORDER BY r.CreatedAt DESC
    """, (session["customer_id"],))
    reservations = cursor.fetchall()
    conn.close()
    return render_template("my_reservations.html", reservations=reservations)

@app.route("/cancel-reservation/<int:res_id>", methods=["POST"])
@login_required
def cancel_reservation(res_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    # Ownership check & eligible status check
    cursor.execute("""
        UPDATE Reservation
        SET Status = 'Cancelled'
        WHERE ReservationID = ? AND CustomerID = ? AND Status = 'Pending'
    """, (res_id, session["customer_id"]))
    conn.commit()
    conn.close()
    flash("Reservation cancelled (if eligible).", "info")
    return redirect(url_for("my_reservations"))

# --- 7. Customer Profile ---
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    conn = get_db_connection()
    cursor = conn.cursor()

    if request.method == "POST":
        action = request.form.get("action")
        if action == "update_info":
            full_name = request.form["full_name"].strip()
            phone = request.form["phone"].strip()
            cursor.execute(
                "UPDATE Customer SET FullName = ?, Phone = ? WHERE CustomerID = ?",
                (full_name, phone, session["customer_id"])
            )
            conn.commit()
            session["customer_name"] = full_name
            flash("Profile updated successfully.", "success")
        elif action == "change_password":
            current_pw = request.form["current_password"]
            new_pw = request.form["new_password"]
            cursor.execute("SELECT PasswordHash FROM Customer WHERE CustomerID = ?", (session["customer_id"],))
            row = cursor.fetchone()
            if row and check_password_hash(row.PasswordHash, current_pw) and len(new_pw) >= 6:
                cursor.execute(
                    "UPDATE Customer SET PasswordHash = ? WHERE CustomerID = ?",
                    (generate_password_hash(new_pw), session["customer_id"])
                )
                conn.commit()
                flash("Password changed securely.", "success")
            else:
                flash("Current password incorrect or new password too short.", "danger")

    cursor.execute("SELECT FullName, Email, Phone FROM Customer WHERE CustomerID = ?", (session["customer_id"],))
    customer = cursor.fetchone()
    conn.close()
    return render_template("profile.html", customer=customer)

if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)