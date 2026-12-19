# -*- coding: utf-8 -*-
"""Тесты валидации входных данных (app.schemas).

Проверяются правила, по которым клиника принимает заявку: формат телефона
и e-mail, запрет записи на прошедшую дату, приём только в целый час и
в рабочем диапазоне 09:00-18:00.
"""

import datetime as dt

import pytest

from app.schemas import AppointmentCreate, AppointmentStatusUpdate, LoginRequest

TOMORROW = dt.date.today() + dt.timedelta(days=1)
NEXT_MONTH = (dt.date.today().replace(day=1) + dt.timedelta(days=32)).replace(day=1)


def make(**kwargs):
    """Валидная заявка с возможностью замены полей."""
    payload = {
        "name": "Петров Пётр Иванович",
        "phone": "+79001112233",
        "email": "petrov@example.com",
        "date": TOMORROW,
        "time": dt.time(10, 0),
        "service": "Первичный приём",
    }
    payload.update(kwargs)
    return AppointmentCreate(**payload)


class TestPhone:
    """Телефон: только +7 или 8 и ещё десять цифр."""

    @pytest.mark.parametrize(
        "phone",
        ["+79001112233", "89001112233", "+7 900 111 22 33", "+7(900)111-22-33"],
    )
    def test_valid_formats(self, phone):
        assert make(phone=phone).phone in ("+79001112233", "89001112233")

    @pytest.mark.parametrize(
        "phone",
        ["9001112233", "+38001112233", "+7900111223", "+790011122334", "телефон", ""],
    )
    def test_invalid_formats(self, phone):
        with pytest.raises(ValueError):
            make(phone=phone)

    def test_spaces_and_dashes_removed(self):
        assert make(phone="+7 900-111-22-33").phone == "+79001112233"


class TestEmail:
    """E-mail: должен содержать @ и домен с точкой."""

    @pytest.mark.parametrize(
        "email",
        ["petrov@example.com", "a.b+c@mail.ru", "user@sub.domain.org"],
    )
    def test_valid(self, email):
        assert make(email=email).email == email.lower()

    @pytest.mark.parametrize(
        "email",
        ["not-an-email", "no@domain", "@example.com", "user@.com", "user example.com", ""],
    )
    def test_invalid(self, email):
        with pytest.raises(ValueError):
            make(email=email)

    def test_lowercased(self):
        assert make(email="Petrov@Example.COM").email == "petrov@example.com"


class TestDate:
    """Дата приёма не может быть в прошлом."""

    def test_future_allowed(self):
        assert make(date=NEXT_MONTH).date == NEXT_MONTH

    def test_today_allowed(self):
        assert make(date=dt.date.today()).date == dt.date.today()

    def test_past_rejected(self):
        with pytest.raises(ValueError):
            make(date=dt.date.today() - dt.timedelta(days=1))


class TestTime:
    """Время приёма: целый час в диапазоне 09:00-18:00."""

    @pytest.mark.parametrize("hour", list(range(9, 19)))
    def test_working_hours_allowed(self, hour):
        assert make(time=dt.time(hour, 0)).time == dt.time(hour, 0)

    @pytest.mark.parametrize("hour", [0, 8, 19, 23])
    def test_outside_working_hours_rejected(self, hour):
        with pytest.raises(ValueError):
            make(time=dt.time(hour, 0))

    @pytest.mark.parametrize("minute", [1, 15, 30, 45, 59])
    def test_not_full_hour_rejected(self, minute):
        with pytest.raises(ValueError):
            make(time=dt.time(10, minute))

    def test_18_00_allowed(self):
        assert make(time=dt.time(18, 0)).time == dt.time(18, 0)

    def test_18_30_rejected(self):
        with pytest.raises(ValueError):
            make(time=dt.time(18, 30))


class TestName:
    """Имя пациента: от двух символов."""

    def test_minimum_length(self):
        with pytest.raises(ValueError):
            make(name="А")

    def test_two_characters_allowed(self):
        assert make(name="ИВ").name == "ИВ"

    def test_too_long(self):
        with pytest.raises(ValueError):
            make(name="Я" * 256)


class TestStatusUpdate:
    """Статус заявки ограничен тремя значениями."""

    @pytest.mark.parametrize("status", ["pending", "confirmed", "cancelled"])
    def test_allowed(self, status):
        assert AppointmentStatusUpdate(status=status).status == status

    def test_unknown_rejected(self):
        with pytest.raises(ValueError):
            AppointmentStatusUpdate(status="archived")


class TestLoginRequest:
    """Логин и пароль не могут быть пустыми."""

    def test_empty_login_rejected(self):
        with pytest.raises(ValueError):
            LoginRequest(login="", password="admin123")

    def test_empty_password_rejected(self):
        with pytest.raises(ValueError):
            LoginRequest(login="admin", password="")

    def test_username_alias_accepted(self):
        assert LoginRequest(username="admin", password="admin123").login == "admin"


class TestCamelCase:
    """Контракт API: поля JSON в camelCase."""

    def test_field_aliases(self):
        appointment = make()
        assert appointment.model_dump(by_alias=True)["service"] == "Первичный приём"

    def test_accepts_camel_case_input(self):
        appointment = AppointmentCreate(
            **{
                "name": "Петров Пётр",
                "phone": "+79001112233",
                "email": "petrov@example.com",
                "date": str(TOMORROW),
                "time": "10:00",
                "requestNumber": "BKS-777777",
            }
        )
        assert appointment.request_number == "BKS-777777"
