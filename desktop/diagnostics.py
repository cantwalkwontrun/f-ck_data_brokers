"""Opt-in sign-in checks in the isolated worker, without sending or opening folders."""

from __future__ import annotations

import imaplib
import smtplib
import socket
import ssl

from fuck_data_brokers import (
    cloudmail,
    errors,
    inbound,
    mailsettings,
    outbound,
    person,
    prompts,
    storage,
)
from fuck_data_brokers.shapes import Profile


def explanation(problem: Exception) -> str:
    """Avoid exposing a provider's response, tokens or account details in the transcript."""
    if isinstance(problem, ssl.SSLError):
        return 'The secure connection failed. Check the server, encryption setting and system clock. For Bridge, check its certificate.'
    if isinstance(problem, socket.gaierror):
        return 'The server name could not be resolved. Check its spelling and your network.'
    if isinstance(problem, TimeoutError):
        return 'The server did not respond in time. Check the port and network, then try again.'
    if isinstance(problem, (smtplib.SMTPAuthenticationError, imaplib.IMAP4.error)):
        return 'Sign-in failed. Check the username, app password and whether this protocol is enabled.'
    if isinstance(problem, (EOFError, KeyboardInterrupt)):
        return 'Check cancelled.'
    if isinstance(problem, errors.Oops):
        return 'Check the active profile, saved mailbox, provider permissions and sign-in method in Settings.'
    return 'Could not connect. Check the host, port and encryption. If using Bridge, make sure it is running.'


def check_server(profile: Profile, protocol: str) -> None:
    """Use the normal encrypted sign-in path with no recipients or folder selection."""
    options = mailsettings.endpoint(profile, protocol)
    if not options['host']:
        raise errors.Oops('No server configured.')
    outbound.check_sign_in(profile)
    secret = mailsettings.password(profile, protocol, options) or prompts.read_prompt(
        f'{protocol} password for {options["host"]} (blank to stop)', True
    )
    if not secret:
        raise EOFError
    secret = mailsettings.sendable(secret)
    if protocol == 'SMTP':
        # The normal transport logs in before iterating the queue. Never pass live mail here.
        outbound.smtp_send(profile, (), password=secret)
    else:
        with inbound.reach(None, options['host'], options) as mailbox:
            mailbox.login(options['user'], secret)


def diagnose() -> int:
    """Check only the configured account and return a worker exit code."""
    try:
        with storage.one_at_a_time():
            profile = person.need_profile(storage.load())
            settings = mailsettings.load(profile)
            transport = settings.get('transport')
            if not transport:
                print('No saved mailbox. Choose Configure mailbox in Settings, or use the manual send page.')
                return 1
            if transport in ('gmail', 'graph'):
                cloudmail.connect(settings, interactive=True)
                print(
                    'Provider sign-in and mailbox identity verified. Sending and reading permissions were not tested.'
                )
                return 0
            for protocol in ('SMTP', 'IMAP'):
                print('Checking ' + protocol + ' sign-in…')
                check_server(profile, protocol)
                print(protocol + ' sign-in succeeded.')
        return 0
    except (OSError, EOFError, ValueError, errors.Oops, imaplib.IMAP4.error) as problem:
        print(explanation(problem))
        return 1
