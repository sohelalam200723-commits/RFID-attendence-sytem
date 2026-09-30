from flask import Flask, render_template, request, session, redirect, jsonify
from functools import wraps
from database import init_db, add_student, add_organization, seed_demo_data
import sqlite3

app = Flask(__name__)
app.secret_key = "change-this-to-a-random-secret-key"

# AUTHENTICATION HELPER
def login_required(view_function):
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect("/login")
        return view_function(*args, **kwargs)

    return wrapped_view

# Database initialize
init_db()
seed_demo_data()


# =========================
# HOME PAGE
# =========================
@app.route("/")
@login_required
def home():
    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name
        FROM class_groups
        WHERE organization_id = ?
        ORDER BY name
    """, (organization_id,))
    class_groups = cursor.fetchall()

    cursor.execute("""
        SELECT batches.id, batches.name, batches.class_group_id
        FROM batches
        JOIN class_groups
            ON batches.class_group_id = class_groups.id
        WHERE class_groups.organization_id = ?
        ORDER BY class_groups.name, batches.name
    """, (organization_id,))
    batches = cursor.fetchall()

    connection.close()

    return render_template(
        "index.html",
        class_groups=class_groups,
        batches=batches
    )


@app.route("/classes", methods=["GET"])
@login_required
def classes_page():
    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT id, name
            FROM class_groups
            WHERE organization_id = ?
            ORDER BY name
        """, (organization_id,))
        class_groups = cursor.fetchall()

        cursor.execute("""
            SELECT batches.id, batches.name, batches.class_group_id
            FROM batches
            JOIN class_groups
                ON batches.class_group_id = class_groups.id
            WHERE class_groups.organization_id = ?
            ORDER BY class_groups.name, batches.name
        """, (organization_id,))
        batches = cursor.fetchall()
    finally:
        connection.close()

    classes = [
        {
            "id": class_group[0],
            "name": class_group[1],
            "batches": []
        }
        for class_group in class_groups
    ]
    batches_by_class = {
        class_item["id"]: class_item["batches"]
        for class_item in classes
    }

    for batch in batches:
        batches_by_class[batch[2]].append({
            "id": batch[0],
            "name": batch[1]
        })
    organization_id = session["organization_id"]

    return render_template(
        "classes.html",
        class_groups=class_groups,
        batches=batches,
        classes=classes,
        organization_id=organization_id
    )


@app.route("/classes", methods=["POST"])
@login_required
def create_class():
    organization_id = session["organization_id"]
    class_name = request.form.get("class_name", request.form.get("name", "")).strip()

    if not class_name:
        return "Class name is required!", 400

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT id
            FROM class_groups
            WHERE organization_id = ?
            AND name = ?
        """, (organization_id, class_name))

        if cursor.fetchone() is not None:
            return "Class already exists for your organization!", 400

        cursor.execute("""
            INSERT INTO class_groups
            (organization_id, name)
            VALUES (?, ?)
        """, (organization_id, class_name))
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        return "Class already exists for your organization!", 400
    finally:
        connection.close()

    return redirect("/classes")


@app.route("/classes/<int:class_group_id>/batches", methods=["POST"])
@login_required
def create_batch(class_group_id):
    organization_id = session["organization_id"]
    batch_name = request.form.get("batch_name", request.form.get("name", "")).strip()

    if not batch_name:
        return "Batch name is required!", 400

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT id
            FROM class_groups
            WHERE id = ?
            AND organization_id = ?
        """, (class_group_id, organization_id))

        if cursor.fetchone() is None:
            return "Selected class is not available for your organization!", 400

        cursor.execute("""
            SELECT id
            FROM batches
            WHERE class_group_id = ?
            AND name = ?
        """, (class_group_id, batch_name))

        if cursor.fetchone() is not None:
            return "Batch already exists for this class!", 400

        cursor.execute("""
            INSERT INTO batches
            (class_group_id, name)
            VALUES (?, ?)
        """, (class_group_id, batch_name))
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        return "Batch already exists for this class!", 400
    finally:
        connection.close()

    return redirect("/classes")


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
@login_required
def select_organization(organization_id):

    logged_in_organization_id = session["organization_id"]

    if organization_id != logged_in_organization_id:
        return "Access denied!", 403

    organization_id = logged_in_organization_id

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

    cursor.execute("""
        SELECT
            students.name,
            attendance_records.rfid_uid,
            subjects.name,
            attendance_records.status,
            attendance_records.marked_at,
            attendance_sessions.session_type
        FROM attendance_records
        JOIN attendance_sessions
            ON attendance_records.session_id = attendance_sessions.id
        JOIN students
            ON attendance_records.student_id = students.id
            AND students.organization_id = attendance_sessions.organization_id
        JOIN subjects
            ON attendance_sessions.subject_id = subjects.id
            AND subjects.organization_id = attendance_sessions.organization_id
        WHERE attendance_sessions.organization_id = ?
        ORDER BY attendance_records.marked_at DESC, attendance_records.id DESC
        LIMIT 5
    """, (organization_id,))
    recent_activity = cursor.fetchall()

    connection.close()

    stats = {
        "people": people_count,
        "present": present_count,
        "sessions": session_count,
        "devices": device_count,
        "today_sessions": today_sessions,
        "recent_activity": recent_activity
    }

    return render_template(
        "organization_dashboard.html",
        organization=organization,
        stats=stats
    )

# STUDENT REGISTRATION
# =========================
@app.route("/register", methods=["GET"])
@login_required
def register_page():
    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name
        FROM class_groups
        WHERE organization_id = ?
        ORDER BY name
    """, (organization_id,))
    class_groups = cursor.fetchall()

    cursor.execute("""
        SELECT batches.id, batches.name, batches.class_group_id
        FROM batches
        JOIN class_groups
            ON batches.class_group_id = class_groups.id
        WHERE class_groups.organization_id = ?
        ORDER BY class_groups.name, batches.name
    """, (organization_id,))
    batches = cursor.fetchall()

    connection.close()

    return render_template(
        "index.html",
        class_groups=class_groups,
        batches=batches
    )


@app.route("/register", methods=["POST"])
@login_required
def register():
    organization_id = session["organization_id"]

    name = request.form["name"]
    roll_number = request.form["roll_number"]
    department = request.form["department"]
    rfid_uid = request.form["rfid_uid"]
    class_group_id = request.form["class_group_id"]
    batch_id = request.form["batch_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id
        FROM class_groups
        WHERE id = ?
        AND organization_id = ?
    """, (class_group_id, organization_id))

    if cursor.fetchone() is None:
        connection.close()
        return "Selected class is not available for your organization!", 400

    cursor.execute("""
        SELECT batches.id
        FROM batches
        JOIN class_groups
            ON batches.class_group_id = class_groups.id
        WHERE batches.id = ?
        AND batches.class_group_id = ?
        AND class_groups.organization_id = ?
    """, (batch_id, class_group_id, organization_id))

    if cursor.fetchone() is None:
        connection.close()
        return "Selected batch is not available for the selected class!", 400

    add_student(
        name,
        roll_number,
        department,
        rfid_uid,
        organization_id,
        class_group_id,
        batch_id
    )

    connection.close()

    return "Student registered successfully!"


# =========================
# VIEW STUDENTS
# =========================
@app.route("/students")
@login_required
def students():
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, roll_number, rfid_uid
        FROM students
        WHERE organization_id = ?
        ORDER BY id DESC
    """, (session["organization_id"],))

    students = cursor.fetchall()

    connection.close()

    return str(students)


# =========================
# RFID SCAN + ATTENDANCE
# =========================
@app.route("/scan")
@login_required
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
        SELECT id, name, class_group_id, batch_id
        FROM students
        WHERE rfid_uid = ?
        AND organization_id = ?
    """, (rfid_uid, session["organization_id"]))

    student = cursor.fetchone()

    # RFID not registered
    if student is None:
        connection.close()
        return "RFID not registered!"

    student_id = student[0]
    student_name = student[1]
    student_class_group_id = student[2]
    student_batch_id = student[3]

    # ---------------------------------
    # STEP 2: Check attendance session
    # ---------------------------------
    cursor.execute("""
        SELECT id, subject_id, class_group_id, batch_id
        FROM attendance_sessions
        WHERE id = ?
        AND organization_id = ?
    """, (session_id, session["organization_id"]))

    attendance_session = cursor.fetchone()

    if attendance_session is None:
        connection.close()
        return "Attendance session not found!"

    # ---------------------------------
    # ---------------------------------
    # STEP 3: Validate student class and batch
    # ---------------------------------
    session_class_group_id = attendance_session[2]
    session_batch_id = attendance_session[3]

    if student_class_group_id != session_class_group_id or student_batch_id != session_batch_id:
        connection.close()
        return "Student is not assigned to this class or batch!", 400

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
# RFID API SCAN
# =========================
@app.route("/api/scan", methods=["POST"])
def api_scan():

    data = request.get_json(silent=True)

    if not data:
        return jsonify({
            "success": False,
            "message": "JSON data is required!"
        }), 400

    device_uid = data.get("device_uid")
    rfid_uid = data.get("rfid_uid")
    session_id = data.get("session_id")

    if not device_uid or not rfid_uid or not session_id:
        return jsonify({
            "success": False,
            "message": "Device UID, RFID UID and Session ID are required!"
        }), 400

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT organization_id
        FROM rfid_devices
        WHERE device_uid = ?
        AND status = ?
    """, (device_uid, "Active"))

    device = cursor.fetchone()

    if device is None:
        connection.close()
        return jsonify({
            "success": False,
            "message": "RFID device is not registered or inactive!"
        }), 403

    organization_id = device[0]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name, class_group_id, batch_id
        FROM students
        WHERE rfid_uid = ?
        AND organization_id = ?
    """, (rfid_uid, organization_id))

    student = cursor.fetchone()

    if student is None:
        connection.close()
        return jsonify({
            "success": False,
            "message": "RFID not registered!"
        }), 404

    student_id = student[0]
    student_name = student[1]
    student_class_group_id = student[2]
    student_batch_id = student[3]

    cursor.execute("""
        SELECT id, class_group_id, batch_id
        FROM attendance_sessions
        WHERE id = ?
        AND organization_id = ?
    """, (session_id, organization_id))

    attendance_session = cursor.fetchone()

    if attendance_session is None:
        connection.close()
        return jsonify({
            "success": False,
            "message": "Attendance session not found!"
        }), 404

    session_class_group_id = attendance_session[1]
    session_batch_id = attendance_session[2]

    if (
        student_class_group_id != session_class_group_id
        or student_batch_id != session_batch_id
    ):
        connection.close()
        return jsonify({
            "success": False,
            "message": "Student is not assigned to this class or batch!"
        }), 400

    cursor.execute("""
        SELECT id
        FROM attendance_records
        WHERE session_id = ?
        AND student_id = ?
    """, (session_id, student_id))

    existing_record = cursor.fetchone()

    if existing_record:
        connection.close()
        return jsonify({
            "success": False,
            "message": f"Attendance already marked for {student_name}!"
        }), 409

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
        "ESP32-RFID"
    ))

    connection.commit()
    connection.close()

    return jsonify({
        "success": True,
        "message": f"Attendance marked for {student_name}!",
        "student_name": student_name,
        "rfid_uid": rfid_uid,
        "session_id": session_id
    }), 201

# =========================
# FINALIZE ATTENDANCE
# =========================
@app.route("/finalize-attendance/<int:session_id>", methods=["POST"])
@login_required
def finalize_attendance(session_id):

    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, class_group_id, batch_id
        FROM attendance_sessions
        WHERE id = ?
        AND organization_id = ?
    """, (session_id, organization_id))

    attendance_session = cursor.fetchone()

    if attendance_session is None:
        connection.close()
        return "Attendance session not found!", 404

    class_group_id = attendance_session[1]
    batch_id = attendance_session[2]

    cursor.execute("""
        SELECT id
        FROM students
        WHERE organization_id = ?
        AND class_group_id = ?
        AND batch_id = ?
        AND status = 'Active'
    """, (organization_id, class_group_id, batch_id))

    students = cursor.fetchall()

    print('FINALIZE DEBUG - students:', students)

    for student in students:

        student_id = student[0]

        cursor.execute("""
            SELECT id
            FROM attendance_records
            WHERE session_id = ?
            AND student_id = ?
        """, (session_id, student_id))

        existing_record = cursor.fetchone()

        if existing_record:
            continue

        cursor.execute("""
            INSERT INTO attendance_records
            (
                session_id,
                student_id,
                rfid_uid,
                status,
                marked_by,
                remarks
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            session_id,
            student_id,
            None,
            "Absent",
            "SYSTEM",
            "No RFID scan"
        ))

    connection.commit()
    connection.close()

    return "Attendance finalized successfully!"

# =========================
# VIEW ATTENDANCE
# =========================
@app.route("/attendance")
@login_required
def attendance():

    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            attendance_records.id,
            attendance_records.session_id,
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
        WHERE attendance_sessions.organization_id = ?
        ORDER BY attendance_records.id DESC
    """, (organization_id,))

    attendance_records = cursor.fetchall()

    cursor.execute("""
        SELECT
            attendance_sessions.id,
            attendance_sessions.session_date,
            attendance_sessions.start_time,
            attendance_sessions.end_time,
            subjects.name,
            attendance_sessions.session_type,
            attendance_sessions.class_group_id,
            attendance_sessions.batch_id
        FROM attendance_sessions
        JOIN subjects
        ON attendance_sessions.subject_id = subjects.id
        WHERE attendance_sessions.organization_id = ?
        ORDER BY attendance_sessions.session_date DESC,
                 attendance_sessions.start_time DESC
    """, (organization_id,))

    attendance_sessions = cursor.fetchall()

    connection.close()

    return render_template(
        "attendance.html",
        attendance=attendance_records,
        attendance_sessions=attendance_sessions
    )


@app.route("/reports")
@login_required
def reports():
    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT
                attendance_sessions.session_date,
                students.name,
                students.roll_number,
                students.rfid_uid,
                subjects.name,
                attendance_sessions.session_type,
                attendance_records.status,
                attendance_records.marked_at
            FROM attendance_records
            JOIN attendance_sessions
                ON attendance_records.session_id = attendance_sessions.id
            JOIN students
                ON attendance_records.student_id = students.id
                AND students.organization_id = attendance_sessions.organization_id
            JOIN subjects
                ON attendance_sessions.subject_id = subjects.id
                AND subjects.organization_id = attendance_sessions.organization_id
            WHERE attendance_sessions.organization_id = ?
            ORDER BY attendance_records.marked_at DESC, attendance_records.id DESC
        """, (organization_id,))
        records = cursor.fetchall()
    finally:
        connection.close()

    total_records = len(records)
    present_count = sum(1 for record in records if record[6] == "Present")
    absent_count = sum(1 for record in records if record[6] == "Absent")

    return render_template(
        "reports.html",
        records=records,
        summary={
            "total": total_records,
            "present": present_count,
            "absent": absent_count
        },
        organization_id=organization_id
    )










# =========================


@app.route("/rfid-devices", methods=["GET"])
@login_required
def rfid_devices_page():
    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT
                id,
                device_uid,
                device_name,
                location,
                status,
                last_seen_at,
                created_at
            FROM rfid_devices
            WHERE organization_id = ?
            ORDER BY created_at DESC, id DESC
        """, (organization_id,))
        devices = cursor.fetchall()
    finally:
        connection.close()

    return render_template(
        "rfid_devices.html",
        devices=devices,
        organization_id=organization_id
    )


@app.route("/rfid-devices", methods=["POST"])
@login_required
def register_rfid_device():
    organization_id = session["organization_id"]
    device_uid = request.form.get("device_uid", "").strip()
    device_name = request.form.get("device_name", "").strip()
    location = request.form.get("location", "").strip()
    status = request.form.get("status", "Active").strip() or "Active"

    if not device_uid:
        return "Device UID is required!", 400

    if not device_name:
        return "Device Name is required!", 400

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT id
            FROM rfid_devices
            WHERE organization_id = ?
            AND device_uid = ?
        """, (organization_id, device_uid))

        if cursor.fetchone() is not None:
            return "Device UID is already registered for your organization!", 400

        cursor.execute("""
            INSERT INTO rfid_devices
            (organization_id, device_uid, device_name, location, status)
            VALUES (?, ?, ?, ?, ?)
        """, (organization_id, device_uid, device_name, location, status))
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        return "Device UID is already registered!", 400
    finally:
        connection.close()

    return redirect("/rfid-devices")


# SCAN PAGE

# =========================
@app.route('/scan-page')
def scan_page():
    return render_template('scan.html')



# CREATE SESSION PAGE
@app.route("/create-session", methods=["GET"])
@login_required
def create_session_page():
    organization_id = session["organization_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, name
        FROM subjects
        WHERE organization_id = ?
        ORDER BY name
    """, (organization_id,))
    subjects = cursor.fetchall()

    cursor.execute("""
        SELECT id, name, employee_code
        FROM teachers
        WHERE organization_id = ?
        ORDER BY name
    """, (organization_id,))
    teachers = cursor.fetchall()

    cursor.execute("""
        SELECT id, name
        FROM class_groups
        WHERE organization_id = ?
        ORDER BY name
    """, (organization_id,))
    class_groups = cursor.fetchall()

    cursor.execute("""
        SELECT batches.id, batches.name, batches.class_group_id
        FROM batches
        JOIN class_groups
            ON batches.class_group_id = class_groups.id
        WHERE class_groups.organization_id = ?
        ORDER BY class_groups.name, batches.name
    """, (organization_id,))
    batches = cursor.fetchall()

    connection.close()

    return render_template(
        "create_session.html",
        subjects=subjects,
        teachers=teachers,
        class_groups=class_groups,
        batches=batches
    )

# CREATE ATTENDANCE SESSION
@app.route("/create-session", methods=["POST"])
@login_required
def create_session():
    organization_id = session["organization_id"]

    subject_id = request.form["subject_id"]
    teacher_id = request.form["teacher_id"]
    session_date = request.form["session_date"]
    start_time = request.form["start_time"]
    end_time = request.form["end_time"]
    session_type = request.form["session_type"]
    room = request.form.get("room")
    attendance_units = request.form["attendance_units"]
    class_group_id = request.form["class_group_id"]
    batch_id = request.form["batch_id"]

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id
        FROM subjects
        WHERE id = ?
        AND organization_id = ?
    """, (subject_id, organization_id))

    if cursor.fetchone() is None:
        connection.close()
        return "Selected subject is not available for your organization!", 400

    cursor.execute("""
        SELECT id
        FROM teachers
        WHERE id = ?
        AND organization_id = ?
    """, (teacher_id, organization_id))

    if cursor.fetchone() is None:
        connection.close()
        return "Selected teacher is not available for your organization!", 400

    cursor.execute("""
        SELECT id
        FROM class_groups
        WHERE id = ?
        AND organization_id = ?
    """, (class_group_id, organization_id))

    if cursor.fetchone() is None:
        connection.close()
        return "Selected class is not available for your organization!", 400

    cursor.execute("""
        SELECT batches.id
        FROM batches
        JOIN class_groups
            ON batches.class_group_id = class_groups.id
        WHERE batches.id = ?
        AND batches.class_group_id = ?
        AND class_groups.organization_id = ?
    """, (batch_id, class_group_id, organization_id))

    if cursor.fetchone() is None:
        connection.close()
        return "Selected batch is not available for the selected class!", 400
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
        "Scheduled"
    ))

    connection.commit()
    connection.close()

    return "Attendance session created successfully!"

# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        return render_template("login.html")

    email = request.form["email"]
    password = request.form["password"]

    from auth import get_user_by_email, verify_password

    user = get_user_by_email(email)

    if user is None:
        return "Invalid email or password!"

    if not verify_password(password, user[5]):
        return "Invalid email or password!"

    session["user_id"] = user[0]
    session["organization_id"] = user[1]
    session["role"] = user[6]
    session["user_name"] = user[3]

    return redirect(f"/organization/{user[1]}")



# LOGOUT
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000, debug=True)

