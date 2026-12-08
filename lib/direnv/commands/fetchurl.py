from __future__ import annotations

from ..core.configuration import Config
from ..core.errors import DirenvError
from ..core.paths import (
    file_exists,
)
import os
import sys


def cmd_fetchurl(env: dict[str, str], args: list[str], config: Config) -> None:
    if len(args) < 2:
        raise DirenvError("missing URL argument")

    url = args[1]
    integrity = ""
    if len(args) > 2:
        integrity = args[2].replace("_", "/")
        parse_sri(integrity)  # validate

    cas_dir = os.path.join(config.cache_dir, "cas")

    if integrity:
        algo, digest = parse_sri(integrity)
        cached = os.path.join(cas_dir, digest.hex())
        if file_exists(cached):
            print(cached)
            return

    # Deferred imports: these modules are expensive to import and only
    # fetchurl needs them. Startup time matters on every export (see the
    # process-fork performance note).
    import base64
    import hashlib
    import tempfile
    import urllib.request

    os.makedirs(cas_dir, mode=0o755, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix="tmp", dir=cas_dir)
    try:
        hasher = hashlib.sha256()
        with os.fdopen(fd, "wb") as tmp_file:
            try:
                with urllib.request.urlopen(url) as response:
                    # Local-file and data URLs have no HTTP status; only reject
                    # an explicit non-200 status from an HTTP response.
                    status = getattr(response, "status", None)
                    if status is not None and status != 200:
                        raise DirenvError(f"expected status code 200 but got {status}")
                    while True:
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        tmp_file.write(chunk)
                        hasher.update(chunk)
            except Exception as exc:  # noqa: BLE001
                raise DirenvError(str(exc)) from exc
        os.chmod(tmp_path, 0o500)
        calculated = "sha256-" + base64.b64encode(hasher.digest()).decode("ascii")
        if integrity and calculated != integrity:
            raise DirenvError(f"hash mismatch. Expected '{integrity}' but got '{calculated}'")
        cas_file = os.path.join(cas_dir, hasher.hexdigest())
        if not file_exists(cas_file):
            os.replace(tmp_path, cas_file)
            tmp_path = ""
        if not integrity:
            if sys.stdout.isatty():
                print(f"Found hash: {calculated}\n")
                print(
                    "Invoke fetchurl again with the hash as an argument to get the disk location:\n"
                )
                print(f'  direnv fetchurl "{url}" "{calculated}"')
                print(f"  #=> {cas_file}")
            else:
                print(calculated)
        else:
            print(cas_file)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


def parse_sri(value: str):
    import base64

    if "-" not in value:
        raise DirenvError(f"sri: not a hash {value}")
    algo, encoded = value.split("-", 1)
    if algo not in ("sha256", "sha384", "sha512"):
        raise DirenvError(f"sri: unsupported algo {algo}")
    try:
        digest = base64.b64decode(encoded, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise DirenvError(str(exc)) from exc
    return algo, digest
