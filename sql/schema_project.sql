-- Схема боевой базы клиники Доктора Фомина.
--
-- Файл повторяет схему из backend/app/db.py проекта
-- drfomin-fullstack-master (константа SCHEMA_SQL) без изменений. Эта схема
-- используется автотестами API: тесты проверяют бэкенд в том виде, в каком
-- он написан, поэтому схема обязана совпадать с боевой.
--
-- Отдельно существует sql/schema.sql - нормализованная схема с
-- справочниками услуг и пациентов. На ней выполняются пять SQL-запросов
-- задания и проверки ограничений. Расхождения между схемами перечислены
-- в разделе 4 отчёта.
--
-- Запуск:
--   psql -h localhost -U postgres -d fomin_api_test_db -f schema_project.sql

CREATE TABLE IF NOT EXISTS appointments (
    id SERIAL PRIMARY KEY,
    patient_name VARCHAR(255) NOT NULL,
    phone VARCHAR(50) NOT NULL,
    email VARCHAR(255) NOT NULL,
    appointment_date DATE NOT NULL,
    appointment_time TIME NOT NULL,
    service VARCHAR(255),
    comment TEXT,
    request_number VARCHAR(50) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE appointments
    ADD COLUMN IF NOT EXISTS status VARCHAR(20) NOT NULL DEFAULT 'pending';

CREATE INDEX IF NOT EXISTS idx_appointments_date
    ON appointments (appointment_date);

CREATE INDEX IF NOT EXISTS idx_appointments_number
    ON appointments (request_number);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    login VARCHAR(64) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'admin',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Легаси-строки из старой базы: без номера заявки и e-mail
UPDATE appointments
   SET request_number = 'BKS-' || LPAD(id::text, 6, '0')
 WHERE request_number IS NULL;

UPDATE appointments
   SET email = 'unknown@clinic.local'
 WHERE email IS NULL;

UPDATE appointments
   SET patient_name = 'Без имени'
 WHERE patient_name IS NULL;
