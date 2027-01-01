"""Run the normal CLI in an isolated child with native, explicitly marked input prompts."""

import json
import os
import sys
from io import TextIOWrapper
from subprocess import SubprocessError

from fuck_data_brokers import cli, errors, prompts


# Session.consume reads one prefixed JSON line. Flush before waiting for stdin and keep answers
# out of the activity transcript.
def ask(prompt: str, secret: bool = False) -> str:
    """Request one line of input through the desktop prompt channel."""
    print('\n\x1e' + os.environ.get('FDBUI_PROMPT', '') + json.dumps([prompt, secret]), flush=True)
    line = sys.stdin.readline()
    if not line:
        raise EOFError
    return line.rstrip('\r\n')


def review_message(message):
    """Review the final routed message, including any SMTP copy, before transport."""
    headers = [f'{name}: {message[name]}' for name in ('From', 'To', 'Cc', 'Bcc', 'Subject') if message[name]]
    print('\n'.join(headers) + '\n\n' + message.get_content(), flush=True)
    if ask('Type SEND to send this message, or press Enter to stop.').strip() != 'SEND':
        raise errors.Oops('Stopped before sending this message.')
    return message


if __name__ == '__main__':
    if not isinstance(sys.stdin, TextIOWrapper):
        sys.exit('Desktop worker requires a text input stream.')
    sys.stdin.reconfigure(encoding='utf8')
    for stream in (sys.stdout, sys.stderr):
        if not isinstance(stream, TextIOWrapper):
            sys.exit('Desktop worker requires text output streams.')
        stream.reconfigure(encoding='utf8', write_through=True, line_buffering=True)
    if os.environ.get('FDBUI_PROTECTED'):
        from pathlib import Path

        from desktop.protection import Protection
        from fuck_data_brokers import storage

        root = Path(os.environ['FDBUI_PROTECTED'])
        if os.environ.get('FDBUI_PROMPT'):
            print('\x1e' + os.environ['FDBUI_PROMPT'] + 'key-v1', flush=True)
        key = bytes.fromhex(sys.stdin.readline().strip())
        if len(key) != 32 or not storage.home().is_relative_to(root) or root.resolve() != root:
            sys.exit('Unable to open protected workspace.')
        storage.protection = Protection(root, key)
    # These adapters replace module attributes only inside the one-command worker. Do not
    # install them in the long-lived GUI or regular CLI process.
    if os.environ.get('FDB_PORTABLE') == '1':
        from fuck_data_brokers import gmail, vault

        def unavailable(*args, **kwargs):
            """Reject attempts to persist portable credentials."""
            raise errors.Oops('Portable mode cannot use saved credentials. Configure mail without Remember.')

        def portable_access(settings, action='read', value=''):
            """Detach local settings without touching the host vault."""
            if action == 'clear':
                print('Detached local settings. The original computer still holds its own vault entry.')
                return None
            return unavailable()

        vault.access = portable_access
        if '--remember' in sys.argv:
            sys.exit('Saving credentials is disabled in portable mode.')
        original = gmail.google

        def interactive(*args, **kwargs):
            """Limit the client secret to this authorisation request."""
            os.environ['FDB_GMAIL_CLIENT_SECRET'] = ask('Gmail desktop client secret', True)
            try:
                return original(*args, **kwargs)
            finally:
                os.environ.pop('FDB_GMAIL_CLIENT_SECRET', None)

        from fuck_data_brokers import cloudmail, simplelogin

        send_request = simplelogin.api

        def simplelogin_request(*args, **kwargs):
            """Reuse the supplied API key only within this worker."""
            if not os.environ.get('FDB_SIMPLELOGIN_API_KEY'):
                os.environ['FDB_SIMPLELOGIN_API_KEY'] = ask('SimpleLogin API key for this operation', True)
            if not os.environ['FDB_SIMPLELOGIN_API_KEY']:
                raise errors.Oops('No SimpleLogin key entered. No mail sent.')
            return send_request(*args, **kwargs)

        simplelogin.api = simplelogin_request
        cloudmail.PROVIDERS['gmail'] = (interactive, gmail.Gmail)
    # Wrap the final builder in the GUI worker only. Keep the queue lazy so a
    # bounce or cancellation can still suppress later messages for this request.
    if os.environ.get('FDBUI_PROMPT'):
        from fuck_data_brokers import outbound

        build_message = outbound.ready_message

        def reviewed_message(profile, item, copy=False):
            """Cover SMTP and provider APIs without modifying ordinary CLI sends."""
            return review_message(build_message(profile, item, copy))

        outbound.ready_message = reviewed_message
    prompts.read_prompt = ask
    prompts.can_ask = lambda: True
    if sys.argv[1] == 'desktop-mail-check':
        from desktop.diagnostics import diagnose

        sys.exit(diagnose())
    if sys.argv[1] == 'desktop-release':
        from desktop.updates import release

        try:
            print(release(sys.argv[2] == 'portable'))
        except (OSError, ValueError, SubprocessError, errors.Oops) as error:
            print('Could not check GitHub releases:', error)
            sys.exit(1)
    elif sys.argv[1] == 'desktop-update':
        from desktop.updates import update

        try:
            print(update(sys.argv[2] if len(sys.argv) > 2 else ''))
        except (OSError, ValueError, SubprocessError, errors.Oops) as error:
            print(error)
            sys.exit(1)
    else:
        sys.exit(cli.main())
