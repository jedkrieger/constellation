#!/bin/bash
# Helper script to run Django development server with the correct Python

cd "$(dirname "$0")"
python3 manage.py runserver
