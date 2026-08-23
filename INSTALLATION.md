# Подробная инструкция по установке и запуску

## Предварительные требования

Перед началом убедитесь, что у вас установлены:

1. **Python 3.7 или выше**
   ```bash
   python3 --version
   ```

2. **PostgreSQL 10 или выше**
   ```bash
   psql --version
   ```

3. **pip (менеджер пакетов Python)**
   ```bash
   pip3 --version
   ```

## Пошаговая установка

### Шаг 1: Распаковка архива

```bash
tar -xzf shop.tar.gz
cd shop
```

### Шаг 2: Создание виртуального окружения (рекомендуется)

```bash
# Для Linux/Mac
python3 -m venv venv
source venv/bin/activate

# Для Windows
python -m venv venv
venv\Scripts\activate
```

### Шаг 3: Установка зависимостей Python

```bash
pip install -r requirements.txt
```

### Шаг 4: Создание базы данных PostgreSQL

#### На Linux/Mac:

```bash
# Подключитесь к PostgreSQL
sudo -u postgres psql

# В интерпретаторе PostgreSQL выполните:
CREATE DATABASE shop;
\q
```

#### На Windows:

```bash
# Откройте Command Prompt или PowerShell
psql -U postgres

# В интерпретаторе PostgreSQL выполните:
CREATE DATABASE shop;
\q
```

### Шаг 5: Настройка переменных окружения

Создайте файл `.env` в корневой директории проекта:

```bash
# Для Linux/Mac
cat > .env << EOF
DB_HOST=localhost
DB_PORT=5432
DB_NAME=shop
DB_USER=postgres
DB_PASSWORD=0000
SECRET_KEY=your-secret-key-change-in-production
FLASK_ENV=development
FLASK_DEBUG=True
EOF

# Для Windows (используйте текстовый редактор и создайте файл .env вручную)
```

**Важно:** Замените значения на ваши реальные учетные данные PostgreSQL.

### Шаг 6: Инициализация базы данных

```bash
python3 init_db.py
```

Вы должны увидеть сообщение:
```
✓ Database initialized successfully!
```

### Шаг 7: Запуск приложения

```bash
python3 app.py
```

Вы должны увидеть:
```
 * Running on http://localhost:5000
 * Debug mode: on
```

## Доступ к приложению

Откройте веб-браузер и перейдите по адресу:
```
http://localhost:5000
```

## Тестовые учетные данные

После инициализации базы данных вы можете использовать следующие учетные данные:

### Покупатель:
- **Email:** client@gmail.com
- **Пароль:** password123
- **Роль:** customer

### Сотрудник:
- **Email:** employee@gmail.com
- **Пароль:** password123
- **Роль:** employee

## Решение проблем

### Проблема: "psycopg2.OperationalError: could not connect to server"

**Решение:**
1. Убедитесь, что PostgreSQL запущен
2. Проверьте учетные данные в файле `.env`
3. Проверьте, что база данных `shop` создана

### Проблема: "ModuleNotFoundError: No module named 'flask'"

**Решение:**
```bash
pip install -r requirements.txt
```

### Проблема: "Permission denied" при запуске init_db.py

**Решение:**
```bash
chmod +x init_db.py
python3 init_db.py
```

### Проблема: Порт 5000 уже используется

**Решение:**
Измените порт в файле `app.py`:
```python
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)  # Измените 5001 на нужный порт
```

## Структура базы данных

### Таблица users
```
id (SERIAL PRIMARY KEY)
email (VARCHAR UNIQUE)
username (VARCHAR UNIQUE)
password (VARCHAR)
first_name (VARCHAR)
last_name (VARCHAR)
phone (VARCHAR)
address (TEXT)
role (VARCHAR) - 'customer' или 'employee'
created_at (TIMESTAMP)
updated_at (TIMESTAMP)
```

### Таблица products
```
id (SERIAL PRIMARY KEY)
name (VARCHAR)
description (TEXT)
category (VARCHAR)
price (DECIMAL)
stock (INT)
image_url (VARCHAR)
created_at (TIMESTAMP)
updated_at (TIMESTAMP)
```

### Таблица orders
```
id (SERIAL PRIMARY KEY)
user_id (INT FOREIGN KEY)
status (VARCHAR) - 'pending', 'shipped', 'delivered'
total_price (DECIMAL)
delivery_date (DATE)
delivery_time (VARCHAR)
delivery_address (TEXT)
created_at (TIMESTAMP)
updated_at (TIMESTAMP)
```

### Таблица order_items
```
id (SERIAL PRIMARY KEY)
order_id (INT FOREIGN KEY)
product_id (INT FOREIGN KEY)
quantity (INT)
price (DECIMAL)
```

### Таблица cart
```
id (SERIAL PRIMARY KEY)
user_id (INT FOREIGN KEY)
product_id (INT FOREIGN KEY)
quantity (INT)
added_at (TIMESTAMP)
```

## Добавление новых товаров

Вы можете добавить товары через SQL:

```sql
INSERT INTO products (name, description, category, price, stock) VALUES
('Кожаная куртка', 'Стильная кожаная куртка с подкладкой', 'jackets', 3000.00, 10),
('Спортивные брюки', 'Удобные брюки для спорта и повседневной носки', 'pants', 1500.00, 12);
```

## Резервное копирование базы данных

```bash
# Создать резервную копию
pg_dump -U postgres shop > shop_backup.sql

# Восстановить из резервной копии
psql -U postgres shop < shop_backup.sql
```

## Развертывание на production

### Используя Gunicorn:

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

### Используя Nginx в качестве reverse proxy:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## Дополнительные команды

### Просмотр логов Flask
```bash
tail -f logs/app.log
```

### Создание дополнительного администратора
```sql
UPDATE users SET role = 'employee' WHERE email = 'user@example.com';
```

### Очистка корзины пользователя
```sql
DELETE FROM cart WHERE user_id = 1;
```

## Поддержка

Если у вас возникли проблемы, проверьте:
1. Версии Python и PostgreSQL
2. Файл `.env` с правильными учетными данными
3. Запущен ли сервис PostgreSQL
4. Созданы ли таблицы в базе данных

## Лицензия

MIT License
