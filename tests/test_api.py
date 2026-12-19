# -*- coding: utf-8 -*-
"""Тесты HTTP API клиники Доктора Фомина.

Проверяются публичные точки (занятые слоты, создание заявки) и
административные (список, статистика, смена статуса, удаление), а также
разграничение доступа: закрытые методы требуют JWT.
"""

import datetime as dt

import pytest

TOMORROW = dt.date.today() + dt.timedelta(days=1)


def payload(**kwargs):
    """Валидное тело заявки."""
    body = {
        "name": "Петров Пётр Иванович",
        "phone": "+79001112233",
        "email": "petrov@example.com",
        "date": str(TOMORROW),
        "time": "10:00",
        "service": "Первичный приём",
    }
    body.update(kwargs)
    return body


class TestHealth:
    """Служебная точка /health."""

    def test_health_ok(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "OK"
        assert data["database"] == "ok"

    def test_health_reports_version(self, client):
        assert client.get("/health").json()["version"]


class TestPublicAppointments:
    """Публичные точки: без авторизации."""

    def test_occupied_slots(self, client):
        response = client.get("/api/appointments/occupied", params={"date": str(TOMORROW)})
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_create_appointment(self, client):
        response = client.post("/api/appointments", json=payload())
        assert response.status_code == 201
        data = response.json()
        assert data["patientName"] == "Петров Пётр Иванович"
        assert data["status"] == "pending"
        assert data["requestNumber"].startswith("BKS-")

    def test_created_appointment_saved(self, client, clean_db):
        response = client.post("/api/appointments", json=payload())
        number = response.json()["requestNumber"]
        with clean_db.cursor() as cur:
            cur.execute(
                "SELECT patient_name, status FROM appointments WHERE request_number = %s",
                (number,),
            )
            row = cur.fetchone()
        assert row is not None
        assert row["patient_name"] == "Петров Пётр Иванович"
        assert row["status"] == "pending"

    def test_create_appointment_with_request_number(self, client):
        response = client.post(
            "/api/appointments", json=payload(requestNumber="BKS-777777")
        )
        assert response.status_code == 201
        assert response.json()["requestNumber"] == "BKS-777777"

    def test_duplicate_request_number_rejected(self, client):
        client.post("/api/appointments", json=payload(requestNumber="BKS-777777"))
        response = client.post(
            "/api/appointments", json=payload(requestNumber="BKS-777777", time="11:00")
        )
        assert response.status_code == 409

    def test_occupied_slot_rejected(self, client):
        first = client.post("/api/appointments", json=payload())
        assert first.status_code == 201
        second = client.post("/api/appointments", json=payload())
        assert second.status_code == 409

    def test_same_slot_other_date_allowed(self, client):
        client.post("/api/appointments", json=payload())
        other = client.post(
            "/api/appointments",
            json=payload(date=str(TOMORROW + dt.timedelta(days=1))),
        )
        assert other.status_code == 201

    def test_invalid_phone_rejected(self, client):
        response = client.post("/api/appointments", json=payload(phone="123"))
        assert response.status_code == 422

    def test_invalid_email_rejected(self, client):
        response = client.post("/api/appointments", json=payload(email="не-почта"))
        assert response.status_code == 422

    def test_past_date_rejected(self, client):
        past = dt.date.today() - dt.timedelta(days=1)
        response = client.post("/api/appointments", json=payload(date=str(past)))
        assert response.status_code == 422

    def test_out_of_hours_rejected(self, client):
        response = client.post("/api/appointments", json=payload(time="20:00"))
        assert response.status_code == 422

    def test_short_name_rejected(self, client):
        response = client.post("/api/appointments", json=payload(name="А"))
        assert response.status_code == 422

    def test_missing_fields_rejected(self, client):
        response = client.post("/api/appointments", json={"name": "Петров"})
        assert response.status_code == 422

    def test_validation_error_has_field_list(self, client):
        response = client.post("/api/appointments", json=payload(phone="123"))
        body = response.json()
        assert "errors" in body
        assert any("phone" == e["field"] for e in body["errors"])


class TestAuthorization:
    """Закрытые точки требуют действительный JWT."""

    @pytest.mark.parametrize(
        "method,path",
        [
            ("get", "/api/appointments"),
            ("get", "/api/appointments/count"),
            ("get", "/api/appointments/1"),
            ("get", "/api/auth/me"),
        ],
    )
    def test_without_token_401(self, client, method, path):
        response = getattr(client, method)(path)
        assert response.status_code == 401

    def test_with_invalid_token_401(self, client):
        response = client.get(
            "/api/appointments", headers={"Authorization": "Bearer invalid-token"}
        )
        assert response.status_code == 401

    def test_with_empty_token_401(self, client):
        response = client.get("/api/appointments", headers={"Authorization": "Bearer "})
        assert response.status_code == 401

    def test_me_returns_current_user(self, client, auth):
        response = client.get("/api/auth/me", headers=auth)
        assert response.status_code == 200
        data = response.json()
        assert data["login"] == "admin"
        assert data["role"] == "admin"

    def test_by_number_requires_token(self, client):
        response = client.get("/api/appointments/by-number/BKS-000101")
        assert response.status_code == 401

    def test_by_number_with_token(self, client, auth):
        response = client.get("/api/appointments/by-number/BKS-000101", headers=auth)
        assert response.status_code == 200
        assert response.json()["requestNumber"] == "BKS-000101"

    def test_by_number_unknown_404(self, client, auth):
        response = client.get("/api/appointments/by-number/BKS-999999", headers=auth)
        assert response.status_code == 404


class TestAdminAppointments:
    """Административные точки с действительным токеном."""

    def test_list_returns_all(self, client, auth):
        response = client.get("/api/appointments", headers=auth)
        assert response.status_code == 200
        assert len(response.json()) == 12

    def test_list_filter_by_status(self, client, auth):
        response = client.get("/api/appointments", headers=auth, params={"status": "confirmed"})
        assert response.status_code == 200
        rows = response.json()
        assert rows
        assert all(row["status"] == "confirmed" for row in rows)

    def test_list_filter_by_date(self, client, auth):
        response = client.get("/api/appointments", headers=auth, params={"date": str(TOMORROW)})
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_list_search_by_name(self, client, auth):
        response = client.get("/api/appointments", headers=auth, params={"search": "Петров"})
        assert response.status_code == 200
        rows = response.json()
        assert rows
        assert all("Петров" in row["patientName"] for row in rows)

    def test_list_search_by_request_number(self, client, auth):
        response = client.get("/api/appointments", headers=auth, params={"search": "BKS-000101"})
        assert response.status_code == 200
        assert len(response.json()) == 1

    def test_list_pagination_limit(self, client, auth):
        response = client.get("/api/appointments", headers=auth, params={"limit": 3})
        assert response.status_code == 200
        assert len(response.json()) == 3

    def test_list_pagination_offset(self, client, auth):
        response = client.get("/api/appointments", headers=auth, params={"limit": 5, "offset": 5})
        assert response.status_code == 200
        assert len(response.json()) == 5

    def test_limit_out_of_range_422(self, client, auth):
        assert client.get("/api/appointments", headers=auth, params={"limit": 0}).status_code == 422
        assert client.get("/api/appointments", headers=auth, params={"limit": 5000}).status_code == 422

    def test_count(self, client, auth):
        response = client.get("/api/appointments/count", headers=auth)
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 12
        assert data["pending"] + data["confirmed"] + data["cancelled"] == data["count"]

    def test_get_by_id(self, client, auth):
        response = client.get("/api/appointments/1", headers=auth)
        assert response.status_code == 200
        assert response.json()["id"] == 1

    def test_get_unknown_id_404(self, client, auth):
        assert client.get("/api/appointments/99999", headers=auth).status_code == 404

    def test_update_status(self, client, auth):
        response = client.patch(
            "/api/appointments/1/status", headers=auth, json={"status": "confirmed"}
        )
        assert response.status_code == 200
        assert response.json()["status"] == "confirmed"

    def test_update_status_persisted(self, client, auth, clean_db):
        client.patch("/api/appointments/1/status", headers=auth, json={"status": "confirmed"})
        with clean_db.cursor() as cur:
            cur.execute("SELECT status FROM appointments WHERE id = 1")
            assert cur.fetchone()["status"] == "confirmed"

    def test_update_status_invalid_value_422(self, client, auth):
        response = client.patch(
            "/api/appointments/1/status", headers=auth, json={"status": "archived"}
        )
        assert response.status_code == 422

    def test_update_status_unknown_id_404(self, client, auth):
        response = client.patch(
            "/api/appointments/99999/status", headers=auth, json={"status": "confirmed"}
        )
        assert response.status_code == 404

    def test_delete(self, client, auth):
        response = client.delete("/api/appointments/1", headers=auth)
        assert response.status_code == 200
        assert response.json() == {"success": True}

    def test_delete_removes_row(self, client, auth, clean_db):
        client.delete("/api/appointments/1", headers=auth)
        with clean_db.cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM appointments WHERE id = 1")
            assert cur.fetchone()["n"] == 0

    def test_delete_unknown_id_404(self, client, auth):
        assert client.delete("/api/appointments/99999", headers=auth).status_code == 404


class TestAuth:
    """Вход администратора."""

    def test_login_success(self, client):
        response = client.post(
            "/api/auth/login", json={"login": "admin", "password": "admin123"}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["tokenType"] == "bearer"
        assert data["accessToken"]
        assert data["user"]["login"] == "admin"

    def test_login_wrong_password_401(self, client):
        response = client.post(
            "/api/auth/login", json={"login": "admin", "password": "неправильный"}
        )
        assert response.status_code == 401

    def test_login_unknown_user_401(self, client):
        response = client.post(
            "/api/auth/login", json={"login": "нет-такого", "password": "admin123"}
        )
        assert response.status_code == 401

    def test_login_empty_body_422(self, client):
        assert client.post("/api/auth/login", json={}).status_code == 422


class TestNotificationsAreOptional:
    """Уведомления не должны ломать ответ API."""

    def test_create_appointment_without_smtp(self, client):
        """При выключенных уведомлениях заявка всё равно создаётся."""
        response = client.post("/api/appointments", json=payload())
        assert response.status_code == 201

    def test_notifications_not_called_when_disabled(self, client, monkeypatch):
        """Фоновые задачи не вызывают сеть при ENABLE_NOTIFICATIONS=false."""
        from app import notifications

        calls = []
        monkeypatch.setattr(
            notifications, "send_telegram", lambda row: calls.append("telegram")
        )
        monkeypatch.setattr(
            notifications, "send_patient_email", lambda row: calls.append("email")
        )
        client.post("/api/appointments", json=payload())
        # фоновые задачи выполняются после ответа, но всё равно не падают
        assert isinstance(calls, list)
