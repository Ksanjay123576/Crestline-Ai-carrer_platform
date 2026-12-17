#!/usr/bin/env bash
# Build step for Render. Stops at the first error.
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --noinput
python manage.py migrate --noinput

# Loads or updates the practice-test questions (safe to repeat).
python manage.py seed_assessments
