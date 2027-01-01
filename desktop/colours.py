"""Shared colour roles for native Qt controls and the offline browser preview."""

# Surfaces stay neutral. Use deeper versions of the pastel tones for text on
# light backgrounds. Keep action and status labels readable without colour.
# Neutral artwork backing is independent of the selected palette. Real logos
# can contain transparent black marks that disappear on dark surfaces.
LOGO_PAPER = '#ffffff'
INITIAL_PAPER = '#e9e5fa'
INITIAL_INK = '#513d88'

DARK = dict(
    rail='#09090b',
    bg='#141416',
    card='#1e1e21',
    ink='#f5f5f7',
    sub='#bfbfc9',
    line='#404046',
    outline='#90909d',
    accent='#c7b7ff',
    wash='#322c46',
    focus='#9fd6ff',
    draft='#ffc594',
    draft_bg='#382a22',
    sent='#b5dcff',
    sent_bg='#16395d',
    done='#91e2c0',
    done_bg='#1a332c',
    rose='#ffaec6',
    rose_bg='#402631',
)
LIGHT = dict(
    rail='#ebebf0',
    bg='#f7f7fa',
    card='#ffffff',
    ink='#202029',
    sub='#565664',
    line='#d7d7e0',
    outline='#767683',
    accent='#6147ae',
    wash='#eee9ff',
    focus='#195db4',
    draft='#8e480e',
    draft_bg='#ffead7',
    sent='#164e8b',
    sent_bg='#cfe6ff',
    done='#12664e',
    done_bg='#dcf5eb',
    rose='#a3325a',
    rose_bg='#ffe6ef',
)

# Icons use the same role in the rail and in action grids. Unlisted symbols
# inherit regular text colour. Filled primary buttons use their own foreground.
ICON_ROLES = {
    'Overview': 'accent',
    'Brokers': 'sent',
    'Requests': 'sent',
    'Action centre': 'draft',
    'Advocacy': 'rose',
    'Profiles': 'accent',
    'Privacy': 'done',
    'Tools': 'draft',
    'Credits': 'rose',
    'Help': 'sent',
    'guide': 'accent',
    'draft': 'draft',
    'inbox': 'sent',
    'send': 'sent',
    'check': 'done',
    'calendar': 'draft',
    'picture': 'accent',
    'reply': 'done',
    'folder': 'draft',
    'plus': 'done',
    'refresh': 'done',
    'form': 'sent',
    'copy': 'accent',
    'info': 'sent',
}


def colours(dark: bool, high: bool = False) -> dict[str, str]:
    """Resolve a full palette, including both high contrast variants."""
    if not high:
        return DARK if dark else LIGHT
    bg, ink = ('#000000', '#ffffff') if dark else ('#ffffff', '#000000')
    accent, wash = ('#ffff00', '#262626') if dark else ('#003c86', '#e5eeff')
    return dict(
        rail=wash,
        bg=bg,
        card=bg,
        ink=ink,
        sub=ink,
        line=ink,
        outline=ink,
        accent=accent,
        wash=wash,
        focus=accent,
        draft=ink,
        sent=ink,
        done=ink,
        rose=ink,
        draft_bg=bg,
        sent_bg=bg,
        done_bg=bg,
        rose_bg=bg,
    )
