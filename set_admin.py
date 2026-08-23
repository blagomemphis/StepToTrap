#!/usr/bin/env python3
"""
Utility to set/reset a user's password and role.
Usage:
  python3 set_admin.py --email employee@gmail.com --password password123 --role employee
If user does not exist, it will be created with `username` derived from email.
"""
import os
import argparse
import psycopg2
from werkzeug.security import generate_password_hash

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'port': os.environ.get('DB_PORT', '5432'),
    'database': os.environ.get('DB_NAME', 'shop'),
    'user': os.environ.get('DB_USER', 'postgres'),
    'password': os.environ.get('DB_PASSWORD', '9999')
}

parser = argparse.ArgumentParser(description='Set/reset user password and role')
parser.add_argument('--email', required=False, default='employee@gmail.com')
parser.add_argument('--password', required=False, default='password123')
parser.add_argument('--role', required=False, default='employee')
args = parser.parse_args()

email = args.email
password = args.password
role = args.role

def main():
    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        cur.execute('SELECT id FROM users WHERE email = %s', (email,))
        row = cur.fetchone()
        pw_hash = generate_password_hash(password)
        if row:
            cur.execute('UPDATE users SET password = %s, role = %s, updated_at = CURRENT_TIMESTAMP WHERE email = %s', (pw_hash, role, email))
            print(f"Updated user {email} (set role={role})")
        else:
            username = email.split('@')[0]
            cur.execute('INSERT INTO users (email, username, password, role, created_at, updated_at) VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)', (email, username, pw_hash, role))
            print(f"Created user {email} with role={role}")
        conn.commit()
        cur.close()
    except Exception as e:
        print('Error:', e)
    finally:
        if conn:
            conn.close()

if __name__ == '__main__':
    main()
