-- Проверки ограничений и граничных случаев тестовой БД клиники.
--
-- Файл выполняется в одной транзакции, которая откатывается в конце, поэтому
-- тестовая база не изменяется. Каждая проверка - блок DO: он выполняется как
-- подтранзакция, поэтому успешная вставка внутри него тоже откатывается.
-- Ожидаемый результат - сообщение NOTICE «OK: ...»; если ограничение не
-- сработало, печатается «ОШИБКА: ...».
--
-- Запуск:
--   psql -h localhost -U postgres -d fomin_test_db -f checks.sql

BEGIN;

\echo '=== 1. Номер заявки должен быть уникальным ==='
DO $$
BEGIN
    INSERT INTO appointments (
        id, patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        900, 1, 1,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '20 days')::date, '18:00',
        'BKS-000101', 'pending'
    );
    RAISE NOTICE 'ОШИБКА: дубль номера заявки не отклонён';
EXCEPTION
    WHEN unique_violation THEN RAISE NOTICE 'OK: дубль номера отклонён';
END $$;

\echo '=== 2. Статус заявки ограничен справочником ==='
DO $$
BEGIN
    INSERT INTO appointments (
        id, patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        901, 1, 1,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '21 days')::date, '17:00',
        'BKS-000901', 'unknown'
    );
    RAISE NOTICE 'ОШИБКА: неизвестный статус не отклонён';
EXCEPTION
    WHEN check_violation THEN RAISE NOTICE 'OK: неизвестный статус отклонён';
END $$;

\echo '=== 3. Занятый слот нельзя занять повторно ==='
DO $$
BEGIN
    INSERT INTO appointments (
        id, patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        902, 2, 2,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '3 days')::date, '09:00',
        'BKS-000902', 'pending'
    );
    RAISE NOTICE 'ОШИБКА: занятый слот не отклонён';
EXCEPTION
    WHEN unique_violation THEN RAISE NOTICE 'OK: занятый слот отклонён';
END $$;

\echo '=== 4. Отменённая заявка слот не занимает ==='
DO $$
BEGIN
    INSERT INTO appointments (
        patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        3, 2,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '3 days')::date, '09:00',
        'BKS-000903', 'cancelled'
    );
    RAISE NOTICE 'OK: заявка со статусом cancelled создана, слот свободен';
EXCEPTION
    WHEN others THEN RAISE NOTICE 'ОШИБКА: %', SQLERRM;
END $$;

\echo '=== 5. Телефон пациента проверяется форматом ==='
DO $$
BEGIN
    INSERT INTO patients (id, full_name, phone, email) VALUES
        (900, 'Тест Тестов', '12345', 'test@example.com');
    RAISE NOTICE 'ОШИБКА: неверный телефон не отклонён';
EXCEPTION
    WHEN check_violation THEN RAISE NOTICE 'OK: неверный телефон отклонён';
END $$;

\echo '=== 6. E-mail пациента проверяется форматом ==='
DO $$
BEGIN
    INSERT INTO patients (id, full_name, phone, email) VALUES
        (901, 'Тест Тестов', '+79009999999', 'not-an-email');
    RAISE NOTICE 'ОШИБКА: неверный e-mail не отклонён';
EXCEPTION
    WHEN check_violation THEN RAISE NOTICE 'OK: неверный e-mail отклонён';
END $$;

\echo '=== 7. Телефон пациента уникален ==='
DO $$
BEGIN
    INSERT INTO patients (id, full_name, phone, email) VALUES
        (902, 'Дубль Пациента', '+79001111111', 'other@example.com');
    RAISE NOTICE 'ОШИБКА: дубль телефона не отклонён';
EXCEPTION
    WHEN unique_violation THEN RAISE NOTICE 'OK: дубль телефона отклонён';
END $$;

\echo '=== 8. E-mail пациента уникален ==='
DO $$
BEGIN
    INSERT INTO patients (id, full_name, phone, email) VALUES
        (903, 'Дубль Пациента', '+79008888888', 'petrov@example.com');
    RAISE NOTICE 'ОШИБКА: дубль e-mail не отклонён';
EXCEPTION
    WHEN unique_violation THEN RAISE NOTICE 'OK: дубль e-mail отклонён';
END $$;

\echo '=== 9. Несуществующая услуга отклоняется внешним ключом ==='
DO $$
BEGIN
    INSERT INTO appointments (
        id, patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        904, 1, 9999,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '22 days')::date, '16:00',
        'BKS-000904', 'pending'
    );
    RAISE NOTICE 'ОШИБКА: несуществующая услуга не отклонена';
EXCEPTION
    WHEN foreign_key_violation THEN RAISE NOTICE 'OK: несуществующая услуга отклонена';
END $$;

\echo '=== 10. Несуществующий пациент отклоняется внешним ключом ==='
DO $$
BEGIN
    INSERT INTO appointments (
        id, patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        905, 9999, 1,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '23 days')::date, '16:00',
        'BKS-000905', 'pending'
    );
    RAISE NOTICE 'ОШИБКА: несуществующий пациент не отклонён';
EXCEPTION
    WHEN foreign_key_violation THEN RAISE NOTICE 'OK: несуществующий пациент отклонён';
END $$;

\echo '=== 11. Приём вне рабочего диапазона 09:00-18:00 отклоняется ==='
DO $$
BEGIN
    INSERT INTO appointments (
        id, patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        906, 1, 1,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '24 days')::date, '20:00',
        'BKS-000906', 'pending'
    );
    RAISE NOTICE 'ОШИБКА: приём после 18:00 не отклонён';
EXCEPTION
    WHEN check_violation THEN RAISE NOTICE 'OK: приём после 18:00 отклонён';
END $$;

\echo '=== 12. Приём не в целый час отклоняется ==='
DO $$
BEGIN
    INSERT INTO appointments (
        id, patient_id, service_id, appointment_date, appointment_time,
        request_number, status
    ) VALUES (
        907, 1, 1,
        (date_trunc('month', CURRENT_DATE) + INTERVAL '25 days')::date, '10:30',
        'BKS-000907', 'pending'
    );
    RAISE NOTICE 'ОШИБКА: неполный час не отклонён';
EXCEPTION
    WHEN check_violation THEN RAISE NOTICE 'OK: неполный час отклонён';
END $$;

\echo '=== 13. Отрицательная цена услуги отклоняется ==='
DO $$
BEGIN
    INSERT INTO services (id, category_id, name, price) VALUES
        (9999, 1, 'Услуга с неверной ценой', -100.00);
    RAISE NOTICE 'ОШИБКА: отрицательная цена не отклонена';
EXCEPTION
    WHEN check_violation THEN RAISE NOTICE 'OK: отрицательная цена отклонена';
END $$;

\echo '=== 14. Название категории услуги уникально ==='
DO $$
BEGIN
    INSERT INTO service_categories (id, name) VALUES
        (9999, 'Консультация и диагностика');
    RAISE NOTICE 'ОШИБКА: дубль категории не отклонён';
EXCEPTION
    WHEN unique_violation THEN RAISE NOTICE 'OK: дубль категории отклонён';
END $$;

\echo '=== 15. Услуга удаляется только если на неё нет заявок ==='
DO $$
BEGIN
    DELETE FROM services WHERE id = 9;
    RAISE NOTICE 'ОШИБКА: удаление услуги с заявками не отклонено';
EXCEPTION
    -- ON DELETE RESTRICT даёт SQLSTATE 23001 (restrict_violation),
    -- а не 23503 (foreign_key_violation)
    WHEN restrict_violation THEN RAISE NOTICE 'OK: удаление услуги с заявками отклонено';
END $$;

\echo '=== 16. Услуга без заявок удаляется ==='
DO $$
BEGIN
    DELETE FROM services WHERE id = 8;
    RAISE NOTICE 'OK: услуга без заявок удалена';
EXCEPTION
    WHEN others THEN RAISE NOTICE 'ОШИБКА: %', SQLERRM;
END $$;

\echo '=== 17. Пациент удаляется только если на него нет заявок ==='
DO $$
BEGIN
    DELETE FROM patients WHERE id = 1;
    RAISE NOTICE 'ОШИБКА: удаление пациента с заявками не отклонено';
EXCEPTION
    WHEN restrict_violation THEN RAISE NOTICE 'OK: удаление пациента с заявками отклонено';
END $$;

\echo '=== 18. Итоговая сводка по данным ==='
SELECT
    (SELECT count(*) FROM service_categories) AS categories,
    (SELECT count(*) FROM services)            AS services,
    (SELECT count(*) FROM patients)            AS patients,
    (SELECT count(*) FROM users)               AS users,
    (SELECT count(*) FROM appointments)        AS appointments,
    (SELECT count(*) FROM appointments WHERE status = 'pending')   AS pending,
    (SELECT count(*) FROM appointments WHERE status = 'confirmed') AS confirmed,
    (SELECT count(*) FROM appointments WHERE status = 'cancelled') AS cancelled,
    (SELECT count(*) FROM appointments a
       JOIN services s ON s.id = a.service_id
      WHERE a.appointment_date >= date_trunc('month', CURRENT_DATE)::date
        AND a.appointment_date <  (date_trunc('month', CURRENT_DATE) + INTERVAL '1 month')::date) AS current_month;

ROLLBACK;
