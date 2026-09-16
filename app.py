from flask import Flask, render_template, request
from database import init_db, add_student, add_organization
import sqlite3

app = Flask(__name__)

# Database initialize
init_db()


# =========================
# HOME PAGE
# =========================
@app.route("/")
def home():
    return render_template("index.html")

# ORGANIZATION SETUP
@app.route("/organization", methods=["GET", "POST"])
def organization():

    if request.method == "POST":

        name = request.form["name"]
        organization_type = request.form["organization_type"]
        code = request.form["code"]
        address = request.form.get("address", "")
        email = request.form.get("email", "")
        phone = request.form.get("phone", "")

        organization_id = add_organization(
            name,
            organization_type,
            code,
            address,
            email,
            phone
        )

        return f"Organization created successfully! ID: {organization_id}"

    return render_template("organization.html")


# =========================

# ORGANIZATION LIST
@app.route("/organizations")
def organizations():

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, organization_type, code
        FROM organizations
        ORDER BY id DESC
    """)

    organizations = cursor.fetchall()

    connection.close()

    return render_template(
        "organizations.html",
        organizations=organizations
    )


# SELECT ORGANIZATION
@app.route("/organization/<int:organization_id>")
def select_organization(organization_id):

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, organization_type, code
        FROM organizations
        WHERE id = ?
    """, (organization_id,))

    organization = cursor.fetchone()

    if organization is None:
        connection.close()
        return "Organization not found!"

    # REAL DASHBOARD STATISTICS

    cursor.execute("""
        SELECT COUNT(*)
        FROM students
        WHERE organization_id = ?
    """, (organization_id,))
    people_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(DISTINCT attendance_records.student_id)
        FROM attendance_records
        JOIN attendance_sessions
            ON attendance_records.session_id = attendance_sessions.id
        WHERE attendance_sessions.organization_id = ?
        AND attendance_sessions.session_date = date('now', 'localtime')
        AND attendance_records.status = 'Present'
    """, (organization_id,))
    present_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance_sessions
        WHERE organization_id = ?
        AND session_date = date('now', 'localtime')
    """, (organization_id,))
    session_count = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM rfid_devices
        WHERE organization_id = ?
    """, (organization_id,))
    device_count = cursor.fetchone()[0]


    # TODAY'S SESSIONS
    cursor.execute("""
        SELECT
            attendance_sessions.id,
            subjects.name,
            attendance_sessions.start_time,
            attendance_sessions.end_time,
            attendance_sessions.session_type,
            attendance_sessions.room
        FROM attendance_sessions
        JOIN subjects
            ON attendance_sessions.subject_id = subjects.id
        WHERE attendance_sessions.organization_id = ?
        AND attendance_sessions.session_date = date('now', 'localtime')
        ORDER BY attendance_sessions.start_time
    """, (organization_id,))

    today_sessions = cursor.fetchall()

    connection.close()

    stats = {
        "people": people_count,
        "present": present_count,
        "sessions": session_count,
        "devices": device_count,
        "today_sessions": today_sessions
    }

    return render_template(
        "organization_dashboard.html",
        organization=organization,
        stats=stats
    )

# STUDENT REGISTRATION# STUDENT REGISTRATION
# =========================
@app.route("/register", methods=["POST"])
def register():
    name = request.form["name"]
    roll_number = request.form["roll_number"]
    department = request.form["department"]
    rfid_uid = request.form["rfid_uid"]

    add_student(name, roll_number, department, rfid_uid)

    return "Student registered successfully!"


# =========================
# VIEW STUDENTS
# =========================
@app.route("/students")
def students():
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, roll_number, rfid_uid
        FROM students
        ORDER BY id DESC
    """)

    students = cursor.fetchall()

    connection.close()

    return str(students)


# =========================
# RFID SCAN + ATTENDANCE
# =========================
@app.route("/scan")
def scan():

    # Get RFID UID and Session ID
    rfid_uid = request.args.get("rfid_uid")
    session_id = request.args.get("session_id")

    # Check required information
    if not rfid_uid or not session_id:
        return "RFID UID and Session ID are required!"

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    # ---------------------------------
    # STEP 1: Find student using RFID
    # ---------------------------------
    cursor.execute("""
        SELECT id, name
        FROM students
        WHERE rfid_uid = ?
    """, (rfid_uid,))

    student = cursor.fetchone()

    # RFID not registered
    if student is None:
        connection.close()
        return "RFID not registered!"

    student_id = student[0]
    student_name = student[1]

    # ---------------------------------
    # STEP 2: Check attendance session
    # ---------------------------------
    cursor.execute("""
        SELECT id, subject_id, class_group_id, batch_id
        FROM attendance_sessions
        WHERE id = ?
    """, (session_id,))

    session = cursor.fetchone()

    if session is None:
        connection.close()
        return "Attendance session not found!"

    # ---------------------------------
    # STEP 3: Check duplicate attendance
    # ---------------------------------
    cursor.execute("""
        SELECT id
        FROM attendance_records
        WHERE session_id = ?
        AND student_id = ?
    """, (session_id, student_id))

    existing_record = cursor.fetchone()

    if existing_record:
        connection.close()
        return f"Attendance already marked for {student_name}!"

    # ---------------------------------
    # STEP 4: Mark attendance
    # ---------------------------------
    cursor.execute("""
        INSERT INTO attendance_records
        (
            session_id,
            student_id,
            rfid_uid,
            status,
            marked_by
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        session_id,
        student_id,
        rfid_uid,
        "Present",
        "RFID"
    ))

    connection.commit()
    connection.close()

    return f"Attendance marked for {student_name}!"


# =========================
# VIEW ATTENDANCE
# =========================
@app.route("/attendance")
def attendance():

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            attendance_records.id,
            students.name,
            students.roll_number,
            students.rfid_uid,
            attendance_sessions.session_date,
            attendance_sessions.start_time,
            attendance_sessions.end_time,
            subjects.name,
            attendance_sessions.session_type,
            attendance_records.status,
            attendance_records.marked_at
        FROM attendance_records

        JOIN students
        ON attendance_records.student_id = students.id

        JOIN attendance_sessions
        ON attendance_records.session_id = attendance_sessions.id

        JOIN subjects
        ON attendance_sessions.subject_id = subjects.id

        ORDER BY attendance_records.id DESC
    """)

    attendance_records = cursor.fetchall()

    connection.close()

    return render_template(
        "attendance.html",
        attendance=attendance_records
    )










# =========================
# SCAN PAGE
# =========================
@app.route('/scan-page')
def scan_page():
    return render_template('scan.html')



# CREATE SESSION PAGE
@app.route("/create-session", methods=["GET"])
def create_session_page():
    return render_template("create_session.html")
# CREATE ATTENDANCE SESSION
@app.route("/create-session", methods=["POST"])
def create_session():

    subject_id = request.form["subject_id"]
    teacher_id = request.form["teacher_id"]
    session_date = request.form["session_date"]
    start_time = request.form["start_time"]
    end_time = request.form["end_time"]
    session_type = request.form["session_type"]
    room = request.form.get("room")
    attendance_units = request.form["attendance_units"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO attendance_sessions
        (
            organization_id,
            class_group_id,
            batch_id,
            subject_id,
            teacher_id,
            session_date,
            start_time,
            end_time,
            session_type,
            room,
            attendance_units,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        1,
        1,
        1,
        subject_id,
        teacher_id,
        session_date,
        start_time,
        end_time,
        session_type,
        room,
        attendance_units,
        "Scheduled"
    ))

    connection.commit()
    connection.close()

    return "Attendance session created successfully!"
# =========================
# START FLASK SERVER
# =========================
if __name__ == '__main__':
    app.run(debug=True)
