"""Authenticated file protection for a separate desktop home. No Qt imports in the worker."""

import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from fuck_data_brokers import errors

HEADER = b'FDB-workspace-v1\0'
FILE = b'FDB-record-v1\0'
MARKER = 'workspace.fdb'


def derive(password: str, salt: bytes) -> AESGCM:
    """Keep v1 work factors fixed rather than accepting values supplied by a file."""
    return AESGCM(Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode()))


class Protection:
    """Bind each encrypted record to its relative profile and filename."""

    def __init__(self, root: Path, key: bytes):
        """Use a new random workspace key independent of the passphrase."""
        self.root = root
        self.key = key
        self.aead = AESGCM(key)

    def context(self, path: Path) -> bytes:
        """Use relative names so a protected portable folder can change drives."""
        if not path.is_relative_to(self.root) or '..' in path.parts or path.parent.resolve() != path.parent:
            raise errors.Oops('Refusing an unexpected protected file location.')
        return FILE + path.relative_to(self.root).as_posix().encode()

    def encode(self, path: Path, raw: bytes) -> bytes:
        """Seal before writing any bytes to a temporary or final file."""
        nonce = os.urandom(12)
        return FILE + nonce + self.aead.encrypt(nonce, raw, self.context(path))

    def decode(self, path: Path, blob: bytes) -> bytes:
        """Fail closed on substitution, truncation or an unexpected plaintext record."""
        payload = blob[len(FILE) :]
        try:
            if not blob.startswith(FILE) or len(payload) < 28:
                raise ValueError
            return self.aead.decrypt(payload[:12], payload[12:], self.context(path))
        except (InvalidTag, ValueError) as problem:
            raise errors.Oops(
                'Protected record could not be verified. Stop and check your backup.'
            ) from problem


def unlock(root: Path, password: str, create: bool = False) -> Protection:
    """Never initialise over existing records or replace a damaged workspace header."""
    marker = root / MARKER
    if root.resolve() != root:
        raise errors.Oops('Choose a real directory for protected data.')
    if create:
        if len(password) < 12:
            raise errors.Oops('Choose a passphrase of at least 12 characters.')
        if any(root.iterdir()):
            raise errors.Oops('The protected folder is not empty. Nothing was changed.')
        key = os.urandom(32)
        salt, nonce = os.urandom(16), os.urandom(12)
        blob = HEADER + salt + nonce + derive(password, salt).encrypt(nonce, key, HEADER)
        with marker.open('xb') as output:
            output.write(blob)
        return Protection(root, key)
    if not marker.is_file() or marker.is_symlink() or marker.stat().st_size != len(HEADER) + 76:
        raise errors.Oops('Missing or damaged workspace header. Restore a trusted backup.')
    blob = marker.read_bytes()
    payload = blob[len(HEADER) :]
    try:
        if not blob.startswith(HEADER):
            raise ValueError
        key = derive(password, payload[:16]).decrypt(payload[16:28], payload[28:], HEADER)
        return Protection(root, key)
    except (InvalidTag, ValueError) as problem:
        raise errors.Oops('Incorrect passphrase or damaged workspace header.') from problem
