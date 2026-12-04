"""Tests for the file:// client in pyzotero.filetransport."""

import httpx2
import pytest

from pyzotero.filetransport import Client

# ruff: noqa: PLR2004


def _redirecting_client(host):
    """Make a client whose http://host mount redirects to the "to" parameter.

    This is what the local Zotero API does for an attachment file.
    """

    def redirect(request):
        return httpx2.Response(302, headers={"Location": request.url.params["to"]})

    return Client(mounts={f"http://{host}": httpx2.MockTransport(redirect)})


def _local_uri(path):
    """Return a file URI with the host localhost."""
    return "file://localhost" + path.as_uri().removeprefix("file://")


def test_import_does_not_change_httpx2_urls():
    assert httpx2.URL("file:///etc/hosts").is_relative_url


def test_reads_a_local_file(tmp_path):
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with Client() as client:
        resp = client.get(_local_uri(target))
    assert resp.status_code == 200
    assert resp.content == b"test content"
    assert resp.headers["Content-Length"] == "12"


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]"])
def test_follows_a_redirect_from_a_loopback_host(tmp_path, host):
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with _redirecting_client(host) as client:
        resp = client.get(
            f"http://{host}:23119/file",
            params={"to": target.as_uri()},
            follow_redirects=True,
        )
    assert resp.status_code == 200
    assert resp.content == b"test content"


def test_does_not_copy_request_headers(tmp_path):
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with Client() as client:
        resp = client.get(_local_uri(target), headers={"Zotero-API-Key": "secret"})
    assert "Zotero-API-Key" not in resp.headers
    assert "Content-Length" not in resp.request.headers


def test_proxy_from_the_environment_does_not_get_file_requests(tmp_path, monkeypatch):
    monkeypatch.setenv("ALL_PROXY", "http://127.0.0.1:9")
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with Client() as client:
        resp = client.get(_local_uri(target))
    assert resp.status_code == 200


def test_refuses_a_remote_host():
    with Client() as client, pytest.raises(NotImplementedError):
        client.get("file://example.com/etc/hosts")


def test_missing_file_is_not_found(tmp_path):
    with Client() as client:
        resp = client.get(_local_uri(tmp_path / "absent.txt"))
    assert resp.status_code == 404


def test_only_reads_are_allowed(tmp_path):
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with Client() as client:
        assert client.post(_local_uri(target)).status_code == 405
        assert client.delete(_local_uri(target)).status_code == 501
