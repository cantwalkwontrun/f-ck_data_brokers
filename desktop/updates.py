"""Explicit, edition-specific updates. Never install a downloaded release automatically."""

import json
import os
import re
import subprocess

from desktop import DESKTOP_VERSION
from desktop.system import PROJECT, ROOT
from fuck_data_brokers import errors


def update(apply: str = '') -> str:
    """Only fast-forward a clean, published desktop checkout from its own GitHub branch."""

    def git(*args):
        """Run Git in the source checkout without waiting for terminal input."""
        result = subprocess.run(
            ['git', *args],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding='utf8',
            errors='replace',
            timeout=90,
            env=dict(os.environ, GIT_TERMINAL_PROMPT='0'),
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        if result.returncode:
            raise errors.Oops(
                'Git could not complete the update. Check the remote, connection and branch history.'
            )
        return result.stdout.strip()

    branch = git('branch', '--show-current')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*', branch):
        raise errors.Oops('Switch to a named branch first.')
    remote = git('for-each-ref', '--format=%(upstream:remotename)', 'refs/heads/' + branch)
    ref = git('for-each-ref', '--format=%(upstream:remoteref)', 'refs/heads/' + branch)
    if not remote or not ref.startswith('refs/heads/'):
        raise errors.Oops('No published tracking branch. Your local checkout was left unchanged.')
    if git('remote', 'get-url', remote).removesuffix('.git') not in (
        PROJECT,
        PROJECT.replace('gary23w', 'cantwalkwontrun'),
    ):
        raise errors.Oops('This Git remote is not a recognised FDB GitHub repository.')
    if git('status', '--porcelain'):
        raise errors.Oops('Save local changes before updating. Nothing was overwritten.')
    git('fetch', '--no-tags', remote, ref)
    target = git('rev-parse', 'FETCH_HEAD')
    if git('rev-parse', 'HEAD') == target:
        return 'Up to date.'
    git('merge-base', '--is-ancestor', 'HEAD', target)
    git('cat-file', '-e', target + ':fdb_desktop.pyw')
    # The GUI presents this exact proposal for approval and passes it back on a second
    # invocation. Re-fetch and compare before merging so a moving branch needs fresh approval.
    proposal = target + ' ' + remote + '/' + ref[11:] + ' into ' + branch
    if apply:
        if proposal != apply or git('status', '--porcelain') or git('branch', '--show-current') != branch:
            raise errors.Oops('The branch changed. Check for updates again.')
        git('merge', '--ff-only', target)
        return 'Updated. Restart FDB Desktop.'
    return proposal


def release(portable: bool) -> str:
    """Find an edition-specific installer without executing downloaded programs."""
    from urllib.request import Request, urlopen

    url = PROJECT.replace('github.com/', 'api.github.com/repos/') + '/releases?per_page=30'
    request = Request(url, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'FDB-Desktop'})
    filename = 'FDB-Desktop-Portable-x64.zip' if portable else 'FDB-Desktop-Setup-x64.msi'
    with urlopen(request, timeout=15) as response:
        items = json.loads(response.read(4_000_000))
    available = {}
    for item in items:
        version = re.fullmatch(r'(?:desktop-)?v?(\d+)\.(\d+)\.(\d+)', item.get('tag_name', ''))
        if not version or tuple(map(int, version.groups())) <= DESKTOP_VERSION:
            continue
        if item.get('draft') or item.get('prerelease'):
            continue
        for asset in item.get('assets', []):
            link = asset.get('browser_download_url', '')
            if (
                asset.get('name') == filename
                and link.startswith(PROJECT + '/releases/download/')
                and link.endswith('/' + filename)
            ):
                available[tuple(map(int, version.groups()))] = link
    if available:
        return available[max(available)]
    return 'No published desktop update was found for this edition. Your files have not been changed.'
