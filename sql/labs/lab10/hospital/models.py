"""
Моделі Django, які повторюють структуру бази даних HospitalDB
(таблиці Doctors, Patients, Treatments, Operations та зв'язки між ними).

Підхід "code first": схему створює сам Django за цими моделями
(`makemigrations` + `migrate`), база зберігається у файлі db.sqlite3.

Зв'язки, як і в HospitalDB:
    Patient.doctor   -> Doctor   (у БД: Patients.DoctorID -> Doctors.ID)
    Operation.doctor  -> Doctor   (у БД: Operations.DoctorID -> Doctors.ID)
    Operation.patient -> Patient  (у БД: Operations.PatientID -> Patients.ID)
Зовнішні ключі в HospitalDB мають правило ON DELETE NO ACTION, тому тут
використано on_delete=models.PROTECT: лікаря чи пацієнта, на якого є
посилання, видалити не можна.
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse


class Doctor(models.Model):
    """Лікар (таблиця Doctors)."""

    last_name = models.CharField(max_length=50, verbose_name="Прізвище")
    first_name = models.CharField(max_length=50, verbose_name="Ім'я")
    middle_name = models.CharField(
        max_length=50, blank=True, null=True, verbose_name="По батькові"
    )
    speciality = models.CharField(max_length=50, verbose_name="Спеціальність")
    title = models.CharField(max_length=50, verbose_name="Звання / категорія")
    hospital_name = models.CharField(max_length=100, verbose_name="Лікарня")
    hospital_address = models.CharField(
        max_length=150, blank=True, null=True, verbose_name="Адреса лікарні"
    )

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name = "Лікар"
        verbose_name_plural = "Лікарі"

    def __str__(self):
        return f"{self.full_name} ({self.speciality})"

    @property
    def full_name(self):
        parts = [self.last_name, self.first_name, self.middle_name or ""]
        return " ".join(part for part in parts if part).strip()

    @property
    def short_name(self):
        initials = "".join(
            f"{part[0]}." for part in (self.first_name, self.middle_name) if part
        )
        return f"{self.last_name} {initials}".strip()

    def get_absolute_url(self):
        return reverse("hospital:doctor-detail", kwargs={"pk": self.pk})


class Patient(models.Model):
    """Пацієнт, закріплений за лікарем (таблиця Patients)."""

    class Gender(models.TextChoices):
        MALE = "Чоловіча", "Чоловіча"
        FEMALE = "Жіноча", "Жіноча"

    last_name = models.CharField(max_length=50, verbose_name="Прізвище")
    first_name = models.CharField(max_length=50, verbose_name="Ім'я")
    middle_name = models.CharField(
        max_length=50, blank=True, null=True, verbose_name="По батькові"
    )
    address = models.CharField(max_length=200, verbose_name="Адреса")
    city = models.CharField(max_length=50, verbose_name="Місто")
    # відповідає обмеженню CHECK (Age >= 0 AND Age <= 125) у HospitalDB
    age = models.IntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(125)],
        verbose_name="Вік",
    )
    gender = models.CharField(
        max_length=10, choices=Gender.choices, verbose_name="Стать"
    )
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.PROTECT,
        related_name="patients",
        verbose_name="Лікар",
    )

    class Meta:
        ordering = ["last_name", "first_name"]
        verbose_name = "Пацієнт"
        verbose_name_plural = "Пацієнти"

    def __str__(self):
        return f"{self.full_name}, {self.age} р."

    @property
    def full_name(self):
        parts = [self.last_name, self.first_name, self.middle_name or ""]
        return " ".join(part for part in parts if part).strip()

    def save(self, *args, **kwargs):
        # у HospitalDB цю саму нормалізацію виконував тригер trg_Patients_Insert:
        # назва міста зберігається з великої літери ("кИЇВ" -> "Київ")
        if self.city:
            self.city = self.city[:1].upper() + self.city[1:].lower()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("hospital:patient-detail", kwargs={"pk": self.pk})


class Treatment(models.Model):
    """Довідник "діагноз — вид лікування" (таблиця Treatments)."""

    diagnosis = models.CharField(max_length=100, verbose_name="Діагноз")
    treatment_type = models.CharField(max_length=100, verbose_name="Вид лікування")

    class Meta:
        ordering = ["diagnosis", "treatment_type"]
        verbose_name = "Лікування"
        verbose_name_plural = "Лікування"

    def __str__(self):
        return f"{self.diagnosis} — {self.treatment_type}"

    def get_absolute_url(self):
        return reverse("hospital:treatment-detail", kwargs={"pk": self.pk})


class Operation(models.Model):
    """Операція, яку лікар виконав пацієнтові (таблиця Operations)."""

    operation_name = models.CharField(max_length=255, verbose_name="Назва операції")
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.PROTECT,
        related_name="operations",
        verbose_name="Лікар",
    )
    operation_date = models.DateField(verbose_name="Дата операції")
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="operations",
        verbose_name="Пацієнт",
    )
    result = models.CharField(max_length=100, verbose_name="Результат")

    class Meta:
        ordering = ["-operation_date", "operation_name"]
        verbose_name = "Операція"
        verbose_name_plural = "Операції"

    def __str__(self):
        return f"{self.operation_name} ({self.operation_date})"

    def get_absolute_url(self):
        return reverse("hospital:operation-detail", kwargs={"pk": self.pk})
