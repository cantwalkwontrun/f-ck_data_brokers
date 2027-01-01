"""Shared display-only language catalogue. English keys remain stable in storage and callbacks."""

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QDate, QLocale, Qt
from PySide6.QtWidgets import QApplication, QComboBox

from .catalogue import PAGE_KEYS


@lru_cache(maxsize=1)
def translations() -> dict[str, dict[str, str]]:
    """Read the bundled UI strings once. No profile or message enters this catalogue."""
    packs = json.loads(Path(__file__).with_name('locales.json').read_text('utf8'))
    for pack in packs.values():
        # Some automatic packs repeat one caption for dozens of unrelated actions.
        # Keep ordinary synonyms, but quarantine mass repetition in both clients.
        counts = Counter(value.strip().casefold() for value in pack.values())
        for key, value in list(pack.items()):
            if not value.strip() or counts[value.strip().casefold()] >= 8:
                del pack[key]

        # Include English fallbacks in comparisons. A fallback can itself collide
        # with a remaining translation, so repeat until all choices are distinct.
        for group in (PAGE_KEYS, ('Accept', 'Cancel'), ('Yes', 'No'), ('Back', 'Next')):
            while True:
                labels = {key: pack.get(key, key).strip().casefold() for key in group}
                uses = Counter(labels.values())
                conflicts = [key for key in group if key in pack and uses[labels[key]] > 1]
                if not conflicts:
                    break
                for key in conflicts:
                    del pack[key]
    return packs


@lru_cache(maxsize=1)
def regions() -> dict[str, dict]:
    """List every Qt region, keeping alternate scripts distinct and searchable by native name."""
    choices: dict[str, dict] = {'en': dict(name='English', pack='en', rtl=False)}
    packs = translations()
    for locale in QLocale.matchingLocales(
        QLocale.Language.AnyLanguage, QLocale.Script.AnyScript, QLocale.Country.AnyCountry
    ):
        lang = QLocale.languageToCode(locale.language())
        if lang == 'C':
            continue
        territory = QLocale.territoryToCode(locale.territory())
        script = QLocale.scriptToCode(locale.script())
        default_script = locale.script() == QLocale(lang).script()
        tag = f'{lang}-{territory}'
        if not default_script or locale.script() != QLocale(tag).script():
            tag = f'{lang}-{script}-{territory}'
        # Never substitute a pack written in a different script.
        options = [tag, f'{lang}-{script}']
        if default_script:
            options.append(lang)
        pack = next((k for k in options if k in packs or k == 'en'), '')
        name = QLocale.languageToString(locale.language())
        native = locale.nativeLanguageName()
        if native and native.casefold() != name.casefold():
            name += ' / ' + native
        name += (
            ' ('
            + (locale.nativeTerritoryName() or QLocale.territoryToString(locale.territory()))
            + ') · '
            + tag
        )
        choices[tag] = dict(
            name=name, pack=pack, rtl=locale.textDirection() == Qt.LayoutDirection.RightToLeft
        )
    return dict(sorted(choices.items(), key=lambda pair: (pair[0] != 'en', pair[1]['name'].casefold())))


def system_language() -> str:
    """Windows can use a different display language from its date and number settings."""
    system = QLocale.system()
    tags = system.uiLanguages()
    preferred = QLocale(tags[0]) if tags else system
    for tag in regions():
        if tag == 'en':
            continue
        locale = QLocale(tag)
        if (locale.language(), locale.script(), locale.territory()) == (
            preferred.language(),
            preferred.script(),
            preferred.territory(),
        ):
            return tag
    return 'en'


def follows_system() -> bool:
    """Use the system's number and date preferences even for unknown UI languages."""
    app = QApplication.instance()
    return bool(app and app.property('followSystem'))


def format_locale() -> QLocale:
    """Respect OS format overrides while following the system display language."""
    return QLocale.system() if follows_system() else QLocale(language())


def language() -> str:
    """Use the saved desktop preference without changing CLI, mail or process locale."""
    app = QApplication.instance()
    return (app.property('interfaceLanguage') or 'en') if app else 'en'


def configure_language(tag: str) -> None:
    """Apply direction when rebuilding the window, including when returning to English."""
    follow = tag == 'system'
    if follow:
        tag = system_language()
    if not isinstance(tag, str) or tag not in regions():
        tag = 'en'
    app = QApplication.instance()
    if app:
        app.setProperty('followSystem', follow)
        app.setProperty('interfaceLanguage', tag)
    QApplication.setLayoutDirection(
        Qt.LayoutDirection.RightToLeft if regions()[tag]['rtl'] else Qt.LayoutDirection.LeftToRight
    )


def tr(key: str) -> str:
    """Translate only known interface captions, never free-form data."""
    pack = regions()[language()]['pack']
    return translations().get(pack, {}).get(key, key)


def display_day(iso: str) -> str:
    """Format a calendar date without changing its time zone or stored value."""
    date = QDate.fromString(iso, Qt.DateFormat.ISODate)
    return (
        iso
        if not date.isValid() or (language() == 'en' and not follows_system())
        else format_locale().toString(date, QLocale.FormatType.ShortFormat)
    )


def display_number(count: int) -> str:
    """Keep the original ungrouped counters for the default interface."""
    return str(count) if language() == 'en' and not follows_system() else format_locale().toString(count)


def language_picker(saved: str) -> QComboBox:
    """Search by any part of the name or tag. Only catalogue entries may be saved."""
    picker = QComboBox()
    picker.setObjectName('language')
    picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    picker.setMinimumContentsLength(16)
    picker.setMaxVisibleItems(12)
    picker.addItem('System · ' + regions()[system_language()]['name'], 'system')
    for tag, entry in regions().items():
        suffix = (
            ''
            if entry['pack'] == 'en'
            else ' · ' + tr('Automatic translation' if entry['pack'] else 'Regional formats only')
        )
        picker.addItem(entry['name'] + suffix, tag)
    picker.setCurrentIndex(max(0, picker.findData(saved)))
    picker.setEditable(True)
    picker.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    completion = picker.completer()
    if completion:
        from PySide6.QtWidgets import QCompleter

        completion.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completion.setFilterMode(Qt.MatchFlag.MatchContains)
    return picker
