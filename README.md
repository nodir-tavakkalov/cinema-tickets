# Cinema Tickets

A study project: a booking site for films and concerts, built with Django.

![Seat map with two seats selected](docs/seats.png)

- Film catalogue with search, genre filter, ratings and reviews
- Seat map for film sessions and concerts
- Demo checkout: no real payments are processed, **do not enter a real card number**
- PDF tickets and purchase history in the user profile
- Admin panel with hall occupancy and revenue charts

![Film catalogue with search and genre filter](docs/catalog.png)

## Security fixes

A review of the first version found several holes. They are closed and covered by tests in `events/tests.py`:

- **Payment bypass:** a direct POST to the seat page issued a ticket for free
- **Card data:** full card numbers were stored and sent back in the page; now only the last four digits are kept
- **Seat validation:** seats that don't exist in the hall could be sold
- **Double booking:** the database now has a unique constraint per seat, so two requests can't buy the same one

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

Run the tests with `python manage.py test`.

Open http://127.0.0.1:8000. The database starts empty: add films, halls and sessions at `/admin/`.

Set `DJANGO_SECRET_KEY` to keep sessions between restarts. PDF tickets use the Arial font from Windows.
