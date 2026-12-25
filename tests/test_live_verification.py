"""Optional live verification for the remote plugin catalog (F5.20).

These tests are skipped by default. Set OMNI_LIVE=1 together with
OMNI_CATALOG_URL and OMNI_ALLOWED_HOSTS to run them against a real
catalog endpoint. They perform only read-only GET requests through
RemotePluginCatalog, which enforces HTTPS, the host allowlist, DNS
validation, redirect rejection, and schema validation.
"""

import os

import pytest

from omniresearch.remote_plugins import RemotePluginCatalog

LIVE = os.environ.get("OMNI_LIVE") == "1"
CATALOG_URL = os.environ.get("OMNI_CATALOG_URL")
ALLOWED_HOSTS = os.environ.get("OMNI_ALLOWED_HOSTS", "")

pytestmark = pytest.mark.skipif(
    not LIVE,
    reason="set OMNI_LIVE=1 with OMNI_CATALOG_URL and OMNI_ALLOWED_HOSTS to run live verification",
)


def live_config():
    assert CATALOG_URL, "OMNI_CATALOG_URL must be set for live verification"
    hosts = [host.strip() for host in ALLOWED_HOSTS.split(",") if host.strip()]
    assert hosts, "OMNI_ALLOWED_HOSTS must be set for live verification"
    return CATALOG_URL, set(hosts)


def test_live_catalog_fetch_returns_validated_entries():
    url, hosts = live_config()
    catalog = RemotePluginCatalog(url, hosts)
    entries = catalog.fetch()
    assert isinstance(entries, list)
    for entry in entries:
        assert entry.url.startswith("https://")
        assert entry.name


def test_live_catalog_rejects_host_outside_allowlist():
    url, hosts = live_config()
    from omniresearch.remote_plugins import RemoteCatalogError

    with pytest.raises(RemoteCatalogError):
        RemotePluginCatalog(url, {"invalid.example"})
