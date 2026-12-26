"""One conditional upload from a disposable worker. Only the controller can accept a frame."""

import http.client
import ssl
import time
from urllib.parse import urlsplit


def upload(
    url,
    data,
    deadline,
    *,
    clock=time.monotonic,
    sleep=time.sleep,
    connect=http.client.HTTPSConnection,
):
    """Retry identical bytes at most twice. Never follow redirects or print signed URLs."""
    target = urlsplit(url)
    if (
        target.scheme != "https"
        or not target.hostname
        or target.username
        or target.fragment
    ):
        raise ValueError("Invalid output grant")
    path = target.path + ("?" + target.query if target.query else "")
    for attempt in range(3):
        remaining = deadline - clock()
        if remaining <= 0:
            break
        connection = connect(target.hostname, target.port, timeout=min(remaining, 20))
        try:
            connection.request("PUT", path, body=data, headers={"If-None-Match": "*"})
            remaining = deadline - clock()
            if remaining <= 0:
                break
            if connection.sock is not None:
                connection.sock.settimeout(min(remaining, 20))
            status = connection.getresponse().status
            if status in (200, 201, 204, 412):
                # 412 can mean a previous PUT committed before we lost the reply.
                # Always ask the controller to verify the stored bytes.
                return {"attempts": attempt + 1, "already_present": status == 412}
            if status not in (408, 409, 429, 500, 502, 503, 504):
                break
        except ssl.SSLCertVerificationError:
            break
        except (OSError, http.client.HTTPException):
            pass
        finally:
            connection.close()
        if attempt == 2 or deadline - clock() <= attempt + 1:
            break
        sleep(attempt + 1)
    raise OSError("Frame upload failed")
