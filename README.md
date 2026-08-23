# Информационная система магазина одежды

Полнофункциональная информационная система для управления магазином одежды с поддержкой каталога товаров, корзины покупок, оформления заказов, личного кабинета пользователя и панели управления для сотрудников.

## Стек технологий

- **Бэкенд:** Python (Flask)
- **База данных:** PostgreSQL
- **Фронтенд:** HTML5, JavaScript, Bootstrap 5, CSS3
- **Авторизация:** Система аутентификации через базу данных (email/логин и пароль)

## Структура проекта

```
├── app.py                 # Основное Flask приложение
├── requirements.txt       # Зависимости Python
├── README.md             # Этот файл
├── templates/            # HTML шаблоны
│   ├── base.html         # Базовый шаблон
│   ├── index.html        # Главная страница
│   ├── login.html        # Страница входа
│   ├── register.html     # Страница регистрации
│   ├── catalog.html      # Каталог товаров
│   ├── cart.html         # Корзина покупок
│   ├── checkout.html     # Оформление заказа
│   ├── profile.html      # Личный кабинет
│   └── admin.html        # Панель администратора
└── static/               # Статические файлы
    ├── css/
    │   └── style.css     # Основные стили
    ├── js/
    │   └── main.js       # JavaScript функции
    └── images/           # Изображения
```

## Требования

- Python 3.7+
- PostgreSQL 10+
- pip (менеджер пакетов Python)

## Установка и запуск

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Настройка переменных окружения

Создайте файл `.env` в корневой директории проекта:

```bash
# Database Configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=shop
DB_USER=postgres
DB_PASSWORD=your_password

# Flask Configuration
SECRET_KEY=your-secret-key-change-in-production
FLASK_ENV=development
FLASK_DEBUG=True
```

### 3. Создание базы данных PostgreSQL

```bash
# Подключитесь к PostgreSQL
psql -U postgres

# Создайте базу данных
CREATE DATABASE shop;

# Выйдите из psql
\q
```

### 4. Запуск приложения

```bash
python app.py
```

Приложение будет доступно по адресу: `http://localhost:5000`

## Функциональность

### Для покупателей

- **Регистрация и авторизация** через email и пароль
- **Каталог товаров** с фильтрацией по категориям и цене
- **Поиск товаров** по названию
- **Корзина покупок** с возможностью изменения количества
- **Оформление заказа** с указанием адреса и времени доставки
- **Личный кабинет** с управлением профилем и просмотром заказов
- **Программа лояльности** с накоплением бонусных баллов

### Для сотрудников

- **Авторизация** как сотрудник
- **Панель управления** с статистикой
- **Управление заказами** (просмотр, обновление статуса)
- **Управление товарами** (добавление, редактирование, удаление)
- **Управление пользователями** (просмотр информации)

## API Endpoints

### Аутентификация

- `POST /login` - Вход в систему
- `POST /register` - Регистрация нового пользователя
- `GET /logout` - Выход из системы

### Товары

- `GET /api/products` - Получить все товары
- `GET /api/products/<id>` - Получить товар по ID
- `GET /api/products?category=<category>` - Получить товары по категории

### Корзина

- `GET /api/cart` - Получить товары в корзине
- `POST /api/cart` - Добавить товар в корзину
- `DELETE /api/cart` - Удалить товар из корзины

### Профиль пользователя

- `GET /api/user/profile` - Получить профиль пользователя
- `PUT /api/user/profile` - Обновить профиль пользователя
- `GET /api/user/orders` - Получить заказы пользователя

## Категории товаров

- **Рубашки** (shirts)
- **Брюки** (pants)
- **Платья** (dresses)
- **Куртки** (jackets)
- **Аксессуары** (accessories)

## Роли пользователей

- **customer** - Покупатель (по умолчанию)
- **employee** - Сотрудник магазина

## Примеры использования

### Регистрация нового пользователя

```bash
curl -X POST http://localhost:5000/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "username": "username",
    "password": "password",
    "first_name": "Иван",
    "last_name": "Петров"
  }'
```

### Вход в систему

```bash
curl -X POST http://localhost:5000/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "password",
    "role": "customer"
  }'
```

### Получить все товары

```bash
curl http://localhost:5000/api/products
```

### Добавить товар в корзину

```bash
curl -X POST http://localhost:5000/api/cart \
  -H "Content-Type: application/json" \
  -d '{
    "product_id": 1,
    "quantity": 2
  }'
```

## Тестовые данные

Вы можете добавить тестовые данные в базу данных используя SQL:

```sql
-- Добавить товары
INSERT INTO products (name, description, category, price, stock, image_url) VALUES
('Классическая рубашка', 'Белая хлопковая рубашка высокого качества', 'shirts', 2500.00, 20, '/images/shirt.jpg'),
('Черные брюки', 'Удобные брюки с современным фасоном', 'pants', 1800.00, 15, '/images/pants.jpg'),
('Летнее платье', 'Легкое платье для теплых дней', 'dresses', 1500.00, 25, '/images/dress.jpg');

-- Добавить тестового пользователя
INSERT INTO users (email, username, password, first_name, last_name, role) VALUES
('test@example.com', 'testuser', 'hashed_password', 'Тест', 'Пользователь', 'customer');
```

## Развертывание

### Для production среды

1. Измените `FLASK_ENV` на `production`
2. Установите надежный `SECRET_KEY`
3. Используйте production WSGI сервер (например, Gunicorn):

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

4. Настройте веб-сервер (nginx или Apache) для проксирования запросов
5. Используйте SSL/TLS сертификаты для HTTPS

## Безопасность

- Пароли хранятся в хешированном виде (Werkzeug)
- Используется сессионная аутентификация
- CORS настроен для безопасности
- Входные данные валидируются на сервере

## Лицензия

MIT License

## Поддержка

Для вопросов и проблем, пожалуйста, создайте issue в репозитории.

## Автор

Создано как учебный проект для информационной системы магазина цветов.
