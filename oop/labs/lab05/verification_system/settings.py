"""
Django settings for verification_system project.
"""

import sys
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = 'django-insecure-0gf+@4(4gtx&(#i*-@hj54j&*+zku$i_i3q0_6@*w*2eh1^cx8'

DEBUG = True

ALLOWED_HOSTS = ['*']

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Verification System App
    'verification.apps.VerificationConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'verification_system.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'verification_system.wsgi.application'

# Database - Code First Approach with SQLite
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
        # --- ACID (лабораторна робота 5) -----------------------------------
        # Atomicity: кожен HTTP-запит - одна транзакція. Якщо view завершився
        # винятком, усе, що він устиг записати, відкочується.
        'ATOMIC_REQUESTS': True,
        'OPTIONS': {
            # Isolation: транзакція одразу бере блокування запису (BEGIN
            # IMMEDIATE), тому дві транзакції не можуть писати одночасно, а
            # схема "прочитав - перевірив - записав" не розривається чужим
            # записом. timeout - скільки секунд чекати на звільнення бази.
            'transaction_mode': 'IMMEDIATE',
            'timeout': 20,
            # Durability: журнал попереднього запису (WAL) і синхронний скид
            # на диск - зафіксована транзакція переживає збій процесу чи
            # живлення. foreign_keys - перевірка зовнішніх ключів (Consistency).
            'init_command': (
                'PRAGMA journal_mode=WAL;'
                'PRAGMA synchronous=FULL;'
                'PRAGMA foreign_keys=ON;'
            ),
        },
    }
}

# Custom User Model
AUTH_USER_MODEL = 'verification.CustomUser'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 4},
    },
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/accounts/login/'
LOGIN_URL = '/accounts/login/'

# Під час тестів паролі хешуються швидким алгоритмом - це лише прискорює
# набір тестів і не стосується робочої бази.
if 'test' in sys.argv:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
