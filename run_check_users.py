#!/usr/bin/env python3
import os
import psycopg2
from psycopg2.extras import RealDictCursor
from werkzeug.security import check_password_hash

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'port': os.environ.get('DB_PORT', '5432'),
    'database': os.environ.get('DB_NAME', 'shop'),
    'user': os.environ.get('DB_USER', 'postgres'),
    'password': os.environ.get('DB_PASSWORD', '9999')
}

EXPECTED_PASS = 'password123'
TARGETS = ['employee@gmail.com', 'client@gmail.com']

def main():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        print('DB_CONN_ERROR', e)
        return
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT id,email,role,password FROM users WHERE email = ANY(%s)", (TARGETS,))
        rows = cur.fetchall()
        if not rows:
            print('NO_USERS_FOUND')
        for r in rows:
            email = r['email']
            role = r['role']
            pw = r['password']
            ok = False
            try:
                ok = check_password_hash(pw, EXPECTED_PASS)
            except Exception as e:
                ok = False
            print(f"USER|{email}|role={role}|password_matches={ok}")

        # Check SECRET_KEY mention
        # Read app.py for default secret
        try:
            with open('app.py','r',encoding='utf-8') as f:
                content = f.read()
            if "your-secret-key-change-in-production" in content:
                print('SECRET_KEY_STATUS|using_default_in_code')
            else:
                print('SECRET_KEY_STATUS|custom_in_code_or_env')
        except Exception as e:
            print('SECRET_KEY_STATUS|unknown', e)

    finally:
        cur.close()
        conn.close()

if __name__ == '__main__':
    main()
