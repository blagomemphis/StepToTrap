CREATE OR REPLACE FUNCTION sp_decrement_stock_for_order(p_order_id INTEGER)
RETURNS VOID AS $$
DECLARE
    rec RECORD;
    avail INTEGER;
BEGIN
    FOR rec IN SELECT product_id, quantity, COALESCE(size, '') AS size FROM order_items WHERE order_id = p_order_id
    LOOP
        IF rec.size <> '' THEN
            SELECT stock INTO avail FROM product_sizes WHERE product_id = rec.product_id AND size = UPPER(rec.size) FOR UPDATE;
            IF avail IS NULL THEN
                SELECT stock INTO avail FROM products WHERE id = rec.product_id FOR UPDATE;
                IF avail IS NULL OR avail < rec.quantity THEN
                    RAISE EXCEPTION 'Not enough stock for product % size %', rec.product_id, rec.size;
                END IF;
            ELSE
                IF avail < rec.quantity THEN
                    RAISE EXCEPTION 'Not enough stock for product % size %', rec.product_id, rec.size;
                END IF;
            END IF;
        ELSE
            SELECT stock INTO avail FROM products WHERE id = rec.product_id FOR UPDATE;
            IF avail IS NULL OR avail < rec.quantity THEN
                RAISE EXCEPTION 'Not enough stock for product %', rec.product_id;
            END IF;
        END IF;
    END LOOP;

    FOR rec IN SELECT product_id, quantity, COALESCE(size, '') AS size FROM order_items WHERE order_id = p_order_id
    LOOP
        IF rec.size <> '' THEN
            UPDATE product_sizes SET stock = GREATEST(stock - rec.quantity, 0) WHERE product_id = rec.product_id AND size = UPPER(rec.size);
            UPDATE products SET stock = GREATEST(stock - rec.quantity, 0) WHERE id = rec.product_id;
        ELSE
            UPDATE products SET stock = GREATEST(stock - rec.quantity, 0) WHERE id = rec.product_id;
        END IF;
    END LOOP;
END;
$$ LANGUAGE plpgsql;