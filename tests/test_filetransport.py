"""Tests for the file:// client in pyzotero.filetransport."""

from pyzotero.filetransport import Client

# ruff: noqa: PLR2004


def test_reads_a_local_file(tmp_path):
    target = tmp_path / "test.txt"
    target.write_text("test content")
    with Client() as client:
        resp = client.get(target.as_uri())
    assert resp.status_code == 200
    assert resp.content == b"test content"
    assert resp.headers["Content-Length"] == "12"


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
