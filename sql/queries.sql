-- Пять SQL-запросов по заданию «Тестовое задание-2».
--
-- Задание сформулировано для интернет-магазина (клиенты, заказы, продукты,
-- категории). Тестируемый проект - клиника Доктора Фомина
-- (drfomin-fullstack-master), поэтому сущности переименованы, а логика
-- запросов сохранена один в один:
--
--   клиенты   -> patients        (пациенты клиники)
--   заказы    -> appointments    (заявки на приём)
--   продукты  -> services        (услуги)
--   категории -> service_categories (разделы прайс-листа)
--
-- Текущий месяц и прошлый год заданы относительно CURRENT_DATE, поэтому
-- результаты не зависят от календарной даты запуска.
--
-- Запуск:
--   psql -h localhost -U postgres -d fomin_test_db -f queries.sql

-- 1. Пациенты, оформившие заявки в текущем месяце, по убыванию общей стоимости заявок
SELECT
    p.id,
    p.full_name                                            AS patient,
    COUNT(DISTINCT a.id)                                    AS appointments_count,
    SUM(s.price)                                            AS total_amount
FROM patients p
JOIN appointments a ON a.patient_id = p.id
JOIN services s     ON s.id = a.service_id
WHERE a.appointment_date >= date_trunc('month', CURRENT_DATE)::date
  AND a.appointment_date <  (date_trunc('month', CURRENT_DATE) + INTERVAL '1 month')::date
  AND a.status <> 'cancelled'
GROUP BY p.id, p.full_name
ORDER BY total_amount DESC, p.full_name ASC;

-- 2. Услуги с ценой выше средней по своей категории, по возрастанию цены
WITH priced AS (
    SELECT
        s.id,
        s.name,
        c.name                                        AS category,
        s.price,
        AVG(s.price) OVER (PARTITION BY s.category_id) AS category_avg_price
    FROM services s
    JOIN service_categories c ON c.id = s.category_id
)
SELECT
    id,
    name                                        AS service,
    category,
    price,
    ROUND(category_avg_price, 2)                AS category_avg_price
FROM priced
WHERE price > category_avg_price
ORDER BY price ASC, service ASC;

-- 3. Заявки, содержащие услуги из категории «Миниинвазивное хирургическое лечение», по дате заявки
SELECT
    a.id                                       AS appointment_id,
    a.appointment_date,
    a.appointment_time,
    p.full_name                                AS patient,
    string_agg(DISTINCT s.name, ', ' ORDER BY s.name)
        FILTER (WHERE c.name = 'Миниинвазивное хирургическое лечение') AS surgery_services,
    SUM(s.price)                               AS appointment_total
FROM appointments a
JOIN patients p      ON p.id = a.patient_id
JOIN services s      ON s.id = a.service_id
JOIN service_categories c ON c.id = s.category_id
WHERE EXISTS (
    SELECT 1
    FROM appointments a2
    JOIN services s2         ON s2.id = a2.service_id
    JOIN service_categories c2 ON c2.id = s2.category_id
    WHERE a2.id = a.id
      AND c2.name = 'Миниинвазивное хирургическое лечение'
)
GROUP BY a.id, a.appointment_date, a.appointment_time, p.full_name
ORDER BY a.appointment_date ASC, a.appointment_time ASC, a.id ASC;

-- 4. Пациенты, не оформившие ни одной заявки в прошлом году, по алфавиту
SELECT
    p.id,
    p.full_name AS patient
FROM patients p
WHERE NOT EXISTS (
    SELECT 1
    FROM appointments a
    WHERE a.patient_id = p.id
      AND a.appointment_date >= (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year')::date
      AND a.appointment_date <  date_trunc('year', CURRENT_DATE)::date
)
ORDER BY p.full_name ASC, p.id ASC;

-- 5. Услуги, которые не были заказаны ни разу, по названию
SELECT
    s.id,
    s.name   AS service,
    c.name   AS category,
    s.price
FROM services s
JOIN service_categories c ON c.id = s.category_id
WHERE NOT EXISTS (
    SELECT 1
    FROM appointments a
    WHERE a.service_id = s.id
)
ORDER BY s.name ASC, s.id ASC;
