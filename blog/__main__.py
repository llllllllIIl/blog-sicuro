"""Avvio in locale: python -m blog"""

import os

from . import crea_app

if __name__ == "__main__":
    crea_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", 8092)), debug=False)
