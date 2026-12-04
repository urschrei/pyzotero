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


def test_reads_a_local_file(tmp_path):
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with Client() as client:
        resp = client.get(target.as_uri())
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


def test_refuses_a_remote_host():
    with Client() as client, pytest.raises(NotImplementedError):
        client.get("file://example.com/etc/hosts")


def test_missing_file_is_not_found(tmp_path):
    with Client() as client:
        resp = client.get((tmp_path / "absent.txt").as_uri())
    assert resp.status_code == 404


def test_only_reads_are_allowed(tmp_path):
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with Client() as client:
        assert client.post(target.as_uri()).status_code == 405
        assert client.delete(target.as_uri()).status_code == 501
