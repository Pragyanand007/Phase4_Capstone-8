# NetPulse Django

An independent Django network-device inventory using Django Admin and a local SQLite database. This project does not connect to any previous NetPulse database. Its default development settings are not suitable for production.

## Setup

Use Python 3.12 or another Python version supported by Django 5.2. From the project root, check Python and create a virtual environment:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, use these commands instead:

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a separate virtual environment on each operating system; virtual environments are not portable across operating systems. If PowerShell blocks activation, follow your organization's execution policy or see the Python documentation for PowerShell activation. Run `deactivate` when finished.

## Database And Migrations

The default database is the new `db.sqlite3` in this project root. Migration files describe schema changes; `migrate` applies them to the database. From an activated environment:

```bash
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py test devices
```

The initial device migration is included. After changing a model, run `makemigrations` and then `migrate`; keep the resulting migration files with the project. Tests use a separate test database.

## Seed Devices

After applying migrations, add the predefined devices with:

```bash
python manage.py seed_devices
```

The command reports created, existing, and current total counts. It uses `get_or_create` with each device ID: an existing matching record is left unchanged, and unrelated records are never deleted or changed. Re-running the command does not duplicate its devices. The existing count refers to matching predefined IDs, not all other records in the database.

On an empty device table, this adds 15 devices: five each of Router, Switch, and Server; 11 Online and four Offline; and five locations (Chennai, Bengaluru, Hyderabad, Coimbatore, and Mumbai). If records already exist, or a predefined ID belongs to an existing record, dashboard totals reflect the actual database and may differ.

## Django ORM

Django's object-relational mapper (ORM) lets Python code query and change database rows through model objects. Open the interactive shell with `python manage.py shell`:

```python
from devices.models import Device

Device.objects.all()
Device.objects.count()
Device.objects.filter(status=Device.Status.ONLINE)
Device.objects.filter(device_type=Device.DeviceType.ROUTER)
Device.objects.filter(location='Chennai')
Device.objects.filter(device_name__icontains='core')
print(Device.objects.filter(status=Device.Status.ONLINE).query)
```

The ORM maps `Device` to its SQLite table and fields to columns. `all()` builds a SELECT query, `filter()` adds WHERE conditions, and `count()` issues a count query. QuerySets are generally lazy: results are fetched when evaluated, such as when displayed or iterated. The `query` example shows the SQL Django constructs; `icontains` is a case-insensitive substring lookup.

Device IDs are unique. Device types are Router, Switch, and Server; statuses are Online and Offline, with Online as the default. `created_at` is set automatically when a device is created. Django Admin validates form input; when constructing objects directly in Python, call `full_clean()` to validate fields and choices before saving.

## Django Admin

Create an administrator interactively after applying migrations:

```bash
python manage.py createsuperuser
```

Enter your own username, email if requested, and password at the prompts. No password is displayed while typing. Then start the local development server:

```bash
python manage.py runserver 127.0.0.1:8085
```

Visit http://127.0.0.1:8085/admin/ and sign in. Use Devices to add, view, edit, or delete records. The list supports searching by ID, name, or IP address and filtering by device type or status. If port 8085 is already in use, choose a free port instead.

## Frontend And MTV Flow

The overview at http://127.0.0.1:8085/ shows live device and location counts. The inventory at http://127.0.0.1:8085/devices/ supports read-only search and filters; Add device opens the existing Django Admin form. No device records are created by these pages.

Django follows the Model-Template-View (MTV) pattern. A request travels from the browser to a URL route, which selects a view. The view queries the model through the ORM, which reads SQLite, and passes the results to a template. Django renders the template and returns the HTML to the browser:

```text
Browser -> URL -> view -> model/ORM -> SQLite -> template -> browser
```

Run the complete test suite with `python manage.py test`.

## Screenshot Checklist

- Overview dashboard showing the total, online, offline, and location counts.
- Device inventory showing the seeded rows and their columns.
- Inventory with a search and type/status filters applied.
- Django Admin device list with search and type/status filters applied.
- Add device link opening the Django Admin creation page (sign in if prompted).

Use the counts visible in your own database; they may differ from the empty-database example. Avoid including private credentials in screenshots.