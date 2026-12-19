-- Тестовые данные для автотестов API.
--
-- Строки повторяют форму боевой базы клиники: ФИО, телефон и e-mail пациента
-- хранятся прямо в заявке, услуга - свободным текстом. Именно эта форма
-- проверяется автотестами бэкенда.
--
-- Хеш пароля администратора проставляется в conftest.py настоящим кодом
-- приложения (app.security.hash_password), поэтому здесь стоит заглушка.
--
-- Запуск:
--   psql -h localhost -U postgres -d fomin_api_test_db -f seed_project.sql

BEGIN;

TRUNCATE appointments, users RESTART IDENTITY CASCADE;

INSERT INTO users (id, login, password_hash, full_name, role, created_at) VALUES
    (1, 'admin', 'PLACEHOLDER', 'Администратор клиники', 'admin',
        CURRENT_TIMESTAMP - INTERVAL '500 days'),
    (2, 'reception', 'PLACEHOLDER', 'Администратор приёмной', 'admin',
        CURRENT_TIMESTAMP - INTERVAL '200 days');

SELECT setval(pg_get_serial_sequence('users', 'id'), 2);

-- 1-5   текущий месяц
-- 6-9   прошлый год
-- 10    следующий месяц
-- 11-12 текущий месяц, пациенты без заказов в прошлом году
INSERT INTO appointments (
    id, patient_name, phone, email, appointment_date, appointment_time,
    service, comment, request_number, status, created_at
) VALUES
    (1, 'Петров Пётр Иванович', '+79001111111', 'petrov@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '3 days')::date, '09:00',
        'Склеротерапия одной нижней конечности', 'Первичная консультация, варикоз',
        'BKS-000101', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '20 days'),
    (2, 'Петров Пётр Иванович', '+79001111111', 'petrov@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '5 days')::date, '11:00',
        'ЭВЛК одной нижней конечности', 'ЭВЛК одной ноги',
        'BKS-000102', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '18 days'),
    (3, 'Смирнова Анна Сергеевна', '+79002222222', 'smirnova@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '7 days')::date, '10:00',
        'Первичный приём', 'Осмотр, жалобы на тяжесть в ногах',
        'BKS-000103', 'pending', CURRENT_TIMESTAMP - INTERVAL '15 days'),
    (4, 'Смирнова Анна Сергеевна', '+79002222222', 'smirnova@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '10 days')::date, '15:00',
        'Наложение венозного бандажа', 'Бандаж после операции',
        'BKS-000104', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '12 days'),
    (5, 'Иванов Иван Иванович', '+79003333333', 'ivanov@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '12 days')::date, '09:00',
        'Срочный приём', 'Срочный приём, тромбоз',
        'BKS-000105', 'pending', CURRENT_TIMESTAMP - INTERVAL '10 days'),
    (6, 'Петров Пётр Иванович', '+79001111111', 'petrov@example.com',
        (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '3 months')::date, '09:00',
        'Повторный приём', 'Повторный контроль',
        'BKS-000106', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '400 days'),
    (7, 'Петров Пётр Иванович', '+79001111111', 'petrov@example.com',
        (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '6 months')::date, '14:00',
        'Склеротерапия двух нижних конечностей', 'Склеротерапия обеих ног',
        'BKS-000107', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '380 days'),
    (8, 'Смирнова Анна Сергеевна', '+79002222222', 'smirnova@example.com',
        (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '9 months')::date, '10:00',
        'Первичный приём', 'Консультация флеболога',
        'BKS-000108', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '350 days'),
    (9, 'Иванов Иван Иванович', '+79003333333', 'ivanov@example.com',
        (date_trunc('year', CURRENT_DATE) - INTERVAL '1 year' + INTERVAL '1 month')::date, '12:00',
        'Минифлебэктомия', 'Минифлебэктомия',
        'BKS-000109', 'cancelled', CURRENT_TIMESTAMP - INTERVAL '340 days'),
    (10, 'Кузнецова Мария Александровна', '+79004444444', 'kuznetsova@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '1 month' + INTERVAL '4 days')::date, '10:00',
        'ЭВЛК двух нижних конечностей', 'Плановая операция',
        'BKS-000110', 'pending', CURRENT_TIMESTAMP - INTERVAL '5 days'),
    (11, 'Кузнецова Мария Александровна', '+79004444444', 'kuznetsova@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '14 days')::date, '16:00',
        'Наложение венозного бандажа на 2 нижние конечности', 'Бандаж на две ноги',
        'BKS-000111', 'pending', CURRENT_TIMESTAMP - INTERVAL '3 days'),
    (12, 'Орлов Дмитрий Петрович', '+79005555555', 'orlov@example.com',
        (date_trunc('month', CURRENT_DATE) + INTERVAL '16 days')::date, '13:00',
        'Выезд на дом', 'Выезд на дом, перевязка',
        'BKS-000112', 'confirmed', CURRENT_TIMESTAMP - INTERVAL '2 days');

SELECT setval(pg_get_serial_sequence('appointments', 'id'), 12);

COMMIT;
