# This is a modified version of httpx_file:
# The async client and transport have been removed. Tests for this module are in
# tests/test_filetransport.py
# https://github.com/nuno-andre/httpx-file
#
# The original changes httpx.URL so that a file:/// URI without a host is
# absolute. This version does not change httpx2. A direct request must use a
# host, for example file://localhost/path. Pyzotero gets file URIs only from
# redirects, and httpx2 adds the request host to these.


# The license and copyright notice are reproduced below
# Copyright (c) 2021, Nuno André Novo
# All rights reserved.

# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
# * Redistributions of source code must retain the above copyright notice, this
#   list of conditions and the following disclaimer.
# * Redistributions in binary form must reproduce the above copyright notice,
#   this list of conditions and the following disclaimer in the documentation
#   and/or other materials provided with the distribution.
# * Neither the name of the <copyright holder> nor the names of its contributors
#   may be used to endorse or promote products derived from this software without
#   specific prior written permission.

# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
# ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
# WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL <COPYRIGHT HOLDER> BE LIABLE FOR ANY DIRECT,
# INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING,
# BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
# DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF
# LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE
# OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF
# ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import httpx2
from httpx2 import (
    BaseTransport,
    ByteStream,
    Request,
    Response,
)
from httpx2 import (
    Client as _Client,
)


# The hosts that refer to this machine. httpx2 copies the host of the request
# into a redirect to a host-less file:/// URI, so a redirect from the local
# Zotero API at 127.0.0.1 gives file://127.0.0.1/path.
LOCAL_HOSTS = frozenset({"", "localhost", "127.0.0.1", "::1"})

# A Windows drive as the first segment of a file URI path: /C:/path or /C|/path
_DRIVE = re.compile(r"[A-Za-z][:|]")
_WINDOWS = sys.platform == "win32"


class FileTransport(BaseTransport):
    def _handle(self, request: Request) -> int | None:
        if request.url.host not in LOCAL_HOSTS:
            msg = f"Only local file URIs are supported, not {request.url.host!r}"
            raise httpx2.UnsupportedProtocol(msg, request=request)
        if request.method in {"PUT", "DELETE"}:
            status = 501  # Not Implemented
        elif request.method not in {"GET", "HEAD"}:
            status = 405  # Method Not Allowed
        else:
            status = None
        return status

    @staticmethod
    def _resolve_path(request: Request) -> Path:
        parts = request.url.path.split("/")
        if _WINDOWS and len(parts) > 1 and _DRIVE.fullmatch(parts[1]):
            parts[1] = parts[1][0] + ":"
            parts.pop(0)
        return Path("/".join(parts))

    @staticmethod
    def _build_response(
        status: int, headers: httpx2.Headers, stream: ByteStream | None
    ) -> Response:
        return Response(
            status_code=status,
            headers=headers,
            stream=stream,
            extensions={},
        )

    def handle_request(self, request: Request) -> Response:
        status = self._handle(request)
        # Do not copy the request headers: they can contain the API key
        headers = httpx2.Headers()
        stream = None
        if status is None:
            try:
                content = self._resolve_path(request).read_bytes()
                status = 200
            except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
                status = 404
            except PermissionError:
                status = 403
            except OSError:
                status = 500
            else:
                if request.method == "GET":
                    stream = ByteStream(content)
                headers["Content-Length"] = str(len(content))
        return self._build_response(status, headers, stream)


class Client(_Client):
    def __init__(self, **kwargs: Any) -> None:
        # httpx2 sorts the mounts from the most specific pattern to the least
        # specific. If you add a mount after __init__, it comes after a proxy
        # mount for all://, and the proxy gets the file:// requests.
        mounts = {"file://": FileTransport(), **(kwargs.pop("mounts", None) or {})}
        super().__init__(mounts=mounts, **kwargs)


__all__ = ["Client", "FileTransport"]
