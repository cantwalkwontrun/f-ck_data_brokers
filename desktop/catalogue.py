"""Navigation and keyboard defaults consumed by Qt and the offline HTML export."""

ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 80, 200, 10

# Insertion order sets the sidebar order. The numbers preserve the original
# Ctrl+1 through Ctrl+0 bindings regardless of where a page appears visually.
# Pages without a number still appear in the editable shortcuts table.
PAGE_KEYS = {
    'Overview': 1,
    'Brokers': 2,
    'Action centre': 9,
    'Requests': 3,
    'Advocacy': 4,
    'Profiles': 5,
    'Tools': 6,
    'Privacy': 10,
    'Settings': 7,
    'Help': 8,
    'Credits': None,
}

# These labels double as keys in desktop.json. Renaming an action needs a migration.
# The two zoom-in keys remain independent for layouts where plus needs Shift.
DEFAULTS = {
    'Back': 'Alt+Left',
    'Forward': 'Alt+Right',
    'Search everywhere': 'Ctrl+K',
    'Search current list': 'Ctrl+F',
    'Refresh': 'F5',
    'Open Help': 'F1',
    'Open Settings': 'Ctrl+,',
    'Zoom in': 'Ctrl++',
    'Zoom in (alternate)': 'Ctrl+=',
    'Zoom out': 'Ctrl+-',
}
for page in sorted(PAGE_KEYS, key=lambda name: PAGE_KEYS[name] or 100):
    number = PAGE_KEYS[page]
    DEFAULTS[page] = f'Ctrl+{number % 10}' if number else ''

# Both recorders protect editing and window commands. Each platform handles
# native keyboard events and focus traversal in its own controls.
RESERVED = (
    'Ctrl+C',
    'Ctrl+X',
    'Ctrl+V',
    'Ctrl+Z',
    'Ctrl+Y',
    'Ctrl+A',
    'Ctrl+Shift+Z',
    'Alt+F4',
    'Ctrl+Q',
)
