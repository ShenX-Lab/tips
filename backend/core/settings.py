"""Django settings for TIPS."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent
load_dotenv(PROJECT_DIR / '.env', interpolate=False)


def configured_path(key, fallback, root=PROJECT_DIR):
    value = os.getenv(key) or fallback
    return (root / value).resolve()


SECRET_KEY = os.environ['DJANGO_SECRET_KEY']
if not SECRET_KEY or SECRET_KEY.startswith('CHANGE_ME'):
    raise ValueError('Generate a DJANGO_SECRET_KEY before starting TIPS')
DEBUG = os.getenv('DJANGO_DEBUG', '0') == '1'
ALLOWED_HOSTS = [h.strip() for h in os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',') if h.strip()]

SQLITE_DIR = configured_path('TIPS_SQLITE_DIR', 'database')
METADATA_PATH = configured_path('TIPS_METADATA_PATH', 'metadata.sqlite3', SQLITE_DIR)
if METADATA_PATH == (SQLITE_DIR / 'runtime.sqlite3').resolve():
    raise ValueError('Metadata and runtime databases must be separate')
DATA_DIR = configured_path('TIPS_DATA_DIR', 'data/files')
REFERENCE_DIR = configured_path('TIPS_DB_DIR', 'data/reference')
STRUCTURE_DIR = configured_path('STRUCTURE_DIR', 'Data/Structure', DATA_DIR)
TIPS_GEOIP_DB = configured_path('TIPS_GEOIP_DB', 'geoip/dbip-city-lite.mmdb', DATA_DIR)
MMSEQS_DIR = configured_path('MMSEQS_DB_DIR', 'mmseqs_db', REFERENCE_DIR)
FOLDSEEK_DIR = configured_path('FOLDSEEK_DB_DIR', 'foldseek_db', REFERENCE_DIR)
MMSEQS_ALL = configured_path('MMSEQS_ALL', 'All_70pLDDT_db/all_70pLDDT', MMSEQS_DIR)
FOLDSEEK_ALL = configured_path('FOLDSEEK_ALL', 'All_70pLDDT_db/all_70pLDDT', FOLDSEEK_DIR)
PROTEIN_FASTA = configured_path('TIPS_PROTEIN_FASTA', 'proteins.faa.gz', REFERENCE_DIR)
TIPS_TEMP_DIR = configured_path('TIPS_TEMP_DIR', 'temp')
TIPS_TRUST_PROXY = os.getenv('TIPS_TRUST_PROXY', '0') == '1'
TIPS_STATS_ENABLED = os.getenv('TIPS_STATS_ENABLED', '1') == '1'
TIPS_STATS_ALLOW_LOCAL = os.getenv('TIPS_STATS_ALLOW_LOCAL', '0') == '1'


# Application definition

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'corsheaders',
    'tips.apps.ApiTestConfig',
    'analytics.apps.AnalyticsConfig',
]

MIDDLEWARE = [
    'django.middleware.gzip.GZipMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

CORS_ORIGIN_ALLOW_ALL = True

CORS_EXPOSE_HEADERS = ['Content-Disposition', 'X-Warning-Missing-IDs']

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / "dist"],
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

WSGI_APPLICATION = 'core.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': SQLITE_DIR / 'runtime.sqlite3',
        'OPTIONS': {'timeout': 20},
    },
    'metadata': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': METADATA_PATH.as_uri() + '?mode=ro',
        'OPTIONS': {'uri': True},
    },
}
DATABASE_ROUTERS = ['core.db_router.MetadataRouter']


# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Asia/Shanghai'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.1/howto/static-files/

STATIC_URL = 'static/'

# Default primary key field type
# https://docs.djangoproject.com/en/5.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Log to stderr so the service manager can capture output.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'INFO'},
}
