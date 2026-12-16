"""Fetch a web page for recipe import, safely.

Everything that touches the network lives here, so importers.py stays pure and the risky part is in one place.
"""
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests

TIMEOUT_SECONDS = 10
MAX_BYTES = 3 * 1024 * 1024  # 3 MB is plenty for a recipe page
MAX_REDIRECTS = 3
HEADERS = {
    "User-Agent": "SimmerRecipeImporter/1.0 (personal recipe app)",
    "Accept": "text/html,application/xhtml+xml",
}


class ImportFailed(Exception):
    """A problem worth showing to the user, worded for them."""


def check_public_url(url):
    """Refuse anything that isn't a public website: localhost, Docker services, private networks, cloud metadata."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ImportFailed("Use a full link that starts with http:// or https://.")

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addresses = socket.getaddrinfo(parsed.hostname, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise ImportFailed("That website couldn't be found. Check the link.")

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if not ip.is_global:  # private, loopback, link-local (169.254.x), reserved...
            raise ImportFailed("That address isn't allowed.")


def fetch_page(url):
    """Return (html, final_url). Every redirect hop is re-checked."""
    with requests.Session() as session:
        for _ in range(MAX_REDIRECTS + 1):
            check_public_url(url)
            try:
                response = session.get(
                    url, headers=HEADERS, timeout=TIMEOUT_SECONDS, allow_redirects=False, stream=True
                )
            except requests.RequestException:
                raise ImportFailed("Couldn't reach that website. Check the link and try again.")

            if response.is_redirect:
                url = urljoin(url, response.headers["Location"])  # handles relative redirects like "/recipes/x"
                response.close()
                continue

            with response:
                if response.status_code in (401, 403, 429):
                    raise ImportFailed("That website blocks automatic imports. You can add this recipe by hand.")
                if response.status_code >= 400:
                    raise ImportFailed(f"That page returned an error ({response.status_code}).")

                content_type = response.headers.get("Content-Type", "")
                if "html" not in content_type.lower():
                    raise ImportFailed("That link isn't a web page.")

                body = b""
                for chunk in response.iter_content(64 * 1024):
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise ImportFailed("That page is too large to import.")

                encoding = response.encoding if "charset" in content_type.lower() else "utf-8"
                return body.decode(encoding or "utf-8", errors="replace"), url

    raise ImportFailed("That link redirects too many times.")