# Cinema Tickets

A study project: a booking site for films and concerts, built with Django.

- Film catalogue with search, genre filter, ratings and reviews
- Seat map for film sessions and concerts
- Demo checkout: no real payments are processed, **do not enter a real card number**
- PDF tickets and purchase history in the user profile
- Admin panel with hall occupancy and revenue charts

## Run locally (Windows, PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DJANGO_DEBUG = "1"
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000. The database starts empty: add films, halls and sessions at `/admin/`.

Set `DJANGO_SECRET_KEY` to keep sessions between restarts. PDF tickets use the Arial font from Windows.
