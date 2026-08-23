import os
import psycopg2
from psycopg2.extras import RealDictCursor
from werkzeug.security import generate_password_hash

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'port': os.environ.get('DB_PORT', '5432'),
    'database': os.environ.get('DB_NAME', 'shop'),
    'user': os.environ.get('DB_USER', 'postgres'),
    'password': os.environ.get('DB_PASSWORD', '9999')
}

def init_database():
    """Initialize database with tables and sample data"""
    conn = None
    cur = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cur = conn.cursor()
        
        print("Creating tables...")
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                email VARCHAR(255) UNIQUE NOT NULL,
                username VARCHAR(255) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                first_name VARCHAR(255),
                last_name VARCHAR(255),
                phone VARCHAR(20),
                address TEXT,
                role VARCHAR(50) DEFAULT 'customer',
                is_blocked BOOLEAN DEFAULT FALSE,
                loyalty_points INT DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        try:
            cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS is_blocked BOOLEAN DEFAULT FALSE")
        except Exception:
            pass
        print("✓ Users table created")
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                description TEXT,
                category VARCHAR(100),
                brand VARCHAR(100),
                price DECIMAL(10, 2) NOT NULL,
                stock INT DEFAULT 0,
                image_url VARCHAR(255),
                color VARCHAR(100),
                type VARCHAR(100),
                size VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        print("✓ Products table created")
        
        try:
            cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS color VARCHAR(100)")
            cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS type VARCHAR(100)")
            cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS size VARCHAR(50)")
            print("✓ Products table migrated (color, type, size)")
        except Exception as e:
            print(f"⚠ Could not migrate products table: {e}")

        try:
            cur.execute('''
                CREATE TABLE IF NOT EXISTS product_sizes (
                    id SERIAL PRIMARY KEY,
                    product_id INT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                    size VARCHAR(50) NOT NULL,
                    stock INT DEFAULT 0,
                    UNIQUE(product_id, size)
                )
            ''')
            print("✓ Product sizes table created (product_sizes)")
        except Exception as e:
            print(f"⚠ Could not create product_sizes table: {e}")
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                user_id INT NOT NULL,
                status VARCHAR(50) DEFAULT 'pending',
                total_price DECIMAL(10, 2),
                delivery_date DATE,
                delivery_time VARCHAR(50),
                delivery_address TEXT,
                payment_method VARCHAR(50) DEFAULT 'cash',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        print("✓ Orders table created")
        try:
            cur.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_fee DECIMAL(10,2) DEFAULT 0")
            cur.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS used_points INT DEFAULT 0")
            print("✓ Orders table migrated (delivery_fee, used_points)")
        except Exception as e:
            print(f"⚠ Could not migrate orders table: {e}")
        try:
            cur.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_fee DECIMAL(10,2) DEFAULT 0")
            cur.execute("ALTER TABLE orders ADD COLUMN IF NOT EXISTS used_points INT DEFAULT 0")
            print("✓ Orders table migrated (delivery_fee, used_points)")
        except Exception as e:
            print(f"⚠ Could not migrate orders table: {e}")
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS order_items (
                id SERIAL PRIMARY KEY,
                order_id INT NOT NULL,
                product_id INT NOT NULL,
                quantity INT NOT NULL,
                price DECIMAL(10, 2),
                size VARCHAR(50),
                FOREIGN KEY (order_id) REFERENCES orders(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        ''')
        print("✓ Order items table created")
        try:
            cur.execute("ALTER TABLE order_items ADD COLUMN IF NOT EXISTS size VARCHAR(50)")
            print("✓ Order items table migrated (size)")
        except Exception as e:
            print(f"⚠ Could not migrate order_items table: {e}")

        cur.execute('''
            CREATE TABLE IF NOT EXISTS order_payments (
                payment_id SERIAL PRIMARY KEY,
                order_id INT NOT NULL,
                amount DECIMAL(10,2) NOT NULL CHECK (amount >= 0),
                method VARCHAR(50) NOT NULL,
                status VARCHAR(50) NOT NULL CHECK (status IN ('paid', 'pending')),
                payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE RESTRICT
            )
        ''')
        print("✓ Order payments table created (order_payments)")
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS cart (
                id SERIAL PRIMARY KEY,
                user_id INT NOT NULL,
                product_id INT NOT NULL,
                quantity INT NOT NULL,
                size VARCHAR(50),
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
        ''')
        print("✓ Cart table created")
        
        try:
            cur.execute("ALTER TABLE cart ADD COLUMN IF NOT EXISTS size VARCHAR(50)")
            print("✓ Cart table migrated (size)")
        except Exception as e:
            print(f"⚠ Could not migrate cart table: {e}")
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS favorites (
                id SERIAL PRIMARY KEY,
                user_id INT NOT NULL REFERENCES users(id),
                product_id INT NOT NULL REFERENCES products(id),
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, product_id)
            )
        ''')
        print("✓ Favorites table created")

        try:
            cur.execute('''
                CREATE TABLE IF NOT EXISTS reviews (
                    id SERIAL PRIMARY KEY,
                    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    product_id INT REFERENCES products(id) ON DELETE SET NULL,
                    rating INT NOT NULL CHECK (rating >= 1 AND rating <= 5),
                    comment TEXT,
                    photo_url TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            print("✓ Reviews table created")
            # ensure photo_url exists on older schemas
            try:
                cur.execute("ALTER TABLE reviews ADD COLUMN IF NOT EXISTS photo_url TEXT")
            except Exception:
                pass
        except Exception as e:
            print(f"⚠ Could not create reviews table: {e}")

        try:
            cur.execute('''
                CREATE TABLE IF NOT EXISTS return_requests (
                    id SERIAL PRIMARY KEY,
                    user_id INT NOT NULL REFERENCES users(id),
                    order_id INT NOT NULL REFERENCES orders(id),
                    order_item_id INT NOT NULL REFERENCES order_items(id),
                    product_id INT NOT NULL REFERENCES products(id),
                    quantity INT NOT NULL DEFAULT 1,
                    reason TEXT,
                    photo_url TEXT,
                    status VARCHAR(50) DEFAULT 'requested',
                    inspection_result VARCHAR(50),
                    admin_id INT REFERENCES users(id),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    auto_approved_at TIMESTAMP,
                    processed_at TIMESTAMP,
                    note TEXT
                )
            ''')
            print("✓ Return requests table created (return_requests)")
            # ensure photo_url column exists on older schemas
            try:
                cur.execute("ALTER TABLE return_requests ADD COLUMN IF NOT EXISTS photo_url TEXT")
            except Exception:
                pass
        except Exception as e:
            print(f"⚠ Could not create return_requests table: {e}")

        try:
            cur.execute('''
                CREATE TABLE IF NOT EXISTS refunds (
                    id SERIAL PRIMARY KEY,
                    user_id INT NOT NULL REFERENCES users(id),
                    order_id INT NOT NULL REFERENCES orders(id),
                    amount DECIMAL(10,2) NOT NULL,
                    processed_by INT REFERENCES users(id),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            print("✓ Refunds table created (refunds)")
        except Exception as e:
            print(f"⚠ Could not create refunds table: {e}")

        try:
            indexes_sql_path = os.path.join(os.path.dirname(__file__), 'sql', 'create_indexes.sql')
            if os.path.exists(indexes_sql_path):
                with open(indexes_sql_path, 'r', encoding='utf-8') as f:
                    sql = f.read()
                for stmt in [s.strip() for s in sql.split(';') if s.strip()]:
                    cur.execute(stmt)
                print("✓ Indexes created (from sql/create_indexes.sql)")
            else:
                print(f"⚠ Indexes SQL file not found: {indexes_sql_path}")
        except Exception as e:
            print(f"⚠ Could not create indexes: {e}")
        # Execute any other SQL files in the sql/ directory (functions, triggers, etc.)
        try:
            sql_dir = os.path.join(os.path.dirname(__file__), 'sql')
            if os.path.isdir(sql_dir):
                for fname in sorted(os.listdir(sql_dir)):
                    if not fname.lower().endswith('.sql'):
                        continue
                    if fname == 'create_indexes.sql':
                        continue
                    path = os.path.join(sql_dir, fname)
                    try:
                        with open(path, 'r', encoding='utf-8') as f:
                            content = f.read()
                        # If file contains function or trigger definitions, execute whole content
                        low = content.lower()
                        if 'create or replace function' in low or 'create function' in low or 'create trigger' in low or 'drop trigger' in low:
                            cur.execute(content)
                        else:
                            for stmt in [s.strip() for s in content.split(';') if s.strip()]:
                                cur.execute(stmt)
                        print(f"✓ Executed SQL file: {fname}")
                    except Exception as e:
                        conn.rollback()
                        print(f"⚠ Could not execute {fname}: {e}")
            else:
                print(f"⚠ SQL directory not found: {sql_dir}")
        except Exception as e:
            print(f"⚠ Error while executing sql files: {e}")
        
        print("\nAdding sample data...")
        
        sample_users = [
            ('client@gmail.com', 'customer', 'Иван', 'Иванов', 'customer'),
            ('employee@gmail.com', 'employee', 'Александр', 'Александров', 'employee'),
            ('courier@gmail.com', 'courier2', 'Егор', 'Егоров', 'courier'),
            ('warehouse@gmail.com', 'warehouse', 'Артем', 'Артемов', 'warehouse'),
        ]
        
        for email, username, first_name, last_name, role in sample_users:
            password_hash = generate_password_hash('password123')
            try:
                cur.execute('''
                    INSERT INTO users (email, username, password, first_name, last_name, role)
                    VALUES (%s, %s, %s, %s, %s, %s)
                ''', (email, username, password_hash, first_name, last_name, role))
                print(f"✓ Added user: {email}")
            except psycopg2.IntegrityError:
                conn.rollback()
                print(f"⚠ User already exists: {email}")
        
        sample_products = [
            ('A Cold Wall', 'Классическая черная футболка из 100% хлопка', 'мужское', 'a cold wall', 9000.00, 15, '/static/img/clothing/acw-tshirt.jpg', 'Черный', 'Футболка', 'M, L, XL'),
            ('Stone Island', 'Комфортный свитшот из мягкого хлопка', 'мужское', 'stone island', 30000.00, 10, '/static/img/clothing/si-sweatshirt.jpg', 'Серый', 'Кофта', 'L, XXL'),
            ('Stone Island', 'Стильная куртка с внешними карманами', 'верхняя одежда,мужское', 'stone island', 90000.00, 8, '/static/img/clothing/si-jacket.jpg','Черный', 'Куртка', 'M'),
            ('C.P. Company', 'Фирменная шапка с линзами', 'аксессуары,мужское', 'c.p. company', 16000.00, 12, '/static/img/clothing/cp-hat.jpg', 'Черный', 'Шапка', 'One Size'),
            ('Cav Empt', 'Премиальное худи с фирменным патчем', 'мужское', 'cav empt', 30000.00, 6, '/static/img/clothing/ce-hoodie.jpg', 'Черный', 'Кофта', 'L'),
            ('Nike Air Force 1', 'Классические кроссовки Nike Air Force 1', 'обувь,мужское', 'nike', 16000.00, 20, '/static/img/clothing/af1.jpg', 'Белый', 'Кроссовки', '42, 43, 44'),
            ('A Cold Wall', 'Футуристическая сумка A Cold Wall', 'аксессуары,мужское', 'a cold wall', 12000.00, 7, '/static/img/clothing/acw-bag.jpg', 'Черный', 'Сумка', 'One Size'),
            ('A Cold Wall', 'Рефлективное худи A Cold Wall', 'мужское', 'a cold wall', 45000.00, 3, '/static/img/clothing/acw-hoodie.jpg', 'Черный', 'Кофта', 'L'),
            ('True Religion', 'Прямые джинсы True Religion', 'мужское', 'true religion', 21000.00, 12, '/static/img/clothing/tr.jpg', 'Черный', 'Джинсы', '30, 32, 34'),
            ('Nike Air Jordan 3 Black Cat', 'Кроссовки Nike Air Jordan 3 Black Cat', 'обувь,мужское', 'nike', 30000.00, 5, '/static/img/clothing/aj3.jpg', 'Черный', 'Кроссовки', '43, 44, 45'),
            ('Nike Air Jordan 13 Midnight Navy', 'Кроссовки Nike Air Jordan 13 Midnight Navy', 'обувь,мужское', 'nike', 35000.00, 8, '/static/img/clothing/aj13.jpg', 'Белый', 'Кроссовки', '40, 43, 45, 46'),
            ('Ferragamo Belt', 'Ремень Ferragamo', 'аксессуары,мужское', 'ferragamo', 40000.00, 4, '/static/img/clothing/ferragamo.jpg', 'Черный', 'Ремень', '90, 95, 100'),
        ]
        
        for name, description, category, brand, price, stock, image_url, color, clothing_type, size in sample_products:
            try:
                cur.execute('''
                    INSERT INTO products (name, description, category, brand, price, stock, image_url, color, type, size)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                ''', (name, description, category, brand, price, stock, image_url, color, clothing_type, size))
                prod_row = cur.fetchone()
                prod_id = prod_row[0] if prod_row else None

                if prod_id and size:
                    tokens = [t.strip() for t in size.split(',') if t.strip()]
                    explicit = False
                    parsed = []
                    for tok in tokens:
                        if ':' in tok:
                            explicit = True
                            parts = tok.split(':')
                            sz = parts[0].strip()
                            try:
                                cnt = int(parts[1].strip())
                            except Exception:
                                cnt = 0
                            parsed.append((sz, cnt))
                        else:
                            parsed.append((tok, None))

                    if explicit:
                        for sz, cnt in parsed:
                            try:
                                cur.execute('''INSERT INTO product_sizes (product_id, size, stock) VALUES (%s, %s, %s) ON CONFLICT (product_id, size) DO UPDATE SET stock = EXCLUDED.stock''', (prod_id, sz.upper(), cnt))
                            except Exception:
                                conn.rollback()
                    else:
                        names_only = [p[0] for p in parsed]
                        n = len(names_only)
                        if n > 0:
                            base = stock // n if n else 0
                            rem = stock - base * n
                            for i, sz in enumerate(names_only):
                                cnt = base + (1 if i < rem else 0)
                                try:
                                    cur.execute('''INSERT INTO product_sizes (product_id, size, stock) VALUES (%s, %s, %s) ON CONFLICT (product_id, size) DO UPDATE SET stock = EXCLUDED.stock''', (prod_id, sz.upper(), cnt))
                                except Exception:
                                    conn.rollback()

                print(f"✓ Added product: {name} ({brand})")
            except psycopg2.IntegrityError:
                conn.rollback()
                print(f"⚠ Product already exists: {name}")
        
        conn.commit()
        print("\n✓ Database initialized successfully!")
        
    except psycopg2.OperationalError as e:
        print(f"✗ Database connection error: {e}")
        print("Make sure PostgreSQL is running and credentials are correct.")
        # Attempt to create the database if it does not exist
        msg = str(e).lower()
        target_db = DB_CONFIG.get('database')
        if 'does not exist' in msg or f'database "{target_db}" does not exist' in msg:
            try:
                tmp_cfg = DB_CONFIG.copy()
                tmp_cfg['database'] = os.environ.get('DB_SUPER_DB', 'postgres')
                tmp_conn = psycopg2.connect(**tmp_cfg)
                tmp_conn.autocommit = True
                tmp_cur = tmp_conn.cursor()
                tmp_cur.execute(f'CREATE DATABASE "{target_db}"')
                tmp_cur.close()
                tmp_conn.close()
                print(f"✓ Created missing database: {target_db}")
                # Retry initialization once
                init_database()
                return
            except Exception as e2:
                print(f"⚠ Could not create database {target_db}: {e2}")
        return
    except Exception as e:
        print(f"✗ Error: {e}")
        if conn is not None:
            conn.rollback()
    finally:
        if cur is not None:
            try:
                cur.close()
            except Exception:
                pass
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

if __name__ == '__main__':
    init_database()
