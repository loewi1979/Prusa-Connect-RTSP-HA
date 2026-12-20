"""Persistent camera identity, independent of display name."""
import hashlib
import os
from pathlib import Path
import secrets
import sys
import json

def resolve(directory, token, name, override=""):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(token.encode()).hexdigest()
    target = directory / ("token-" + key + ".txt")
    legacy = directory / (name.replace(" ", "_") + ".txt")
    if override:
        value = override
    elif target.is_file():
        return target.read_text().strip()
    elif legacy.parent == directory and legacy.is_file():
        value = legacy.read_text().strip()
        # Do not reuse a legacy identity already claimed by another token.
        if any(p.read_text().strip() == value for p in directory.glob("token-*.txt")):
            value = secrets.token_hex(20)
    else:
        value = secrets.token_hex(20)
    temp = target.with_suffix(".tmp")
    temp.write_text(value + "\n")
    os.chmod(temp, 0o600)
    temp.replace(target)
    return value

if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        camera = json.load(f)["cameras"][int(sys.argv[2])]
    print(resolve(sys.argv[3], camera["token"], camera["name"], camera.get("fingerprint") or ""))
