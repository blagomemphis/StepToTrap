import threading
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import jwt
from datetime import datetime, timedelta, timezone
from functools import wraps
import psycopg2
from psycopg2.extras import RealDictCursor
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import math

app = Flask(__name__)
CORS(app)
app.secret_key = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production')

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'port': os.environ.get('DB_PORT', '5432'),
    'database': os.environ.get('DB_NAME', 'shop'),
    'user': os.environ.get('DB_USER', 'postgres'),
    'password': os.environ.get('DB_PASSWORD', '9999')
}

EMAIL_CONFIG = {
    'smtp_server': os.environ.get('SMTP_SERVER', 'smtp.gmail.com'),
    'smtp_port': int(os.environ.get('SMTP_PORT', '587')),
    'sender_email': os.environ.get('SENDER_EMAIL', 'your-email@gmail.com'),
    'sender_password': os.environ.get('SENDER_PASSWORD', 'your-app-password')
}

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'img', 'clothing')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
MAX_FILE_SIZE = 10 * 1024 * 1024  

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def send_email(recipient_email, subject, body_html):
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = EMAIL_CONFIG['sender_email']
        msg['To'] = recipient_email
        part = MIMEText(body_html, 'html', 'utf-8')
        msg.attach(part)
        with smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port']) as server:
            server.starttls()
            server.login(EMAIL_CONFIG['sender_email'], EMAIL_CONFIG['sender_password'])
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"Error sending email: {e}")
        return False

def get_db_connection():
    """Get database connection"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        print(f"Database connection error: {e}")
        return None

ERROR_TRANSLATIONS = {
    'Database error': 'Ошибка базы данных',
    'Internal error': 'Внутренняя ошибка',
    'Forbidden': 'Доступ запрещён',
    'Invalid credentials': 'Неверные данные для входа',
    'Email or username already exists': 'Email или имя пользователя уже существуют',
    'Order not found': 'Заказ не найден',
    'Order item not found': 'Товар в заказе не найден',
    'Order already cancelled': 'Заказ уже отменён',
    'Cannot cancel order after it has been handed to the courier': 'Нельзя отменить заказ после передачи курьеру',
    'Cannot cancel shipped order': 'Нельзя отменить заказ после передачи курьеру',
    'Cannot cancel order in processing status': 'Нельзя отменить заказ после начала обработки',
    'Invalid rating': 'Неверная оценка',
    'You have already reviewed this product': 'Вы уже оставили отзыв на этот товар',
    'Failed to submit review': 'Не удалось отправить отзыв',
    'Failed to manage review': 'Не удалось обработать отзыв',
    'Failed to cancel order': 'Не удалось отменить заказ',
    'Invalid status for courier update': 'Недопустимый статус для обновления курьером',
    'Order is not shipped yet': 'Заказ ещё не передан курьеру',
    'Order is not in processing status': 'Заказ не находится в статусе "В обработке"',
    'Return request not found': 'Заявка на возврат не найдена',
    'Return request already processed': 'Заявка на возврат уже обработана',
    'inspection_result must be "accepted" or "rejected"': 'inspection_result должно быть "accepted" или "rejected"',
}

@app.after_request
def translate_json_errors(response):
    try:
        if response.is_json:
            payload = response.get_json(silent=True)
            if isinstance(payload, dict) and isinstance(payload.get('error'), str):
                payload['error'] = ERROR_TRANSLATIONS.get(payload['error'], payload['error'])
                response.set_data(json.dumps(payload, ensure_ascii=False))
                response.headers['Content-Type'] = 'application/json; charset=utf-8'
    except Exception:
        pass
    return response

def init_db():
    """Initialize database with tables"""
    conn = get_db_connection()
    if not conn:
        print("Failed to connect to database")
        return
    
    cur = conn.cursor()
    try:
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
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                description TEXT,
                category VARCHAR(100),
                price DECIMAL(10, 2) NOT NULL,
                stock INT DEFAULT 0,
                image_url VARCHAR(500),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        try:
            cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS images JSONB")
        except Exception:
            pass
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id SERIAL PRIMARY KEY,
                user_id INT NOT NULL REFERENCES users(id),
                total_price DECIMAL(10, 2),
                delivery_fee DECIMAL(10,2) DEFAULT 0,
                used_points INT DEFAULT 0,
                status VARCHAR(50) DEFAULT 'pending',
                delivery_date DATE,
                delivery_time VARCHAR(50),
                delivery_address TEXT,
                payment_method VARCHAR(50) DEFAULT 'cash',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS order_items (
                id SERIAL PRIMARY KEY,
                order_id INT NOT NULL REFERENCES orders(id),
                product_id INT NOT NULL REFERENCES products(id),
                quantity INT NOT NULL,
                price DECIMAL(10, 2) NOT NULL,
                size VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        try:
            cur.execute("ALTER TABLE order_items ADD COLUMN IF NOT EXISTS size VARCHAR(50)")
        except:
            pass
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS cart (
                id SERIAL PRIMARY KEY,
                user_id INT NOT NULL REFERENCES users(id),
                product_id INT NOT NULL REFERENCES products(id),
                quantity INT NOT NULL,
                size VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        try:
            cur.execute("ALTER TABLE cart ADD COLUMN IF NOT EXISTS size VARCHAR(50)")
        except:
            pass
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS favorites (
                id SERIAL PRIMARY KEY,
                user_id INT NOT NULL REFERENCES users(id),
                product_id INT NOT NULL REFERENCES products(id),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, product_id)
            )
        ''')
        
        cur.execute('''
            CREATE TABLE IF NOT EXISTS reviews (
                id SERIAL PRIMARY KEY,
                user_id INT NOT NULL REFERENCES users(id),
                product_id INT REFERENCES products(id),
                rating INT NOT NULL CHECK (rating >= 1 AND rating <= 5),
                comment TEXT,
                photo_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # make sure existing installs have the column
        try:
            cur.execute('ALTER TABLE reviews ADD COLUMN IF NOT EXISTS photo_url TEXT')
        except Exception:
            pass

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
                status VARCHAR(50) DEFAULT 'requested', -- requested, approved, rejected, processed
                inspection_result VARCHAR(50), -- accepted, rejected
                admin_id INT REFERENCES users(id),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                auto_approved_at TIMESTAMP,
                processed_at TIMESTAMP,
                note TEXT
            )
        ''')
        # Ensure only one return request can exist per order_item
        try:
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_return_requests_order_item ON return_requests(order_item_id)")
        except Exception:
            pass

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
        
        conn.commit()
        print("Database initialized successfully")
    except Exception as e:
        conn.rollback()
        print(f"Error initializing database: {e}")
    finally:
        cur.close()
        conn.close()

def login_required(f):
    """Decorator to check if user is logged in"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def api_login_required(f):
    """Decorator to check if user is logged in for API routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Decorator to check if user is admin or employee"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401

        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500

        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
            user = cur.fetchone()
            if not user or (user['role'] != 'admin' and user['role'] != 'employee'):
                return jsonify({'error': 'Forbidden'}), 403
        except Exception as e:
            print(f"Admin check error: {e}")
            return jsonify({'error': 'Internal error'}), 500
        finally:
            cur.close()
            conn.close()
        return f(*args, **kwargs)
    return decorated_function

def courier_required(f):
    """Decorator to check if user is courier"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401

        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500

        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
            user = cur.fetchone()
            if not user or user['role'] != 'courier':
                return jsonify({'error': 'Forbidden'}), 403
        except Exception as e:
            print(f"Courier check error: {e}")
            return jsonify({'error': 'Internal error'}), 500
        finally:
            cur.close()
            conn.close()
        return f(*args, **kwargs)
    return decorated_function

def warehouse_required(f):
    """Decorator to check if user is warehouse"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401

        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500

        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
            user = cur.fetchone()
            if not user or user['role'] != 'warehouse':
                return jsonify({'error': 'Forbidden'}), 403
        except Exception as e:
            print(f"Warehouse check error: {e}")
            return jsonify({'error': 'Internal error'}), 500
        finally:
            cur.close()
            conn.close()
        return f(*args, **kwargs)
    return decorated_function

def customer_required(f):
    """Decorator to check if user is a customer for page routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))

        role = session.get('role')
        if role == 'courier':
            return redirect(url_for('courier_panel'))
        
        return f(*args, **kwargs)
    return decorated_function


def api_customer_required(f):
    """Decorator to check if API caller is authenticated customer"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Unauthorized'}), 401
        role = session.get('role')
        if role != 'customer':
            return jsonify({'error': 'Forbidden'}), 403
        return f(*args, **kwargs)
    return decorated_function

def process_refund(conn, user_id, order_id, amount, admin_id=None):
    """Record a refund and adjust order total_price."""
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO refunds (user_id, order_id, amount, processed_by) VALUES (%s, %s, %s, %s)",
                    (user_id, order_id, amount, admin_id))
        cur.execute("UPDATE orders SET total_price = GREATEST(0, COALESCE(total_price,0) - %s), updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                    (amount, order_id))
        conn.commit()
        cur.close()
        return True
    except Exception as e:
        print(f"Error processing refund: {e}")
        try:
            conn.rollback()
        except:
            pass
        return False


def customer_has_active_orders(conn, user_id):
    """Return True if customer has any unfinished orders."""
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT 1
            FROM orders
            WHERE user_id = %s
              AND status NOT IN ('delivered', 'cancelled')
            LIMIT 1
            """,
            (user_id,)
        )
        return cur.fetchone() is not None
    finally:
        cur.close()


def customer_has_open_return_requests(conn, user_id):
    """Return True if customer has any return request that is not fully resolved yet."""
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT 1
            FROM return_requests
            WHERE user_id = %s
              AND status IN ('requested', 'approved', 'received')
            LIMIT 1
            """,
            (user_id,)
        )
        return cur.fetchone() is not None
    finally:
        cur.close()

@app.route('/')
def index():
    """Homepage"""
    conn = get_db_connection()
    if not conn:
        return render_template('index.html', popular_products=[], reviews=get_reviews())
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('''
            SELECT p.*, COUNT(oi.product_id) as order_count
            FROM products p
            LEFT JOIN order_items oi ON p.id = oi.product_id
            GROUP BY p.id
            ORDER BY order_count DESC
            LIMIT 4
        ''')
        popular_products = cur.fetchall()
        
        return render_template('index.html', popular_products=popular_products, reviews=get_reviews())
    finally:
        cur.close()
        conn.close()


@app.route('/api/returns', methods=['POST'])
@api_customer_required
def create_return_request():
    """Customer creates a return request for an order item.
    If the order was delivered within last 7 days, the system auto-approves and notifies admin.
    """
    # support both JSON and multipart/form-data (for photo upload)
    photo_file = None
    if request.content_type and request.content_type.startswith('multipart/form-data'):
        order_item_id = request.form.get('order_item_id')
        reason = request.form.get('reason', '')
        photo_file = request.files.get('photo')
    else:
        data = request.get_json() or {}
        order_item_id = data.get('order_item_id')
        reason = data.get('reason', '')
        # photo cannot be sent in pure JSON
        photo_file = None

    if not order_item_id:
        return jsonify({'error': 'order_item_id is required'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('''SELECT oi.*, o.user_id, o.status as order_status, o.updated_at as order_updated_at, p.id as product_id, p.name as product_name
                       FROM order_items oi
                       JOIN orders o ON oi.order_id = o.id
                       JOIN products p ON oi.product_id = p.id
                       WHERE oi.id = %s''', (order_item_id,))
        oi = cur.fetchone()
        if not oi:
            return jsonify({'error': 'Товар в заказе не найден'}), 404

        if oi['user_id'] != session.get('user_id'):
            return jsonify({'error': 'Forbidden'}), 403

        if oi['order_status'] != 'delivered':
            return jsonify({'error': 'Для оформления возврата заказ должен быть доставлен'}), 400

        # Determine delivered timestamp (use order.updated_at as delivered time)
        delivered_at = oi.get('order_updated_at')
        if not delivered_at:
            return jsonify({'error': 'Время доставки неизвестно; заявка на возврат не может быть принята'}), 400

        delivered_dt = delivered_at
        try:
            if isinstance(delivered_dt, str):
                try:
                    delivered_dt = datetime.fromisoformat(delivered_dt)
                except Exception:
                    parsed = None
                    for fmt in ('%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S'):
                        try:
                            parsed = datetime.strptime(delivered_dt, fmt)
                            break
                        except Exception:
                            continue
                    if parsed is None:
                        raise ValueError('Unrecognized timestamp format')
                    delivered_dt = parsed
            if isinstance(delivered_dt, datetime):
                if delivered_dt.tzinfo is not None:
                    delivered_dt = delivered_dt.astimezone(timezone.utc).replace(tzinfo=None)
            else:
                return jsonify({'error': 'Неверный формат времени доставки'}), 400
        except Exception as e:
            import traceback
            print('Error parsing delivery timestamp:', e)
            traceback.print_exc()
            return jsonify({'error': 'Неверное время доставки'}), 400

        now_utc = datetime.utcnow()
        delta = now_utc - delivered_dt
        if delta.total_seconds() > 7 * 24 * 3600:
            return jsonify({'error': 'Срок возврата (7 дней) истёк'}), 400

        # Prevent duplicate return requests for the same order item
        cur.execute('SELECT id FROM return_requests WHERE order_item_id = %s', (order_item_id,))
        if cur.fetchone():
            return jsonify({'error': 'Заявка на возврат для этого товара уже существует'}), 400

        # handle optional photo upload path
        photo_url = None
        if photo_file:
            # save file to static/uploads/return_photos
            import uuid, os
            filename = secure_filename(photo_file.filename)
            if filename:
                ext = os.path.splitext(filename)[1]
                unique = f"{uuid.uuid4().hex}{ext}"
                upload_dir = os.path.join(app.root_path, 'static', 'uploads', 'return_photos')
                os.makedirs(upload_dir, exist_ok=True)
                dest_path = os.path.join(upload_dir, unique)
                photo_file.save(dest_path)
                # build URL path
                photo_url = f"/static/uploads/return_photos/{unique}"

        # attempt the insert; if the photo_url column doesn't yet exist we try to add it and retry
        insert_sql = '''INSERT INTO return_requests (user_id, order_id, order_item_id, product_id, quantity, reason, status, auto_approved_at, photo_url)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, %s) RETURNING id, created_at'''
        try:
            cur.execute(insert_sql,
                        (session['user_id'], oi['order_id'], order_item_id, oi['product_id'], oi.get('quantity', 1), reason, 'requested', photo_url))
        except Exception as e:
            # handle undefined column by adding it then retrying
            if isinstance(e, psycopg2.errors.UndefinedColumn) and 'photo_url' in str(e):
                # abort current transaction before making schema changes
                conn.rollback()
                try:
                    cur.execute('ALTER TABLE return_requests ADD COLUMN photo_url TEXT')
                    conn.commit()
                    # start a fresh transaction/cursor for the insert
                    cur = conn.cursor(cursor_factory=RealDictCursor)
                    cur.execute(insert_sql,
                                (session['user_id'], oi['order_id'], order_item_id, oi['product_id'], oi.get('quantity', 1), reason, 'requested', photo_url))
                except Exception:
                    # if it still fails, propagate
                    raise
            else:
                raise
        rr = cur.fetchone()
        conn.commit()

        try:
            subject = f"Новая заявка на возврат #{rr['id']}"
            body = f"Пользователь ID {session.get('user_id')} создал заявку на возврат товара {oi.get('product_name')} (order_item_id={order_item_id}). Автоматически одобрена системой. Пожалуйста, выполните проверку при поступлении товара."
            threading.Thread(target=send_email, args=( 'employee@gmail.com', subject, body)).start()
        except Exception as e:
            print('Failed to send return notification email:', e)

        return jsonify({'success': True, 'request_id': rr['id']}), 201
    except Exception as e:
        conn.rollback()
        import traceback
        print('Error creating return request:', e)
        traceback.print_exc()
        return jsonify({'error': 'Internal error'}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/user/returns')
@api_customer_required
def list_user_returns():
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT rr.*, p.name as product_name FROM return_requests rr JOIN products p ON rr.product_id = p.id WHERE rr.user_id = %s ORDER BY rr.created_at DESC', (session['user_id'],))
        rows = cur.fetchall()
        return jsonify(rows)
    except Exception as e:
        print('Error listing user returns:', e)
        return jsonify({'error': 'Internal error'}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/user/returns/<int:return_id>/confirm-shipment', methods=['POST'])
@api_customer_required
def user_confirm_return_shipment(return_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT * FROM return_requests WHERE id = %s AND user_id = %s', (return_id, session['user_id']))
        rr = cur.fetchone()
        if not rr:
            return jsonify({'error': 'Заявка на возврат не найдена'}), 404

        if rr['status'] != 'approved':
            return jsonify({'error': 'Заявка должна быть одобрена администратором перед отправкой товара'}), 400

        # Update status to 'received' - waiting for admin confirmation
        cur.execute('UPDATE return_requests SET status = %s WHERE id = %s', ('received', return_id))
        conn.commit()
        
        # Notify admin
        try:
            admins_sql = 'SELECT email FROM users WHERE role IN (%s, %s)'
            cur.execute(admins_sql, ('admin', 'employee'))
            admins = cur.fetchall()
            for admin in admins:
                subject = f"Товар по возврату #{return_id} отправлен"
                body = f"Пользователь подтвердил отправку товара по возврату #{return_id}. Пожалуйста, проверьте его получение и подтвердите возврат денежных средств."
                threading.Thread(target=send_email, args=(admin['email'], subject, body)).start()
        except Exception:
            pass

        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print('Error confirming return shipment:', e)
        return jsonify({'error': 'Internal error'}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/admin/returns')
@admin_required
def admin_list_returns():
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT rr.*, u.email as user_email, p.name as product_name FROM return_requests rr JOIN users u ON rr.user_id = u.id JOIN products p ON rr.product_id = p.id ORDER BY rr.created_at DESC')
        rows = cur.fetchall()
        return jsonify(rows)
    except Exception as e:
        print('Error listing admin returns:', e)
        return jsonify({'error': 'Internal error'}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/admin/returns/<int:return_id>/inspect', methods=['POST'])
@admin_required
def admin_inspect_return(return_id):
    data = request.get_json() or {}
    result = data.get('inspection_result')  # 'accepted' or 'rejected'
    note = data.get('note', '')

    if result not in ('accepted', 'rejected'):
        return jsonify({'error': 'inspection_result должно быть "accepted" или "rejected"'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT * FROM return_requests WHERE id = %s', (return_id,))
        rr = cur.fetchone()
        if not rr:
            return jsonify({'error': 'Заявка на возврат не найдена'}), 404

        if rr['status'] == 'processed':
            return jsonify({'error': 'Заявка на возврат уже обработана'}), 400

        # If accepted -> move to 'approved' status (waiting for user to ship item back)
        if result == 'accepted':
            cur.execute('UPDATE return_requests SET inspection_result = %s, status = %s, admin_id = %s, processed_at = CURRENT_TIMESTAMP, note = %s WHERE id = %s',
                        (result, 'approved', session['user_id'], note, return_id))

            # notify user
            try:
                subject = f"Возврат #{return_id} одобрен"
                body = f"Ваша заявка на возврат товара была одобрена. Пожалуйста, отправьте товар обратно в магазин. После получения товара деньги будут возвращены на Вашу учётную запись."
                threading.Thread(target=send_email, args=(get_user_email(rr['user_id']), subject, body)).start()
            except Exception:
                pass

        else:
            # rejected -> mark as processed immediately
            cur.execute('UPDATE return_requests SET inspection_result = %s, status = %s, admin_id = %s, processed_at = CURRENT_TIMESTAMP, note = %s WHERE id = %s',
                        (result, 'processed', session['user_id'], note, return_id))

            # notify user
            try:
                subject = f"Возврат #{return_id} отклонён"
                body = f"Ваша заявка на возврат товара была отклонена после проверки. Примечание: {note}"
                threading.Thread(target=send_email, args=(get_user_email(rr['user_id']), subject, body)).start()
            except Exception:
                pass

        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print('Error inspecting return request:', e)
        return jsonify({'error': 'Internal error'}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/admin/returns/<int:return_id>/receive', methods=['POST'])
@admin_required
def admin_receive_return(return_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT * FROM return_requests WHERE id = %s', (return_id,))
        rr = cur.fetchone()
        if not rr:
            return jsonify({'error': 'Заявка на возврат не найдена'}), 404

        if rr['status'] not in ('received', 'approved'):
            return jsonify({'error': 'Возврат должен быть в статусе "одобрен" или "товар отправлен"'}), 400

        # Mark as processed and process refund
        cur.execute('UPDATE return_requests SET status = %s WHERE id = %s', ('processed', return_id))

        # Load order item details so we can restore stock correctly
        cur.execute('SELECT price, size FROM order_items WHERE id = %s', (rr['order_item_id'],))
        oi = cur.fetchone()
        amount = 0
        if oi and oi.get('price') is not None:
            try:
                amount = float(oi['price']) * float(rr['quantity'])
            except:
                amount = 0

        # Restock product: if size exists, restore both the size row and the total stock
        size_value = (oi.get('size') or '').strip() if oi else ''
        if size_value:
            try:
                cur.execute(
                    'UPDATE product_sizes SET stock = COALESCE(stock, 0) + %s WHERE product_id = %s AND UPPER(TRIM(size)) = %s',
                    (rr['quantity'], rr['product_id'], size_value.upper())
                )
            except Exception:
                # If size-level stock cannot be updated, fall back to the general product stock
                pass

        cur.execute(
            'UPDATE products SET stock = COALESCE(stock,0) + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s',
            (rr['quantity'], rr['product_id'])
        )

        # Create refund record and adjust order total
        process_refund(conn, rr['user_id'], rr['order_id'], amount, admin_id=session['user_id'])

        # Notify user
        try:
            subject = f"Возврат #{return_id} подтверждён"
            body = f"Ваш товар был получен и проверен. Сумма {amount} ₽ была возвращена на Вашу учётную запись."
            threading.Thread(target=send_email, args=(get_user_email(rr['user_id']), subject, body)).start()
        except Exception:
            pass

        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print('Error receiving return:', e)
        return jsonify({'error': 'Internal error'}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/admin/returns/<int:return_id>/reject-after-receive', methods=['POST'])
@admin_required
def admin_reject_return_after_receive(return_id):
    """Reject return after receiving the item (no refund, item returned to user)"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT * FROM return_requests WHERE id = %s', (return_id,))
        rr = cur.fetchone()
        if not rr:
            return jsonify({'error': 'Заявка на возврат не найдена'}), 404

        if rr['status'] not in ('received', 'approved'):
            return jsonify({'error': 'Возврат должен быть в статусе "товар отправлен" или "одобрен"'}), 400

        # Mark as processed (rejected after receive) - no refund
        cur.execute('UPDATE return_requests SET status = %s, inspection_result = %s WHERE id = %s', 
                    ('processed', 'rejected', return_id))

        # Notify user
        try:
            subject = f"Возврат #{return_id} отклонён"
            body = f"После проверки товара принято решение не возвращать деньги."
            threading.Thread(target=send_email, args=(get_user_email(rr['user_id']), subject, body)).start()
        except Exception:
            pass

        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print('Error rejecting return after receive:', e)
        return jsonify({'error': 'Internal error'}), 500
    finally:
        cur.close()
        conn.close()


def get_user_email(user_id):
    conn = get_db_connection()
    if not conn:
        return None
    cur = conn.cursor()
    try:
        cur.execute('SELECT email FROM users WHERE id = %s', (user_id,))
        r = cur.fetchone()
        return r[0] if r else None
    except:
        return None
    finally:
        cur.close()
        conn.close()


def get_reviews(limit=4):
    """Return recent reviews for display on the homepage."""
    conn = get_db_connection()
    if not conn:
        return []
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        query = '''
            SELECT r.id, r.rating, r.comment, r.photo_url, r.created_at,
                   u.first_name, u.last_name, u.username,
                   p.id as product_id, p.name as product_name
            FROM reviews r
            LEFT JOIN users u ON r.user_id = u.id
            LEFT JOIN products p ON r.product_id = p.id
            ORDER BY r.created_at DESC
            LIMIT %s
        '''
        try:
            cur.execute(query, (limit,))
        except Exception as e:
            if isinstance(e, psycopg2.errors.UndefinedColumn) and 'photo_url' in str(e):
                conn.rollback()
                cur.execute('ALTER TABLE reviews ADD COLUMN photo_url TEXT')
                conn.commit()
                cur = conn.cursor(cursor_factory=RealDictCursor)
                cur.execute(query, (limit,))
            else:
                raise
        rows = cur.fetchall()
        # Build user display name
        for row in rows:
            fn = (row.get('first_name') or '').strip()
            ln = (row.get('last_name') or '').strip()
            row['user_full_name'] = (fn + ' ' + ln).strip() or row.get('username') or 'Покупатель'
        return rows
    except Exception as e:
        print(f"Error fetching reviews: {e}")
        return []
    finally:
        cur.close()
        conn.close()

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if request.method == 'POST':
        # Проверяем Content-Type
        if request.is_json:
            data = request.get_json()
        else:
            # Если не JSON, пытаемся получить данные из формы
            data = request.form.to_dict()
        
        email = data.get('email')
        password = data.get('password')
        selected_role = data.get('role', 'customer')  # Получаем выбранный тип входа
        
        if not email or not password:
            return jsonify({'error': 'Email and password required'}), 400
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500
        
        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute('SELECT * FROM users WHERE email = %s', (email,))
            user = cur.fetchone()
            
            if user and check_password_hash(user['password'], password):
                if user.get('is_blocked'):
                    return jsonify({'error': 'Аккаунт заблокирован администратором.'}), 403

                # Проверяем соответствие роли пользователя выбранному типу входа
                user_role = user['role']
                employee_roles = ['employee', 'admin', 'courier', 'warehouse']
                
                if selected_role == 'customer' and user_role != 'customer':
                    return jsonify({'error': 'Пожалуйста, выберите "Сотрудник" для входа'}), 403
                elif selected_role == 'employee' and user_role not in employee_roles:
                    return jsonify({'error': 'Пожалуйста, выберите "Покупатель" для входа'}), 403
                
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']
                session['first_name'] = user.get('first_name') or ''
                session['last_name'] = user.get('last_name') or ''
                return jsonify({'success': True, 'role': user['role']})
            else:
                return jsonify({'error': 'Invalid credentials'}), 401
        except Exception as e:
            print(f"Login error: {e}")
            return jsonify({'error': 'Login failed'}), 500
        finally:
            cur.close()
            conn.close()
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if request.method == 'POST':
        if request.is_json:
            data = request.get_json()
        else:
            data = request.form.to_dict()
        
        email = data.get('email')
        username = data.get('username')
        password = data.get('password')
        first_name = data.get('first_name')
        last_name = data.get('last_name')
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500
        
        cur = conn.cursor()
        try:
            hashed_password = generate_password_hash(password)
            cur.execute('''
                INSERT INTO users (email, username, password, first_name, last_name)
                VALUES (%s, %s, %s, %s, %s)
            ''', (email, username, hashed_password, first_name, last_name))
            
            conn.commit()
            return jsonify({'success': True})
        except psycopg2.IntegrityError:
            conn.rollback()
            return jsonify({'error': 'Email or username already exists'}), 400
        except Exception as e:
            conn.rollback()
            return jsonify({'error': str(e)}), 500
        finally:
            cur.close()
            conn.close()
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    """User logout"""
    session.clear()
    return redirect(url_for('index'))

@app.route('/catalog')
def catalog():
    """Product catalog

    Allow both customers and employees to view the catalog page. The
    template receives `is_employee` so the UI can hide/disable cart actions
    for employees (server still enforces API-level restrictions).
    """
    is_employee = session.get('role') == 'employee'
    return render_template('catalog.html', is_employee=is_employee)

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    """Product detail page"""
    is_employee = session.get('role') == 'employee'
    return render_template('product.html', product_id=product_id, is_employee=is_employee)

@app.route('/cart')
@customer_required
def cart():
    """Shopping cart page"""
    return render_template('cart.html')

@app.route('/favorites')
@login_required
def favorites():
    """Favorites page"""
    is_employee = session.get('role') == 'employee'
    return render_template('favorites.html', is_employee=is_employee)

@app.route('/checkout', methods=['GET', 'POST'])
@customer_required
def checkout():
    """Checkout page"""
    if request.method == 'POST':
        data = request.get_json()
        user_id = session['user_id']
        items = data.get('items', [])
        total_price = data.get('total_price', 0)
        points_to_redeem = int(data.get('points_to_redeem', 0) or 0)
        try:
            delivery_fee = float(data.get('delivery_fee', 0) or 0)
        except Exception:
            delivery_fee = 0.0
        delivery_date = data.get('delivery_date')
        delivery_time = data.get('delivery_time')
        delivery_address = data.get('delivery_address')
        payment_method = data.get('payment_method', 'cash')
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500
        
        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            cur.execute('SELECT loyalty_points FROM users WHERE id = %s', (user_id,))
            user_row = cur.fetchone()
            available_points = int(user_row['loyalty_points'] or 0) if user_row else 0

            total_price_float = float(total_price or 0)
            redeem = min(points_to_redeem, available_points, int(total_price_float + delivery_fee))

            final_price = total_price_float + delivery_fee - redeem
            if final_price < 0:
                final_price = 0.0

            cur.execute('''
                INSERT INTO orders (user_id, total_price, delivery_fee, used_points, delivery_date, delivery_time, delivery_address, payment_method, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            ''', (user_id, final_price, delivery_fee, redeem, delivery_date, delivery_time, delivery_address, payment_method, 'pending'))
            
            order = cur.fetchone()
            order_id = order['id']
            
            for item in items:
                cur.execute('''
                    INSERT INTO order_items (order_id, product_id, quantity, price, size)
                    VALUES (%s, %s, %s, %s, %s)
                ''', (order_id, item['product_id'], item['quantity'], item['price'], item.get('size')))
            ok, err = decrement_stock_for_order(order_id, conn, cur)
            if not ok:
                conn.rollback()
                return jsonify({'error': f'Не удалось зарезервировать товары: {err}'}), 400
            
            if redeem > 0:
                cur.execute('UPDATE users SET loyalty_points = GREATEST(COALESCE(loyalty_points,0) - %s, 0) WHERE id = %s', (redeem, user_id))
            
            cur.execute('DELETE FROM cart WHERE user_id = %s', (user_id,))

            
            payment_info = data.get('payment') or {}
            payment_status = payment_info.get('status') if payment_info.get('status') else data.get('payment_status')
            if payment_status:
                payment_status = 'paid' if str(payment_status).lower() in ('paid', 'success', 'completed') else 'pending'
            else:
                payment_status = 'pending'

            payment_method_to_store = payment_info.get('method') or payment_method or 'unknown'
            try:
                cur.execute('''
                    INSERT INTO order_payments (order_id, amount, method, status)
                    VALUES (%s, %s, %s, %s)
                    RETURNING payment_id
                ''', (order_id, final_price, payment_method_to_store, payment_status))
                payment_row = cur.fetchone()
                payment_id = payment_row['payment_id'] if payment_row else None
            except Exception as e:
                print(f"Warning: could not insert into order_payments: {e}")
                payment_id = None
            
            # Начисление бонусов только если клиент не списывает бонусы
            points_awarded = 0
            if redeem == 0:
                try:
                    points_awarded = int(math.floor(float(final_price) * 0.05)) if final_price else 0
                    if points_awarded > 0:
                        cur.execute('UPDATE users SET loyalty_points = COALESCE(loyalty_points,0) + %s WHERE id = %s', (points_awarded, user_id))
                except Exception as e:
                    print(f"Warning: could not update loyalty points on checkout: {e}")

            conn.commit()
            return jsonify({'success': True, 'order_id': order_id, 'redeemed_points': redeem, 'final_price': final_price, 'payment_id': payment_id, 'payment_status': payment_status, 'points_awarded': points_awarded})
        except Exception as e:
            conn.rollback()
            print(f"Checkout error: {e}")
            return jsonify({'error': str(e)}), 500
        finally:
            cur.close()
            conn.close()
    
    return render_template('checkout.html')

@app.route('/profile')
@customer_required
def profile():
    """User profile"""
    return render_template('profile.html')

@app.route('/admin')
@login_required
def admin():
    """Admin panel"""
    conn = get_db_connection()
    if not conn:
        return render_template('admin.html')
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        if not user or (user['role'] != 'admin' and user['role'] != 'employee'):
            return redirect(url_for('index'))
    finally:
        cur.close()
        conn.close()
    
    return render_template('admin.html')

# API Routes
@app.route('/api/user', methods=['GET'])
@api_customer_required
def get_user():
    """Get current user info"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT id, email, username, first_name, last_name, phone, address, loyalty_points FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        if user:
            return jsonify(user)
        return jsonify({'error': 'User not found'}), 404
    finally:
        cur.close()
        conn.close()

@app.route('/api/user/profile', methods=['GET', 'PUT'])
@api_customer_required
def get_user_profile():
    """Get current user profile (alias for /api/user)"""
    if request.method == 'GET':
        return get_user()
    
    elif request.method == 'PUT':
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500
        
        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            data = request.get_json()
            user_id = session['user_id']
            # Load current values to avoid overwriting with nulls when fields are omitted
            cur.execute('SELECT email, first_name, last_name, phone, address FROM users WHERE id = %s', (user_id,))
            current = cur.fetchone() or {}

            # Merge incoming data with existing values
            email = data.get('email') if data and data.get('email') is not None else current.get('email')
            first_name = data.get('first_name') if data and data.get('first_name') is not None else current.get('first_name')
            last_name = data.get('last_name') if data and data.get('last_name') is not None else current.get('last_name')
            phone = data.get('phone') if data and data.get('phone') is not None else current.get('phone')
            address = data.get('address') if data and data.get('address') is not None else current.get('address')

            # Check for existing email in use by another user when email changes
            if email and email != current.get('email'):
                cur.execute('SELECT id FROM users WHERE email = %s AND id != %s', (email, user_id))
                existing = cur.fetchone()
                if existing:
                    return jsonify({'error': 'Email уже используется другим пользователем'}), 400
            
            cur.execute('''
                UPDATE users 
                SET email = %s, first_name = %s, last_name = %s, phone = %s, address = %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            ''', (email, first_name, last_name, phone, address, user_id))
            
            conn.commit()
            session['first_name'] = first_name or ''
            session['last_name'] = last_name or ''
            return jsonify({'success': True})
        except Exception as e:
            conn.rollback()
            print(f"Profile update error: {e}")
            return jsonify({'error': 'Profile update failed'}), 500
        finally:
            cur.close()
            conn.close()

@app.route('/api/cart', methods=['GET', 'POST', 'DELETE'])
@api_customer_required
def manage_cart():
    """Manage shopping cart"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        user_id = session['user_id']
        
        if request.method == 'GET':
            cur.execute('''
                SELECT c.id, c.product_id, c.quantity, c.size, p.name, p.price, p.category, p.image_url
                FROM cart c
                JOIN products p ON c.product_id = p.id
                WHERE c.user_id = %s
            ''', (user_id,))
            items = cur.fetchall()
            return jsonify(items)
        
        elif request.method == 'POST':
            data = request.get_json()
            product_id = data.get('product_id')
            try:
                product_id = int(product_id)
            except Exception:
                return jsonify({'error': 'Некорректный товар'}), 400

            quantity = int(data.get('quantity', 1) or 1)
            size = (data.get('size') or '').strip()
            if not size:
                size = None
            else:
                size = size.upper()

            # Ensure product exists
            cur.execute('SELECT id FROM products WHERE id = %s', (product_id,))
            if not cur.fetchone():
                return jsonify({'error': 'Товар не найден'}), 404

            # If product has per-size rows, size selection is mandatory
            cur.execute('SELECT COUNT(*) AS cnt FROM product_sizes WHERE product_id = %s', (product_id,))
            ps = cur.fetchone() or {}
            has_size_rows = int(ps.get('cnt') or 0) > 0
            if has_size_rows and not size:
                return jsonify({'error': 'Пожалуйста, выберите размер'}), 400

            def get_general_available(pid):
                """Return available stock for product without explicit size selection.
                Prefer sum(product_sizes.stock) when size rows exist; fallback to products.stock.
                """
                try:
                    cur.execute('SELECT COALESCE(SUM(stock), 0) AS total, COUNT(*) AS cnt FROM product_sizes WHERE product_id = %s', (pid,))
                    sr = cur.fetchone()
                    if sr and int(sr.get('cnt') or 0) > 0:
                        return int(sr.get('total') or 0)
                except Exception:
                    pass

                cur.execute('SELECT stock FROM products WHERE id = %s', (pid,))
                prow = cur.fetchone()
                return int(prow['stock']) if prow and prow.get('stock') is not None else 0

            def get_size_stock(pid, normalized_size):
                """Return (found, stock) from product_sizes for given size.
                Stock may be NULL in DB; treat as unknown (caller should fallback).
                """
                if not normalized_size:
                    return False, None
                try:
                    cur.execute(
                        'SELECT stock FROM product_sizes WHERE product_id = %s AND UPPER(TRIM(size)) = %s',
                        (pid, normalized_size)
                    )
                    row = cur.fetchone()
                    if not row:
                        return False, None
                    return True, row.get('stock')
                except Exception:
                    return False, None

            # Check stock availability
            if size:
                # Size explicitly selected - check per-size stock first
                try:
                    found, stock = get_size_stock(product_id, size)
                    if found and stock is not None:
                        avail = int(stock)
                        if avail < int(quantity):
                            return jsonify({'error': f'Недостаточно товара выбранного размера на складе (доступно: {avail}, запрошено: {int(quantity)})'}), 400
                    else:
                        # No row for this size OR stock is NULL -> fallback to general stock
                        p_avail = get_general_available(product_id)
                        if p_avail < int(quantity):
                            return jsonify({'error': f'Недостаточно товара на складе (доступно: {p_avail}, запрошено: {int(quantity)})'}), 400
                except Exception:
                    pass
            else:
                # No size selected - use general product stock
                try:
                    p_avail = get_general_available(product_id)
                    if p_avail < int(quantity):
                        return jsonify({'error': f'Недостаточно товара на складе (доступно: {p_avail}, запрошено: {int(quantity)})'}), 400
                except Exception:
                    pass
            
            cur.execute('SELECT id, quantity FROM cart WHERE user_id = %s AND product_id = %s AND (size = %s OR (size IS NULL AND %s IS NULL))', 
                       (user_id, product_id, size, size))
            existing = cur.fetchone()
            
            if existing:
                if size:
                    found, stock = get_size_stock(product_id, size)
                    if found and stock is not None:
                        avail = int(stock)
                        current_in_cart = int(existing.get('quantity') or 0)
                        requested_total = current_in_cart + int(quantity)
                        if avail < requested_total:
                            return jsonify({'error': f'Недостаточно товара выбранного размера на складе (доступно: {avail}, в корзине: {current_in_cart}, итого нужно: {requested_total})'}), 400
                    else:
                        # No row for this size OR stock is NULL -> fallback to general stock
                        avail = get_general_available(product_id)
                        current_in_cart = int(existing.get('quantity') or 0)
                        requested_total = current_in_cart + int(quantity)
                        if avail < requested_total:
                            return jsonify({'error': f'Недостаточно товара на складе (доступно: {avail}, в корзине: {current_in_cart}, итого нужно: {requested_total})'}), 400
                else:
                    avail = get_general_available(product_id)
                    current_in_cart = int(existing.get('quantity') or 0)
                    requested_total = current_in_cart + int(quantity)
                    if avail < requested_total:
                        return jsonify({'error': f'Недостаточно товара на складе (доступно: {avail}, в корзине: {current_in_cart}, итого нужно: {requested_total})'}), 400

                cur.execute('UPDATE cart SET quantity = quantity + %s WHERE id = %s', (quantity, existing['id']))
            else:
                cur.execute('INSERT INTO cart (user_id, product_id, quantity, size) VALUES (%s, %s, %s, %s)', 
                           (user_id, product_id, quantity, size))
            
            conn.commit()
            return jsonify({'success': True})
        
        elif request.method == 'DELETE':
            data = request.get_json()
            cart_id = data.get('cart_id')
            
            cur.execute('DELETE FROM cart WHERE id = %s AND user_id = %s', (cart_id, user_id))
            conn.commit()
            return jsonify({'success': True})
    
    except Exception as e:
        conn.rollback()
        print(f"Cart error: {e}")
        return jsonify({'error': 'Cart operation failed'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/cart/<int:cart_id>', methods=['PUT'])
@api_customer_required
def update_cart_item(cart_id):
    """Update cart item quantity"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        user_id = session['user_id']
        data = request.get_json()
        quantity = data.get('quantity')
        
        cur.execute('UPDATE cart SET quantity = %s WHERE id = %s AND user_id = %s', (quantity, cart_id, user_id))
        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Cart update error: {e}")
        return jsonify({'error': 'Cart update failed'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/products')
def get_products():
    """Get all products from database"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        category = request.args.get('category')
        search = request.args.get('search', '').lower()
        brands = request.args.getlist('brand')
        
        query = 'SELECT * FROM products'
        params = []
        where_clauses = []
        
        if category and category != 'all':
            where_clauses.append('category = %s')
            params.append(category)
        
        if search:
            where_clauses.append('(LOWER(name) LIKE %s OR LOWER(description) LIKE %s)')
            params.extend([f'%{search}%', f'%{search}%'])
        
        if brands:
            brand_conditions = []
            for brand in brands:
                brand_conditions.append("(LOWER(COALESCE(brand, '')) LIKE %s OR LOWER(name) LIKE %s)")
                params.append(f'%{brand.lower()}%')
                params.append(f'%{brand.lower()}%')
            where_clauses.append('(' + ' OR '.join(brand_conditions) + ')')
        
        if where_clauses:
            query += ' WHERE ' + ' AND '.join(where_clauses)
        
        query += ' ORDER BY id ASC'
        
        cur.execute(query, tuple(params))
        products = cur.fetchall()

        if products:
            ids = [p['id'] for p in products]
            try:
                cur.execute('SELECT product_id, size, stock FROM product_sizes WHERE product_id IN %s', (tuple(ids),))
                size_rows = cur.fetchall()
                sizes_map = {}
                for row in size_rows:
                    pid = row['product_id']
                    if pid not in sizes_map:
                        sizes_map[pid] = {}
                    sizes_map[pid][row['size']] = row['stock']

                for p in products:
                    p['sizes'] = sizes_map.get(p['id'], {})
                    try:
                        imgs = p.get('images')
                        if imgs:
                            if isinstance(imgs, str):
                                try:
                                    p['images'] = json.loads(imgs)
                                except Exception:
                                    # if it's plain string path, wrap it
                                    p['images'] = [{'url': imgs}]
                            elif isinstance(imgs, list):
                                norm = []
                                for it in imgs:
                                    if isinstance(it, dict) and it.get('url'):
                                        norm.append({'url': it.get('url')})
                                    elif isinstance(it, str) and it.strip():
                                        norm.append({'url': it.strip()})
                                p['images'] = norm
                            else:
                                p['images'] = [{'url': imgs}]
                        else:
                            if p.get('image_url'):
                                p['images'] = [{'url': p.get('image_url')}]
                            else:
                                p['images'] = []
                    except Exception:
                        p['images'] = [{'url': p.get('image_url')}] if p.get('image_url') else []
            except Exception:
                # If product_sizes table doesn't exist or other error, skip sizes enrichment
                for p in products:
                    p['sizes'] = {}
                    try:
                        imgs = p.get('images')
                        if imgs:
                            if isinstance(imgs, str):
                                try:
                                    p['images'] = json.loads(imgs)
                                except Exception:
                                    p['images'] = [{'url': imgs}]
                            elif isinstance(imgs, list):
                                norm = []
                                for it in imgs:
                                    if isinstance(it, dict) and it.get('url'):
                                        norm.append({'url': it.get('url')})
                                    elif isinstance(it, str) and it.strip():
                                        norm.append({'url': it.strip()})
                                p['images'] = norm
                            else:
                                p['images'] = [{'url': imgs}]
                        else:
                            p['images'] = [{'url': p.get('image_url')}] if p.get('image_url') else []
                    except Exception:
                        p['images'] = [{'url': p.get('image_url')}] if p.get('image_url') else []

        return jsonify(products)
    finally:
        cur.close()
        conn.close()

@app.route('/api/products/<int:product_id>')
def get_product(product_id):
    """Get single product from database"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT * FROM products WHERE id = %s', (product_id,))
        product = cur.fetchone()
        if product:
            # attach per-size stocks
            try:
                cur.execute('SELECT size, stock FROM product_sizes WHERE product_id = %s', (product_id,))
                rows = cur.fetchall()
                sizes = {}
                for r in rows:
                    sizes[r['size']] = r['stock']
                product['sizes'] = sizes
            except Exception:
                product['sizes'] = {}
            # Ensure `images` is present for frontend (support JSON stored in DB or fallback to `image_url`)
            try:
                imgs = product.get('images')
                if imgs:
                    if isinstance(imgs, str):
                        try:
                            product['images'] = json.loads(imgs)
                        except Exception:
                            product['images'] = [{'url': imgs}]
                    elif isinstance(imgs, list):
                        norm = []
                        for it in imgs:
                            if isinstance(it, dict) and it.get('url'):
                                norm.append({'url': it.get('url')})
                            elif isinstance(it, str) and it.strip():
                                norm.append({'url': it.strip()})
                        product['images'] = norm
                    else:
                        product['images'] = [{'url': imgs}]
                else:
                    product['images'] = [{'url': product.get('image_url')}] if product.get('image_url') else []
            except Exception:
                product['images'] = [{'url': product.get('image_url')}] if product.get('image_url') else []
            return jsonify(product)
        return jsonify({'error': 'Product not found'}), 404
    finally:
        cur.close()
        conn.close()

@app.route('/api/user/orders')
@api_customer_required
def user_orders():
    """Get user orders"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        user_id = session['user_id']
        cur.execute('SELECT * FROM orders WHERE user_id = %s ORDER BY created_at DESC', (user_id,))
        orders = cur.fetchall()
        return jsonify(orders)
    finally:
        cur.close()
        conn.close()

@app.route('/api/user/orders/<int:order_id>')
@api_customer_required
def user_order_detail(order_id):
    """Get order details"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        user_id = session['user_id']
        
        # Get order
        cur.execute('SELECT * FROM orders WHERE id = %s AND user_id = %s', (order_id, user_id))
        order = cur.fetchone()
        
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        # Get order items (include product fields for previews)
        cur.execute('''
            SELECT oi.*, p.name, p.category, p.image_url
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            WHERE oi.order_id = %s
        ''', (order_id,))
        items = cur.fetchall()
        
        order['items'] = items
        return jsonify(order)
    finally:
        cur.close()
        conn.close()


@app.route('/api/user/orders/<int:order_id>/cancel', methods=['POST'])
@api_customer_required
def user_cancel_order(order_id):
    """Allow a user to cancel their own order until it has been shipped."""
    user_id = session['user_id']
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT id, status, user_id FROM orders WHERE id = %s', (order_id,))
        order = cur.fetchone()
        if not order:
            return jsonify({'error': 'Order not found'}), 404

        if order['user_id'] != user_id:
            return jsonify({'error': 'Forbidden'}), 403

        status = order.get('status')
        if status == 'cancelled':
            return jsonify({'error': 'Order already cancelled'}), 400
        if status in ('shipped', 'delivered'):
            return jsonify({'error': 'Cannot cancel order after it has been handed to the courier'}), 400

        # Restore stock for items in the order and update status to cancelled in the same transaction
        ok, err = restore_stock_for_order(order_id, conn, cur)
        if not ok:
            conn.rollback()
            return jsonify({'error': f'Не удалось вернуть запасы: {err}'}), 500

        # Revoke awarded loyalty points (5% of order total) since order cancelled
        try:
            cur.execute('SELECT total_price FROM orders WHERE id = %s', (order_id,))
            o = cur.fetchone()
            total = float(o['total_price'] or 0) if o else 0
            pts = int(math.floor(total * 0.05)) if total else 0
            if pts > 0:
                cur.execute('UPDATE users SET loyalty_points = GREATEST(COALESCE(loyalty_points,0) - %s, 0) WHERE id = %s', (pts, user_id))
        except Exception as e:
            print(f"Warning: could not revoke loyalty points on cancel: {e}")

        cur.execute("UPDATE orders SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s", ('cancelled', order_id))
        conn.commit()

        try:
            cur.execute('SELECT u.email, u.first_name FROM users u WHERE u.id = %s', (user_id,))
            u = cur.fetchone()
            if u and u.get('email'):
                subject = f"Заказ #{order_id} отменён"
                name = u.get('first_name') or 'Клиент'
                body = f"<p>Здравствуйте, {name}.</p><p>Ваш заказ #{order_id} был успешно отменён.</p>"
                threading.Thread(target=send_email, args=(u.get('email'), subject, body), daemon=True).start()
        except Exception as e:
            print(f"Error sending cancel email: {e}")

        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Error cancelling order: {e}")
        return jsonify({'error': 'Failed to cancel order'}), 500
    finally:
        cur.close()
        conn.close()


def user_bought_product(user_id, product_id):
    """Check if the user bought the product in a shipped order"""
    conn = get_db_connection()
    if not conn:
        return False
    cur = conn.cursor()
    try:
        cur.execute('''
            SELECT 1 FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE o.user_id = %s AND oi.product_id = %s AND o.status IN ('shipped','delivered') LIMIT 1
        ''', (user_id, product_id))
        row = cur.fetchone()
        return bool(row)
    except Exception as e:
        print(f"Error checking purchase for review: {e}")
        return False
    finally:
        cur.close()
        conn.close()


@app.route('/api/reviews', methods=['POST'])
@api_customer_required
def submit_review():
    """Submit a review for a product only if user bought it (shipped orders)"""
    # allow multipart/form-data for photo upload
    photo_file = None
    if request.content_type and request.content_type.startswith('multipart/form-data'):
        product_id = request.form.get('product_id')
        rating = request.form.get('rating')
        comment = (request.form.get('comment') or '').strip()
        photo_file = request.files.get('photo')
    else:
        data = request.get_json() or {}
        product_id = data.get('product_id')
        rating = data.get('rating')
        comment = (data.get('comment') or '').strip()
        photo_file = None

    try:
        rating = int(rating)
    except Exception:
        return jsonify({'error': 'Invalid rating'}), 400

    if not product_id or rating < 1 or rating > 5:
        return jsonify({'error': 'Product and rating (1-5) required'}), 400

    user_id = session['user_id']

    # Check user actually bought the product in a shipped order
    if not user_bought_product(user_id, product_id):
        return jsonify({'error': 'You can only review products you have purchased and received'}), 403

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Prevent duplicate reviews by same user for same product
        cur.execute('SELECT id FROM reviews WHERE user_id = %s AND product_id = %s', (user_id, product_id))
        exists = cur.fetchone()
        if exists:
            return jsonify({'error': 'You have already reviewed this product'}), 400

        # handle optional photo upload
        photo_url = None
        if photo_file:
            import uuid, os
            filename = secure_filename(photo_file.filename)
            if filename:
                ext = os.path.splitext(filename)[1]
                unique = f"{uuid.uuid4().hex}{ext}"
                upload_dir = os.path.join(app.root_path, 'static', 'uploads', 'review_photos')
                os.makedirs(upload_dir, exist_ok=True)
                dest_path = os.path.join(upload_dir, unique)
                photo_file.save(dest_path)
                photo_url = f"/static/uploads/review_photos/{unique}"

        insert_sql = '''
            INSERT INTO reviews (user_id, product_id, rating, comment, photo_url)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, created_at
        '''
        try:
            cur.execute(insert_sql, (user_id, product_id, rating, comment, photo_url))
        except Exception as e:
            if isinstance(e, psycopg2.errors.UndefinedColumn) and 'photo_url' in str(e):
                conn.rollback()
                cur.execute('ALTER TABLE reviews ADD COLUMN photo_url TEXT')
                conn.commit()
                cur = conn.cursor(cursor_factory=RealDictCursor)
                cur.execute(insert_sql, (user_id, product_id, rating, comment, photo_url))
            else:
                raise
        review = cur.fetchone()
        conn.commit()
        return jsonify({'success': True, 'review': review})
    except Exception as e:
        conn.rollback()
        print(f"Error submitting review: {e}")
        return jsonify({'error': 'Failed to submit review'}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/products/<int:product_id>/reviews', methods=['GET'])
def get_product_reviews(product_id):
    """Return reviews for a product"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        query = '''
            SELECT r.id, r.user_id, u.username, u.first_name, u.last_name,
                   COALESCE(NULLIF(TRIM(u.first_name || ' ' || u.last_name), ''), u.username) AS user_full_name,
                   r.rating, r.comment, r.photo_url, r.created_at
            FROM reviews r
            JOIN users u ON r.user_id = u.id
            WHERE r.product_id = %s
            ORDER BY r.created_at DESC
        '''
        try:
            cur.execute(query, (product_id,))
        except Exception as e:
            if isinstance(e, psycopg2.errors.UndefinedColumn) and 'photo_url' in str(e):
                conn.rollback()
                cur.execute('ALTER TABLE reviews ADD COLUMN photo_url TEXT')
                conn.commit()
                cur = conn.cursor(cursor_factory=RealDictCursor)
                cur.execute(query, (product_id,))
            else:
                raise
        reviews = cur.fetchall()
        return jsonify(reviews)
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/orders/<int:order_id>', methods=['GET'])
@admin_required
def admin_order_detail(order_id):
    """Get order details for admin/employee"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Get order and user info
        cur.execute('''
            SELECT o.*, u.first_name, u.last_name, u.email, u.phone
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE o.id = %s
        ''', (order_id,))
        order = cur.fetchone()
        
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        # Get order items
        cur.execute('''
            SELECT oi.*, p.name, p.category
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            WHERE oi.order_id = %s
        ''', (order_id,))
        items = cur.fetchall()
        
        order['items'] = items
        return jsonify(order)
    finally:
        cur.close()
        conn.close()

@app.route('/api/favorites', methods=['GET', 'POST', 'DELETE'])
@api_customer_required
def manage_favorites():
    """Manage favorites"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        user_id = session['user_id']
        
        if request.method == 'GET':
            cur.execute('''
                SELECT p.* FROM favorites f
                JOIN products p ON f.product_id = p.id
                WHERE f.user_id = %s
            ''', (user_id,))
            favorites = cur.fetchall()
            return jsonify(favorites)
        
        elif request.method == 'POST':
            data = request.get_json()
            product_id = data.get('product_id')
            
            try:
                cur.execute('''
                    INSERT INTO favorites (user_id, product_id)
                    VALUES (%s, %s)
                ''', (user_id, product_id))
                conn.commit()
                return jsonify({'success': True})
            except psycopg2.IntegrityError:
                conn.rollback()
                # Already in favorites, remove it
                cur.execute('DELETE FROM favorites WHERE user_id = %s AND product_id = %s', (user_id, product_id))
                conn.commit()
                return jsonify({'success': True, 'removed': True})
        
        elif request.method == 'DELETE':
            data = request.get_json()
            product_id = data.get('product_id')
            cur.execute('DELETE FROM favorites WHERE user_id = %s AND product_id = %s', (user_id, product_id))
            conn.commit()
            return jsonify({'success': True})
    
    except Exception as e:
        conn.rollback()
        print(f"Favorites error: {e}")
        return jsonify({'error': 'Favorites operation failed'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/dashboard')
@admin_required
def admin_dashboard():
    """Get dashboard statistics"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # New orders
        cur.execute("SELECT COUNT(*) as count FROM orders WHERE status = 'pending'")
        new_orders = cur.fetchone()['count']
        
        # Processing orders
        cur.execute("SELECT COUNT(*) as count FROM orders WHERE status = 'processing'")
        processing_orders = cur.fetchone()['count']
        
        # Total customers
        cur.execute("SELECT COUNT(*) as count FROM users WHERE role = 'customer'")
        total_customers = int(cur.fetchone()['count']) # Приводим к int для корректной сериализации
        
        # Today's revenue
        cur.execute("SELECT COALESCE(SUM(total_price), 0) as total FROM orders WHERE DATE(created_at) = CURRENT_DATE AND status = 'shipped'")
        today_revenue = cur.fetchone()['total']

        # Sales data for the last 30 days (for line chart)
        cur.execute("""
            SELECT 
                DATE(created_at) as date, 
                COALESCE(SUM(total_price), 0) as revenue
            FROM orders
            WHERE status = 'shipped' AND created_at >= CURRENT_DATE - INTERVAL '30 days'
            GROUP BY DATE(created_at)
            ORDER BY date;
        """)
        sales_data = cur.fetchall()

        # Order status distribution (for pie chart)
        cur.execute("SELECT status, COUNT(*) as count FROM orders GROUP BY status;")
        status_distribution = cur.fetchall()

        # Top 5 categories by revenue (for bar chart)
        cur.execute("""
            SELECT 
                p.category, 
                COALESCE(SUM(oi.quantity * oi.price), 0) as total_revenue
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            JOIN products p ON oi.product_id = p.id
            WHERE o.status = 'shipped' AND o.created_at >= CURRENT_DATE - INTERVAL '30 days'
            GROUP BY p.category
            ORDER BY total_revenue DESC
            LIMIT 5;
        """)
        top_categories = cur.fetchall()
        
        # Low stock products
        cur.execute("SELECT * FROM products WHERE stock < 5 ORDER BY stock ASC")
        low_stock = cur.fetchall()
        
        # Recent orders
        cur.execute('''
            SELECT o.*, u.first_name, u.last_name
            FROM orders o
            JOIN users u ON o.user_id = u.id
            ORDER BY o.created_at DESC
            LIMIT 5
        ''')
        recent_orders = cur.fetchall()
        
        # Обработка recent_orders для предотвращения undefined
        for order in recent_orders:
            order['first_name'] = order['first_name'] if order['first_name'] is not None else ''
            order['last_name'] = order['last_name'] if order['last_name'] is not None else ''
        # Fetch some review stats and recent reviews for admin panel
        try:
            cur.execute("SELECT COUNT(*) as count, COALESCE(AVG(rating),0) as avg_rating FROM reviews")
            rev_stats = cur.fetchone()
            review_count = int(rev_stats['count']) if rev_stats and rev_stats.get('count') is not None else 0
            average_rating = float(rev_stats['avg_rating']) if rev_stats and rev_stats.get('avg_rating') is not None else 0.0

            review_query = '''
                SELECT r.id, r.user_id, u.username, r.product_id, p.name as product_name, r.rating, r.comment, r.photo_url, r.created_at
                FROM reviews r
                LEFT JOIN users u ON r.user_id = u.id
                LEFT JOIN products p ON r.product_id = p.id
                ORDER BY r.created_at DESC
                LIMIT 20
            '''
            try:
                cur.execute(review_query)
            except Exception as exc:
                if isinstance(exc, psycopg2.errors.UndefinedColumn) and 'photo_url' in str(exc):
                    conn.rollback()
                    cur.execute('ALTER TABLE reviews ADD COLUMN photo_url TEXT')
                    conn.commit()
                    cur = conn.cursor(cursor_factory=RealDictCursor)
                    cur.execute(review_query)
                else:
                    raise
            recent_reviews = cur.fetchall()
        except Exception as e:
            print(f"Error fetching reviews for dashboard: {e}")
            review_count = 0
            average_rating = 0.0
            recent_reviews = []

        return jsonify({
            'new_orders': new_orders,
            'processing_orders': processing_orders,
            'total_customers': total_customers,
            'today_revenue': float(today_revenue),
            'low_stock': low_stock,
            'recent_orders': recent_orders,
            'sales_data': sales_data,
            'status_distribution': status_distribution,
            'top_categories': top_categories,
            'review_count': review_count,
            'average_rating': average_rating,
            'recent_reviews': recent_reviews
        })
            # Recent reviews and review stats for admin
            
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/orders')
@admin_required
def admin_orders():
    """Get all orders"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        limit = request.args.get('limit', 100)
        cur.execute('''
            SELECT o.*, u.first_name, u.last_name, u.email
            FROM orders o
            JOIN users u ON o.user_id = u.id
            ORDER BY o.created_at DESC
            LIMIT %s
        ''', (limit,))
        orders = cur.fetchall()
        return jsonify(orders)
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/clients', methods=['GET'])
@admin_required
def admin_clients():
    """List registered customers"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('''
            SELECT u.id, u.first_name, u.last_name, u.email, u.phone, u.address, u.is_blocked, u.created_at,
                   EXISTS(
                       SELECT 1
                       FROM return_requests rr
                       WHERE rr.user_id = u.id
                         AND rr.status IN ('requested', 'approved', 'received')
                   ) AS has_open_returns
            FROM users u
            WHERE u.role = 'customer'
            ORDER BY u.created_at DESC
            LIMIT 500
        ''')
        users = cur.fetchall()
        return jsonify(users)
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/clients/<int:user_id>', methods=['GET'])
@admin_required
def admin_client_detail(user_id):
    """Get details for a single customer"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('''
            SELECT u.id, u.email, u.username, u.first_name, u.last_name, u.phone, u.address, u.loyalty_points, u.is_blocked, u.created_at,
                   EXISTS(
                       SELECT 1
                       FROM return_requests rr
                       WHERE rr.user_id = u.id
                         AND rr.status IN ('requested', 'approved', 'received')
                   ) AS has_open_returns
            FROM users u
            WHERE u.id = %s AND u.role = 'customer'
        ''', (user_id,))
        user = cur.fetchone()
        if not user:
            return jsonify({'error': 'Not found'}), 404
        return jsonify(user)
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/clients/<int:user_id>/block', methods=['PUT'])
@admin_required
def admin_client_block(user_id):
    """Block or unblock a customer account."""
    data = request.get_json(silent=True) or {}
    blocked = data.get('blocked')
    if blocked is None:
        blocked = True

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT id, role FROM users WHERE id = %s', (user_id,))
        user = cur.fetchone()
        if not user or user.get('role') != 'customer':
            return jsonify({'error': 'Пользователь не найден'}), 404

        if bool(blocked) and customer_has_open_return_requests(conn, user_id):
            return jsonify({'error': 'Нельзя заблокировать пользователя, пока у него есть незавершённые заявки на возврат'}), 400

        if bool(blocked) and customer_has_active_orders(conn, user_id):
            return jsonify({'error': 'Нельзя заблокировать пользователя, пока у него есть незавершённые заказы'}), 400

        cur.execute('UPDATE users SET is_blocked = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s', (bool(blocked), user_id))
        conn.commit()
        return jsonify({'success': True, 'blocked': bool(blocked)})
    except Exception as e:
        conn.rollback()
        print(f'Error updating block status: {e}')
        return jsonify({'error': 'Не удалось обновить блокировку'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/clients/<int:user_id>', methods=['DELETE'])
@admin_required
def admin_client_delete(user_id):
    """Delete a customer account if database constraints allow it."""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT id, role FROM users WHERE id = %s', (user_id,))
        user = cur.fetchone()
        if not user or user.get('role') != 'customer':
            return jsonify({'error': 'Пользователь не найден'}), 404

        if customer_has_open_return_requests(conn, user_id):
            return jsonify({'error': 'Нельзя удалить пользователя, пока у него есть незавершённые заявки на возврат'}), 400

        if customer_has_active_orders(conn, user_id):
            return jsonify({'error': 'Нельзя удалить пользователя, пока у него есть незавершённые заказы'}), 400

        cur.execute('DELETE FROM users WHERE id = %s', (user_id,))
        conn.commit()
        return jsonify({'success': True})
    except psycopg2.IntegrityError:
        conn.rollback()
        return jsonify({'error': 'Нельзя удалить пользователя, у которого есть заказы или связанные записи. Сначала заблокируйте его.'}), 400
    except Exception as e:
        conn.rollback()
        print(f'Error deleting client: {e}')
        return jsonify({'error': 'Не удалось удалить пользователя'}), 500
    finally:
        cur.close()
        conn.close()

def handle_shipped_status(order_id, order_total, order_user_id, conn, cur):
    """Handles stock decrease and loyalty point addition when an order is shipped."""
    return


def decrement_stock_for_order(order_id, conn, cur):
    """Decrease stock for all items in an order. Returns (True, None) or (False, error_message)."""
    try:
        cur.execute('SELECT sp_decrement_stock_for_order(%s)', (order_id,))
        return True, None
    except Exception as e:
        return False, str(e)

def restore_stock_for_order(order_id, conn, cur):
    """Restore stock for all items in an order (used when order is cancelled)."""
    try:
        cur.execute('SELECT product_id, quantity, size FROM order_items WHERE order_id = %s', (order_id,))
        items = cur.fetchall()
        for it in items:
            pid = it['product_id']
            qty = int(it['quantity'] or 0)
            size = (it.get('size') or '').strip()
            if size:
                try:
                    cur.execute('UPDATE product_sizes SET stock = stock + %s WHERE product_id = %s AND size = %s', (qty, pid, size.upper()))
                except Exception:
                    cur.execute('UPDATE products SET stock = COALESCE(stock,0) + %s WHERE id = %s', (qty, pid))
                else:
                    cur.execute('UPDATE products SET stock = COALESCE(stock,0) + %s WHERE id = %s', (qty, pid))
            else:
                cur.execute('UPDATE products SET stock = COALESCE(stock,0) + %s WHERE id = %s', (qty, pid))
        return True, None
    except Exception as e:
        return False, str(e)

@app.route('/api/admin/orders/<int:order_id>', methods=['PUT'])
@admin_required
def admin_update_order(order_id):
    """Update order status"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        data = request.get_json()
        status = data.get('status')
        send_email_flag = data.get('sendEmail', False)

        # Get order info and user info (including current status)
        cur.execute('SELECT o.total_price, o.user_id, o.status as current_status, u.email, u.first_name FROM orders o JOIN users u ON o.user_id = u.id WHERE o.id = %s', (order_id,))
        order_info = cur.fetchone()
        if not order_info:
            return jsonify({'error': 'Order not found'}), 404

        user_email = order_info.get('email')
        user_name = order_info.get('first_name') or 'Клиент'
        order_total = float(order_info.get('total_price') or 0)
        order_user_id = order_info.get('user_id')
        current_status = order_info.get('current_status')

        # Terminal orders cannot be changed by admin
        if current_status in ('delivered', 'cancelled') and status != current_status:
            return jsonify({'error': f'Нельзя изменить статус заказа в состоянии {current_status}'}), 400

        # If admin is cancelling the order, restore stock first
        if status == 'cancelled' and current_status != 'cancelled':
            ok, err = restore_stock_for_order(order_id, conn, cur)
            if not ok:
                conn.rollback()
                return jsonify({'error': f'Не удалось вернуть запасы: {err}'}), 500
            try:
                pts = int(math.floor(float(order_total) * 0.05)) if order_total else 0
                if pts > 0:
                    cur.execute('UPDATE users SET loyalty_points = GREATEST(COALESCE(loyalty_points,0) - %s, 0) WHERE id = %s', (pts, order_user_id))
            except Exception as e:
                print(f"Warning: could not revoke loyalty points on admin cancel: {e}")

        # Award loyalty points only when order becomes 'delivered' (prevent double-award)
        if status == 'delivered' and current_status != 'delivered':
            handle_shipped_status(order_id, order_total, order_user_id, conn, cur)

        # Update order status and updated_at
        cur.execute('UPDATE orders SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s', (status, order_id))
        conn.commit()

        # Send email notification if requested (do this asynchronously so request is not blocked)
        if send_email_flag and user_email:
            subject = f"Статус заказа #{order_id} обновлён"
            body_html = f"""
                <p>Здравствуйте, {user_name}!</p>
                <p>Статус вашего заказа #{order_id} изменён на: <strong>{status}</strong>.</p>
                <p>Спасибо, что пользуетесь нашим магазином.</p>
            """
            # send in background thread
            threading.Thread(target=send_email, args=(user_email, subject, body_html), daemon=True).start()

        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Error updating order: {e}")
        return jsonify({'error': 'Error updating order'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/upload-image', methods=['POST'])
@login_required
def upload_image():
    """Upload product image"""
    try:
        # Check if user is admin or warehouse
        conn = get_db_connection()
        if not conn:
            return jsonify({'error': 'Database error'}), 500
        
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        cur.close()
        conn.close()
        
        if not user or user['role'] not in ['admin', 'warehouse']:
            return jsonify({'error': 'Access denied'}), 403
        
        # Check if file is in request
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'File type not allowed. Allowed: png, jpg, jpeg, gif'}), 400
        
        # Check file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        if file_size > MAX_FILE_SIZE:
            return jsonify({'error': 'File too large. Max size: 10MB'}), 400
        file.seek(0)
        
        # Generate unique filename
        filename = secure_filename(file.filename)
        timestamp = int(datetime.now().timestamp() * 1000)
        name, ext = os.path.splitext(filename)
        filename = f"{name}_{timestamp}{ext}"
        
        # Save file
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # Return URL path
        image_url = f"/static/img/clothing/{filename}"
        return jsonify({'success': True, 'image_url': image_url})
    
    except Exception as e:
        print(f"Error uploading image: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/products')
@admin_required
def admin_products():
    """Get all products"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT * FROM products ORDER BY created_at DESC')
        products = cur.fetchall()
        return jsonify(products)
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/products/<int:product_id>', methods=['GET'])
@admin_required
def admin_get_product(product_id):
    """Get specific product"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT * FROM products WHERE id = %s', (product_id,))
        product = cur.fetchone()
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        return jsonify(product)
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/products', methods=['POST'])
@login_required
def admin_add_product():
    """Add new product"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        if not user or user['role'] not in ['admin', 'warehouse']:
            cur.close()
            conn.close()
            return jsonify({'error': 'Access denied'}), 403
        
        data = request.get_json()
        name = data.get('name')
        description = data.get('description')
        category = data.get('category')
        price = data.get('price')
        stock = data.get('stock')
        image_url = data.get('image_url')
        brand = data.get('brand')
        color = data.get('color')
        product_type = data.get('type')
        size = data.get('size')
        images = data.get('images')
        try:
            cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS images JSONB")
        except Exception:
            pass
        if image_url is None and isinstance(images, list) and len(images) > 0 and isinstance(images[0], dict):
            image_url = images[0].get('url')
        images_json = json.dumps(images) if isinstance(images, list) else None
        
        cur.execute('''
            INSERT INTO products (name, description, category, price, stock, image_url, brand, color, type, size, images)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
            RETURNING id
        ''', (name, description, category, price, stock, image_url, brand, color, product_type, size, images_json))
        
        product = cur.fetchone()
        prod_id = product['id'] if product else None

        sizes_map = data.get('sizes')
        try:
            if prod_id and isinstance(sizes_map, dict):
                total = 0
                has_numeric_sizes = False
                for sz, cnt in sizes_map.items():
                    c = None
                    try:
                        if cnt is not None and str(cnt).strip() != '':
                            c = int(cnt)
                            has_numeric_sizes = True
                            total += c
                    except Exception:
                        c = None
                    cur.execute('''INSERT INTO product_sizes (product_id, size, stock) VALUES (%s, %s, %s) ON CONFLICT (product_id, size) DO UPDATE SET stock = EXCLUDED.stock''', (prod_id, sz.upper(), c))
                if has_numeric_sizes:
                    cur.execute('UPDATE products SET stock = %s WHERE id = %s', (total, prod_id))
        except Exception:
            conn.rollback()

        conn.commit()
        
        return jsonify({'success': True, 'product_id': prod_id})
    except Exception as e:
        conn.rollback()
        print(f"Error adding product: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/products/<int:product_id>', methods=['PUT'])
@login_required
def admin_update_product(product_id):
    """Update product"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Verify user role - allow admin, employee, and warehouse
        cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        if not user or user['role'] not in ['admin', 'warehouse']:
            cur.close()
            conn.close()
            return jsonify({'error': 'Access denied'}), 403
        
        data = request.get_json()
        name = data.get('name')
        description = data.get('description')
        category = data.get('category')
        price = data.get('price')
        stock = data.get('stock')
        brand = data.get('brand')
        color = data.get('color')
        product_type = data.get('type')
        size = data.get('size')
        image_url = data.get('image_url')
        images = data.get('images')
        try:
            cur.execute("ALTER TABLE products ADD COLUMN IF NOT EXISTS images JSONB")
        except Exception:
            pass
        if image_url is None and isinstance(images, list) and len(images) > 0 and isinstance(images[0], dict):
            image_url = images[0].get('url')
        images_json = json.dumps(images) if isinstance(images, list) else None
        
        if stock is None:
            cur.execute('SELECT stock FROM products WHERE id = %s', (product_id,))
            current_product = cur.fetchone()
            stock = current_product['stock'] if current_product and current_product.get('stock') is not None else 0

        cur.execute('''
            UPDATE products 
            SET name = %s, description = %s, category = %s, price = %s, stock = %s,
                brand = %s, color = %s, type = %s, size = %s, image_url = %s, images = %s::jsonb,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
        ''', (name, description, category, price, stock, brand, color, product_type, size, image_url, images_json, product_id))
        # If sizes mapping provided, update product_sizes
        sizes_map = data.get('sizes')
        try:
            if isinstance(sizes_map, dict):
                # remove existing sizes and insert new ones
                cur.execute('DELETE FROM product_sizes WHERE product_id = %s', (product_id,))
                total = 0
                has_numeric_sizes = False
                for sz, cnt in sizes_map.items():
                    c = None
                    try:
                        if cnt is not None and str(cnt).strip() != '':
                            c = int(cnt)
                            has_numeric_sizes = True
                            total += c
                    except Exception:
                        c = None
                    cur.execute('INSERT INTO product_sizes (product_id, size, stock) VALUES (%s, %s, %s)', (product_id, sz.upper(), c))
                # Update overall stock only when explicit per-size quantities exist
                if has_numeric_sizes:
                    cur.execute('UPDATE products SET stock = %s WHERE id = %s', (total, product_id))
        except Exception:
            conn.rollback()

        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Error updating product: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/products/<int:product_id>', methods=['DELETE'])
@login_required
def admin_delete_product(product_id):
    """Delete product"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Verify user role - allow admin and warehouse only
        cur.execute('SELECT role FROM users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        if not user or user['role'] not in ['admin', 'warehouse']:
            cur.close()
            conn.close()
            return jsonify({'error': 'Access denied'}), 403
        
        cur.execute('DELETE FROM products WHERE id = %s', (product_id,))
        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Error deleting product: {e}")
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()
        conn.close()


@app.route('/api/admin/reviews/<int:review_id>', methods=['PUT', 'DELETE'])
@admin_required
def admin_manage_review(review_id):
    """Admin can update or delete a review"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        if request.method == 'DELETE':
            # Verify review exists and belongs to a customer before deleting
            cur.execute('''
                SELECT r.id, r.user_id, u.role
                FROM reviews r
                LEFT JOIN users u ON r.user_id = u.id
                WHERE r.id = %s
            ''', (review_id,))
            rv = cur.fetchone()
            if not rv:
                return jsonify({'error': 'Not found'}), 404
            # Only allow deleting reviews created by customers
            if rv.get('role') != 'customer':
                return jsonify({'error': 'Нельзя удалить отзыв, оставленный сотрудником'}), 403

            cur.execute('DELETE FROM reviews WHERE id = %s', (review_id,))
            conn.commit()
            return jsonify({'success': True})

        # PUT -> update review (rating and/or comment)
        data = request.get_json() or {}
        rating = data.get('rating')
        comment = data.get('comment')

        # Validate rating if provided
        if rating is not None:
            try:
                rating = int(rating)
            except Exception:
                return jsonify({'error': 'Invalid rating'}), 400
            if rating < 1 or rating > 5:
                return jsonify({'error': 'Rating must be between 1 and 5'}), 400

        # Build update parts
        updates = []
        params = []
        if rating is not None:
            updates.append('rating = %s')
            params.append(rating)
        if comment is not None:
            updates.append('comment = %s')
            params.append(comment)

        if not updates:
            return jsonify({'error': 'Nothing to update'}), 400

        params.append(review_id)
        query = f"UPDATE reviews SET {', '.join(updates)}, created_at = COALESCE(created_at, CURRENT_TIMESTAMP) WHERE id = %s"
        cur.execute(query, tuple(params))
        conn.commit()
        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Error managing review: {e}")
        return jsonify({'error': 'Failed to manage review'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/courier/orders')
@courier_required
def courier_orders():
    """Get orders ready for delivery"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Заказы со статусом 'shipped' (отправлены кладовщиком)
        cur.execute('''
            SELECT o.*, u.first_name, u.last_name, u.phone, u.address
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE o.status = 'shipped'
            ORDER BY o.created_at ASC
        ''')
        orders = cur.fetchall()
        return jsonify(orders)
    finally:
        cur.close()
        conn.close()

@app.route('/api/courier/orders/<int:order_id>/details')
@courier_required
def courier_order_details(order_id):
    """Get order details with items for courier"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Получаем товары в заказе
        cur.execute('''
            SELECT oi.id, oi.quantity, oi.price, oi.size,
                   p.id as product_id, p.name, p.category, p.image_url
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            WHERE oi.order_id = %s
            ORDER BY oi.id
        ''', (order_id,))
        items = cur.fetchall()
        return jsonify({'success': True, 'items': items})
    except Exception as e:
        print(f"Error loading order details: {e}")
        return jsonify({'error': 'Error loading order details'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/courier/orders/<int:order_id>', methods=['PUT'])
@courier_required
def courier_update_order(order_id):
    """Update order status to delivered or cancelled by courier"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        data = request.get_json()
        status = data.get('status') # Ожидаем 'delivered' или 'cancelled'

        if status not in ['delivered', 'cancelled']:
            return jsonify({'error': 'Недопустимый статус для обновления курьером'}), 400

        # Get order info
        cur.execute('SELECT o.status, o.total_price, o.user_id FROM orders o WHERE o.id = %s', (order_id,))
        order_info = cur.fetchone()
        if not order_info:
            return jsonify({'error': 'Order not found'}), 404

        # Проверяем, что заказ в статусе 'shipped'
        if order_info['status'] != 'shipped':
            return jsonify({'error': 'Заказ ещё не передан курьеру'}), 400

        # If status is being set to 'delivered', call shipped handler (no-op for points now)
        if status == 'delivered':
            order_total = float(order_info.get('total_price') or 0)
            order_user_id = order_info.get('user_id')
            handle_shipped_status(order_id, order_total, order_user_id, conn, cur)

        # If courier cancels, restore stock and revoke points
        if status == 'cancelled':
            ok, err = restore_stock_for_order(order_id, conn, cur)
            if not ok:
                conn.rollback()
                return jsonify({'error': f'Не удалось вернуть запасы: {err}'}), 500
            try:
                cur.execute('SELECT total_price, user_id FROM orders WHERE id = %s', (order_id,))
                o = cur.fetchone()
                total = float(o['total_price'] or 0) if o else 0
                pts = int(math.floor(total * 0.05)) if total else 0
                if pts > 0:
                    cur.execute('UPDATE users SET loyalty_points = GREATEST(COALESCE(loyalty_points,0) - %s, 0) WHERE id = %s', (pts, o['user_id']))
            except Exception as e:
                print(f"Warning: could not revoke loyalty points on courier cancel: {e}")

        # Обновляем статус
        cur.execute('UPDATE orders SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s', (status, order_id))
        conn.commit()

        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Error updating order by courier: {e}")
        return jsonify({'error': 'Error updating order'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/admin/users')
@admin_required
def admin_users():
    """Get all users"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('''
	            SELECT 
	                u.id, u.email, u.username, u.first_name, u.last_name, u.phone, u.role, u.created_at,
	                COALESCE(COUNT(o.id), 0) AS total_orders,
	                COALESCE(SUM(o.total_price), 0) AS total_spent
	            FROM users u
	            LEFT JOIN orders o ON u.id = o.user_id
	            WHERE u.role = 'customer'
	            GROUP BY u.id
	            ORDER BY u.created_at DESC
	        ''')
        users = cur.fetchall()
        return jsonify(users)
    finally:
        cur.close()
        conn.close()

# Additional pages
@app.route('/about')
def about():
    """About page"""
    return render_template('about.html')

@app.route('/contacts')
def contacts():
    """Contacts page"""
    return render_template('contacts.html')

@app.route('/blog')
def blog():
    """Blog page"""
    return render_template('blog.html')

@app.route('/delivery')
def delivery():
    """Delivery page"""
    return render_template('delivery.html')

@app.route('/returns')
def returns():
    """Returns page"""
    return render_template('returns.html')

@app.route('/faq')
def faq():
    """FAQ page"""
    return render_template('faq.html')

@app.route('/admin')
@admin_required
def admin_panel():
    """Admin panel page"""
    return render_template('admin.html')

@app.route('/courier')
@courier_required
def courier_panel():
    """Courier panel page"""
    return render_template('courier.html')

@app.route('/warehouse')
@warehouse_required
def warehouse_panel():
    """Warehouse panel page"""
    return render_template('warehouse.html')

@app.route('/api/warehouse/orders')
@warehouse_required
def warehouse_orders():
    """Get orders ready for warehouse processing (status = 'processing')"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Заказы со статусом 'processing' (обработаны менеджером)
        cur.execute('''
            SELECT o.id, o.user_id, o.status, o.total_price, o.delivery_address, 
                   o.delivery_date, o.delivery_time, o.created_at,
                   u.first_name, u.last_name, u.email, u.phone
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE o.status = 'processing'
            ORDER BY o.created_at ASC
        ''')
        orders = cur.fetchall()
        return jsonify(orders)
    except Exception as e:
        print(f"Error loading warehouse orders: {e}")
        return jsonify({'error': 'Error loading orders'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/warehouse/orders/<int:order_id>/details')
@warehouse_required
def warehouse_order_details(order_id):
    """Get order details with items for warehouse"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        # Получаем товары в заказе
        cur.execute('''
            SELECT oi.id, oi.quantity, oi.price, oi.size,
                   p.id as product_id, p.name, p.category, p.image_url
            FROM order_items oi
            JOIN products p ON oi.product_id = p.id
            WHERE oi.order_id = %s
            ORDER BY oi.id
        ''', (order_id,))
        items = cur.fetchall()
        return jsonify({'success': True, 'items': items})
    except Exception as e:
        print(f"Error loading order details: {e}")
        return jsonify({'error': 'Error loading order details'}), 500
    finally:
        cur.close()
        conn.close()

@app.route('/api/warehouse/orders/<int:order_id>', methods=['PUT'])
@warehouse_required
def warehouse_update_order(order_id):
    """Update order status from warehouse (processing -> ready)"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500

    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        data = request.get_json()
        status = data.get('status')  # Ожидаем 'ready'

        # Получаем информацию о заказе
        cur.execute('SELECT status FROM orders WHERE id = %s', (order_id,))
        order_info = cur.fetchone()
        if not order_info:
            return jsonify({'error': 'Order not found'}), 404

        # Проверяем, что заказ в статусе 'processing'
        if order_info['status'] != 'processing':
            return jsonify({'error': 'Заказ не находится в статусе "В обработке"'}), 400

        # Обновляем статус (обычно на 'ready' - готов к доставке)
        cur.execute('UPDATE orders SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s', (status, order_id))
        conn.commit()

        return jsonify({'success': True})
    except Exception as e:
        conn.rollback()
        print(f"Error updating order by warehouse: {e}")
        return jsonify({'error': 'Error updating order'}), 500
    finally:
        cur.close()
        conn.close()

if __name__ == '__main__':
    # init_db() # Commented out for sandbox environment where PostgreSQL is not running
    port = int(os.environ.get('PORT', 5001))
    app.run(debug=True, host='0.0.0.0', port=port)
