-- Тестовые данные клиники Доктора Фомина.
--
-- Услуги и цены взяты из прайс-листа frontend/src/i18n.ts проекта
-- drfomin-fullstack-master, категории соответствуют разделам прайса:
--   prices_cat_consult -> Консультация и диагностика
--   prices_cat_surgery -> Миниинвазивное хирургическое лечение
--   prices_cat_other   -> Прочее
--
-- Даты заявок заданы относительно CURRENT_DATE, чтобы результаты всех
-- пяти запросов и автотестов не зависели от календарной даты запуска:
--   заявки 1-5   всегда в текущем месяце (пациенты 1-3);
--   заявки 6-9   всегда в прошлом году (пациенты 1-3);
--   заявка 10    всегда в следующем месяце (пациент 4);
--   заявки 11-12 всегда в текущем месяце, но у пациентов без заказов
--                в прошлом году, чтобы запрос 4 давал непустой результат.
--
-- Запуск:
--   psql -h localhost -U postgres -d fomin_test_db -f seed.sql

BEGIN;

-- ------------------------------------------------------------ категории услуг

INSERT INTO service_categories (id, name) VALUES
    (1, 'Консультация и диагностика'),
    (2, 'Миниинвазивное хирургическое лечение'),
    (3, 'Прочее');

SELECT setval(pg_get_serial_sequence('service_categories', 'id'), 3);

-- -------------------------------------------------------------------- услуги

INSERT INTO services (id, category_id, name, price, duration) VALUES
    (1,  1, 'Первичный приём (осмотр, консультация) зав.отделения врача-флеболога/сосудистого хирурга Фомин К.Н., к.м.н.',  6000.00, 60),
    (2,  1, 'Повторный приём (осмотр, консультация) зав.отделения врача-флеболога/сосудистого хирурга Фомин К.Н., к.м.н.',   5000.00, 60),
    (3,  1, 'Первичный приём (осмотр, консультация) зав.отделения флебологии Фомин К.Н. к.м.н.',                                7500.00, 60),
    (4,  1, 'Повторный приём (осмотр, консультация) зав.отделения флебологии Фомин К.Н. к.м.н.',                                 6800.00, 60),
    (5,  1, 'Срочный приём (осмотр, консультация) зав.отделения врача-флеболога/сосудистого хирурга Фомин К.Н., к.м.н.',     10000.00, 60),
    (6,  1, 'Осмотр после операции',                                                                                        0.00, 30),
    (7,  2, 'Минифлебэктомия (микрофлебэктомия) одной нижней конечности',                                               20000.00, 90),
    (8,  2, 'Минифлебэктомия (микрофлебэктомия) двух нижних конечностей',                                                 29000.00, 120),
    (9,  2, 'Склеротерапия одной нижней конечности',                                                                       15000.00, 60),
    (10, 2, 'Склеротерапия двух нижних конечностей',                                                                         24000.00, 90),
    (11, 2, 'ЭВЛК (эндовенозная лазерная коагуляция подкожных вен) одной нижней конечности',                              68000.00, 90),
    (12, 2, 'ЭВЛК (эндовенозная лазерная коагуляция подкожных вен) двух нижних конечностей',                               105000.00, 120),
    (13, 3, 'Наложение венозного бандажа',                                                                                  10000.00, 30),
    (14, 3, 'Наложение венозного бандажа на 2 нижние конечности',                                                          14000.00, 45),
    (15, 3, 'Выезд на дом (осмотр, консультация, перевязка)',                                                                8000.00, 60);

SELECT setval(pg_get_serial_sequence('services', 'id'), 15);

-- ------------------------------------------------------------------ пациенты

INSERT INTO patients (id, full_name, phone, email, created_at) VALUES
    (1, 'Петров Пётр Иванович',        '+79001111111', 'petrov@example.com',   CURRENT_TIMESTAMP - INTERVAL '400 days'),
    (2, 'Смирнова Анна Сергеевна',      '+79002222222', 'smirnova@example.com',  CURRENT_TIMESTAMP - INTERVAL '300 days'),
    (3, 'Иванов Иван Иванович',         '+79003333333', 'ivanov@example.com',   CURRENT_TIMESTAMP - INTERVAL '200 days'),
    (4, 'Кузнецова Мария Александровна','+79004444444', 'kuznetsova@example.com',CURRENT_TIMESTAMP - INTERVAL '100 days'),
    (5, 'Орлов Дмитрий Петрович',       '+79005555555', 'orlov@example.com',    CURRENT_TIMESTAMP - INTERVAL '50 days'),
    (6, 'Сидорова Елена Андреевна',     '+79006666666', 'sidorova@example.com', CURRENT_TIMESTAMP - INTERVAL '20 days');

SELECT setval(pg_get_serial_sequence('patients', 'id'), 6);

-- --------------------------------------------------------- администраторы

INSERT INTO users (id, login, password_hash, full_name, role, created_at) VALUES
    (1, 'admin', 'pbkdf2_sha256$260000$J0aGxvU8wHR2cm1sGwIY3Q==$Z0h4cU1wYw0h0Zb9VY0Zz0k4bXh1dVJpZUt2RnZVQ0J3Y3Q=', 'Администратор клиники', 'admin', CURRENT_TIMESTAMP - INTERVAL '500 days'),
    (2, 'reception', 'pbkdf2_sha256$260000$J0aGxvU8wHR2cm1sGwIY3Q==$Z0h4cU1wYw0h0Zb9VY0Zz0k4bXh1dVJpZUt2RnZVQ0J3Y3Q=', 'Администратор приёмной', 'receptionist', CURRENT_TIMESTAMP - INTERVAL '200 days');

SELECT setval(pg_get_serial_sequence('users', 'id'), 2);

-- --------------------------------------------------------------------- заявки
--
-- 1-5   текущий месяц, пациенты 1-3
-- 6-9   прошлый год, пациенты 1-3
-- 10    следующий месяц, пациент 4
-- 11-12 текущий месяц, пациенты 4 и 5 (нет заказов в прошлом году)

INSERT INTO appointments (
    id, patient_id, service_id, appointment_date, appointment_time,
    comment, request_number, status, created_at
) VALUES
    (1, 1, 9,  (date_trunc('month', CURRENT_DATE) + INTERVAL '3 days')::date,  '09:00',
        'Первичная консультация, варикоз', 'BKS-000101', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '20 days'),
    (2, 1, 11, (date_trunc('month', CURRENT_DATE) + INTERVAL '5 days')::date,  '11:00',
        'ЭВЛК одной ноги', 'BKS-000102', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '18 days'),
    (3, 2, 1,  (date_trunc('month', CURRENT_DATE) + INTERVAL '7 days')::date,  '10:00',
        'Осмотр, жалобы на тяжесть в ногах', 'BKS-000103', 'pending', CURRENT_TIMESTAMP - INTERVAL '15 days'),
    (4, 2, 13, (date_trunc('month', CURRENT_DATE) + INTERVAL '10 days')::date, '15:00',
        'Наложение бандажа после операции', 'BKS-000104', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '12 days'),
    (5, 3, 5,  (date_trunc('month', CURRENT_DATE) + INTERVAL '12 days')::date, '09:00',
        'Срочный приём, тромбоз', 'BKS-000105', 'pending', CURRENT_TIMESTAMP - INTERVAL '10 days'),

    (6, 1, 2,  (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '3 months')::date, '09:00',
        'Повторный контроль', 'BKS-000106', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '400 days'),
    (7, 1, 10, (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '6 months')::date, '14:00',
        'Склеротерапия обеих ног', 'BKS-000107', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '380 days'),
    (8, 2, 3,  (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '9 months')::date, '10:00',
        'Консультация флеболога', 'BKS-000108', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '350 days'),
    (9, 3, 7,  (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '1 month')::date,  '12:00',
        'Минифлебэктомия', 'BKS-000109', 'cancelled', CURRENT_TIMESTAMP - INTERVAL '340 days'),

    (10, 4, 12, (date_trunc('month', CURRENT_DATE) + INTERVAL '1 month' + INTERVAL '4 days')::date, '10:00',
        'ЭВЛК обеих ног, плановая', 'BKS-000110', 'pending', CURRENT_TIMESTAMP - INTERVAL '5 days'),

    (11, 4, 14, (date_trunc('month', CURRENT_DATE) + INTERVAL '14 days')::date, '16:00',
        'Бандаж на две ноги', 'BKS-000111', 'pending', CURRENT_TIMESTAMP - INTERVAL '3 days'),
    (12, 5, 15, (date_trunc('month', CURRENT_DATE) + INTERVAL '16 days')::date, '13:00',
        'Выезд на дом, перевязка', 'BKS-000112', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '2 days');

SELECT setval(pg_get_serial_sequence('appointments', 'id'), 12);

COMMIT;
