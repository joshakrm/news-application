# Design

This document records the planning done before implementation.

## Functional requirements

| # | Requirement |
|---|-------------|
| F1 | Users register, log in and log out. Each user has one role: Reader, Editor, Journalist or Publisher. |
| F2 | A user is placed in the group that matches their role; the group carries the permissions. |
| F3 | Journalists create, view, update and delete their own articles and newsletters. |
| F4 | An article belongs to its journalist and, optionally, to one publisher the journalist writes for. Without a publisher it is an independent article. |
| F5 | Editors review pending articles and approve, update or delete them. Editors cannot create content. |
| F6 | Readers view approved articles and newsletters, and subscribe to publishers and journalists. |
| F7 | When an article is approved it is emailed to subscribers of its journalist and publisher. |
| F8 | When an article is approved it is logged by a POST to the project's own `/api/approved/` endpoint. |
| F9 | A token-authenticated REST API exposes articles (all approved, subscribed only, single), newsletters and publishers, with the same role rules as the website. |
| F10 | Registering as a Publisher creates that account's publication. The publisher edits its details and assigns the editors and journalists who work for it, without using the admin panel. |

## Non-functional requirements

| # | Requirement |
|---|-------------|
| N1 | **Security** – every write is checked on the server by role and ownership; CSRF protection on all forms; passwords validated and hashed; unapproved articles return 404 to users who may not see them. |
| N2 | **Reliability** – a failing mail server or API call is logged and never blocks an approval. |
| N3 | **Maintainability** – PEP 8, small single-purpose functions, queries shared between website and API (`selectors.py`), side effects isolated (`services.py`). |
| N4 | **Testability** – automated tests cover every role, with email and HTTP calls mocked. |
| N5 | **Usability** – responsive layout, role-aware navigation, confirmation before deleting, clear feedback messages. |
| N6 | **Data integrity** – MariaDB with a normalised schema and foreign-key constraints. |

## Roles and permissions

| Group | Article | Newsletter |
|-------|---------|------------|
| Reader | view | view |
| Publisher | view | view |
| Editor | view, change, delete | view, change, delete |
| Journalist | add, view, change, delete | add, view, change, delete |

Extra rules enforced on top of the group permissions:

* Journalists may only change or delete **their own** content.
* The Publisher group also holds add, view and change on the Publisher
  model, and a publisher can only manage the publication they own.
* Only editors may approve; `approved` cannot be set through create or update.

## Data model

```mermaid
erDiagram
    CustomUser ||--o{ Article : writes
    CustomUser ||--o{ Newsletter : curates
    Publisher  |o--o{ Article : publishes
    Newsletter }o--o{ Article : contains
    CustomUser |o--o| Publisher : "owns"
    Publisher  }o--o{ CustomUser : "editors"
    Publisher  }o--o{ CustomUser : "journalists"
    CustomUser }o--o{ Publisher : "subscribed_publishers"
    CustomUser }o--o{ CustomUser : "subscribed_journalists"
    Article    ||--o{ ApprovedArticleLog : "logged as"

    CustomUser {
        bigint id PK
        string username UK
        string email UK
        string role
    }
    Publisher {
        bigint id PK
        bigint owner_id FK "unique, nullable"
        string name UK
        text description
        datetime created_at
    }
    Article {
        bigint id PK
        string title
        text content
        bigint author_id FK
        bigint publisher_id FK "nullable"
        bool approved
        bigint approved_by_id FK "nullable"
        datetime approved_at
        datetime created_at
    }
    Newsletter {
        bigint id PK
        string title
        text description
        bigint author_id FK
        datetime created_at
    }
    ApprovedArticleLog {
        bigint id PK
        bigint article_id FK
        string title
        bigint logged_by_id FK
        datetime logged_at
    }
```

### Normalisation

* **1NF** – every column is atomic. Lists (subscriptions, a publisher's
  staff, a newsletter's articles) are never stored in a column; each is a
  join table created by a `ManyToManyField`.
* **2NF** – every table has a single-column surrogate key, so no
  attribute depends on part of a key.
* **3NF** – non-key attributes depend only on the key. An article stores
  `author_id` and `publisher_id`, never the author's or publisher's name.
  The one deliberate exception is `ApprovedArticleLog.title`: it is a
  snapshot of the title *at the time of approval*, which is a fact about
  the log entry and not a copy of the article's current title.

### Role-specific user fields

| Role | Fields | Stored as |
|------|--------|-----------|
| Reader | subscriptions to publishers and journalists | two `ManyToManyField`s on `CustomUser` |
| Journalist | independently published articles and newsletters | reverse relations `user.articles` / `user.newsletters` |
| Publisher | the publication the account owns | reverse relation `user.publisher_profile` (one-to-one) |

The fields of the other role are always empty: saving a user who is not
a reader clears their subscriptions, and the `reader_subscriptions`,
`independent_articles` and `independent_newsletters` properties return
`None` for a user of the wrong role.

## Approval flow (Option 1 – Django signals)

1. An editor presses **Approve** (website) or calls
   `POST /api/articles/<id>/approve/` (API).
2. `selectors.approve_article` sets `approved`, `approved_by` and
   `approved_at`, then saves.
3. `pre_save` notes whether the article was already approved; `post_save`
   acts only on the change from unapproved to approved, so later edits do
   not notify subscribers again.
4. The signal emails each subscriber and uses `requests` to POST the
   article to `/api/approved/`, authenticated with the editor's token.

## Pages

| Page | URL | Who |
|------|-----|-----|
| Latest news | `/` | everyone |
| Article | `/articles/<id>/` | everyone (drafts: author and editors) |
| Publishers / journalists | `/publishers/`, `/journalists/` | everyone; readers can subscribe |
| My feed | `/feed/` | readers |
| Newsletters | `/newsletters/` | logged-in users |
| My articles, write, edit | `/articles/mine/`, `/articles/new/` | journalists |
| Review queue | `/review/` | editors |
| My publication | `/publishers/manage/` | publishers |
| Log in / sign up | `/accounts/login/`, `/accounts/register/` | visitors |

The navigation bar shows only the links that apply to the current role.
