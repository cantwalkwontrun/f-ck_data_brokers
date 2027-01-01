"""Generate an offline, single-file tour from disposable desktop records."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path

from fuck_data_brokers import storage

from .artwork import ACTION_ICONS, PATHS
from .catalogue import DEFAULTS, PAGE_KEYS, RESERVED
from .colours import ICON_ROLES, colours
from .credits import CREDITS
from .demo import ANSWER, PEOPLE, sandbox
from .faq import PREVIEW_COUNT, QUESTIONS
from .i18n import regions, translations


def sample_data() -> dict:
    """Export only the fields displayed by the tour, never paths or settings."""
    with sandbox():
        state = storage.load()
        requests = {r['broker']: r for r in state['requests'].values()}
        entries = []
        for key, broker in state['brokers'].items():
            request = requests.get(key)
            entries.append(
                {
                    'name': broker['name'],
                    'email': broker['email'],
                    'status': request['state'] if request else '',
                    'body': request['body'] if request else '',
                    'history': request['log'] if request else [],
                    'due': request.get('due_at', 0) if request else 0,
                }
            )
        letter = next(iter(state['advocacy'].values()))
        # This object becomes readable page source. Export only the fictional fields
        # used by tour.html, even if the core record later grows more fields.
        return {
            'regions': regions(),
            'translations': translations(),
            'people': PEOPLE,
            'brokers': entries,
            'letter': {k: letter[k] for k in ('office', 'subject', 'body')},
            'reply': ANSWER,
            'icons': PATHS,
            'iconRoles': ICON_ROLES,
            'actionIcons': ACTION_ICONS,
            'credits': CREDITS,
            'pages': list(PAGE_KEYS),
            'shortcuts': DEFAULTS,
            'reservedKeys': RESERVED,
            'questions': QUESTIONS,
            'questionLimit': PREVIEW_COUNT,
        }


# Explicit inputs keep local files out of the public export. CSS overrides
# come last. Navigation mounts the page only after every feature is available.
STYLES = ('base', 'navigation', 'requests', 'profiles', 'settings', 'review', 'responsive')
SCRIPTS = (
    'language',
    'state',
    'controls',
    'theme',
    'requests',
    'profiles',
    'advocacy',
    'settings',
    'security',
    'tools',
    'review',
    'help',
    'workspace',
    'navigation',
)


def web_assets(names: tuple[str, ...], extension: str) -> str:
    """Combine trusted sources in order with file labels for browser debugging."""
    root = Path(__file__).parent / 'web'
    sections = []
    for name in names:
        path = root / f'{name}.{extension}'
        sections.append(f'/* {path.name} */\n' + path.read_text(encoding='utf8'))
    return '\n'.join(sections)


def browser_colours(dark: bool, high: bool) -> dict[str, str]:
    """Use a sky blue fallback for browsers that auto-darken pale blues to grey."""
    values = colours(dark, high)
    if not dark and not high:
        return {**values, 'sent_bg': '#cbefff'}
    return values


def theme_css() -> str:
    """Generate all four browser palettes from the desktop colour roles."""
    styles = []
    for dark, high in [(False, False), (True, False), (False, True), (True, True)]:
        selector = ':root' + ('.dark' if dark else '') + ('.contrast' if high else '')
        values = browser_colours(dark, high)
        variables = ';'.join(f'--{key}:{value}' for key, value in values.items())
        scheme = 'dark' if dark else 'light'
        styles.append(f'{selector}{{color-scheme:{scheme};{variables}}}')
    return '\n'.join(styles)


def render() -> str:
    """Embed local styles, scripts and fictional data in a single offline page."""
    root = Path(__file__).parent
    template = (root / 'tour.html').read_text(encoding='utf8')
    styles = theme_css() + '\n' + web_assets(STYLES, 'css')
    template = template.replace('@@STYLES@@', styles)
    template = template.replace('@@BEHAVIOUR@@', web_assets(SCRIPTS, 'js'))
    for face in ('Regular', 'Bold'):
        datafile = root / 'fonts' / f'OpenDyslexic-{face}.otf'
        template = template.replace(f'@@{face}@@', base64.b64encode(datafile.read_bytes()).decode())
    template = template.replace('@@LICENSE@@', (root / 'fonts/OFL.txt').read_text(encoding='utf8'))
    # JSON quoting alone cannot prevent a closing script tag in a sample letter.
    # Replace the sample last so placeholder-like text in a letter remains literal.
    rendered = template.replace(
        '@@SAMPLE@@',
        json.dumps(sample_data(), ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c'),
    )

    # Pin the exact inline module after inserting the sample. Browsers normalize
    # line endings before checking the content security policy digest.
    module = rendered.split('<script type="module">', 1)[1].split('</script>', 1)[0]
    digest = base64.b64encode(hashlib.sha256(module.encode()).digest()).decode('ascii')
    return rendered.replace('@@MODULE_DIGEST@@', digest, 1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.parse_args().output.write_text(render(), encoding='utf8')
