#!/usr/bin/env bash
# Script de build para Render. En el dashboard de Render:
#   Build Command: ./build.sh
#   Start Command: (la toma del Procfile)
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate
