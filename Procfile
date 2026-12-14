web: python manage.py migrate --noinput && python manage.py seed_homi && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --log-file -
