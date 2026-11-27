"""Django settings for the news_project project.

Deployment-specific values (secret key, debug flag, database credentials,
email backend) are loaded with django-environ from a ``.env`` file in
the project root. Copy ``.env.example`` to ``.env`` and edit the values.

The database is MariaDB by default. Setting ``DB_ENGINE=sqlite`` uses a
SQLite file instead, which the Docker image does when a container is
run on its own.
"""

import sys
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / '.env')

SECRET_KEY = env(
    'SECRET_KEY',
    default='django-insecure-development-only-key-change-me-in-production',
)

DEBUG = env.bool('DEBUG', default=False)

ALLOWED_HOSTS = env.list(
    'ALLOWED_HOSTS', default=['localhost', '127.0.0.1', 'testserver']
)

# Origins trusted for form submissions, for example
# "https://example.com". Needed when the site is served over HTTPS behind
# a proxy, such as the Docker playground.
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'news',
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

ROOT_URLCONF = 'news_project.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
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

WSGI_APPLICATION = 'news_project.wsgi.application'

# Database: MariaDB by default (Django's MySQL backend with the
# mysqlclient driver). Setting DB_ENGINE=sqlite switches to a SQLite file
# so the site can be tried out, for example in a single Docker container,
# without a database server.
DB_ENGINE = env('DB_ENGINE', default='mariadb').strip().lower()

if DB_ENGINE == 'sqlite':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
            # Wait for a short time instead of failing at once when two
            # requests write at the same moment.
            'OPTIONS': {'timeout': 20},
        }
    }
elif DB_ENGINE == 'mariadb':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': env('DB_NAME', default='news_db'),
            'USER': env('DB_USER', default='news_user'),
            'PASSWORD': env('DB_PASSWORD', default='news_password'),
            'HOST': env('DB_HOST', default='localhost'),
            'PORT': env.int('DB_PORT', default=3306),
            'OPTIONS': {
                'charset': 'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
        }
    }
else:
    raise ImproperlyConfigured(
        f"DB_ENGINE must be 'mariadb' or 'sqlite', not '{DB_ENGINE}'."
    )

AUTH_USER_MODEL = 'news.CustomUser'

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.'
                'UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.'
                'MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.'
                'CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.'
                'NumericPasswordValidator',
    },
]

# A fast hasher keeps the test suite quick; never used outside tests.
if 'test' in sys.argv:
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

LOGIN_URL = 'news:login'
LOGIN_REDIRECT_URL = 'news:article_list'
LOGOUT_REDIRECT_URL = 'news:article_list'

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Email: printed to the console in development. Set EMAIL_BACKEND in
# .env to send real mail.
EMAIL_BACKEND = env(
    'EMAIL_BACKEND',
    default='django.core.mail.backends.console.EmailBackend',
)
DEFAULT_FROM_EMAIL = env(
    'DEFAULT_FROM_EMAIL', default='newsroom@example.com'
)

# Django REST Framework: token authentication for third-party clients,
# session authentication so the browsable API works when logged in.
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
}

# Base URL of this site, used when an approval is logged to our own
# /api/approved/ endpoint with the requests module.
SITE_BASE_URL = env('SITE_BASE_URL', default='http://127.0.0.1:8000')
APPROVED_API_TIMEOUT = env.int('APPROVED_API_TIMEOUT', default=5)
