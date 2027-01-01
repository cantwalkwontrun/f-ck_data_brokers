"""Build public reference data only. Never read a user's profile or mail."""

import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from fuck_data_brokers import civic, clock, coverage  # noqa: E402


def uk():
    bills = {}
    for term in ('Data Protection', 'Privacy', 'Data Broker'):
        query = urlencode(dict(SearchTerm=term, SortOrder='DateUpdatedDescending', Take=25))
        for item in json.loads(civic.get('https://bills-api.parliament.uk/api/v1/Bills?' + query))['items']:
            if item['lastUpdate'][:10] >= clock.day(clock.now() - 730 * clock.DAY):
                stage = (item.get('currentStage') or {}).get('description') or 'See Parliament'
                bills[item['billId']] = dict(title=item['shortTitle'] + ' · ' + stage + ' · ' + item['lastUpdate'][:10],
                                             source='https://bills.parliament.uk/bills/' + str(item['billId']))
    return list(bills.values())


def canada():
    bills = []
    for item in json.loads(civic.get('https://www.parl.ca/legisinfo/en/bills/json')):
        title = item['ShortTitleEn'] or item['LongTitleEn']
        if re.search(r'privacy|data broker|personal information|data protection', title, re.I):
            url = 'https://www.parl.ca/legisinfo/en/bill/{}-{}/{}'.format(item['ParliamentNumber'], item['SessionNumber'], item['NumberCode'].lower())
            bills.append(dict(title=item['NumberCode'] + ' · ' + title[:400] + ' · ' + item['StatusNameEn'], source=url))
    return bills


def us(key, regions):
    for term in ('data broker', 'consumer privacy', 'personal data'):
        page = 1
        while True:
            query = urlencode(dict(q=term, updated_since=clock.day(clock.now() - 30 * clock.DAY), page=page, per_page=50))
            result = json.loads(civic.get('https://v3.openstates.org/bills?' + query, {'X-API-KEY': key}))
            for bill in result['results']:
                code = 'US-' + bill['jurisdiction']['id'].split('/state:')[-1].split('/')[0].upper()
                if code in regions:
                    entries = regions[code]['bills']
                    source = bill['openstates_url']
                    entries[:] = [entry for entry in entries if entry['source'] != source]
                    entries.append(dict(title=bill['identifier'] + ' · ' + ' '.join(bill['title'].split())[:380] + ' · ' + ' '.join((bill.get('latest_action_description') or '').split())[:120] + ' · ' + bill['updated_at'][:10], source=source))
            time.sleep(7)
            if page >= result['pagination']['max_page']:
                break
            page += 1


def build():
    path = ROOT / 'src/fuck_data_brokers/data/advocacy.json'
    data = json.loads(path.read_text('utf8')) if path.exists() else dict(schema=1, members={}, regions={})
    regions = data['regions']
    sources = dict(civic.SOURCES, unknown='https://www.ipu.org/national-parliaments')
    sources.update({'US-' + code: sources['US'] for code in coverage.STATES})
    sources.update({code: civic.MEPS for code in civic.EU})
    sources.update({'US-DC': 'https://dccouncil.gov/councilmembers/',
                    'US-CA': 'https://cppa.ca.gov/data_broker_registry/',
                    'US-OR': 'https://dfr.oregon.gov/business/licensing/data-broker-registry/Pages/index.aspx',
                    'US-TX': 'https://www.sos.texas.gov/resource-hub/faq-library?department=Business&journey=data_brokers'})
    for code, link in sources.items():
        regions.setdefault(code, dict(coverage='unverified', title='Official directory or program', source=link, checked='2027-01-01', bills=[]))
    reviews = json.loads((ROOT / 'docs/advocacy-regions.json').read_text('utf8'))
    for code in civic.EU:
        reviews.setdefault(code, reviews['EU'])
    for code, review in reviews.items():
        regions.setdefault(code, dict(bills=[])).update(review)
    if '--weekly' in sys.argv:
        def members(code):
            try:
                return civic.us_members(code) if code != 'CA-MP' else civic.canadian_members()
            except Exception as exc:
                print('Directory unavailable', code, type(exc).__name__)
                return []
        codes = list(coverage.STATES) + ['CA-MP', 'US']
        with ThreadPoolExecutor(max_workers=5) as pool:
            for code, rows in zip(codes, pool.map(members, codes)):
                target = {'CA-MP': 'CA', 'US': 'US'}.get(code, 'US-' + code)
                if rows and len(rows) >= 0.8 * len(data['members'].get(target, [])):
                    data['members'][target] = rows
                    regions[target]['directory_date'] = clock.day(clock.now())
                elif target in data['members']:
                    raise ValueError('Incomplete roster for ' + target)
    for code, source in [('GB', uk), ('CA', canada)]:
        regions[code]['bills'] = source()
        regions[code]['bill_date'] = clock.day(clock.now())
    if os.getenv('OPENSTATES_KEY'):
        us(os.environ['OPENSTATES_KEY'], regions)
        for code in coverage.STATES:
            regions['US-' + code]['bill_date'] = clock.day(clock.now())
    data['generated'] = clock.now()
    civic.validate(data)
    translations = json.loads((path.parent / 'advocacy-letters.json').read_text('utf8'))
    for lang in ('es', 'pt', 'de', 'it', 'fr'):
        greeting, intro, question, closing = translations[lang]
        civic.clean(greeting.format(office='Office'))
        civic.clean(intro.format(area='Area'))
        civic.clean(question)
        civic.clean(closing)
    print(len(data['members']), 'directories;', sum(len(r['bills']) for r in regions.values()), 'bill matches')
    if '--audit' in sys.argv:
        for code, row in regions.items():
            if row['checked'] < clock.day(clock.now() - 90 * clock.DAY):
                print('::warning::Review regional evidence for ' + code)
        def check(url):
            try:
                civic.get(url)
            except Exception:
                print('::warning::Check public link ' + url)
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(check, set(row['source'] for row in regions.values())))
    if '--dry-run' not in sys.argv:
        path.write_bytes((json.dumps(data, ensure_ascii=False, sort_keys=True) + '\n').encode())


if __name__ == '__main__':
    build()
