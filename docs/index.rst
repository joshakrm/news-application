The Daily Dispatch documentation
================================

The Daily Dispatch is a Django news application. Journalists write
articles (on their own or for a publisher), editors review and approve
them, and readers subscribe to publishers and journalists. Approved
articles are emailed to subscribers and logged through the project's
own REST API.

These pages explain how to use the site and its API, and describe the
code behind them. Installation steps are in the project ``README.md``,
and the original planning is in ``docs/design.md``.

.. toctree::
   :maxdepth: 2
   :caption: User guide

   usage
   api

.. toctree::
   :maxdepth: 2
   :caption: Code reference

   models
   website
   rest
   internals

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
