from pathlib import Path

# PARIS API configuration
API_BASE_URL = "https://www.gemeinderat-zuerich.ch/api"
DOCUMENT_BASE_URL = "https://www.gemeinderat-zuerich.ch/dokumente"
LANGUAGE = "de-CH"

# Date range
START_DATE = "2022-05-04 00:00:00"

# Pagination
PAGE_SIZE = 100

# Rate limiting (seconds between requests)
REQUEST_DELAY = 0.5

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

SITZUNGEN_DIR = RAW_DIR / "sitzungen"
GESCHAEFTE_DIR = RAW_DIR / "geschaefte"
ABSTIMMUNGEN_DIR = RAW_DIR / "abstimmungen"
DOKUMENTE_DIR = RAW_DIR / "dokumente"
