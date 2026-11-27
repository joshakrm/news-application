# The Daily Dispatch – News Application

A Django news application in which journalists write articles (on their
own or for a publisher), editors review and approve them, and readers
subscribe to publishers and journalists. Approved articles are emailed
to subscribers and logged through the project's own REST API.

Built with Django, Django REST Framework and MariaDB.

* **Repository:** <https://github.com/joshakrm/news-application>
* **Documentation:** open
  [`docs/_build/html/index.html`](docs/_build/html/index.html) in a
  browser after cloning (generated with Sphinx).

There are two ways to run the site: in a
[virtual environment](#setup-with-a-virtual-environment-venv) or with
[Docker](#setup-with-docker).

## Features

* **Custom user model** with four roles – Reader, Editor, Journalist,
  Publisher – each mapped to a group with its own model permissions.
* **Publisher accounts**: registering as a publisher creates the
  publication, and the publisher assigns its editors and journalists.
  No admin panel is needed to run the site.
* **Editor review queue** to read, approve, edit or delete submissions.
* **Approval signal** (`post_save`): emails the article to subscribers
  and POSTs it to `/api/approved/` using `requests`.
* **Subscriptions** to publishers and journalists, with a personal feed.
* **Newsletters**: curated collections of approved articles.
* **Token-authenticated REST API** with role-based authorisation.
* **96 automated tests** covering every role, with email and HTTP mocked.

The planning (requirements, data model, normalisation, page plan) is in
[docs/design.md](docs/design.md).

## Secrets and configuration

No secrets are stored in this repository. Passwords and the Django
secret key are read from a `.env` file that you create yourself from
[`.env.example`](.env.example); `.env` is listed in `.gitignore`, so it
is never committed.

* **`SECRET_KEY`** – generate your own (after installing the
  requirements):

  ```bash
  python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
  ```

* **`DB_PASSWORD`** – choose any password. With venv you give the same
  password to MariaDB in step 3 below; with Docker Compose the database
  container is created with whatever password is in your `.env`.

The values in `.env.example` are placeholders that work for a local
test, so the reviewer needs no real credentials to run the project.

## Setup with a virtual environment (venv)

Requirements: Git, Python 3.12+ and MariaDB 10.6+.

### 1. Clone the repository and enter the project folder

```bash
git clone https://github.com/joshakrm/news-application.git
```

```bash
cd news-application
```

All the commands below are run from this folder (the one that contains
`manage.py`).

### 2. Install the dependencies

```bash
python -m venv .venv
```

```bash
source .venv/bin/activate    # Windows: .venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

### 3. Create the MariaDB database

Open the MariaDB client as an administrator (`mariadb -u root -p`) and run:

```sql
CREATE DATABASE news_db CHARACTER SET utf8mb4;
CREATE USER 'news_user'@'localhost' IDENTIFIED BY 'news_password';
GRANT ALL PRIVILEGES ON news_db.* TO 'news_user'@'localhost';
-- Needed so that "manage.py test" can create its temporary database:
GRANT ALL PRIVILEGES ON test_news_db.* TO 'news_user'@'localhost';
FLUSH PRIVILEGES;
```

### 4. Set the environment variables

The settings are read from a `.env` file with
[django-environ](https://django-environ.readthedocs.io/). Create yours
from the example file:

```bash
cp .env.example .env    # Windows: copy .env.example .env
```

Then open `.env` and change the values to match your machine. `.env` is
ignored by git, so your secrets are never committed.

| Variable | Default if unset | Purpose |
|----------|------------------|---------|
| `SECRET_KEY` | development key | Django's secret key. Use a long random value. |
| `DEBUG` | `False` | `True` for local development (set in `.env.example`). |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names the site may be served from. |
| `CSRF_TRUSTED_ORIGINS` | *(empty)* | Comma-separated origins trusted for form posts when the site is served over HTTPS behind a proxy. |
| `DB_ENGINE` | `mariadb` | `mariadb`, or `sqlite` to use a local SQLite file with no database server. |
| `DB_NAME` | `news_db` | MariaDB database name. |
| `DB_USER` | `news_user` | MariaDB user. |
| `DB_PASSWORD` | `news_password` | MariaDB password. |
| `DB_HOST` | `localhost` | MariaDB host. |
| `DB_PORT` | `3306` | MariaDB port. |
| `EMAIL_BACKEND` | console backend | By default emails are printed in the `runserver` terminal. |
| `DEFAULT_FROM_EMAIL` | `newsroom@example.com` | Sender address of the article emails. |
| `SITE_BASE_URL` | `http://127.0.0.1:8000` | Where the approval signal sends its `/api/approved/` request. Change it if the site runs on another host or port. |
| `APPROVED_API_TIMEOUT` | `5` | Seconds to wait for that request. |

### 5. Create the tables and run the site

```bash
python manage.py migrate
```

```bash
python manage.py createsuperuser
```

```bash
python manage.py seed_demo
```

```bash
python manage.py runserver
```

`migrate` also creates the four role groups and their permissions.
`createsuperuser` is only needed for the maintenance admin at `/admin/`;
nothing in the normal workflow depends on it. `seed_demo` is optional;
it adds five demo accounts (`reader`, `editor`, `journalist`,
`freelancer`, `publisher`, password `DemoPass123!`), a publication,
articles and a newsletter.

Open <http://127.0.0.1:8000/>.

## Setup with Docker

Requirement: Docker (Docker Desktop includes Docker Compose). Clone the
repository and enter the folder as in step 1 above.

### Option A – Docker Compose with MariaDB (recommended)

This starts two containers: the site and a MariaDB database.

Create your `.env` file (the database container takes its name, user and
password from it):

```bash
cp .env.example .env    # Windows: copy .env.example .env
```

Build and start everything:

```bash
docker compose up --build
```

Wait for `Starting WSGI development server`, then open
<http://localhost:8000/>. The migrations are applied automatically.

Optionally, in a second terminal, load the demo accounts:

```bash
docker compose exec web python manage.py seed_demo
```

Stop with `Ctrl+C`. To also delete the database volume:

```bash
docker compose down -v
```

### Option B – a single container (no database server)

Useful for a quick look or for the
[Docker playground](https://labs.play-with-docker.com/). The image then
stores its data in a SQLite file inside the container, so nothing is
kept when the container is removed.

```bash
docker build -t news-application .
```

```bash
docker run --rm -p 8000:8000 -e LOAD_DEMO_DATA=True news-application
```

Open <http://localhost:8000/>. `LOAD_DEMO_DATA=True` creates the demo
accounts listed above; leave it out for an empty site.

In the Docker playground the site is served over HTTPS, so add the
playground address as a trusted origin for the forms to work, then click
the **8000** port badge:

```bash
docker run --rm -p 8000:8000 -e LOAD_DEMO_DATA=True -e CSRF_TRUSTED_ORIGINS=https://*.play-with-docker.com news-application
```

### Running the tests in Docker

```bash
docker run --rm --entrypoint python news-application manage.py test
```

## Using the site

1. **Publisher** – sign up with the *Publisher* role and name your
   publication. Under **My publication** you edit its details and tick
   the editors and journalists who work for it.
2. **Journalist** – sign up, then **Write** an article, either
   independently or for a publication that has added you.
3. **Editor** – sign up, then open the **Review queue** to approve, edit
   or delete submitted articles. Approval emails the article to
   subscribers and logs it to `/api/approved/`.
4. **Reader** – sign up, subscribe to publications and journalists, and
   read their articles under **My feed**.

## Running the tests

```bash
python manage.py test
```

No server needs to be running: the outgoing `/api/approved/` request and
the emails are mocked.

## Documentation

The code is documented with docstrings and published with Sphinx. The
generated pages are committed in `docs/_build/html`. To rebuild them
after changing the code (with the virtual environment active):

```bash
cd docs
```

```bash
make html    # Windows: .\make.bat html
```

## REST API

All endpoints need the header `Authorization: Token <token>`.

Get a token:

```bash
curl -X POST http://127.0.0.1:8000/api/token/ -d "username=reader" -d "password=DemoPass123!"
```

| Method | Endpoint | Who | Description |
|--------|----------|-----|-------------|
| POST | `/api/token/` | anyone | Exchange username and password for a token. |
| GET | `/api/users/me/` | any role | The client's own profile. |
| GET | `/api/articles/` | any role | All approved articles. |
| GET | `/api/articles/subscribed/` | readers | Approved articles from the reader's subscribed publishers and journalists. |
| GET | `/api/articles/pending/` | editors | Articles awaiting approval. |
| GET | `/api/articles/<id>/` | any role | One article (drafts: author and editors only). |
| POST | `/api/articles/` | journalists | Create an article. |
| PUT / PATCH | `/api/articles/<id>/` | editors, the author | Update an article. |
| DELETE | `/api/articles/<id>/` | editors, the author | Delete an article. |
| POST | `/api/articles/<id>/approve/` | editors | Approve an article. |
| GET | `/api/newsletters/`, `/api/newsletters/<id>/` | any role | View newsletters. |
| POST | `/api/newsletters/` | journalists | Create a newsletter. |
| PUT / PATCH / DELETE | `/api/newsletters/<id>/` | editors, the author | Update or delete a newsletter. |
| GET | `/api/publishers/`, `/api/publishers/<id>/` | any role | View publishers. |
| GET | `/api/journalists/` | any role | List journalists. |
| GET / POST | `/api/approved/` | editors | Log of approved articles; the approval signal POSTs here. |

## Project layout

```
news_project/          Project settings and root URLs
news/
    models.py          CustomUser, Publisher, Article, Newsletter, ApprovedArticleLog
    permissions.py     Role groups and their permissions
    signals.py         Group creation after migrate; approval signal
    services.py        Emailing subscribers; POST to /api/approved/
    selectors.py       Queries shared by the website and the API
    views.py, urls.py, forms.py          Website
    api_views.py, api_urls.py,
    api_permissions.py, serializers.py   REST API
    tests.py           Automated tests
    templates/, static/                  Front end
docs/                  Sphinx sources; generated pages in docs/_build/html
docs/design.md         Requirements, data model and page plan
Dockerfile             Image for the site
docker-compose.yml     Site + MariaDB
docker-entrypoint.sh   Container start-up: migrate, then run the server
requirements.txt       Python dependencies
.env.example           Template for the .env settings file
```
