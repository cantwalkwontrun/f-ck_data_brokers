"""Loopback-only TLS checks. No external mailbox, OS certificate changes or real credentials."""

import datetime
import importlib.util
import ipaddress
import os
import socket
import ssl
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch


def certificate(folder):
    """Make a short-lived test identity, trusted only by these two connections."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'localhost')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=1))
            .not_valid_after(now + datetime.timedelta(minutes=15))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), False)
            .sign(key, hashes.SHA256()))
    public, private = folder / 'test.crt', folder / 'test.key'
    public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(public, private)
    private.unlink()
    return context, public


def serve(listener, context, smtp):
    """Accept the small diagnostic exchange and reject any mail or folder commands."""
    connection, _ = listener.accept()
    connection.settimeout(5)
    with connection, context.wrap_socket(connection, server_side=True) as tls, tls.makefile('rb') as stream:
        tls.sendall(b'220 localhost ready\r\n' if smtp else b'* OK localhost ready\r\n')
        commands = []
        while True:
            parts = stream.readline(4096).split()
            if not parts:
                break
            verb = parts[0 if smtp else 1].upper()
            commands.append(verb)
            if smtp:
                response = {b'EHLO': b'250-localhost\r\n250 AUTH PLAIN', b'AUTH': b'235 accepted',
                            b'QUIT': b'221 bye'}[verb]
            else:
                response = {b'CAPABILITY': b'* CAPABILITY IMAP4rev1\r\n',
                            b'LOGIN': b'', b'LOGOUT': b'* BYE closing\r\n'}[verb] + parts[0] + b' OK completed'
            tls.sendall(response + b'\r\n')
            if verb in (b'QUIT', b'LOGOUT'):
                break
        return commands


@unittest.skipUnless(importlib.util.find_spec('cryptography') and importlib.util.find_spec('desktop'),
                     'optional desktop dependencies')
class DesktopMailTests(unittest.TestCase):
    def test_diagnostics_use_tls_and_never_submit_or_read(self):
        from desktop.diagnostics import check_server
        with tempfile.TemporaryDirectory() as tmp:
            context, public = certificate(Path(tmp))
            for protocol in ('SMTP', 'IMAP'):
                with self.subTest(protocol=protocol), socket.socket() as listener:
                    listener.settimeout(5)
                    listener.bind(('127.0.0.1', 0))
                    listener.listen(1)
                    prefix = 'FDB_' + protocol + '_'
                    settings = {'FDB_HOME': tmp, 'FDB_MAIL_CA_FILE': str(public),
                                prefix + 'HOST': '127.0.0.1', prefix + 'SECURITY': 'ssl',
                                prefix + 'PORT': str(listener.getsockname()[1]), prefix + 'PASS': 'fictional'}
                    with patch.dict(os.environ, settings, clear=True), ThreadPoolExecutor(1) as pool:
                        job = pool.submit(serve, listener, context, protocol == 'SMTP')
                        check_server({'email': 'fictional@example.org'}, protocol)
                        commands = job.result(timeout=8)
                        if protocol == 'SMTP':
                            self.assertEqual(commands, [b'EHLO', b'AUTH', b'QUIT'])
                        else:
                            # Some imaplib versions refresh capabilities after authentication.
                            self.assertIn(commands, ([b'CAPABILITY', b'LOGIN', b'LOGOUT'],
                                                     [b'CAPABILITY', b'LOGIN', b'CAPABILITY', b'LOGOUT']))
