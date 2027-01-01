"""Letters to representatives. Only the person writing one can say it went or was answered."""

from __future__ import annotations

import json
import re
import secrets
import webbrowser
from typing import Any
from urllib.parse import quote

from . import civic, clock, coverage, errors, laws, person, prompts, storage
from .shapes import Profile


# Look up the current office on the day, without sending anyone's profile to a directory.
US = ('state legislator', 'https://www.usa.gov/elected-officials',
      'Does our state have a public data broker registry and a free, single opt-out? Would you support introducing any missing protections and making existing ones easier to use?')
DC = ('Councilmember', 'https://dccouncil.gov/councilmembers/',
      'Would you ask the Council to review how District residents can find data brokers and opt out of data sales?')
AUSTRALIA = ('MP', 'https://www.aph.gov.au/Senators_and_Members',
             'Would you ask the minister responsible for privacy how Australians can identify data brokers and stop the resale of their details?')
UK = ('MP', 'https://members.parliament.uk/FindYourMP',
      'Would you ask the government how people can find which brokers hold their details and exercise their rights in one place?')
CANADA = ('MP', 'https://www.ourcommons.ca/members/en',
          'Would you raise a common opt-out for data brokers with the federal minister and ask how it could work across provinces?')
OTHER = ('representative', '',
         'Would you raise the need for a public list of data brokers and a free way to stop them selling personal information?')


def route(profile: Profile) -> tuple[str, str, str]:
    place = profile['place']
    if place in laws.US_PLACES:
        return DC if coverage.state_code(profile.get('region') or profile.get('batch_state')) == 'DC' else US
    if place == 'australia':
        return AUSTRALIA
    if place in ('canada_other', 'quebec'):
        return CANADA
    if place == 'uk':
        return UK
    if civic.region(profile) in civic.EU:
        return 'MEP', civic.MEPS, 'Would you ask the European Commission how people can identify data brokers and exercise their rights across borders?'
    return OTHER


def draft(profile: Profile, office: str, detail: str, language: str = 'en', topic: str = '', federal: bool = False) -> dict[str, Any]:
    ref = 'adv-' + secrets.token_hex(6)
    region = profile.get('region') or profile.get('batch_state') or profile.get('country') or profile.get('batch_country')
    area = ', '.join(filter(None, (profile.get('city'), region)))
    if not area and profile['place'] in laws.PLACES and profile['place'] not in ('us_other', 'other', 'eu'):
        area = laws.PLACES[profile['place']][0]
    if not area or not profile.get('name'):
        raise errors.Oops('Run "setup" to add your name and location before writing a letter.')
    office, detail = person.shown(office).strip(), person.shown(detail).strip()
    if not office:
        raise errors.Oops('Enter the name of the office.')
    request = route(profile)[2]
    if federal:
        request = 'Would you support federal protections that let people see who trades their personal information and opt out through one free request?'
    elif profile['place'] == 'california':
        request = 'How is California measuring whether DROP requests lead to deletion? Would you support public reporting on compliance and enforcement?'
    elif profile['place'] in ('oregon', 'texas'):
        request = 'How can residents use the state registry to reach every listed broker? Would you support a single free opt-out across the registry?'
    body = [f'Dear {office},', f'I live in {area}. I am concerned about companies selling personal information without our knowledge.',
            detail, request, 'What protections apply here today, and what steps will you take to address any gaps?',
            'Thank you,\n' + profile['name']]
    subject = 'Data broker privacy in ' + area
    if language != 'en':
        translations = json.loads((storage.DATA / 'advocacy-letters.json').read_text('utf8'))
        greeting, intro, question, signoff = translations[language]
        body = [greeting.format(office=office), intro.format(area=area), detail, question, signoff + '\n' + profile['name']]
        subject = {'fr': 'Données personnelles', 'es': 'Datos personales', 'de': 'Datenschutz',
                   'it': 'Dati personali', 'pt': 'Dados pessoais'}[language] + ' - ' + area
    if topic:
        body.insert(-1, topic)
    return dict(ref=ref, office=office, area=area, created=clock.now(), subject=f'{subject} [{ref}]',
                body='\n\n'.join(filter(None, body)), sent=0, answered=0, matches={})


def summary(letters: dict[str, Any]) -> dict[str, int]:
    counts = {}
    for letter in letters.values():
        if letter.get('closed'):
            key = 'closed'
        elif letter['answered']:
            key = 'answered'
        elif not letter['sent']:
            key = 'draft'
        elif len(letter['matches']) > letter.get('reviewed', 0):
            key = 'possible_reply'
        else:
            key = 'waiting'
        counts[key] = counts.get(key, 0) + 1
    return counts


def status(letter: dict[str, Any]) -> str:
    if letter.get('closed'):
        return 'Closed ' + clock.day(letter['closed'])
    if letter['answered']:
        return 'Sent ' + clock.day(letter['sent']) + ' | Answered ' + clock.day(letter['answered'])
    if not letter['sent']:
        return 'Draft ' + clock.day(letter['created'])
    line = 'Sent ' + clock.day(letter['sent'])
    if len(letter['matches']) > letter.get('reviewed', 0):
        line += ' | Possible reply ' + clock.day(max(letter['matches'].values())) + ' - search your mailbox for ' + letter['ref']
    elif due(letter):
        line += ' | Consider a follow-up'
    return line


def due(letter: dict[str, Any]) -> bool:
    return (waiting(letter) and len(letter['matches']) <= letter.get('reviewed', 0)
            and clock.now() >= letter.get('remind', letter['sent'] + 30 * clock.DAY))


def notice(letters: dict[str, Any], subject: str, key: str, arrived: float, thread: str = '', sender: str = '', threads: dict[str, str] | None = None) -> str | None:
    """None for unrelated mail, an empty string for an old or inactive match."""
    from . import inbound
    refs = re.findall(r'\badv-[0-9a-f]{12}\b', subject.lower())
    if threads and thread:
        refs.extend(threads[ident] for ident in inbound.thread_ids(thread) if ident in threads)
    for ref in refs:
        letter = letters.get(ref)
        if not letter:
            continue
        if not waiting(letter) or arrived < letter['created'] - 300 or key in letter['matches']:
            return ''
        letter['matches'][key] = int(arrived)
        hint = 'Possible reply'
        if sender.split('@')[0].lower() in ('mailer-daemon', 'postmaster') or re.search('undeliverable|delivery failure|delivery status notification', subject, re.I):
            hint = 'Possible delivery failure'
        elif re.search('automatic reply|auto.?reply|out of office|acknowledg|thank you for contacting', subject, re.I):
            hint = 'Possible receipt'
        elif re.search('more information|additional details|confirm your', subject, re.I):
            hint = 'May need information'
        letter.setdefault('hints', {})[key] = hint
        return hint + ' about your letter to ' + letter['office'] + '. Search your mailbox for ' + ref + ' and review it in advocate.'
    return None


def waiting(letter: dict[str, Any]) -> bool:
    return bool(letter['sent'] and not letter['answered'] and not letter.get('closed'))


def review(letter: dict[str, Any]) -> None:
    print('\nSubject: ' + letter['subject'] + '\n\n' + letter['body'])
    if letter.get('closed') or letter['answered']:
        if prompts.ask('Reopen this letter? (y/N)').lower() in ('y', 'yes'):
            letter.update(closed=0, answered=0)
        return
    if letter['sent']:
        action = prompts.ask('Y. Answered   C. Close   N. Note   T. Track Message-ID   F. Follow up   Enter to wait').lower()
        if action == 'n':
            note = person.shown(prompts.ask('Private note'))
            if note:
                letter['notes'] = letter.get('notes', []) + [[clock.now(), note]]
            return
        if action == 't':
            ident = prompts.ask('Message-ID from your original sent email headers').strip('<>').lower()
            if re.fullmatch(r'[^<>\s@]+@[^<>\s@]+', ident) and ident.isprintable():
                letter['message_id'] = ident
            else:
                print('No valid Message-ID entered.')
            return
        if action == 'f':
            print('Reply in the original thread if you choose. Suggested wording:\n\nDear ' + letter['office'] +
                  ',\n\nI am following up on my letter about data broker privacy. Could you let me know what action is planned? Thank you.')
            if prompts.ask('Remind me again in 30 days? (y/N)').lower() in ('y', 'yes'):
                letter['remind'] = clock.now() + 30 * clock.DAY
                letter['notes'] = letter.get('notes', []) + [[clock.now(), 'Follow-up reminder deferred for 30 days']]
            return
        if action == 'c':
            letter['closed'] = clock.now()
        elif action in ('y', 'yes'):
            letter['answered'] = clock.now()
        elif len(letter['matches']) > letter.get('reviewed', 0) and prompts.ask('Dismiss current alerts and keep waiting? (y/N)').lower() in ('yes', 'y'):
            letter['reviewed'] = len(letter['matches'])
        return
    print('\nCopy into the official form or use your mail app. Keep the reference in the subject if possible.')
    action = prompts.ask('Y. Open mail app and add the verified address   C. Close draft   Enter to skip').lower()
    if action == 'c':
        letter['closed'] = clock.now()
        return
    if action in ('y', 'yes'):
        body = letter['body'].replace('\n', '\r\n')
        link = 'mailto:?subject=' + quote(letter['subject'], safe='') + '&body=' + quote(body, safe='')
        if len(link) > 2000 or not webbrowser.open(link):
            print('Could not open a mail app. Copy the text above.')
    if prompts.ask('Already sent or submitted this letter? (y/N)').lower() in ('y', 'yes'):
        letter['sent'] = clock.now()


def record(profile: Profile, letter: dict[str, Any], before: dict[str, Any] | None = None) -> None:
    # Keep mailbox matches and other work completed while the letter was open.
    with storage.one_at_a_time():
        state = storage.load()
        if profile != state.get('profile'):
            raise errors.Oops('Your profile changed. Open advocate again before saving this letter.')
        letters = state.setdefault('advocacy', {})
        if before is None:
            letters[letter['ref']] = letter
        else:
            saved = letters.get(letter['ref'])
            fields = ('sent', 'answered', 'closed', 'reviewed', 'notes', 'message_id', 'remind')
            if not saved or any(saved.get(field) != before.get(field) for field in fields):
                raise errors.Oops('This letter changed in another session. Reopen it to review its status.')
            for field in fields:
                if field in letter:
                    saved[field] = letter[field]
        storage.save(state)


def find_office(profile: Profile, data: dict[str, Any], federal: bool = False) -> str:
    code = civic.region(profile)
    try:
        matches = []
        if federal and code.startswith('US-'):
            state = code[3:]
            district = prompts.ask('US House district number (Enter for senators only)')
            seats = {'upper': coverage.STATES[state].replace('_', ' ')}
            if district:
                seats['lower'] = state + '-' + district
            matches = civic.candidates(data, 'US', seats)
        elif code == 'AU':
            division = prompts.ask('Download the public OpenAustralia directory from GitHub? Enter your electoral division for local matching or leave blank')
            if division:
                matches = civic.australian_members(division)
        elif code == 'GB':
            postcode = prompts.ask('Send a postcode to UK Parliament? Enter it to agree, blank to cancel')
            if postcode:
                matches = [(name, 'UK Parliament') for name in civic.uk_members(postcode)]
        elif code.startswith('US-'):
            address = prompts.ask('Optional: send your address to the US Census Geocoder for districts. Enter for offline lookup')
            seats = civic.districts(address, code[3:]) if address else {}
            if not seats:
                district = prompts.ask('State legislative district or ward (blank to cancel)')
                seats = {key: district for key in ('lower', 'upper', 'legislature')}
            if code == 'US-NE' and 'upper' in seats:
                seats['legislature'] = seats.pop('upper')
            matches = civic.candidates(data, code, seats)
        elif code in ('CA', 'CA-QC'):
            matches = civic.candidates(data, 'CA', {'MP': prompts.ask('Federal riding name')})
        if matches:
            for i, (name, seat) in enumerate(matches, 1):
                print(f'{i}. {name} ({seat})')
            choice = prompts.menu_number(prompts.ask('Confirm the district and current office on the official site. Choose a number or Enter to cancel'), len(matches))
            return matches[choice - 1][0] if choice else ''
    except Exception as problem:
        if isinstance(problem, (EOFError, errors.QuitRequested)):
            raise
        print('Lookup unavailable. No address or postcode was saved.')
    print('No exact local match. Use the official directory above and N to enter an office.')
    return ''


def dashboard() -> None:
    from . import advocacy_page
    with storage.one_at_a_time():
        state = storage.load()
        person.need_profile(state)
        path = advocacy_page.write(state)
    print(path)
    if prompts.ask('Open private dashboard? (y/N)').lower() in ('y', 'yes'):
        from pathlib import Path
        webbrowser.open(Path(path).as_uri())


def do_advocate() -> None:
    language, topic = 'en', ''
    while True:
        with storage.one_at_a_time():
            state = storage.load()
        profile = person.need_profile(state)
        role, url, _ = route(profile)
        data = civic.load()
        row = civic.info(profile, data)
        items = list(state.get('advocacy', {}).values())
        print('\nPrivacy letters to representatives')
        print(row['code'], '| Coverage:', row['coverage'], '| Snapshot:', clock.day(data['generated']))
        print('Official directory:', url or row['source'])
        if row.get('directory_date'):
            print('Directory retrieved', row['directory_date'], '- check the office before sending.')
        print('F. Find representative   D. Dashboard   L. Language (' + language + ')   B. Bills and local rules   U. Updates')
        if row['code'].startswith('US-'):
            print('G. Find federal representatives')
        for number, letter in enumerate(items, 1):
            print(f"{number}. {letter['office']} ({letter['area']}) - {status(letter)}")
        choice = prompts.ask('N. New letter   I. Check FDB inbox   Number to review   Enter to return').lower()
        if not choice:
            return
        if choice == 'd':
            dashboard()
            continue
        if choice == 'l':
            selected = prompts.ask('Draft language: en, fr, de, es, pt, it').lower()
            if selected in ('en', 'fr', 'de', 'es', 'pt', 'it'):
                language = selected
            continue
        if choice == 'b':
            print(row['title'], row['source'], 'Last reviewed', row['checked'])
            print('Broker template:', row['basis'] or 'No verified local template. This does not establish that there is no law.')
            if row.get('effective'):
                print('Check commencement:', row['effective'])
            print('Candidate bills only. Verify current status before including one. Last scan:', row.get('bill_date', 'unavailable'))
            for i, bill in enumerate(row['bills'], 1):
                print(i, bill['title'], bill['source'])
            topic = ''
            if row['bills']:
                index = prompts.menu_number(prompts.ask('Include a bill in your next letter? Number or Enter for none'), len(row['bills']))
                if index:
                    bill = row['bills'][index - 1]
                    topic = bill['title'] + '\n' + bill['source']
            continue
        if choice == 'u':
            print('Daily checks during auto:', 'on' if state.get('advocacy_updates', {}).get('enabled') else 'off')
            action = prompts.ask('GitHub verified data: on, off, now or Enter to cancel').lower()
            if action in ('on', 'off', 'now'):
                with storage.one_at_a_time():
                    current = storage.load()
                    if action != 'now':
                        current.setdefault('advocacy_updates', {})['enabled'] = action == 'on'
                    if action != 'off':
                        print('\n'.join(civic.check(current, force=True)))
                    storage.save(current)
            continue
        if choice == 'i':
            from . import commands
            with storage.one_at_a_time():
                state = storage.load()
                commands.attempt(lambda: commands.do_inbox(state))
                storage.save(state)
            continue
        elif choice in ('n', 'f') or (choice == 'g' and row['code'].startswith('US-')):
            print('Check local rules and the office contact instructions. Use your own words and leave out sensitive details.')
            if url and choice == 'n':
                print('Find your ' + role + ': ' + url)
                if prompts.ask('Open the official directory? (y/N)').lower() in ('y', 'yes'):
                    webbrowser.open(url)
            elif not url:
                print('No directory configured here. Check your legislature website for the right office and permitted contact method.')
            office = find_office(profile, data, choice == 'g') if choice in ('f', 'g') else prompts.ask('Name and title of your ' + role + ' (blank to cancel)')
            if not office or not office.isprintable():
                continue
            detail = prompts.ask('How has this affected you? (optional)')
            letter = draft(profile, office, detail, language, topic, choice == 'g')
            topic = ''
            record(profile, letter)
        else:
            index = prompts.menu_number(choice, len(items))
            if not index:
                print('Choose a letter number or a listed action.')
                continue
            letter = items[index - 1]
        before = letter.copy()
        review(letter)
        if letter != before:
            record(profile, letter, before)
