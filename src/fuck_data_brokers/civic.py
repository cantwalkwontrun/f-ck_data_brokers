"""Public directories and reviewed regional data. Never send a profile with a feed request."""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
from datetime import date
from typing import Any
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree

from . import clock, coverage, errors, laws, storage
from .shapes import Profile, State


REPO = 'gary23w/f-ck_data_brokers'
FEED = 'https://github.com/' + REPO + '/releases/download/advocacy-data/advocacy.json'
LIMIT = 8_000_000
EU = coverage.EEA - {'NO', 'IS', 'LI'}
MEPS = 'https://www.europarl.europa.eu/meps/en/full-list/all'
SOURCES = {
    'US': 'https://www.usa.gov/elected-officials',
    'GB': 'https://members.parliament.uk/FindYourMP',
    'CA': 'https://www.ourcommons.ca/members/en',
    'AU': 'https://www.aph.gov.au/Senators_and_Members',
    'EU': MEPS,
}


def region(profile: Profile) -> str:
    try:
        return coverage.market(profile)
    except errors.Oops:
        return 'unknown'


def get(url: str, headers: dict[str, str] | None = None) -> bytes:
    request = urllib.request.Request(url)
    for key, value in (headers or {}).items():
        request.add_unredirected_header(key, value)
    with urllib.request.urlopen(request, timeout=12) as result:
        raw = result.read(LIMIT + 1)
        if len(raw) > LIMIT or not result.geturl().startswith('https://'):
            raise ValueError('Invalid response.')
        return raw


def clean(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 600:
        raise ValueError('Invalid public data.')
    return value.strip()


def us_members(code: str) -> list[list[str]]:
    if code not in coverage.STATES and code != 'US':
        raise ValueError('Choose a US state.')
    raw = get('https://data.openstates.org/people/current/' + code.lower() + '.csv')
    rows = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    return [[clean(row['current_chamber']), clean(row['current_district']), clean(row['name'])]
            for row in rows if row['current_district'] and row['current_chamber']]


def australian_members(division: str) -> list[tuple[str, str]]:
    # The full public list is fetched. The electoral division is matched here.
    raw = get('https://raw.githubusercontent.com/openaustralia/openaustralia-parser/main/data/representatives.csv')
    rows = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    return [(clean(row['name']) + ' MP', clean(row['Division'])) for row in rows
            if row['reason'] == 'still_in_office' and not row['Date ceased to be a Member']
            and row['Division'].casefold() == division.casefold()]


def canadian_members() -> list[list[str]]:
    raw = get('https://www.ourcommons.ca/Members/en/search/XML')
    if b'<!DOCTYPE' in raw.upper():
        raise ValueError('Unexpected XML.')
    return [['MP', clean(row.findtext('ConstituencyName') or ''),
             clean(' '.join(row.findtext(key) or '' for key in ('PersonOfficialFirstName', 'PersonOfficialLastName')))]
            for row in ElementTree.fromstring(raw)]


def districts(address: str, state: str) -> dict[str, str]:
    query = urlencode(dict(address=address, benchmark='Public_AR_Current', vintage='Current_Current', format='json'))
    result = json.loads(get('https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress?' + query))
    matches = result['result']['addressMatches']
    if len(matches) != 1:
        return {}
    geo = matches[0]['geographies']
    if len(geo['States']) != 1 or geo['States'][0]['STUSAB'] != state:
        return {}
    found = {}
    for key, rows in geo.items():
        if 'State Legislative Districts - ' in key and len(rows) == 1:
            chamber = key.split()[-1].lower()
            if chamber in found:
                return {}
            found[chamber] = clean(rows[0]['BASENAME'])
    return found


def uk_members(postcode: str) -> list[str]:
    if not re.fullmatch(r'[A-Za-z0-9 ]{5,9}', postcode):
        return []
    query = urlencode({'searchText': postcode})
    rows = json.loads(get('https://members-api.parliament.uk/api/Location/Constituency/Search?' + query))['items']
    return [clean(row['value']['currentRepresentation']['member']['value']['nameDisplayAs']) + ' MP'
            for row in rows if not row['value']['endDate'] and row['value'].get('currentRepresentation')]


def candidates(data: dict[str, Any], code: str, seats: dict[str, str]) -> list[tuple[str, str]]:
    matches = []
    for chamber, seat, name in data.get('members', {}).get(code, []):
        if seats.get(chamber, '').casefold() == seat.casefold():
            title = {'lower': 'Representative ', 'upper': 'Senator '}.get(chamber, '')
            matches.append((title + name + (' MP' if chamber == 'MP' else ''), chamber + ' ' + seat))
    return matches


def validate(data: dict[str, Any]) -> dict[str, Any]:
    if data['schema'] != 1 or type(data['generated']) is not int or not 0 < data['generated'] <= clock.now() + clock.DAY:
        raise ValueError('Unsupported regional file.')
    if not all(code in data['regions'] for code in ('unknown', 'GB', 'CA', 'AU')):
        raise ValueError('Incomplete regional file.')
    for code, row in data['regions'].items():
        clean(code)
        if row['coverage'] not in ('unverified', 'limited', 'comprehensive', 'no comprehensive law', 'pending', 'awaiting commencement'):
            raise ValueError('Unknown coverage.')
        date.fromisoformat(row['checked'])
        for field in ('directory_date', 'bill_date'):
            if field in row:
                date.fromisoformat(row[field])
        if row.get('effective'):
            date.fromisoformat(row['effective'])
        for item in [row] + row['bills']:
            clean(item['title'])
            link = urlsplit(clean(item['source']))
            if link.scheme != 'https' or not link.hostname or link.username is not None:
                raise ValueError('Invalid source.')
    for code, members in data['members'].items():
        clean(code)
        for chamber, seat, name in members:
            clean(chamber)
            clean(seat)
            clean(name)
    if not data['members'].get('US'):
        raise ValueError('Missing federal directory.')
    if not data['members'].get('CA'):
        raise ValueError('Missing Canadian directory.')
    if not all('US-' + key in data['regions'] and data['members'].get('US-' + key) for key in coverage.STATES):
        raise ValueError('Missing state.')
    return data


def load() -> dict[str, Any]:
    bundled = storage.DATA / 'advocacy.json'
    shipped = validate(json.loads(bundled.read_bytes()))
    cache = storage.record_file('advocacy.json')
    if cache.exists():
        try:
            local = validate(json.loads(cache.read_bytes()))
            if local['generated'] > shipped['generated']:
                return local
        except (ValueError, TypeError, KeyError, AttributeError, OSError):
            pass
    return shipped


def refresh() -> str:
    gh = shutil.which('gh')
    if not gh:
        raise errors.Oops('Install GitHub CLI to verify updates. Local data still works.')
    raw = get(FEED)
    with tempfile.TemporaryDirectory(dir=storage.home()) as folder:
        from pathlib import Path
        path = Path(folder) / 'advocacy.json'
        path.write_bytes(raw)
        result = subprocess.run([gh, 'attestation', 'verify', str(path), '--repo', REPO, '--source-ref', 'refs/heads/main',
                                 '--signer-workflow', REPO + '/.github/workflows/advocacy.yml', '--deny-self-hosted-runners'],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
        if result.returncode:
            raise errors.Oops('GitHub could not verify the regional file. Check gh auth status.')
    fresh = validate(json.loads(raw))
    old = load()
    if fresh['generated'] <= old['generated']:
        return 'No newer verified regional file.'
    if any(len(fresh['members'].get(code, [])) < 0.8 * len(rows) for code, rows in old['members'].items()):
        raise ValueError('Incomplete directory.')
    with storage.private_output(storage.record_file('advocacy.json')) as output:
        output.write(raw)
    return 'Regional data refreshed.'


def info(profile: Profile, data: dict[str, Any]) -> dict[str, Any]:
    code = region(profile)
    row = data['regions'].get(code) or data['regions'].get(code.split('-')[0]) or data['regions']['unknown']
    law = laws.applicable(laws.PLACES.get(profile.get('place', ''), ('', 'policy'))[1])
    basis = laws.LAW_NAME.get(law, '') if law not in ('policy', 'us_other') else ''
    if law == 'dpdp' and clock.day(clock.now()) < '2027-05-13':
        basis = ''
    return dict(row, code=code, basis=basis)


def check(state: State, force: bool = False) -> list[str]:
    prefs = state.get('advocacy_updates', {})
    if not force and (not prefs.get('enabled') or clock.now() - prefs.get('attempt', 0) < clock.DAY):
        return []
    state['advocacy_updates'] = prefs
    prefs['attempt'] = clock.now()
    notes = []
    try:
        notes.append(refresh())
    except Exception:
        notes.append('No verified update available. Keeping local data. Check the advocacy release and GitHub CLI sign-in.')
    row = info(state['profile'], load())
    comparison = {key: value for key, value in row.items() if key not in ('bill_date', 'directory_date', 'checked')}
    if prefs.get('last') != comparison:
        notes.append('Review regional sources and bill updates in advocate for ' + row['code'] + '.')
        prefs['last'] = comparison
    if row.get('effective') and row['effective'] <= clock.day(clock.now()) and prefs.get('due') != [row['code'], row['effective']]:
        notes.append('An effective date has arrived. Check the official source before relying on it.')
        prefs['due'] = [row['code'], row['effective']]
    return notes
