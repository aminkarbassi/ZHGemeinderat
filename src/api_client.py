"""PARIS API client for Zurich Gemeinderat parliamentary data."""

import logging
import time
from xml.etree import ElementTree as ET

import requests

from src.config import API_BASE_URL, LANGUAGE, PAGE_SIZE, REQUEST_DELAY

logger = logging.getLogger(__name__)


class ParisAPIClient:
    """Client for the PARIS API (Parlamentsinformationssystem)."""

    def __init__(
        self,
        base_url: str = API_BASE_URL,
        language: str = LANGUAGE,
        page_size: int = PAGE_SIZE,
        request_delay: float = REQUEST_DELAY,
    ):
        self.base_url = base_url.rstrip("/")
        self.language = language
        self.page_size = page_size
        self.request_delay = request_delay
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/xml"})

    def _build_url(self, index: str) -> str:
        return f"{self.base_url}/{index}/searchdetails"

    def search(self, index: str, query: str, start: int = 1) -> requests.Response:
        """Execute a single paginated search query against an index.

        Args:
            index: API index name (e.g. 'sitzung', 'geschaeft', 'abstimmung')
            query: CQL query string
            start: Start position (1-based)

        Returns:
            Response object with XML content
        """
        url = self._build_url(index)
        params = {
            "q": query,
            "l": self.language,
            "s": start,
            "m": self.page_size,
        }
        logger.debug("GET %s params=%s", url, params)
        response = self.session.get(url, params=params, timeout=60)
        response.raise_for_status()
        time.sleep(self.request_delay)
        return response

    @staticmethod
    def _count_hits(root: ET.Element) -> int:
        """Extract numHits from the SearchDetailResponse root element."""
        # The numHits attribute is on the root element
        num_hits = root.attrib.get("numHits")
        return int(num_hits) if num_hits else 0

    @staticmethod
    def _find_hits(root: ET.Element) -> list[ET.Element]:
        """Find all Hit elements regardless of namespace."""
        # The API uses namespaces, so we search with wildcard
        hits = root.findall(".//{http://www.cmiag.ch/cdws/searchDetailResponse}Hit")
        if not hits:
            # Fallback: try without namespace
            hits = root.findall(".//Hit")
        return hits

    def search_all(self, index: str, query: str) -> list[ET.Element]:
        """Fetch all pages for a query, returning parsed XML Hit elements."""
        all_hits = []
        start = 1

        while True:
            response = self.search(index, query, start=start)
            root = ET.fromstring(response.content)

            hits = self._find_hits(root)
            if not hits:
                break

            all_hits.extend(hits)
            logger.info(
                "Fetched %d hits from %s (start=%d, total so far=%d)",
                len(hits),
                index,
                start,
                len(all_hits),
            )

            if len(hits) < self.page_size:
                break

            start += self.page_size

        logger.info("Total hits fetched from %s: %d", index, len(all_hits))
        return all_hits

    def search_all_raw(self, index: str, query: str) -> list[bytes]:
        """Fetch all pages for a query, returning raw XML bytes per page."""
        all_pages = []
        start = 1

        while True:
            response = self.search(index, query, start=start)
            all_pages.append(response.content)

            root = ET.fromstring(response.content)
            hits = self._find_hits(root)

            logger.info(
                "Fetched page with %d hits from %s (start=%d)",
                len(hits),
                index,
                start,
            )

            if len(hits) < self.page_size:
                break

            start += self.page_size

        return all_pages

    def download_document(self, file_id: str) -> bytes | None:
        """Download a document by its file ID.

        Args:
            file_id: Document file ID

        Returns:
            Document bytes or None if download failed
        """
        from src.config import DOCUMENT_BASE_URL

        url = f"{DOCUMENT_BASE_URL}/{file_id}"
        try:
            response = self.session.get(url, timeout=120)
            response.raise_for_status()
            time.sleep(self.request_delay)
            return response.content
        except requests.RequestException as e:
            logger.warning("Failed to download document %s: %s", file_id, e)
            return None

    def get_schema(self, index: str) -> str:
        """Fetch the schema for an index."""
        url = f"{self.base_url}/{index}/schema"
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        return response.text
