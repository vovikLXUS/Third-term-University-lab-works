"""Бізнес-операції лабораторної роботи 5.

Тут зібрано операції, які складаються з кількох записів у базу даних і тому
мають виконуватися як одна транзакція (Atomicity):

* :func:`verify_identity` та :func:`confirm_pin` - процес верифікації особи з
  діаграм діяльності та станів лабораторної роботи 1;
* :func:`register_guest` - прецедент "Реєстрація в системі": обліковий запис,
  біометричний профіль і перший шаблон створюються разом або не створюються
  зовсім;
* :func:`enrol_template` - прецедент "Оновлення біоданих";
* :func:`calibrate_sensor` - прецедент техніка "Калібрування обладнання".

Реального обладнання до застосунку не під'єднано, тому показники сенсора
(якість сканування і рівень збігу) вводяться у формі симулятора.
"""

import hashlib
import uuid
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from .models import (
    AccessPoint,
    BiometricProfile,
    BiometricTemplate,
    CustomUser,
    SensorDevice,
    SystemSettings,
    VerificationEvent,
)

Status = VerificationEvent.Status


class EnrolmentError(Exception):
    """Біометричний зразок не можна прийняти (наприклад, низька якість)."""


@dataclass
class VerificationOutcome:
    """Результат одного кроку процесу верифікації.

    ``state`` повторює стани діаграми станів: ``APPROVED`` (Схвалено),
    ``REJECTED`` (Відхилено), ``CANCELLED`` (Скасовано), ``RESCAN`` (повернення
    до "Збору даних") і ``PIN_REQUIRED`` (Додаткова перевірка).
    """

    state: str
    message: str
    event: VerificationEvent | None = None
    attempts_left: int = 0

    @property
    def is_final(self):
        return self.state in ("APPROVED", "REJECTED", "CANCELLED")


def protect_sample(sample):
    """Шаблон зберігається не у відкритому вигляді, а як SHA-256 від зразка."""
    return "SHA256:" + hashlib.sha256(sample.encode("utf-8")).hexdigest()


def _new_event_code():
    return f"EV-{timezone.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6].upper()}"


def _log_event(*, user, sensor, status, match_score):
    """Крок "Записати подію в журнал" - ним завершується кожна гілка."""
    event = VerificationEvent(
        event_code=_new_event_code(),
        user=user,
        access_point=sensor.access_point,
        sensor=sensor,
        success=status in VerificationEvent.SUCCESS_STATUSES,
        match_score=match_score,
        status=status,
    )
    event.full_clean()
    event.save()
    return event


def _rejected(user, sensor, status, match_score=0.0):
    event = _log_event(user=user, sensor=sensor, status=status, match_score=match_score)
    return VerificationOutcome("REJECTED", event.get_status_display(), event)


@transaction.atomic
def verify_identity(*, user, sensor, scan_quality, match_score, attempt=1):
    """Виконати процес верифікації до першої зупинки.

    Кроки відповідають діаграмі діяльності: перевірка готовності сенсора ->
    оцінка якості сканування -> пошук профілю та еталона -> порівняння ->
    рішення за рівнем збігу. Подія в журнал пишеться тільки тоді, коли сесія
    дійшла до кінцевого стану.
    """
    settings = SystemSettings.load()
    # Рядки сенсора й точки доступу перечитуються всередині транзакції, щоб
    # рішення приймалося за їх поточним, а не закешованим у формі станом.
    sensor = SensorDevice.objects.select_related("access_point").get(pk=sensor.pk)

    # 1. Сенсор готовий?
    if sensor.access_point.status != AccessPoint.Status.ACTIVE:
        return _rejected(user, sensor, Status.REJECTED_POINT_CLOSED)
    if not sensor.is_online:
        return _rejected(user, sensor, Status.REJECTED_SENSOR_OFFLINE)

    # 2. Якість достатня? Якщо ні - повторне зчитування, а після вичерпання
    #    спроб сесія скасовується.
    if scan_quality < settings.min_scan_quality:
        attempts_left = settings.max_scan_attempts - attempt
        if attempts_left > 0:
            return VerificationOutcome(
                "RESCAN",
                f"Scan quality {scan_quality:.1f}% is below the required "
                f"{settings.min_scan_quality:.1f}%. Please scan again.",
                attempts_left=attempts_left,
            )
        event = _log_event(
            user=user, sensor=sensor, status=Status.CANCELLED_LOW_QUALITY, match_score=0.0
        )
        return VerificationOutcome("CANCELLED", event.get_status_display(), event)

    # 3. Знайти профіль користувача та еталонний шаблон.
    profile = BiometricProfile.objects.filter(user=user).first()
    if profile is None:
        return _rejected(user, sensor, Status.REJECTED_NO_PROFILE)
    if profile.status != BiometricProfile.Status.ACTIVE:
        return _rejected(user, sensor, Status.REJECTED_PROFILE_INACTIVE)
    if not profile.templates.filter(biometry_type=sensor.biometry_type).exists():
        return _rejected(user, sensor, Status.REJECTED_NO_TEMPLATE)

    # 4. Порівняти з еталоном і прийняти рішення за рівнем збігу.
    if match_score >= settings.approve_threshold:
        event = _log_event(
            user=user, sensor=sensor, status=Status.SUCCESS, match_score=match_score
        )
        return VerificationOutcome("APPROVED", event.get_status_display(), event)
    if match_score < settings.pin_threshold:
        return _rejected(user, sensor, Status.REJECTED_LOW_MATCH, match_score)
    return VerificationOutcome(
        "PIN_REQUIRED",
        f"Match score {match_score:.1f}% is not conclusive. Enter your backup PIN.",
    )


@transaction.atomic
def confirm_pin(*, user, sensor, match_score, pin):
    """Стан "Додаткова перевірка": правильний PIN - схвалено, хибний - відхилено."""
    user = CustomUser.objects.get(pk=user.pk)
    sensor = SensorDevice.objects.select_related("access_point").get(pk=sensor.pk)
    if user.pin_code and pin == user.pin_code:
        event = _log_event(
            user=user, sensor=sensor, status=Status.SUCCESS_PIN, match_score=match_score
        )
        return VerificationOutcome("APPROVED", event.get_status_display(), event)
    return _rejected(user, sensor, Status.REJECTED_WRONG_PIN, match_score)


def _check_quality(scan_quality):
    settings = SystemSettings.load()
    if scan_quality < settings.min_scan_quality:
        raise EnrolmentError(
            f"Scan quality {scan_quality:.1f}% is below the required "
            f"{settings.min_scan_quality:.1f}%. Repeat the scan."
        )


def _save_template(profile, biometry_type, sample, scan_quality):
    template, _ = BiometricTemplate.objects.select_for_update().get_or_create(
        profile=profile,
        biometry_type=biometry_type,
        defaults={
            "template_code": f"BT-U{profile.user_id}-{biometry_type}",
            "template_data": "",
        },
    )
    template.template_data = protect_sample(sample)
    template.quality_score = scan_quality
    template.version += 1
    template.full_clean()
    template.save()
    return template


@transaction.atomic
def register_guest(*, form, biometry_type, sample, scan_quality):
    """Реєстрація гостя: користувач + профіль + шаблон однією транзакцією.

    Якщо будь-який із трьох записів не вдається (наприклад, якість сканування
    нижча за поріг), відкочуються всі - "напівзареєстрованих" працівників без
    профілю в базі не лишається. Профіль створюється зі статусом PENDING:
    проходити верифікацію можна лише після того, як його активує адміністратор.
    """
    user = form.save(commit=False)
    user.role = CustomUser.Role.EMPLOYEE
    user.is_staff = False
    user.is_superuser = False
    user.save()
    profile = BiometricProfile.objects.create(
        user=user,
        profile_code=f"BP-U{user.pk}",
        status=BiometricProfile.Status.PENDING,
    )
    _check_quality(scan_quality)  # виняток тут відкочує і user, і profile
    _save_template(profile, biometry_type, sample, scan_quality)
    return user


@transaction.atomic
def enrol_template(*, user, biometry_type, sample, scan_quality):
    """Оновлення біоданих: замінити (або додати) власний шаблон обраного типу."""
    _check_quality(scan_quality)
    profile = BiometricProfile.objects.select_for_update().filter(user=user).first()
    if profile is None:
        profile = BiometricProfile.objects.create(
            user=user,
            profile_code=f"BP-U{user.pk}",
            status=BiometricProfile.Status.PENDING,
        )
    if profile.status == BiometricProfile.Status.BLOCKED:
        raise EnrolmentError(
            "Your biometric profile is blocked. Contact the administrator."
        )
    template = _save_template(profile, biometry_type, sample, scan_quality)
    # Другий запис тієї самої транзакції: дата оновлення профілю.
    profile.version += 1
    profile.save()
    return template


@transaction.atomic
def calibrate_sensor(sensor):
    """Калібрування: сенсор отримує позначку часу і повертається в роботу."""
    sensor = SensorDevice.objects.select_for_update().get(pk=sensor.pk)
    sensor.last_calibrated_at = timezone.now()
    sensor.is_online = True
    sensor.version += 1
    sensor.save()
    return sensor
