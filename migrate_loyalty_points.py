#!/usr/bin/env python3
"""
Migration script to add loyalty_points column to users table
Run this script if you get "column loyalty_points does not exist" error
"""

import psycopg2
import os

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'port': os.environ.get('DB_PORT', '5432'),
    'database': os.environ.get('DB_NAME', 'shop'),
    'user': os.environ.get('DB_USER', 'postgres'),
    'password': os.environ.get('DB_PASSWORD', '0000')
}

def migrate():
    """Add loyalty_points column to users table"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        
        # Check if column already exists
        cur.execute("""
            SELECT column_name FROM information_schema.columns 
            WHERE table_name = 'users' AND column_name = 'loyalty_points'
        """)
        
        if cur.fetchone():
            print("✓ Column 'loyalty_points' already exists in 'users' table")
            cur.close()
            conn.close()
            return
        
        # Add the column
        print("Adding 'loyalty_points' column to 'users' table...")
        cur.execute("""
            ALTER TABLE users 
            ADD COLUMN loyalty_points INT DEFAULT 0
        """)
        
        conn.commit()
        print("✓ Migration completed successfully!")
        print("✓ Column 'loyalty_points' added to 'users' table with default value 0")
        
        cur.close()
        conn.close()
        
    except Exception as e:
        print(f"✗ Migration failed: {e}")
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        exit(1)

if __name__ == '__main__':
    migrate()
