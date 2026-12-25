import json
import os

import pytest
import yaml

from omniresearch.adapters import AdapterError, HttpResponse
from omniresearch.plugins import RemotePluginConfig
from omniresearch.remote_plugins import (
    RemoteCatalogError,
    RemotePluginCatalog,
    RemotePluginMetadata,
)


CATALOG_URL = "https://plugins.example/catalog.json"
PLUGIN_URL = "https://plugins.example/mcp"


class FakeHttpClient:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def get(self, url):
        self.calls.append(url)
        if self.error is not None:
            raise self.error
        return self.response


def response(payload, status=200):
    return HttpResponse(status=status, body=json.dumps(payload), headers={})


def resolve_public(host, port):
    return ["93.184.216.34"]


def catalog(client, allowed_hosts=None):
    return RemotePluginCatalog(
        CATALOG_URL,
        allowed_hosts or {"plugins.example"},
        http_client=client,
        resolver=resolve_public,
    )


def test_remote_catalog_fetches_valid_metadata():
    client = FakeHttpClient(
        response(
            {
                "plugins": [
                    {
                        "name": "alpha",
                        "url": PLUGIN_URL,
                        "description": "Alpha plugin",
                        "version": "1.2.3",
                        "tools": ["echo", "env"],
                        "timeout_seconds": 5,
                        "enabled": True,
                    }
                ]
            }
        )
    )
    entries = catalog(client).fetch()
    assert len(entries) == 1
    entry = entries[0]
    assert entry.name == "alpha"
    assert entry.url == PLUGIN_URL
    assert entry.description == "Alpha plugin"
    assert entry.version == "1.2.3"
    assert entry.tools == ("echo", "env")
    assert entry.timeout_seconds == 5.0
    assert entry.enabled is True
    assert client.calls == [CATALOG_URL]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"plugins": [], "extra": True},
        {"plugins": [{"name": "alpha"}]},
        {"plugins": [{"name": "alpha", "url": PLUGIN_URL, "command": "python"}]},
        {
            "plugins": [
                {"name": "alpha", "url": PLUGIN_URL},
                {"name": "alpha", "url": PLUGIN_URL},
            ]
        },
        {"plugins": [{"name": "alpha", "url": PLUGIN_URL, "tools": ["_hidden"]}]},
        {"plugins": [{"name": "alpha", "url": PLUGIN_URL, "timeout_seconds": 0}]},
        {"plugins": [{"name": "alpha", "url": PLUGIN_URL, "enabled": "yes"}]},
    ],
)
def test_remote_catalog_rejects_invalid_schema(payload):
    with pytest.raises(RemoteCatalogError):
        catalog(FakeHttpClient(response(payload))).fetch()


@pytest.mark.parametrize(
    "url",
    [
        "http://plugins.example/mcp",
        "https://evil.example/mcp",
        "https://user:pass@plugins.example/mcp",
        "https://plugins.example:444/mcp",
        "https://plugins.example/mcp?token=secret",
        "https://plugins.example/mcp#fragment",
        "https://127.0.0.1/mcp",
        "https://169.254.169.254/mcp",
        "https://plugins.example../mcp",
        "https://plugins.example/mcp\r",
    ],
)
def test_remote_catalog_rejects_unsafe_urls(url):
    allowed = {"plugins.example"}
    with pytest.raises(RemoteCatalogError):
        RemotePluginCatalog(url, allowed, http_client=FakeHttpClient(), resolver=resolve_public)


def test_remote_catalog_rejects_redirect_without_following_it():
    client = FakeHttpClient(HttpResponse(status=302, body="", headers={}))
    with pytest.raises(RemoteCatalogError, match="redirect"):
        catalog(client).fetch()
    assert client.calls == [CATALOG_URL]


def test_remote_catalog_errors_do_not_expose_url_credentials():
    client = FakeHttpClient(
        error=AdapterError("HTTP 500 from https://user:secret@plugins.example/mcp?token=secret")
    )
    with pytest.raises(RemoteCatalogError) as exc_info:
        catalog(client).fetch()
    assert str(exc_info.value) == "remote catalog request failed"
    assert "secret" not in str(exc_info.value)


@pytest.mark.parametrize(
    "body,status,message",
    [
        ("not-json", 200, "invalid JSON"),
        ("{}", 500, "request failed"),
        ("{}", 200, "schema is invalid"),
    ],
)
def test_remote_catalog_rejects_invalid_responses(body, status, message):
    client = FakeHttpClient(HttpResponse(status=status, body=body, headers={}))
    with pytest.raises(RemoteCatalogError, match=message):
        catalog(client).fetch()


def test_remote_catalog_rejects_private_dns_resolution_before_request():
    client = FakeHttpClient(response({"plugins": []}))
    remote = RemotePluginCatalog(
        CATALOG_URL,
        {"plugins.example"},
        http_client=client,
        resolver=lambda host, port: ["10.0.0.8"],
    )
    with pytest.raises(RemoteCatalogError, match="non-public"):
        remote.fetch()
    assert client.calls == []


def test_remote_catalog_requires_nonempty_allowed_hosts():
    with pytest.raises(RemoteCatalogError, match="allowed_hosts"):
        RemotePluginCatalog(CATALOG_URL, set(), http_client=FakeHttpClient())


# F5.8: offline plugin installation planning
from omniresearch.install import (
    PluginInstallError,
    plan_catalog_install,
    plan_remote_install,
    render_install_yaml,
)


def _meta(name="alpha", url="https://plugins.example/mcp", **kwargs):
    defaults = {
        "name": name,
        "url": url,
        "description": "Demo",
        "version": "1.0.0",
        "tools": ("echo",),
        "timeout_seconds": 10.0,
        "enabled": True,
    }
    defaults.update(kwargs)
    return RemotePluginMetadata(**defaults)


def test_plan_remote_install_produces_validated_config():
    config = plan_remote_install(_meta(), {"plugins.example"})
    assert isinstance(config, RemotePluginConfig)
    assert config.name == "alpha"
    assert config.url == "https://plugins.example/mcp"
    assert config.allowed_hosts == frozenset({"plugins.example"})
    assert config.tools == ("echo",)


def test_plan_remote_install_rejects_unlisted_host():
    with pytest.raises(PluginInstallError):
        plan_remote_install(_meta(url="https://evil.example/mcp"), {"plugins.example"})


def test_plan_remote_install_rejects_http_url():
    with pytest.raises(PluginInstallError):
        plan_remote_install(_meta(url="http://plugins.example/mcp"), {"plugins.example"})


def test_plan_remote_install_rejects_credentials_in_url():
    with pytest.raises(PluginInstallError):
        plan_remote_install(
            _meta(url="https://user:pass@plugins.example/mcp"),
            {"plugins.example"},
        )


def test_plan_catalog_install_detects_duplicate_names():
    with pytest.raises(PluginInstallError, match="duplicate"):
        plan_catalog_install([_meta(), _meta()], {"plugins.example"})


def test_render_install_yaml_round_trips_through_registry_parser():
    from omniresearch.plugins import _parse_config

    configs = plan_catalog_install(
        [_meta(), _meta(name="beta", url="https://plugins.example/beta", tools=None)],
        {"plugins.example"},
    )
    text = render_install_yaml(configs)
    assert "mcp_servers:" in text
    parsed = _parse_config(yaml.safe_load(text))
    assert [c.name for c in parsed] == ["alpha", "beta"]
    assert all(isinstance(c, RemotePluginConfig) for c in parsed)


def test_render_install_yaml_rejects_empty_configs():
    with pytest.raises(PluginInstallError):
        render_install_yaml([])

# F5.9: explicit atomic write to disk
from omniresearch.install import write_install_yaml


def test_write_install_yaml_writes_expected_file(tmp_path):
    configs = plan_catalog_install([_meta()], {"plugins.example"})
    target = tmp_path / "mcp_servers.yaml"
    result = write_install_yaml(configs, target)
    assert result == target
    assert target.is_file()
    parsed = yaml.safe_load(target.read_text(encoding="utf-8"))
    assert parsed["mcp_servers"][0]["name"] == "alpha"
    assert not (tmp_path / "mcp_servers.yaml.tmp").exists()


def test_write_install_yaml_refuses_overwrite_without_flag(tmp_path):
    configs = plan_catalog_install([_meta()], {"plugins.example"})
    target = tmp_path / "mcp_servers.yaml"
    write_install_yaml(configs, target)
    with pytest.raises(PluginInstallError, match="already exists"):
        write_install_yaml(configs, target)
    write_install_yaml(configs, target, overwrite=True)


def test_write_install_yaml_rejects_wrong_filename(tmp_path):
    configs = plan_catalog_install([_meta()], {"plugins.example"})
    with pytest.raises(PluginInstallError, match="mcp_servers.yaml"):
        write_install_yaml(configs, tmp_path / "other.yaml")


def test_write_install_yaml_rejects_missing_parent(tmp_path):
    configs = plan_catalog_install([_meta()], {"plugins.example"})
    with pytest.raises(PluginInstallError, match="parent directory"):
        write_install_yaml(configs, tmp_path / "missing" / "mcp_servers.yaml")


def test_write_install_yaml_rejects_non_boolean_overwrite(tmp_path):
    configs = plan_catalog_install([_meta()], {"plugins.example"})
    with pytest.raises(PluginInstallError, match="boolean"):
        write_install_yaml(configs, tmp_path / "mcp_servers.yaml", overwrite="yes")


def test_write_install_yaml_rejects_symlinked_parent(tmp_path, monkeypatch):
    if not hasattr(os, "symlink"):
        pytest.skip("symlink not supported on this platform")
    monkeypatch.chdir(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    inside = tmp_path / "inside"
    inside.mkdir()
    os.symlink(outside, inside / "link")
    configs = plan_catalog_install([_meta()], {"plugins.example"})
    with pytest.raises(PluginInstallError, match="parent"):
        write_install_yaml(configs, inside / "link" / "mcp_servers.yaml")
    assert not (outside / "mcp_servers.yaml").exists()

