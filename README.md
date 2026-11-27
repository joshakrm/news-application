# The Daily Dispatch – News Application

A Django news application in which journalists write articles (on their
own or for a publisher), editors review and approve them, and readers
subscribe to publishers and journalists. Approved articles are emailed
to subscribers and logged through the project's own REST API.

Built with Django, Django REST Framework and MariaDB.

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

## Setup

Requirements: Git, Python 3.12+ and MariaDB 10.6+.

### 1. Clone the repository and enter the project folder

Replace the URL with the address of your copy of the repository.

```bash
git clone https://github.com/<your-username>/news_capstone.git
```

```bash
cd news_capstone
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
docs/design.md         Requirements, data model and page plan
.env.example           Template for the .env settings file
```
