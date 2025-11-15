# Document Summary Assistant (Django)

## Quick start (dev)
1. Install Tesseract OCR on your system (apt, brew, or Windows installer).
2. Create & activate a Python virtualenv.
3. pip install -r requirements.txt
4. python manage.py migrate
5. python manage.py runserver
6. Open http://127.0.0.1:8000

Notes:
- The model `facebook/bart-large-cnn` is large and uses significant RAM. For dev use a lighter model like `sshleifer/distilbart-cnn-12-6`.
- This project is for local development only. Add proper security, file size limits, CSRF protections, and auth before deploying.

