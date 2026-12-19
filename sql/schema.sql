-- Схема тестовой БД клиники Доктора Фомина.
--
-- База fomin_test_db нужна для проверки SQL-запросов задания и автотестов.
-- Проект-источник: C:\Users\Gditneverends\Desktop\drfomin-fullstack-master
-- Схема выведена из реальных сущностей проекта:
--   appointments (заявки пациентов) -> appointments
--   users (администраторы)         -> users
--   прайс-лист услуг (frontend/src/i18n.ts) -> service_categories + services
--
-- Отличия от боевой базы doctorfomin_db:
--   1. пациенты вынесены в отдельную таблицу patients, в appointments хранится
--      только patient_id (в боевой базе ФИО, телефон и e-mail дублируются в
--      каждой заявке, из-за чего один пациент не агрегируется);
--   2. услуги вынесены в services с ценой и категорией, в appointments стоит
--      service_id (в боевой базе service - свободный текст, цены нет вовсе);
--   3. добавлены ограничения целостности: внешние ключи, CHECK на статус,
--      уникальность номера заявки, CHECK на дату и время.
--
-- Запуск:
--   psql -h localhost -U postgres -d postgres -c "CREATE DATABASE fomin_test_db;"
--   psql -h localhost -U postgres -d fomin_test_db -f schema.sql
--   psql -h localhost -U postgres -d fomin_test_db -f seed.sql

DROP TABLE IF EXISTS appointments, services, service_categories, patients, users CASCADE;

-- ---------------------------------------------------------------- справочники

CREATE TABLE service_categories (
    id   SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL UNIQUE
);

CREATE TABLE services (
    id          SERIAL PRIMARY KEY,
    category_id INTEGER NOT NULL REFERENCES service_categories(id) ON DELETE RESTRICT,
    name        VARCHAR(300) NOT NULL,
    price       NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    duration    INTEGER NOT NULL DEFAULT 60 CHECK (duration > 0 AND duration % 15 = 0),
    UNIQUE (category_id, name)
);

CREATE INDEX idx_services_category ON services(category_id);
CREATE INDEX idx_services_price    ON services(price);

-- ------------------------------------------------------------------- пациенты

CREATE TABLE patients (
    id         SERIAL PRIMARY KEY,
    full_name  VARCHAR(255) NOT NULL,
    phone      VARCHAR(20)  NOT NULL UNIQUE,
    email      VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT patients_phone_format CHECK (phone ~ '^\+7\d{10}$'),
    CONSTRAINT patients_email_format CHECK (email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$')
);

CREATE INDEX idx_patients_name ON patients(full_name);

-- ------------------------------------------------------------- администраторы

CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    login         VARCHAR(64)  NOT NULL UNIQUE,
    password_hash TEXT         NOT NULL,
    full_name     VARCHAR(255) NOT NULL,
    role          VARCHAR(20)  NOT NULL DEFAULT 'admin',
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT users_role_check CHECK (role IN ('admin', 'receptionist'))
);

-- -------------------------------------------------------------------- заявки

CREATE TABLE appointments (
    id                SERIAL PRIMARY KEY,
    patient_id        INTEGER      NOT NULL REFERENCES patients(id) ON DELETE RESTRICT,
    service_id        INTEGER      NOT NULL REFERENCES services(id) ON DELETE RESTRICT,
    appointment_date  DATE         NOT NULL,
    appointment_time  TIME         NOT NULL,
    comment           TEXT,
    request_number    VARCHAR(50)  NOT NULL UNIQUE,
    status            VARCHAR(20)  NOT NULL DEFAULT 'pending',
    created_at        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT appointments_status_check
        CHECK (status IN ('pending', 'confirmed', 'cancelled')),
    CONSTRAINT appointments_time_check
        CHECK (EXTRACT(HOUR FROM appointment_time) BETWEEN 9 AND 18
               AND EXTRACT(MINUTE FROM appointment_time) = 0)
);

CREATE INDEX idx_appointments_date    ON appointments(appointment_date);
CREATE INDEX idx_appointments_number  ON appointments(request_number);
CREATE INDEX idx_appointments_patient ON appointments(patient_id);
CREATE INDEX idx_appointments_service ON appointments(service_id);
CREATE INDEX idx_appointments_status  ON appointments(status);

-- один слот (дата + час) занимает не более одной активной заявки
CREATE UNIQUE INDEX uq_appointments_slot
    ON appointments(appointment_date, appointment_time)
    WHERE status <> 'cancelled';
