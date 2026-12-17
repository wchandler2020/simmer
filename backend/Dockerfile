FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Production: gather admin/DRF static files into /app/staticfiles for WhiteNoise.
# Placeholder values only let settings.py load during the build; nothing connects to a database here.
RUN DJANGO_SECRET_KEY=collectstatic-only POSTGRES_DB=x POSTGRES_USER=x POSTGRES_PASSWORD=x \
    python manage.py collectstatic --noinput

CMD ["sh", "start.sh"]