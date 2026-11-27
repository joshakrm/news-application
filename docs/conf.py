"""Sphinx configuration for the News Application documentation."""
import os
import sys

import django

# Make the Django project importable and configure Django so that
# autodoc can import the models, forms and views.
sys.path.insert(0, os.path.abspath('..'))
os.environ['DJANGO_SETTINGS_MODULE'] = 'news_project.settings'
django.setup()

# -- Project information -----------------------------------------------------

project = 'The Daily Dispatch'
copyright = '2026, Joshua'
author = 'Joshua'
release = '1.0'

# -- General configuration ---------------------------------------------------

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.viewcode',
]

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

autodoc_member_order = 'bysource'

# -- Options for HTML output -------------------------------------------------

html_theme = 'sphinx_rtd_theme'
