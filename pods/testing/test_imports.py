import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


class ReputationImportTests(SimpleTestCase):
    def test_reputation_does_not_load_scraping_deps(self):
        # selenium / linkedin_scraper were imported at module load for a scrape
        # call that is commented out; loading the URLconf must not pull them in.
        code = (
            "import sys, django; django.setup();"
            "import open_insure.urls;"
            "bad = [m for m in ('selenium', 'linkedin_scraper') if m in sys.modules];"
            "print(bad); sys.exit(1 if bad else 0)"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=settings.BASE_DIR,
            env={**os.environ, "DJANGO_SETTINGS_MODULE": "open_insure.settings"},
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
