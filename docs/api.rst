Using the REST API
==================

Every endpoint except ``/api/token/`` needs the header
``Authorization: Token <token>``. Get a token by posting a username and
password::

    curl -X POST http://127.0.0.1:8000/api/token/ -d "username=reader" -d "password=DemoPass123!"

Then send it with each request::

    curl http://127.0.0.1:8000/api/articles/ -H "Authorization: Token <token>"

Endpoints
---------

.. list-table::
   :header-rows: 1
   :widths: 14 34 18 34

   * - Method
     - Endpoint
     - Who
     - Description
   * - POST
     - ``/api/token/``
     - anyone
     - Exchange a username and password for a token.
   * - GET
     - ``/api/users/me/``
     - any role
     - The client's own profile.
   * - GET
     - ``/api/articles/``
     - any role
     - All approved articles.
   * - GET
     - ``/api/articles/subscribed/``
     - readers
     - Approved articles from the reader's subscriptions.
   * - GET
     - ``/api/articles/pending/``
     - editors
     - Articles awaiting approval.
   * - GET
     - ``/api/articles/<id>/``
     - any role
     - One article (drafts: the author and editors only).
   * - POST
     - ``/api/articles/``
     - journalists
     - Create an article.
   * - PUT, PATCH
     - ``/api/articles/<id>/``
     - editors, the author
     - Update an article.
   * - DELETE
     - ``/api/articles/<id>/``
     - editors, the author
     - Delete an article.
   * - POST
     - ``/api/articles/<id>/approve/``
     - editors
     - Approve an article.
   * - GET
     - ``/api/newsletters/``, ``/api/newsletters/<id>/``
     - any role
     - View newsletters.
   * - POST
     - ``/api/newsletters/``
     - journalists
     - Create a newsletter.
   * - PUT, PATCH, DELETE
     - ``/api/newsletters/<id>/``
     - editors, the author
     - Update or delete a newsletter.
   * - GET
     - ``/api/publishers/``, ``/api/publishers/<id>/``
     - any role
     - View publishers.
   * - GET
     - ``/api/journalists/``
     - any role
     - List journalists.
   * - GET, POST
     - ``/api/approved/``
     - editors
     - Log of approved articles; the approval signal posts here.
