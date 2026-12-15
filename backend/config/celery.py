import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Celery ilovasiga nom berildi (avval nomsiz edi).
app = Celery('config')

# Sozlamalar Django settings.py dan "CELERY_" prefiksi bilan olinadi.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Har bir ilovadagi tasks.py faylini avtomatik topadi.
app.autodiscover_tasks()
