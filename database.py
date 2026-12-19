import sqlite3

DATABASE = "attendance.db"


def get_connection():
    connection = sqlite3.connect(DATABASE)

    # Foreign keys ko enable karta hai
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def init_db():
    connection = get_connection()
    cursor = connection.cursor()

    # =========================================================
    # 1. ORGANIZATIONS
    # College / School / Office / Coaching / Institute
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS organizations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            organization_type TEXT NOT NULL,
            code TEXT NOT NULL UNIQUE,
            address TEXT,
            email TEXT,
            phone TEXT,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =========================================================
    # 2. ACADEMIC SESSIONS
    # Example: 2026-27, Semester 3
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS academic_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            academic_year TEXT NOT NULL,
            semester INTEGER,
            start_date TEXT,
            end_date TEXT,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE
        )
    """)

    # =========================================================
    # 3. PROGRAMS
    # Example: BE EXTC, Computer Engineering, BBA
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            code TEXT NOT NULL,
            degree TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            UNIQUE (organization_id, code)
        )
    """)

    # =========================================================
    # 4. CLASS GROUPS
    # Example: SE EXTC A, Class 10 A, Coaching Batch
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS class_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            academic_session_id INTEGER,
            program_id INTEGER,
            year_name TEXT,
            division TEXT,
            name TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            FOREIGN KEY (academic_session_id)
                REFERENCES academic_sessions(id)
                ON DELETE SET NULL,

            FOREIGN KEY (program_id)
                REFERENCES programs(id)
                ON DELETE SET NULL
        )
    """)

    # =========================================================
    # 5. BATCHES
    # Mainly useful for practical / coaching batches
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (class_group_id)
                REFERENCES class_groups(id)
                ON DELETE CASCADE,

            UNIQUE (class_group_id, name)
        )
    """)

    # =========================================================
    # 6. STUDENTS / MEMBERS
    # Person who will mark attendance using RFID
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            class_group_id INTEGER NOT NULL,
            batch_id INTEGER,
            name TEXT NOT NULL,
            roll_number TEXT NOT NULL,
            enrollment_number TEXT,
            email TEXT,
            rfid_uid TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            FOREIGN KEY (class_group_id)
                REFERENCES class_groups(id)
                ON DELETE CASCADE,

            FOREIGN KEY (batch_id)
                REFERENCES batches(id)
                ON DELETE SET NULL,

            UNIQUE (organization_id, roll_number)
        )
    """)

    # =========================================================
    # 7. SUBJECTS
    # Example: DSD, EDLC, Mathematics, Physics
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            code TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            UNIQUE (organization_id, code)
        )
    """)

    # =========================================================
    # 8. TEACHERS / FACULTY
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            employee_code TEXT,
            email TEXT,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            UNIQUE (organization_id, employee_code)
        )
    """)

    # =========================================================
    # 9. TIMETABLE ENTRIES
    # Recurring weekly schedule
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS timetable_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            class_group_id INTEGER NOT NULL,
            batch_id INTEGER,
            subject_id INTEGER NOT NULL,
            teacher_id INTEGER,
            day_of_week INTEGER NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            session_type TEXT NOT NULL,
            room TEXT,
            active_from TEXT,
            active_to TEXT,
            status TEXT NOT NULL DEFAULT 'Active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            FOREIGN KEY (class_group_id)
                REFERENCES class_groups(id)
                ON DELETE CASCADE,

            FOREIGN KEY (batch_id)
                REFERENCES batches(id)
                ON DELETE SET NULL,

            FOREIGN KEY (subject_id)
                REFERENCES subjects(id)
                ON DELETE CASCADE,

            FOREIGN KEY (teacher_id)
                REFERENCES teachers(id)
                ON DELETE SET NULL
        )
    """)

    # =========================================================
    # 10. ATTENDANCE SESSIONS
    # Actual class that happened on a particular date
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timetable_entry_id INTEGER,
            organization_id INTEGER NOT NULL,
            class_group_id INTEGER NOT NULL,
            batch_id INTEGER,
            subject_id INTEGER NOT NULL,
            teacher_id INTEGER,
            session_date TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            session_type TEXT NOT NULL,
            room TEXT,
            duration_minutes INTEGER,
            attendance_units INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'Scheduled',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (timetable_entry_id)
                REFERENCES timetable_entries(id)
                ON DELETE SET NULL,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            FOREIGN KEY (class_group_id)
                REFERENCES class_groups(id)
                ON DELETE CASCADE,

            FOREIGN KEY (batch_id)
                REFERENCES batches(id)
                ON DELETE SET NULL,

            FOREIGN KEY (subject_id)
                REFERENCES subjects(id)
                ON DELETE CASCADE,

            FOREIGN KEY (teacher_id)
                REFERENCES teachers(id)
                ON DELETE SET NULL
        )
    """)

    # =========================================================
    # 11. ATTENDANCE RECORDS
    # One student's attendance for one particular session
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            rfid_uid TEXT,
            status TEXT NOT NULL DEFAULT 'Present',
            marked_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            marked_by TEXT,
            remarks TEXT,

            FOREIGN KEY (session_id)
                REFERENCES attendance_sessions(id)
                ON DELETE CASCADE,

            FOREIGN KEY (student_id)
                REFERENCES students(id)
                ON DELETE CASCADE,

            UNIQUE (session_id, student_id)
        )
    """)

    # =========================================================
    # 12. USERS
    # Admin / Teacher / Staff login accounts
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            teacher_id INTEGER,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Teacher',
            status TEXT NOT NULL DEFAULT 'Active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE,

            FOREIGN KEY (teacher_id)
                REFERENCES teachers(id)
                ON DELETE SET NULL
        )
    """)

    # =========================================================
    # 13. RFID DEVICES
    # Future ESP32 + RFID readers
    # =========================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rfid_devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization_id INTEGER NOT NULL,
            device_uid TEXT NOT NULL UNIQUE,
            device_name TEXT NOT NULL,
            location TEXT,
            status TEXT NOT NULL DEFAULT 'Active',
            last_seen_at DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (organization_id)
                REFERENCES organizations(id)
                ON DELETE CASCADE
        )
    """)

        # =========================================================
    # RFID DEVICE AUTHENTICATION MIGRATION
    cursor.execute("PRAGMA table_info(rfid_devices)")
    device_columns = {row[1] for row in cursor.fetchall()}
    if "device_secret_hash" not in device_columns:
        cursor.execute(
            "ALTER TABLE rfid_devices ADD COLUMN device_secret_hash TEXT"
        )

    # INDEXES
    # Make searches faster as data grows
    # =========================================================

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_students_rfid
        ON students(rfid_uid)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_attendance_session
        ON attendance_records(session_id)
    """)

    connection.commit()
    connection.close()


def add_organization(name, organization_type, code, address="", email="", phone=""):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO organizations
        (name, organization_type, code, address, email, phone)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, organization_type, code, address, email, phone))

    organization_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return organization_id
def add_student(name, roll_number, department, rfid_uid, organization_id, class_group_id, batch_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO students
        (organization_id, class_group_id, batch_id, name, roll_number, rfid_uid)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        organization_id,
        class_group_id,
        batch_id,
        name,
        roll_number,
        rfid_uid
    ))

    student_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return student_id
def add_organization(name, organization_type, code, address="", email="", phone=""):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO organizations
        (name, organization_type, code, address, email, phone)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, organization_type, code, address, email, phone))

    organization_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return organization_id


# ðŸ‘‡ ISKE JUST NICHE PASTE KARNA HAI

def create_attendance_session(
    organization_id,
    class_group_id,
    batch_id,
    subject_id,
    teacher_id,
    session_date,
    start_time,
    end_time,
    session_type,
    room="",
    attendance_units=1
):
    connection = get_connection()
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
            attendance_units
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
        attendance_units
    ))

    session_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return session_id
def mark_session_attendance(session_id, student_id, rfid_uid):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO attendance_records
        (session_id, student_id, rfid_uid, status, marked_by)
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

def seed_demo_data():
    from werkzeug.security import generate_password_hash

    connection = get_connection()
    cursor = connection.cursor()

    # Demo organization create karo agar missing hai
    cursor.execute("""
        SELECT id
        FROM organizations
        WHERE code = ?
    """, ("DEMO001",))

    organization = cursor.fetchone()

    if organization is None:
        cursor.execute("""
            INSERT INTO organizations
            (name, organization_type, code, address, email, phone)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "Demo College",
            "College",
            "DEMO001",
            "",
            "",
            ""
        ))

        organization_id = cursor.lastrowid
    else:
        organization_id = organization[0]

    # Demo Admin create karo agar missing hai
    cursor.execute("""
        SELECT id
        FROM users
        WHERE lower(email) = lower(?)
    """, ("admin@demo.com",))

    user = cursor.fetchone()

    if user is None:
        password_hash = generate_password_hash("Admin@123")

        cursor.execute("""
            INSERT INTO users
            (
                organization_id,
                teacher_id,
                name,
                email,
                password_hash,
                role,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            organization_id,
            None,
            "Demo Admin",
            "admin@demo.com",
            password_hash,
            "Admin",
            "Active"
        ))

    connection.commit()
    connection.close()
