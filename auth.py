from werkzeug.security import generate_password_hash, check_password_hash
from database import get_connection


def get_user_by_email(email):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            organization_id,
            teacher_id,
            name,
            email,
            password_hash,
            role,
            status
        FROM users
        WHERE lower(email) = lower(?)
    """, (email.strip(),))

    user = cursor.fetchone()
    connection.close()

    return user


def create_password_hash(password):
    return generate_password_hash(password)


def verify_password(password, password_hash):
    return check_password_hash(password_hash, password)



