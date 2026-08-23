import psycopg2

conn = psycopg2.connect(
    host='localhost',
    port='5432',
    database='shop',
    user='postgres',
    password='9999'
)

cur = conn.cursor()

# Сначала добавляем колонку images, если её нет
print("=== Проверка и добавление колонки images ===")
try:
    cur.execute("""
        ALTER TABLE products 
        ADD COLUMN IF NOT EXISTS images JSONB
    """)
    conn.commit()
    print("✓ Колонка images добавлена/существует")
except Exception as e:
    print(f"Ошибка при добавлении колонки: {e}")
    conn.rollback()

print("\n=== Список товаров ===")
cur.execute("SELECT id, name FROM products ORDER BY id")
products = cur.fetchall()
for p in products:
    print(f"ID: {p[0]} - {p[1]}")

print("\n=== Добавляем фотографии ===")

# # Пример 1: Добавляем фото для товара с ID=1
# cur.execute("""
#     UPDATE products 
#     SET images = '[
#         {"url": "/static/img/clothing/product1_main.jpg"},
#         {"url": "/static/img/clothing/product1_back.jpg"},
#         {"url": "/static/img/clothing/product1_detail.jpg"}
#     ]'
#     WHERE id = 1
# """)

# cur.execute("""
#     UPDATE products 
#     SET images = '[
#         {"url": "/static/img/clothing/product2_main.jpg"},
#         {"url": "/static/img/clothing/product2_side.jpg"}
#     ]'
#     WHERE id = 2
# """)

cur.execute("""
    UPDATE products 
    SET images = '[
        {"url": "/static/img/clothing/af1.jpg"},
        {"url": "/static/img/clothing/af1-1.jpg"},
        {"url": "/static/img/clothing/af1-2.jpg"}
    ]'
    WHERE id = 6
""")

cur.execute("""
    UPDATE products 
    SET images = '[
        {"url": "/static/img/clothing/acw-hoodie.jpg"},
        {"url": "/static/img/clothing/acw-hoodie-1.jpg"}
    ]'
    WHERE id = 8
""")

# cur.execute("""
#     UPDATE products 
#     SET images = '[
#         {"url": "/static/img/clothing/acw-hoodie.jpg"},
#         {"url": "/static/img/clothing/acw-hoodie-1.jpg"}
#     ]'
#     WHERE id = 9
# """)

cur.execute("""
    UPDATE products 
    SET images = '[
        {"url": "/static/img/clothing/aj3.jpg"},
        {"url": "/static/img/clothing/aj3-1.jpg"},
        {"url": "/static/img/clothing/aj3-2.jpg"}
    ]'
    WHERE id = 10
""")

cur.execute("""
    UPDATE products 
    SET images = '[
        {"url": "/static/img/clothing/aj13.jpg"},
        {"url": "/static/img/clothing/aj13-1.jpg"},
        {"url": "/static/img/clothing/aj13-2.jpg"}
    ]'
    WHERE id = 11
""")

conn.commit()
cur.close()
conn.close()

print("\n✅ Все фотографии успешно добавлены в базу данных!")
print("Теперь перезагрузи страницу товара в браузере")
