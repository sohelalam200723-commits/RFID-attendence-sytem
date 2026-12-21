import os
from flask import Flask, render_template, request, session, redirect, jsonify
from functools import wraps
from database import init_db, add_student, add_organization, seed_demo_data
import sqlite3

import secrets
import hashlib
import hmac
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-local-change-in-production")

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

    return render_template("students.html", students=students)


# =========================
# RFID SCAN + ATTENDANCE
# =========================
@app.route("/scan")
@login_required
def scan():
    rfid_uid = (request.args.get("rfid_uid") or "").strip()
    session_id_raw = (request.args.get("session_id") or "").strip()

    if not rfid_uid or not session_id_raw:
        return "RFID UID and Session ID are required!", 400

    try:
        session_id = int(session_id_raw)
    except ValueError:
        return "Invalid Session ID!", 400

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()
    try:
        cursor.execute("""
            SELECT id, name, class_group_id, batch_id, status, rfid_uid
            FROM students
            WHERE UPPER(rfid_uid) = UPPER(?)
            AND organization_id = ?
        """, (rfid_uid, session["organization_id"]))
        student = cursor.fetchone()

        if student is None:
            return "RFID not registered!", 404

        student_id, student_name, student_class_group_id, student_batch_id, student_status, canonical_uid = student
        if student_status != "Active":
            return "Student account is not active!", 403

        cursor.execute("""
            SELECT id, subject_id, class_group_id, batch_id, status
            FROM attendance_sessions
            WHERE id = ?
            AND organization_id = ?
        """, (session_id, session["organization_id"]))
        attendance_session = cursor.fetchone()

        if attendance_session is None:
            return "Attendance session not found!", 404

        _, _, session_class_group_id, session_batch_id, session_status = attendance_session
        if session_status == "Finalized":
            return "Attendance session is already finalized!", 409

        if student_class_group_id != session_class_group_id or student_batch_id != session_batch_id:
            return "Student is not assigned to this class or batch!", 400

        cursor.execute("""
            SELECT id FROM attendance_records
            WHERE session_id = ? AND student_id = ?
        """, (session_id, student_id))
        if cursor.fetchone():
            return f"Attendance already marked for {student_name}!", 409

        cursor.execute("""
            INSERT INTO attendance_records
            (session_id, student_id, rfid_uid, status, marked_by)
            VALUES (?, ?, ?, ?, ?)
        """, (session_id, student_id, canonical_uid, "Present", "RFID"))
        connection.commit()
        return f"Attendance marked for {student_name}!"
    except sqlite3.IntegrityError:
        connection.rollback()
        return "Attendance already recorded!", 409
    except Exception:
        connection.rollback()
        app.logger.exception("Manual RFID scan failed")
        return "Scan failed. Check server logs.", 500
    finally:
        connection.close()


@app.route("/api/heartbeat", methods=["POST"])
def api_heartbeat():
    data = request.get_json(silent=True) or {}
    device_uid = data.get("device_uid")
    device_secret = data.get("device_secret")

    if not device_uid or not device_secret:
        return jsonify({
            "success": False,
            "message": "Device UID and device secret are required!"
        }), 400

    provided_hash = hashlib.sha256(device_secret.encode("utf-8")).hexdigest()
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT device_secret_hash
            FROM rfid_devices
            WHERE device_uid = ? AND status = 'Active'
        """, (device_uid,))
        device = cursor.fetchone()

        if (
            device is None
            or not device[0]
            or not hmac.compare_digest(provided_hash, device[0])
        ):
            return jsonify({
                "success": False,
                "message": "Invalid device credentials!"
            }), 403

        cursor.execute("""
            UPDATE rfid_devices
            SET last_seen_at = CURRENT_TIMESTAMP
            WHERE device_uid = ? AND status = 'Active'
        """, (device_uid,))

        if cursor.rowcount == 0:
            connection.rollback()
            return jsonify({
                "success": False,
                "message": "Active RFID device not found!"
            }), 404

        connection.commit()
        return jsonify({"success": True}), 200

    except Exception:
        connection.rollback()
        app.logger.exception("RFID heartbeat failed")
        return jsonify({
            "success": False,
            "message": "Heartbeat failed!"
        }), 500

    finally:
        connection.close()
# =========================
# RFID API SCAN
# =========================
@app.route("/api/scan", methods=["POST"])
def api_scan():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "JSON object is required!"
        }), 400

    device_uid = data.get("device_uid")
    device_secret = data.get("device_secret")
    rfid_uid = data.get("rfid_uid")
    session_id_raw = data.get("session_id")

    if (
        not isinstance(device_uid, str) or not device_uid.strip()
        or not isinstance(device_secret, str) or not device_secret
        or not isinstance(rfid_uid, str) or not rfid_uid.strip()
        or session_id_raw is None or isinstance(session_id_raw, bool)
    ):
        return jsonify({
            "success": False,
            "message": "Device UID, device secret, RFID UID and Session ID are required!"
        }), 400

    device_uid = device_uid.strip()
    rfid_uid = rfid_uid.strip()
    try:
        session_id = int(session_id_raw)
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "Session ID must be a valid integer!"
        }), 400

    provided_hash = hashlib.sha256(device_secret.encode("utf-8")).hexdigest()
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()
    try:
        cursor.execute("""
            SELECT organization_id, device_secret_hash
            FROM rfid_devices
            WHERE device_uid = ? AND status = 'Active'
        """, (device_uid,))
        device = cursor.fetchone()

        if (
            device is None
            or not device[1]
            or not hmac.compare_digest(provided_hash, device[1])
        ):
            return jsonify({
                "success": False,
                "message": "Invalid device credentials!"
            }), 403

        organization_id = device[0]

        cursor.execute("""
            SELECT id, name, class_group_id, batch_id, status, rfid_uid
            FROM students
            WHERE UPPER(rfid_uid) = UPPER(?)
            AND organization_id = ?
        """, (rfid_uid, organization_id))
        student = cursor.fetchone()

        if student is None:
            return jsonify({
                "success": False,
                "message": "RFID not registered!"
            }), 404

        student_id, student_name, student_class_group_id, student_batch_id, student_status, canonical_uid = student
        if student_status != "Active":
            return jsonify({
                "success": False,
                "message": "Student account is not active!"
            }), 403

        cursor.execute("""
            SELECT id, class_group_id, batch_id, status
            FROM attendance_sessions
            WHERE id = ?
            AND organization_id = ?
        """, (session_id, organization_id))
        attendance_session = cursor.fetchone()

        if attendance_session is None:
            return jsonify({
                "success": False,
                "message": "Attendance session not found!"
            }), 404

        _, session_class_group_id, session_batch_id, session_status = attendance_session
        if session_status == "Finalized":
            return jsonify({
                "success": False,
                "message": "Attendance session is already finalized!"
            }), 409

        if (
            student_class_group_id != session_class_group_id
            or student_batch_id != session_batch_id
        ):
            return jsonify({
                "success": False,
                "message": "Student is not assigned to this class or batch!"
            }), 400

        cursor.execute("""
            SELECT id FROM attendance_records
            WHERE session_id = ? AND student_id = ?
        """, (session_id, student_id))
        if cursor.fetchone():
            return jsonify({
                "success": False,
                "message": f"Attendance already marked for {student_name}!"
            }), 409

        cursor.execute("""
            INSERT INTO attendance_records
            (session_id, student_id, rfid_uid, status, marked_by)
            VALUES (?, ?, ?, ?, ?)
        """, (session_id, student_id, canonical_uid, "Present", "ESP32-RFID"))
        connection.commit()

        return jsonify({
            "success": True,
            "message": f"Attendance marked for {student_name}!",
            "student_name": student_name,
            "rfid_uid": canonical_uid,
            "session_id": session_id
        }), 201
    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({
            "success": False,
            "message": "Attendance already recorded!"
        }), 409
    except Exception:
        connection.rollback()
        app.logger.exception("ESP32 API scan failed")
        return jsonify({
            "success": False,
            "message": "Scan failed due to server error!"
        }), 500
    finally:
        connection.close()


@app.route("/finalize-attendance/<int:session_id>", methods=["POST"])
@login_required
def finalize_attendance(session_id):
    organization_id = session["organization_id"]
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT id, class_group_id, batch_id, status
            FROM attendance_sessions
            WHERE id = ? AND organization_id = ?
        """, (session_id, organization_id))

        attendance_session = cursor.fetchone()

        if attendance_session is None:
            return "Attendance session not found!", 404

        _, class_group_id, batch_id, current_status = attendance_session

        if current_status == "Finalized":
            return "Attendance is already finalized!", 409

        cursor.execute("""
            SELECT id
            FROM students
            WHERE organization_id = ?
              AND class_group_id = ?
              AND batch_id IS ?
              AND status = 'Active'
        """, (organization_id, class_group_id, batch_id))

        for (student_id,) in cursor.fetchall():
            cursor.execute("""
                SELECT id FROM attendance_records
                WHERE session_id = ? AND student_id = ?
            """, (session_id, student_id))

            if cursor.fetchone():
                continue

            cursor.execute("""
                INSERT INTO attendance_records
                (session_id, student_id, rfid_uid, status, marked_by, remarks)
                VALUES (?, ?, NULL, 'Absent', 'SYSTEM', 'No RFID scan')
            """, (session_id, student_id))

        cursor.execute("""
            UPDATE attendance_sessions
            SET status = 'Finalized'
            WHERE id = ? AND organization_id = ?
        """, (session_id, organization_id))

        connection.commit()
        return "Attendance finalized successfully!"

    except Exception:
        connection.rollback()
        app.logger.exception("Attendance finalization failed")
        return "Could not finalize attendance. Check server logs.", 500

    finally:
        connection.close()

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




@app.route("/api/rfid-devices/status", methods=["GET"])
@login_required
def rfid_device_status_api():
    organization_id = session["organization_id"]
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT device_uid, status, last_seen_at,
                   CASE
                     WHEN status = 'Active'
                      AND last_seen_at IS NOT NULL
                      AND (julianday('now') - julianday(last_seen_at)) * 86400 <= 20
                     THEN 1 ELSE 0
                   END
            FROM rfid_devices
            WHERE organization_id = ?
        """, (organization_id,))

        devices = [
            {
                "device_uid": row[0],
                "status": row[1],
                "last_seen_at": row[2],
                "hardware_connected": bool(row[3])
            }
            for row in cursor.fetchall()
        ]
        return jsonify({"success": True, "devices": devices})
    except Exception:
        app.logger.exception("Unable to retrieve RFID device status")
        return jsonify({"success": False}), 500
    finally:
        connection.close()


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

        device_secret = secrets.token_urlsafe(32)
        device_secret_hash = hashlib.sha256(device_secret.encode("utf-8")).hexdigest()

        cursor.execute("""
            INSERT INTO rfid_devices
            (organization_id, device_uid, device_name, location, status, device_secret_hash)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            organization_id, device_uid, device_name, location, status,
            device_secret_hash
        ))
        connection.commit()

        cursor.execute("""
            SELECT id, device_uid, device_name, location, status,
                   last_seen_at, created_at
            FROM rfid_devices
            WHERE organization_id = ?
            ORDER BY created_at DESC, id DESC
        """, (organization_id,))
        devices = cursor.fetchall()

        return render_template(
            "rfid_devices.html",
            devices=devices,
            organization_id=organization_id,
            new_device_secret=device_secret,
            new_device_name=device_name
        )

    except sqlite3.IntegrityError:
        connection.rollback()
        return "Device UID is already registered!", 400
    finally:
        connection.close()

    return redirect("/rfid-devices")


# ROTATE RFID DEVICE SECRET
@app.route("/rfid-devices/<int:device_id>/rotate-secret", methods=["POST"])
@login_required
def rotate_rfid_device_secret(device_id):
    organization_id = session.get("organization_id")

    if not organization_id:
        return "Organization session missing.", 400

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT device_name
            FROM rfid_devices
            WHERE id = ? AND organization_id = ?
            """,
            (device_id, organization_id),
        )
        device = cursor.fetchone()

        if not device:
            return "Device not found.", 404

        new_secret = secrets.token_urlsafe(32)
        new_secret_hash = hashlib.sha256(
            new_secret.encode("utf-8")
        ).hexdigest()

        cursor.execute(
            """
            UPDATE rfid_devices
            SET device_secret_hash = ?
            WHERE id = ? AND organization_id = ?
            """,
            (new_secret_hash, device_id, organization_id),
        )
        connection.commit()

        devices = cursor.execute(
            """
            SELECT id, device_uid, device_name, location, status,
                   last_seen_at, created_at
            FROM rfid_devices
            WHERE organization_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (organization_id,),
        ).fetchall()

        return render_template(
            "rfid_devices.html",
            devices=devices,
            organization_id=organization_id,
            new_device_secret=new_secret,
            new_device_name=device[0],
        )

    except Exception:
        connection.rollback()
        app.logger.exception("Failed to rotate RFID device secret")
        return "Could not rotate device secret.", 500

    finally:
        connection.close()
# SCAN PAGE

# =========================
@app.route('/scan-page')
@login_required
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
# SUBJECTS PAGE
@app.route("/subjects", methods=["GET", "POST"])
@login_required
def subjects_page():
    organization_id = session["organization_id"]
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    if request.method == "POST":
        code = request.form.get("code", "").strip()
        name = request.form.get("name", "").strip()

        if not code or not name:
            connection.close()
            return "Subject code and name are required!", 400

        try:
            cursor.execute(
                "INSERT INTO subjects (organization_id, code, name) VALUES (?, ?, ?)",
                (organization_id, code, name)
            )
            connection.commit()
        except sqlite3.IntegrityError:
            connection.close()
            return "Subject code already exists in this organization!", 400

    cursor.execute(
        "SELECT id, code, name FROM subjects WHERE organization_id = ? ORDER BY name",
        (organization_id,)
    )
    subjects = cursor.fetchall()
    connection.close()

    return render_template("subjects.html", subjects=subjects)


# TEACHERS PAGE
@app.route("/teachers", methods=["GET", "POST"])
@login_required
def teachers_page():
    organization_id = session["organization_id"]
    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        employee_code = request.form.get("employee_code", "").strip()
        email = request.form.get("email", "").strip()

        if not name:
            connection.close()
            return "Teacher name is required!", 400

        try:
            cursor.execute(
                """INSERT INTO teachers
                   (organization_id, name, employee_code, email)
                   VALUES (?, ?, ?, ?)""",
                (organization_id, name, employee_code or None, email or None)
            )
            connection.commit()
        except sqlite3.IntegrityError:
            connection.close()
            return "Teacher employee code already exists!", 400

    cursor.execute(
        """SELECT id, name, employee_code, email
           FROM teachers WHERE organization_id = ? ORDER BY name""",
        (organization_id,)
    )
    teachers = cursor.fetchall()
    connection.close()

    return render_template("teachers.html", teachers=teachers)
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



# SIGNUP
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        return render_template("signup.html")

    organization_name = request.form.get("organization_name", "").strip()
    organization_type = request.form.get("organization_type", "").strip()
    organization_code = request.form.get("organization_code", "").strip()
    admin_name = request.form.get("admin_name", "").strip()
    admin_email = request.form.get("admin_email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not all([
        organization_name, organization_type, organization_code,
        admin_name, admin_email, password, confirm_password
    ]):
        return "All fields are required.", 400

    if len(organization_name) > 100 or len(admin_name) > 100:
        return "Names must be 100 characters or fewer.", 400

    if len(organization_code) > 50 or len(admin_email) > 254:
        return "Organization code or email is too long.", 400

    # Basic email format check; does not verify mailbox ownership.
    email_pattern = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    if not (admin_email.count("@") == 1 and " " not in admin_email and "." in admin_email.split("@")[-1] and "." not in admin_email.split("@")[-1][:1] and not admin_email.endswith(".")):
        return "Please enter a valid email address.", 400

    if len(password) < 8:
        return "Password must contain at least 8 characters.", 400

    if password != confirm_password:
        return "Passwords do not match.", 400

    allowed_types = {"College", "School", "Coaching", "Company", "Other"}
    if organization_type not in allowed_types:
        return "Please select a valid organization type.", 400

    from auth import create_password_hash

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT id FROM organizations WHERE lower(code) = lower(?)",
            (organization_code,)
        )
        if cursor.fetchone():
            return "Organization code already exists!", 409

        cursor.execute(
            "SELECT id FROM users WHERE lower(email) = lower(?)",
            (admin_email,)
        )
        if cursor.fetchone():
            return "Email already registered!", 409

        cursor.execute("""
            INSERT INTO organizations (name, organization_type, code)
            VALUES (?, ?, ?)
        """, (organization_name, organization_type, organization_code))

        organization_id = cursor.lastrowid
        password_hash = create_password_hash(password)

        cursor.execute("""
            INSERT INTO users
            (organization_id, teacher_id, name, email, password_hash, role, status)
            VALUES (?, NULL, ?, ?, ?, 'Admin', 'Active')
        """, (organization_id, admin_name, admin_email, password_hash))

        connection.commit()

    except sqlite3.IntegrityError:
        connection.rollback()
        return "Signup failed. Organization code or email may already exist.", 409

    except Exception:
        connection.rollback()
        app.logger.exception("Organization signup failed")
        return "Signup failed. Please try again.", 500


    finally:
        connection.close()

    return redirect("/login")



@app.after_request
def wrap_plain_text_responses(response):
    try:
        if (
            response.direct_passthrough
            or request.path.startswith("/api/")
            or request.path.startswith("/static/")
            or response.status_code in (301, 302, 303, 307, 308)
            or response.mimetype != "text/html"
            or "text/html" not in request.headers.get("Accept", "")
        ):
            return response

        body = response.get_data(as_text=True).strip()
        if not body or "<html" in body.lower() or "<!doctype" in body.lower():
            return response

        lower = body.lower()
        error_terms = (
            "invalid", "required", "not found", "not registered", "not available",
            "not assigned", "denied", "failed", "could not", "missing",
            "must contain", "do not match", "please enter", "please select",
            "too long", "fewer"
        )

        if "already" in lower and response.status_code < 500:
            status_kind, badge_label, title = "warning", "NOTICE", "Already Recorded"
        elif response.status_code >= 400 or any(term in lower for term in error_terms):
            status_kind, badge_label, title = "error", "ACTION NEEDED", "Request Could Not Be Completed"
        else:
            status_kind, badge_label, title = "success", "SUCCESS", "Action Completed"

        org_id = session.get("organization_id")
        path = request.path
        primary_label, primary_url = ("Back to Dashboard", f"/organization/{org_id}") if org_id else ("Back to Login", "/login")
        secondary_label, secondary_url = None, None

        if path.startswith("/register"):
            primary_label, primary_url = "View All Students", "/students"
            secondary_label, secondary_url = "Register Another", "/register"
        elif path.startswith("/scan"):
            primary_label, primary_url = "Scan Next Card", "/scan-page"
            secondary_label, secondary_url = "View Attendance", "/attendance"
        elif path.startswith("/create-session"):
            primary_label, primary_url = "View Sessions", "/attendance"
            secondary_label, secondary_url = "Scan RFID", "/scan-page"
        elif path.startswith("/finalize-attendance"):
            primary_label, primary_url = "View Reports", "/reports"
            secondary_label, secondary_url = "Back to Sessions", "/attendance"
        elif path.startswith("/classes"):
            primary_label, primary_url = "Back to Classes", "/classes"
        elif path.startswith("/subjects"):
            primary_label, primary_url = "Back to Subjects", "/subjects"
        elif path.startswith("/teachers"):
            primary_label, primary_url = "Back to Teachers", "/teachers"
        elif path.startswith("/rfid-devices"):
            primary_label, primary_url = "Back to RFID Devices", "/rfid-devices"
        elif path == "/organization":
            if org_id:
                primary_label, primary_url = "View Organizations", "/organizations"
            else:
                primary_label, primary_url = "Go to Signup", "/signup"
        elif path.startswith("/login"):
            primary_label, primary_url = "Try Login Again", "/login"
        elif path.startswith("/signup"):
            primary_label, primary_url = "Back to Signup", "/signup"

        html = render_template(
            "status_message.html",
            title=title,
            badge_label=badge_label,
            status_kind=status_kind,
            message=body,
            primary_label=primary_label,
            primary_url=primary_url,
            secondary_label=secondary_label,
            secondary_url=secondary_url,
        )
        response.set_data(html)
    except Exception:
        pass
    return response


@app.route("/api/dashboard-summary", methods=["GET"])
@login_required
def api_dashboard_summary():
    organization_id = session.get("organization_id")
    if not organization_id:
        return jsonify({"success": False, "message": "Organization session missing."}), 401

    connection = sqlite3.connect("attendance.db")
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT COUNT(*) FROM students WHERE organization_id = ?", (organization_id,))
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
            SELECT COUNT(*) FROM attendance_sessions
            WHERE organization_id = ?
            AND session_date = date('now', 'localtime')
        """, (organization_id,))
        session_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM rfid_devices WHERE organization_id = ?", (organization_id,))
        device_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT
                attendance_sessions.id,
                subjects.name,
                attendance_sessions.start_time,
                attendance_sessions.end_time,
                attendance_sessions.session_type,
                attendance_sessions.room,
                attendance_sessions.status
            FROM attendance_sessions
            JOIN subjects
                ON attendance_sessions.subject_id = subjects.id
                AND subjects.organization_id = attendance_sessions.organization_id
            WHERE attendance_sessions.organization_id = ?
            AND attendance_sessions.session_date = date('now', 'localtime')
            ORDER BY attendance_sessions.start_time
        """, (organization_id,))
        today_sessions = [
            {
                "id": r[0],
                "subject": r[1],
                "start_time": r[2] or "",
                "end_time": r[3] or "",
                "session_type": r[4] or "",
                "room": r[5] or "",
                "status": r[6] or "Scheduled",
            }
            for r in cursor.fetchall()
        ]

        cursor.execute("""
            SELECT
                attendance_records.id,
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
        recent_activity = [
            {
                "id": r[0],
                "student_name": r[1] or "",
                "rfid_uid": r[2] or "",
                "subject": r[3] or "",
                "status": r[4] or "Marked",
                "marked_at": r[5] or "",
                "session_type": r[6] or "",
            }
            for r in cursor.fetchall()
        ]

        pct = round((present_count / people_count) * 100, 1) if people_count else 0.0
        return jsonify({
            "success": True,
            "people": people_count,
            "present": present_count,
            "sessions": session_count,
            "devices": device_count,
            "pct": pct,
            "today_sessions": today_sessions,
            "recent_activity": recent_activity,
        })
    except Exception:
        app.logger.exception("Dashboard summary API failed")
        return jsonify({"success": False, "message": "Unable to load summary."}), 500
    finally:
        connection.close()


@app.route("/reports/export", methods=["GET"])
@login_required
def export_reports_csv():
    import csv
    import io
    from datetime import datetime, timedelta
    from flask import Response

    def _safe_csv(val):
        text = "" if val is None else str(val)
        return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

    def _utc_to_ist(ts):
        if not ts:
            return ""
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                return (datetime.strptime(ts, fmt) + timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
        return ts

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
                attendance_records.marked_at,
                attendance_records.marked_by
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
        rows = cursor.fetchall()
    finally:
        connection.close()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Session Date", "Student Name", "Roll Number", "RFID UID", "Subject", "Session Type", "Status", "Marked At (IST)", "Marked By"])
    for r in rows:
        writer.writerow([
            _safe_csv(r[0]), _safe_csv(r[1]), _safe_csv(r[2]), _safe_csv(r[3]),
            _safe_csv(r[4]), _safe_csv(r[5]), _safe_csv(r[6]), _safe_csv(_utc_to_ist(r[7])),
            _safe_csv(r[8]),
        ])

    return Response(
        buf.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="attendx-reports.csv"'},
    )



if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)



import re


