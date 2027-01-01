"""Public data, voluntary lookups, scheduled checks and private timelines."""

import json
import runpy
from pathlib import Path
from unittest import mock

from fuck_data_brokers import advocacy, advocacy_page, civic, clock, coverage, errors, prompts, storage

from .support import FdbCase


class CivicTests(FdbCase):
    def setUp(self):
        super().setUp()
        self.person()
        self.profile = self.state['profile']
        self.data = civic.load()

    def test_every_state_and_canada_have_offline_lookup(self):
        for code in ['US-' + state for state in coverage.STATES] + ['CA']:
            chamber, seat, name = self.data['members'][code][0]
            self.assertIn(name, civic.candidates(self.data, code, {chamber: seat})[0][0])
        self.assertEqual(civic.info(self.profile, self.data)['code'], 'US-CA')
        self.assertEqual(civic.info(dict(self.profile, place='us_other', region='AL'), self.data)['coverage'], 'unverified')
        self.assertEqual(civic.candidates(self.data, 'CA', {'MP': 'not a riding'}), [])

    def test_address_is_optional_and_ambiguous_answers_fail_closed(self):
        geo = {'States': [{'STUSAB': 'TX'}], '2026 State Legislative Districts - Upper': [{'BASENAME': '14'}]}
        match = {'geographies': geo}
        def result(rows):
            return json.dumps({'result': {'addressMatches': rows}}).encode()
        with mock.patch.object(civic, 'get', side_effect=[result([match]), result([match, match]), result([match])]):
            self.assertEqual(civic.districts('example', 'TX'), {'upper': '14'})
            self.assertEqual(civic.districts('example', 'TX'), {})
            self.assertEqual(civic.districts('example', 'CA'), {})
        with mock.patch.object(civic, 'get') as fetch, mock.patch.object(prompts, 'ask', side_effect=['', '', '']):
            self.assertFalse(advocacy.find_office(self.profile, self.data))
            fetch.assert_not_called()

    def test_uk_lookup_never_saves_postcode(self):
        item = {'value': {'endDate': None, 'currentRepresentation': {'member': {'value': {'nameDisplayAs': 'Example'}}}}}
        with mock.patch.object(civic, 'get', return_value=json.dumps({'items': [item]}).encode()):
            self.assertEqual(civic.uk_members('SW1A 1AA'), ['Example MP'])
        self.assertNotIn('SW1A', json.dumps(self.state))

    def test_dashboard_escapes_fields_and_refreshes(self):
        letter = advocacy.draft(self.profile, '<script>test</script>', 'A & B')
        self.state['advocacy'] = {letter['ref']: letter}
        page = Path(advocacy_page.write(self.state))
        self.assertNotIn('<script>test', page.read_text('utf8'))
        letter['notes'] = [[clock.now(), '<private>']]
        storage.save(self.state)
        text = page.read_text('utf8')
        self.assertIn('&lt;private&gt;', text)
        self.assertNotIn(self.profile['email'], text)
        self.assertNotIn('src="https:', text)

    def test_translations_and_selected_topic(self):
        for language in ('en', 'es', 'fr', 'de', 'pt', 'it'):
            letter = advocacy.draft(self.profile, 'Example', 'My experience', language, 'Test bill')
            for value in ('Example', 'My experience', 'Test bill', self.profile['name']):
                self.assertIn(value, letter['body'])
            self.assertIn(letter['ref'], letter['subject'])

    def test_inactive_checks_and_failed_verification_keep_local_data(self):
        with mock.patch.object(civic, 'refresh') as update:
            self.assertEqual(civic.check(self.state), [])
            update.assert_not_called()
        target = storage.record_file('advocacy.json')
        target.write_bytes(json.dumps(self.data).encode())
        before = target.read_bytes()
        with mock.patch.object(civic.shutil, 'which', return_value='gh'), mock.patch.object(civic, 'get', return_value=b'bad'), \
                mock.patch.object(civic.subprocess, 'run', return_value=mock.Mock(returncode=1)) as verify:
            with self.assertRaises(errors.Oops):
                civic.refresh()
            self.assertIn('--source-ref', verify.call_args.args[0])
            self.assertIn('--signer-workflow', verify.call_args.args[0])
        self.assertEqual(target.read_bytes(), before)

    def test_verified_update_and_rollback(self):
        old = self.data['generated']
        self.data['generated'] += 1
        with mock.patch.object(civic.shutil, 'which', return_value='gh'), \
                mock.patch.object(civic.subprocess, 'run', return_value=mock.Mock(returncode=0)), \
                mock.patch.object(civic, 'get', side_effect=[json.dumps(self.data).encode(), (storage.DATA / 'advocacy.json').read_bytes()]):
            self.assertIn('refreshed', civic.refresh())
            self.assertIn('No newer', civic.refresh())
        self.assertEqual(civic.load()['generated'], old + 1)

    def test_invalid_source_and_invalid_schema_rejected(self):
        self.data['regions']['GB']['source'] = 'javascript:alert(1)'
        with self.assertRaises(ValueError):
            civic.validate(self.data)
        self.data['schema'] = 2
        with self.assertRaises(ValueError):
            civic.validate(self.data)

    def test_thread_match_and_reminders(self):
        letter = advocacy.draft(self.profile, 'Example', '')
        letter['created'] -= clock.DAY * 32
        letter['sent'] = letter['created']
        self.assertTrue(advocacy.due(letter))
        letters = {letter['ref']: letter}
        result = advocacy.notice(letters, 'Automatic reply', 'id', clock.now(), '<msg@example.org>', '', {'msg@example.org': letter['ref']})
        self.assertIn('receipt', result)
        self.assertFalse(advocacy.due(letter))
        self.assertFalse(letter['answered'])
        self.assertIsNone(advocacy.notice(letters, 'Other', 'id2', clock.now()))

    def test_daily_throttle_and_effective_date(self):
        self.state['advocacy_updates'] = {'enabled': True}
        self.data['regions']['US-CA']['effective'] = '2020-01-01'
        with mock.patch.object(civic, 'load', return_value=self.data), mock.patch.object(civic, 'refresh', return_value='Checked') as update:
            self.assertIn('effective date', ' '.join(civic.check(self.state)))
            self.assertEqual(civic.check(self.state), [])
            self.assertEqual(update.call_count, 1)
            self.assertEqual(civic.check(self.state, True), ['Checked'])

    def test_maintainer_search_is_not_a_user_setting(self):
        path = Path(__file__).resolve().parents[1] / 'docs' / 'advocacy-build.py'
        build = runpy.run_path(str(path))
        bill = dict(jurisdiction={'id': 'ocd-jurisdiction/country:us/state:ca/government'}, identifier='AB 1',
                    openstates_url='https://openstates.org/example', title='Test bill', updated_at='2027-01-01')
        response = json.dumps(dict(results=[bill], pagination={'max_page': 1})).encode()
        regions = {'US-CA': {'bills': []}}
        with mock.patch.object(civic, 'get', return_value=response) as fetch, mock.patch('time.sleep'):
            build['us']('example-key', regions)
        self.assertEqual(len(regions['US-CA']['bills']), 1)
        self.assertNotIn('example-key', json.dumps(regions))
        self.assertNotIn('example-key', fetch.call_args.args[0])

    def test_federal_letters_do_not_ask_congress_to_manage_a_state_program(self):
        matches = civic.candidates(self.data, 'US', {'upper': 'california'})
        self.assertTrue(matches)
        letter = advocacy.draft(self.profile, matches[0][0], '', federal=True)
        self.assertIn('federal protections', letter['body'])
        self.assertNotIn('DROP', letter['body'])

    def test_australian_division_is_only_used_locally(self):
        roster = b'name,Division,Date ceased to be a Member,reason\nFormer,Example,2020,retired\nCurrent,Example,,still_in_office\n'
        with mock.patch.object(civic, 'get', return_value=roster) as request:
            self.assertEqual(civic.australian_members('Example'), [('Current MP', 'Example')])
            self.assertNotIn('Example', request.call_args.args[0])

    def test_new_letter_from_lookup_notes_and_dashboard(self):
        storage.save(self.state)
        chamber, seat, name = self.data['members']['US-CA'][0]
        choices = ['f', '', seat, '1', 'My concern', 'n', 'y', '1', 'n', 'Called the office', 'd', 'n', '']
        with mock.patch.object(prompts, 'ask', side_effect=choices):
            advocacy.do_advocate()
        letter, = storage.load()['advocacy'].values()
        self.assertIn(name, letter['office'])
        self.assertIn('Called the office', storage.outbox('advocacy.html').read_text('utf8'))

    def test_stale_cache_cannot_override_newer_shipped_data(self):
        old = dict(self.data, generated=self.data['generated'] - 1)
        storage.record_file('advocacy.json').write_bytes(json.dumps(old).encode())
        self.assertEqual(civic.load()['generated'], self.data['generated'])

    def test_verified_but_truncated_roster_is_not_installed(self):
        self.data['generated'] += 1
        self.data['members']['US'] = self.data['members']['US'][:1]
        with mock.patch.object(civic.shutil, 'which', return_value='gh'), \
                mock.patch.object(civic.subprocess, 'run', return_value=mock.Mock(returncode=0)), \
                mock.patch.object(civic, 'get', return_value=json.dumps(self.data).encode()):
            with self.assertRaises(ValueError):
                civic.refresh()
        self.assertFalse(storage.record_file('advocacy.json').exists())
