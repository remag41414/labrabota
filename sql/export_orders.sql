-- Лабораторная работа №5: получение заказов со связанными данными.
-- Запрос 1: основная таблица orders + клиент (связь N:1).
SELECT
    o.order_id,
    o.created_at,
    o.status,
    o.total_amount,
    o.payment_method,
    o.delivery_method,
    o.delivery_address,
    c.customer_id,
    c.full_name AS customer_full_name,
    c.phone AS customer_phone,
    c.email AS customer_email,
    c.delivery_address AS customer_registered_address
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
ORDER BY o.created_at, o.order_id;

-- Запрос 2: позиции заказа и связанные товары (orders 1:N order_items N:1 products).
SELECT
    oi.order_id,
    oi.order_item_id,
    oi.quantity,
    oi.unit_price,
    p.product_id,
    p.name AS product_name,
    p.description AS product_description
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
ORDER BY oi.order_id, oi.order_item_id;

-- Запрос 3: история статусов и сотрудник, который выполнил изменение.
SELECT
    h.order_id,
    h.history_id,
    h.old_status,
    h.new_status,
    h.changed_at,
    h.comment,
    e.employee_id,
    e.full_name AS employee_full_name,
    e.position AS employee_position
FROM order_status_history AS h
LEFT JOIN employees AS e ON e.employee_id = h.employee_id
ORDER BY h.order_id, h.changed_at, h.history_id;
