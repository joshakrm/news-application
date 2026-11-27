Using the site
==============

Start the application by following the steps in the project
``README.md`` (in a virtual environment or with Docker), then open
http://127.0.0.1:8000/ in a browser.

Roles
-----

Every account has exactly one role, chosen when signing up.

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Role
     - What the user can do
   * - Reader
     - Read approved articles and newsletters, subscribe to publishers
       and journalists, and read their articles under **My feed**.
   * - Journalist
     - Write, edit and delete their own articles and newsletters,
       independently or for a publication that has added them.
   * - Editor
     - Review submitted articles in the **Review queue** and approve,
       edit or delete them. Editors cannot create content.
   * - Publisher
     - Owns a publication (created at sign-up), edits its details and
       chooses which editors and journalists work for it.

A typical workflow
------------------

1. A **publisher** signs up, names their publication and, under
   **My publication**, ticks the editors and journalists who work for it.
2. A **journalist** signs up and uses **Write** to submit an article.
3. An **editor** opens the **Review queue** and approves the article.
4. On approval the article becomes visible to everyone, is emailed to
   the subscribers of its journalist and publisher, and is logged to
   ``/api/approved/``.
5. A **reader** subscribes to publications and journalists and finds
   their articles under **My feed**.

Demo data
---------

To try the site without creating accounts by hand, run::

    python manage.py seed_demo

This creates the accounts ``reader``, ``editor``, ``journalist``,
``freelancer`` and ``publisher`` (password ``DemoPass123!``), plus a
publication, three articles and a newsletter.

Running the tests
-----------------

::

    python manage.py test

No server needs to be running: the emails and the outgoing
``/api/approved/`` request are mocked.
