"""Desktop tests run with the optional Qt dependency. All data lives in temporary homes."""
import importlib.util
import os
import unittest
from unittest import mock

from .support import FdbCase


@unittest.skipUnless(importlib.util.find_spec('PySide6') and importlib.util.find_spec('desktop'), 'optional FDB Desktop')
class DesktopTests(FdbCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setProperty('bodyFont', cls.app.font().family())

    def setUp(self):
        super().setUp()
        from desktop.profiles import Profiles
        self.profiles = Profiles()
        self.fields = dict(name='Avery Exampleton', email='avery@example.com', place='california',
                           country='USA', city='Sampleville', region='CA', email2='')
        self.profiles.setup('Personal', self.fields)

    def test_profile_switching_and_drafts(self):
        from fuck_data_brokers import storage, tracker
        state = storage.load()
        request, = tracker.prepare(state, 1)
        storage.save(state)
        self.profiles.setup('Work', dict(self.fields, email='work@example.org'), True)
        self.assertEqual(storage.load()['requests'], {})
        self.assertEqual(storage.load()['profile']['email'], 'work@example.org')
        self.profiles.activate('default')
        self.assertIn(request['ref'], storage.load()['requests'])
        self.profiles.setup('Personal', dict(self.fields, name='Updated Example'))
        self.assertIn('Updated Example', storage.load()['requests'][request['ref']]['body'])

    def test_pages_navigation_and_repeated_wizard(self):
        from desktop.app import PAGES, Window
        from desktop.dialogs import Wizard
        window = Window()
        try:
            for page in PAGES:
                window.go(page)
                self.assertTrue(window.nav[page].isChecked())
            window.travel(-1)
            self.assertTrue(window.nav['Help'].isChecked())
            window.travel(1)
            self.assertTrue(window.nav['Credits'].isChecked())
            window.toggle_theme()
            window.zoom(10)
            wizard = Wizard(window, False)
            wizard.restart()
            wizard.next()
            self.assertEqual(wizard.currentId(), 1)
            wizard.next()
            self.assertEqual(wizard.currentId(), 2)
            self.assertEqual(wizard.place.currentData(), 'california')
        finally:
            window.quit()

    def test_exact_exclusion(self):
        from fuck_data_brokers import storage, roster
        state = storage.load()
        first = roster.add_broker(state, 'Example', 'privacy@example.org')
        other = roster.add_broker(state, 'Example Two', 'other@example.org')
        roster.skip_keys(state, [first])
        self.assertIn(first, state['skip'])
        self.assertNotIn(other, state['skip'])
        roster.skip_keys(state, [first], True)
        self.assertNotIn(first, state['skip'])

    def test_portable_worker(self):
        from desktop.app import Window
        from desktop.session import Session
        window = Window(True)
        try:
            with mock.patch.dict(os.environ, {'FDB_SMTP_PASS': 'example'}):
                job = Session(window, ['setup', '--mail', 'smtp', '--remember'])
                self.assertFalse(job.process.processEnvironment().contains('FDB_SMTP_PASS'))
                job.process.waitForFinished(8000)
                self.assertNotEqual(job.process.exitCode(), 0)
                self.assertIn('disabled', job.view.toPlainText())
        finally:
            window.quit()


    def test_concurrent_preferences_preserve_other_profiles(self):
        from desktop.profiles import Profiles
        first = self.profiles
        second = Profiles()
        first.setup('Second', dict(self.fields, email='new@example.org'), True)
        second.options['zoom'] = 130
        second.save()
        self.assertIn('Second', first.read()['names'].values())
        self.assertEqual(first.read()['active'], first.options['active'])
        self.assertEqual(first.read()['zoom'], 130)

    def test_failed_registry_write_restores_profile(self):
        from fuck_data_brokers import storage
        old = storage.home()
        with mock.patch.object(storage, 'private_output', side_effect=OSError('full')):
            with self.assertRaises(OSError):
                self.profiles.setup('Second', self.fields, True)
        self.assertEqual(storage.home(), old)
        self.assertNotIn('Second', self.profiles.options['names'].values())
        self.assertFalse(any((old / 'profiles').glob('*/state.json')))


    def test_filter_reuses_rows_and_removes_hidden_selection(self):
        from desktop.app import Window
        from desktop.widgets import chosen
        from PySide6.QtWidgets import QTableWidget
        from PySide6.QtCore import Qt
        from fuck_data_brokers import errors
        window = Window()
        try:
            window.go('Brokers')
            grid = window.viewport_area.widget().findChild(QTableWidget)
            grid.sortItems(1, Qt.DescendingOrder)
            grid.selectRow(0)
            key, cell = chosen(grid), grid.item(0, 0)
            window.search.setText(cell.text()[:3])
            self.assertEqual(chosen(grid), key)
            window.search.setText('a name that cannot match any company...')
            with self.assertRaises(errors.Oops):
                chosen(grid)
            window.search.clear()
            self.assertIs(grid.item(0, 0), cell)
            self.assertEqual(grid.horizontalHeader().sortIndicatorSection(), 1)
        finally:
            window.quit()

    def test_reopened_letter_keeps_milestones(self):
        from fuck_data_brokers import advocacy
        letter = dict(answered=100, sent=10, closed=0, notes=[])
        before = letter.copy()
        advocacy.reopen(letter)
        self.assertEqual(before['notes'], [])
        self.assertEqual(letter['notes'][0], [100, 'Answer confirmed'])
        self.assertEqual(letter['notes'][-1][1], 'Reopened')


    def test_zoom_and_theme_do_not_lose_search_or_selection(self):
        from desktop.app import Window
        from desktop.widgets import chosen
        from PySide6.QtWidgets import QTableWidget
        window = Window()
        try:
            window.go('Brokers')
            grid = window.viewport_area.widget().findChild(QTableWidget)
            window.search.setText(grid.item(0, 0).text()[:2])
            grid.selectRow(0)
            key, text = chosen(grid), window.search.text()
            window.zoom(10)
            window.toggle_theme()
            self.assertEqual(window.search.text(), text)
            self.assertEqual(chosen(grid), key)
            self.assertIs(grid, window.viewport_area.widget().findChild(QTableWidget))
        finally:
            window.quit()

    def test_keyboard_focus_does_not_override_selected_broker(self):
        from desktop.widgets import table, populate, chosen
        from PySide6.QtCore import QItemSelectionModel
        grid = table(['Company'], 'Example')
        populate(grid, [('one', 'First'), ('two', 'Second')])
        grid.selectRow(0)
        grid.setCurrentCell(1, 0, QItemSelectionModel.NoUpdate)
        self.assertEqual(chosen(grid), 'one')

    def test_profile_state_write_failure_retains_previous_identity(self):
        from fuck_data_brokers import storage
        with mock.patch.object(storage, 'save', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.profiles.setup('Second', self.fields, True)
        self.assertEqual(self.profiles.read()['active'], 'default')
        self.assertEqual(self.profiles.saved['active'], 'default')
        self.assertNotIn('Second', self.profiles.read()['names'].values())
        self.profiles.setup('Second', self.fields, True)

    def test_repeated_navigation_releases_old_pages_and_shortcuts(self):
        from desktop.app import Window
        from PySide6.QtCore import QCoreApplication, QEvent
        from PySide6.QtGui import QShortcut
        from shiboken6 import isValid
        win = Window()
        try:
            count = len(win.findChildren(QShortcut))
            previous = []
            for _ in range(4):
                for page in ['Brokers', 'Requests', 'Tools', 'Settings', 'Overview']:
                    previous.append(win.viewport_area.widget())
                    win.go(page)
                win.configure_shortcuts()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertFalse(any(isValid(page) for page in previous))
            self.assertEqual(len(win.findChildren(QShortcut)), count)
        finally:
            win.quit()

    def test_worker_handles_split_prompt_and_cancellation(self):
        from desktop.app import Window
        from desktop.session import Session
        from PySide6.QtCore import QProcess
        from PySide6.QtWidgets import QLineEdit
        win = Window(True)
        try:
            job = Session(win, ['advocate'])
            try:
                for _ in range(25):
                    job.process.waitForReadyRead(300)
                    if not job.answer.isHidden():
                        break
                self.assertFalse(job.answer.isHidden())
                job.answer.hide()
                job.buffer = job.marker + b'["Test'
                job.consume()
                self.assertTrue(job.answer.isHidden())
                job.buffer += b' password", true]\n'
                job.consume()
                self.assertEqual(job.answer.echoMode(), QLineEdit.Password)
                job.reject()
                if job.process.state() != QProcess.NotRunning:
                    self.assertTrue(job.process.waitForFinished(5000))
                job.reject()
                self.assertFalse(job.isVisible())
            finally:
                if job.process.state() != QProcess.NotRunning:
                    job.process.kill()
                    job.process.waitForFinished(5000)
        finally:
            win.quit()

    def test_release_filter_ignores_downgrades_and_wrong_assets(self):
        import json
        from desktop.updates import release, PROJECT
        name = 'FDB-Desktop-Portable-x64.zip'
        def item(tag):
            url = PROJECT + '/releases/download/' + tag + '/' + name
            return {'tag_name': tag, 'assets': [{'name': name, 'browser_download_url': url}]}
        with mock.patch('urllib.request.urlopen') as fetch:
            fetch.return_value.__enter__.return_value.read.return_value = json.dumps([item('v0.1.0')]).encode()
            self.assertIn('No published', release(True))
            fetch.return_value.__enter__.return_value.read.return_value = json.dumps([item('desktop-v0.2.0')]).encode()
            self.assertIn('desktop-v0.2.0', release(True))
            self.assertIn('No published', release(False))

    def test_demo_isolated_and_blocks_worker_and_external_actions(self):
        from desktop.app import PAGES, Window
        from desktop.demo import sandbox
        from desktop.preferences import switch
        from desktop.requests import mark_sent, open_report
        from desktop.session import Session
        from fuck_data_brokers import storage

        original = storage.home()
        before = storage.load()
        with sandbox():
            temporary = storage.home()
            self.assertNotEqual(temporary, original)
            win = Window(demo=True)
            try:
                for page in PAGES:
                    win.go(page)
                self.assertIn('Demo', win.windowTitle())
                with mock.patch('desktop.app.Session') as worker, mock.patch('desktop.app.QDesktopServices') as urls:
                    win.run('send')
                    win.launch('inbox')
                    win.open_path(original)
                    win.run('desktop-update')
                    writer = mock.Mock()
                    open_report(win, writer)
                    writer.assert_not_called()
                    worker.assert_not_called()
                    urls.openUrl.assert_not_called()
                with self.assertRaises(RuntimeError):
                    Session(win, ['send'])
                refs = {r['state']: r['ref'] for r in win.state['requests'].values()}
                self.assertEqual(set(refs), {'draft', 'sent', 'done'})
                mark_sent(win, refs['draft'])
                self.assertEqual(win.state['requests'][refs['draft']]['state'], 'sent')
                self.assertEqual(len(win.state['advocacy']), 1)
                from PySide6.QtWidgets import QPushButton

                self.assertEqual(win.opts['names'], {'default': 'avery@example.com'})
                win.go('Profiles')
                page = win.viewport_area.widget()
                next(b for b in page.findChildren(QPushButton) if b.text() == 'Add sample profile').click()
                self.assertEqual(len(win.opts['names']), 2)
                self.assertNotEqual(win.opts['active'], 'default')
                self.assertFalse(win.state['requests'])
                self.assertFalse(win.state.get('advocacy'))
                switch(win, 'default')
                self.assertEqual(win.state['requests'][refs['draft']]['state'], 'sent')
            finally:
                win.quit()
        self.assertFalse(temporary.exists())
        self.assertEqual(storage.home(), original)
        self.assertEqual(storage.load(), before)

    def test_demo_failure_restores_home(self):
        from desktop.demo import sandbox
        from fuck_data_brokers import storage

        original = storage.home()
        with mock.patch('desktop.demo._sample', side_effect=OSError('No space')):
            with self.assertRaises(OSError), sandbox():
                self.fail('Setup should have failed')
        self.assertEqual(storage.home(), original)

    def test_browser_preview_excludes_local_records(self):
        from desktop.preview import render
        from fuck_data_brokers import storage

        original = storage.home()
        self.profiles.setup('Private', dict(self.fields, name='Unrelated Profile'))
        html = render()
        self.assertIn('Avery Exampleton', html)
        self.assertNotIn('Unrelated Profile', html)
        self.assertNotIn(str(original), html)
        self.assertNotIn('@@', html)
        self.assertNotIn('class="brand"', html)
        self.assertIn("default-src 'none'", html)
        self.assertNotIn('<script src', html)
        self.assertEqual(storage.home(), original)

    def test_malformed_prompt_fails_closed(self):
        from desktop.session import Session

        job = mock.Mock()
        job.marker = b'prefix'
        job.buffer = b'prefix["invalid", 1]\n'
        job.process.readAllStandardOutput.return_value.data.return_value = b''
        Session.consume(job)
        self.assertTrue(job.protocol_error)
        job.process.closeWriteChannel.assert_called_once()
        job.answer.show.assert_not_called()

    def test_stale_window_cannot_overwrite_newer_state(self):
        from desktop.app import Window
        from fuck_data_brokers import storage, errors, roster

        win = Window()
        try:
            state = storage.load()
            key = roster.add_broker(state, 'Example', 'extra@example.com')
            storage.save(state)
            action = mock.Mock()
            with self.assertRaises(errors.Oops):
                win.mutate(action)
            action.assert_not_called()
            self.assertIn(key, win.state['brokers'])
        finally:
            win.quit()

    def test_setup_corrects_input_reviews_and_saves_without_mail(self):
        from desktop.app import Window
        from desktop.dialogs import Wizard
        from fuck_data_brokers import storage

        original = storage.home()
        win = Window()
        wizard = Wizard(win, True)
        try:
            wizard.restart()
            wizard.next()
            self.assertIs(wizard.invalid, wizard.inputs['name'])
            wizard.profile_name.setText('Personal')
            wizard.next()
            self.assertIn('already', wizard.profile_name.accessibleDescription())
            wizard.profile_name.setText('Second')
            wizard.inputs['name'].setText('Another Example')
            wizard.inputs['email'].setText('invalid')
            wizard.next()
            self.assertIs(wizard.invalid, wizard.inputs['email'])
            wizard.inputs['email'].setText('another@example.org')
            wizard.next()
            wizard.next()
            self.assertIs(wizard.invalid, wizard.place)
            wizard.place.setCurrentIndex(wizard.place.findData('california'))
            wizard.next()
            self.assertIn('another@example.org', wizard.summary.text())
            wizard.reviewed.setChecked(True)
            wizard.back()
            wizard.next()
            self.assertFalse(wizard.reviewed.isChecked())
            self.assertFalse(wizard.validateCurrentPage())
            self.assertEqual(storage.home(), original)
            wizard.reviewed.setChecked(True)
            self.assertTrue(wizard.validateCurrentPage())
            self.assertEqual(storage.load()['profile']['email'], 'another@example.org')
            self.assertEqual(storage.load()['requests'], {})
        finally:
            wizard.reject()
            win.manager.activate('default')
            win.quit()

    def test_theme_icons_and_keyboard_checkbox(self):
        from desktop.app import Window
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QCheckBox

        win = Window()
        try:
            win.go('Settings')
            win.show()
            for dark in (True, False):
                if win.dark != dark:
                    win.toggle_theme()
                self.assertEqual(win.mode.accessibleName(), 'Light mode' if dark else 'Dark mode')
                self.assertFalse(win.mode.icon().isNull())
                self.assertEqual(win.viewport_area.accessibleName(), 'Settings')
                box = next(w for w in win.viewport_area.findChildren(QCheckBox) if w.text() == 'High contrast')
                before = box.isChecked()
                box.setFocus()
                QTest.keyClick(box, Qt.Key.Key_Space)
                self.assertNotEqual(box.isChecked(), before)
                self.assertGreaterEqual(box.height(), 24)
        finally:
            win.quit()

    def test_action_centre_tracks_deadlines_and_unreviewed_receipts(self):
        from desktop.actions import pending
        from desktop.demo import sandbox
        from fuck_data_brokers import clock, storage

        with sandbox():
            state = storage.load()
            sent = next(r for r in state['requests'].values() if r['state'] == 'sent')
            sent['due_at'] = clock.now() - 1
            letter = next(iter(state['advocacy'].values()))
            letter.update(sent=clock.now() - 35 * clock.DAY, matches={'receipt': clock.now()})
            items = pending(state)
            self.assertEqual({i.reason for i in items[:2]}, {'Overdue', 'Possible reply'})
            self.assertFalse(letter.get('answered'))
            letter['reviewed'] = 1
            self.assertIn('Consider follow-up', [i.reason for i in pending(state)])
            letter['answered'] = clock.now()
            state['skip'] = [sent['broker']]
            self.assertTrue(all(i.reason == 'Review draft' for i in pending(state)))

    def test_exclusion_undo_restores_queue_and_rejects_stale_updates(self):
        from desktop.app import Window
        from desktop.brokers import exclude, undo
        from desktop.demo import sandbox
        from fuck_data_brokers import storage, errors

        with sandbox():
            state = storage.load()
            sent = next(r for r in state['requests'].values() if r['state'] == 'sent')
            state['mail'] = [dict(ref=sent['ref'], label='reminder', subject='Reminder', body='Sample')]
            storage.save(state)
            win = Window(demo=True)
            try:
                win.go('Brokers')
                for key in (sent['broker'], next(r['broker'] for r in state['requests'].values() if r['state']=='draft')):
                    exclude(win, key)
                    self.assertIn(key, win.state['skip'])
                    undo(win)
                    self.assertEqual(storage.load(), state)
                    self.assertIsNone(win.undo_exclusion)
                exclude(win, sent['broker'])
                changed = storage.load()
                changed['to_read'] = ['Later update']
                storage.save(changed)
                with self.assertRaises(errors.Oops):
                    undo(win)
                self.assertEqual(storage.load(), changed)
                self.assertIsNone(win.undo_exclusion)
            finally:
                win.quit()

    def test_guided_request_is_single_recipient_and_cancel_safe(self):
        from desktop.app import Window
        from desktop.brokers import choices, prepare_one
        from desktop.demo import sandbox
        from fuck_data_brokers import storage

        with sandbox():
            win = Window(demo=True)
            try:
                before = storage.load()
                available = choices(before)
                self.assertEqual(len(available), 2)
                with mock.patch('desktop.brokers.confirm', return_value=False):
                    prepare_one(win, available[0])
                self.assertEqual(storage.load(), before)
                with mock.patch('desktop.brokers.confirm', return_value=True), mock.patch('desktop.brokers.request_detail') as review:
                    prepare_one(win, available[0])
                    review.assert_called_once()
                after = storage.load()
                self.assertEqual(len(after['requests']), len(before['requests'])+1)
                self.assertEqual(choices(after), available[1:])
                self.assertEqual(before['advocacy'], after['advocacy'])
            finally:
                win.quit()

    def test_mail_check_signs_in_without_messages_or_folders(self):
        from desktop.diagnostics import check_server
        from fuck_data_brokers import storage

        profile = storage.load()['profile']
        options = dict(host='mail.example.org', user=profile['email'], implicit=True, port=465)
        with mock.patch('desktop.diagnostics.mailsettings.endpoint', return_value=options), \
                mock.patch('desktop.diagnostics.mailsettings.password', return_value='sample'), \
                mock.patch('smtplib.SMTP_SSL') as connect, mock.patch('desktop.diagnostics.inbound.reach') as reach:
            check_server(profile, 'SMTP')
            check_server(profile, 'IMAP')
            smtp = connect.return_value.__enter__.return_value
            imap = reach.return_value.__enter__.return_value
            smtp.login.assert_called_once()
            smtp.send_message.assert_not_called()
            imap.login.assert_called_once()
            imap.select.assert_not_called()
            imap.fetch.assert_not_called()

    def test_mail_check_keeps_provider_errors_private(self):
        import io
        import smtplib
        from desktop.diagnostics import diagnose
        from fuck_data_brokers import storage

        with mock.patch('desktop.diagnostics.mailsettings.load', return_value={'transport':'gmail'}), \
                mock.patch('desktop.diagnostics.cloudmail.connect') as connect, mock.patch('sys.stdout', new_callable=io.StringIO) as output:
            self.assertEqual(diagnose(), 0)
            connect.assert_called_once_with({'transport':'gmail'}, interactive=True)
            connect.side_effect = smtplib.SMTPAuthenticationError(535, b'private response')
            self.assertEqual(diagnose(), 1)
            self.assertNotIn('private response', output.getvalue())
            self.assertIn('Sign-in failed', output.getvalue())
            self.assertTrue(storage.load()['profile'])

    def test_request_grid_reflows_and_selection_meets_page(self):
        from PySide6.QtCore import QPoint, Qt
        from desktop.app import Window
        from desktop.demo import sandbox
        from desktop.widgets import ActionGrid

        with sandbox():
            win = Window(demo=True)
            try:
                win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
                win.show()
                for width, zoom in [(1280, 100), (760, 200), (1280, 100)]:
                    win.go('Overview')
                    self.app.processEvents()
                    if zoom == 100 and win.opts['zoom'] == 100:
                        self.assertEqual(win.nav['Overview'].mapTo(win, QPoint()), QPoint())
                    win.go('Requests')
                    win.resize(width, 640)
                    win.zoom(zoom - win.opts['zoom'])
                    for _ in range(4):
                        self.app.processEvents()
                    grid, = [g for g in win.findChildren(ActionGrid)
                             if g.isVisible() and len(g.buttons) == 6]
                    self.assertEqual(grid.columns, 3 if zoom == 100 else 1)
                    self.assertEqual(grid.grid.count(), 6)
                    widths = [b.width() for b in grid.buttons]
                    self.assertLessEqual(max(widths) - min(widths), 1)
                    for index, control in enumerate(grid.buttons):
                        cell = grid.grid.itemAtPosition(*divmod(index, grid.columns))
                        self.assertIs(cell.widget(), control)
                        self.assertTrue(grid.rect().contains(control.geometry()))

                    # Sample the actual rendered join, including when the rail scrolls.
                    nav = win.nav['Requests']
                    point = nav.mapTo(win, QPoint(nav.width(), nav.height() // 2))
                    self.assertEqual(point.x(), win.rail.geometry().right() + 1)
                    image = win.grab().toImage()
                    x, y = (round(v * image.devicePixelRatio()) for v in (point.x(), point.y()))
                    self.assertEqual(len({image.pixel(i, y) for i in range(x - 3, x + 3)}), 1)
            finally:
                win.quit()

    def test_shortcut_recorder_and_bundled_reading_font(self):
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtGui import QKeySequence
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QCheckBox, QKeySequenceEdit, QPushButton, QTableWidget
        from desktop.app import Window
        from desktop.demo import sandbox
        from desktop.shortcuts import bindings, DEFAULTS, problem

        self.assertEqual(bindings({}), DEFAULTS)
        for reserved in ('A', 'Ctrl+C', 'Tab', 'Alt+F4'):
            self.assertTrue(problem(QKeySequence(reserved)))
        with sandbox():
            win = Window(demo=True)
            try:
                win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
                win.show()
                win.go('Settings')
                page = win.viewport_area.widget()
                grid = page.findChild(QTableWidget)
                self.assertEqual(grid.rowCount(), len(DEFAULTS))
                font = next(c for c in page.findChildren(QCheckBox) if 'OpenDyslexic' in c.text())
                save = next(b for b in page.findChildren(QPushButton) if b.text() == 'Save preferences')
                font.click()
                save.click()
                self.app.processEvents()
                self.assertEqual(self.app.font().family(), 'OpenDyslexic')
                self.assertTrue(win.manager.read()['dyslexic'])
                font.click()
                save.click()
                self.assertNotEqual(self.app.font().family(), 'OpenDyslexic')
                grid.setCurrentCell(0, 0)
                messages = []

                def record():
                    modal = self.app.activeModalWidget()
                    if modal is None:
                        return
                    try:
                        editor = modal.findChild(QKeySequenceEdit)
                        assign = next(b for b in modal.findChildren(QPushButton) if b.text() == 'Assign')
                        QTest.keyClick(editor, Qt.Key.Key_F1)
                        assign.click()
                        messages.append(editor.accessibleDescription())
                        QTest.keyClick(editor, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier |
                                       Qt.KeyboardModifier.ShiftModifier)
                        assign.click()
                    finally:
                        if modal.isVisible():
                            modal.reject()

                QTimer.singleShot(10, record)
                QTest.keyClick(grid, Qt.Key.Key_Return)
                self.assertIn('Open Help', messages[0])
                self.assertEqual(win.manager.read()['shortcuts'], {'Back': 'Ctrl+Shift+K'})
                self.assertEqual(win.shortcuts[0].key().toString(), 'Ctrl+Shift+K')
                assigned = grid.item(0, 1).text()
                win.go('Help')
                table = win.viewport_area.widget().findChild(QTableWidget)
                self.assertEqual(table.item(0, 1).text(), assigned)
            finally:
                win.quit()

    def test_help_search_expansion_and_browser_parity(self):
        from PySide6.QtWidgets import QLabel, QPushButton
        from desktop.app import Window
        from desktop.faq import PREVIEW_COUNT, QUESTIONS
        from desktop.preview import render

        win = Window()
        try:
            win.go('Help')
            page = win.viewport_area.widget()
            search = win.search
            self.assertEqual(search.accessibleName(), 'Search help')
            more = next(b for b in page.findChildren(QPushButton) if b.text().startswith('Show all'))
            titles = {q for q, _ in QUESTIONS}
            labels = [w for w in page.findChildren(QLabel) if w.text() in titles]

            def visible():
                return [w.text() for w in labels if not w.isHidden()]

            self.assertEqual(len(visible()), PREVIEW_COUNT)
            search.setText('  REFRESH   tokens ')
            self.assertEqual(visible(), ['Where are my data and passwords stored?'])
            self.assertTrue(more.isHidden())
            search.setText('unmatched-9876')
            self.assertFalse(visible())
            self.assertTrue(any(w.text().startswith('No matching') and not w.isHidden()
                                for w in page.findChildren(QLabel)))
            search.clear()
            more.click()
            self.assertEqual(set(visible()), titles)
            search.setText('advocacy')
            search.clear()
            self.assertEqual(set(visible()), titles)
            more.click()
            self.assertEqual(len(visible()), PREVIEW_COUNT)
            html = render()
            for question in titles:
                self.assertIn(question, html)
        finally:
            win.quit()

    def test_action_icons_credits_and_demo_tools(self):
        from PySide6.QtWidgets import QPushButton, QTableWidget
        from desktop.app import Window
        from desktop.artwork import ACTION_ICONS, PATHS
        from desktop.demo import sandbox
        from desktop.widgets import ActionGrid

        self.assertFalse(set(ACTION_ICONS.values()) - set(PATHS))
        with sandbox():
            win = Window(demo=True)
            try:
                win.go('Overview')
                actions = win.viewport_area.widget().findChild(ActionGrid).buttons
                self.assertEqual(len(actions), 6)
                for control in actions:
                    self.assertFalse(control.icon().isNull())
                    self.assertEqual(control.accessibleName(), control.text())
                win.go('Help')
                next(b for b in win.viewport_area.widget().findChildren(QPushButton)
                     if b.text() == 'Credits and links').click()
                self.assertTrue(win.nav['Credits'].isChecked())
                links = win.viewport_area.widget().findChild(ActionGrid).buttons
                self.assertEqual(len(links), 8)
                self.assertTrue(all(not link.isEnabled() for link in links))
                win.go('Tools')
                page = win.viewport_area.widget()
                page.findChild(QTableWidget).selectRow(0)
                launch = next(b for b in page.findChildren(QPushButton) if b.text() == 'Open tool')
                self.assertFalse(launch.isEnabled())
            finally:
                win.quit()

    def test_startup_preference_and_portable_guard(self):
        from desktop.app import Window
        from PySide6.QtWidgets import QCheckBox, QPushButton

        with mock.patch('desktop.profiles.login') as login:
            for portable in (False, True):
                win = Window(portable=portable)
                try:
                    win.go('Settings')
                    page = win.viewport_area.widget()
                    start = page.findChild(QCheckBox, 'login')
                    save = next(b for b in page.findChildren(QPushButton) if b.text() == 'Save preferences')
                    self.assertEqual(start.isEnabled(), not portable)
                    login.reset_mock()
                    start.click()
                    save.click()
                    if portable:
                        login.assert_not_called()
                    else:
                        login.assert_called_once_with(True, win.manager.base)
                        self.assertTrue(win.manager.read()['login'])
                        save.click()
                        login.assert_called_once()
                        start.click()
                        save.click()
                        login.assert_called_with(False, win.manager.base)
                        self.assertFalse(win.manager.read()['login'])
                finally:
                    win.quit()

    def test_startup_repair_and_rollback(self):
        import json
        from desktop.profiles import Profiles

        old = self.profiles.read()
        old['login'] = True
        self.profiles.file.write_text(json.dumps(old), encoding='utf8')
        manager = Profiles()
        with mock.patch('desktop.profiles.login') as login:
            manager.save(startup=True)
            manager.save(startup=True)
            login.assert_called_once_with(True, manager.base)
            login.reset_mock()
            with mock.patch('desktop.profiles.storage.private_output', side_effect=OSError('write failed')):
                with self.assertRaises(OSError):
                    manager.save(startup=False)
            self.assertEqual(login.call_args_list, [mock.call(False, manager.base), mock.call(True, manager.base)])
            self.assertTrue(manager.read()['login'])

    @unittest.skipUnless(os.name == 'nt', 'Windows registry')
    def test_windows_login_uses_shared_home(self):
        import subprocess
        import sys
        import winreg
        from desktop.system import login

        with mock.patch.object(winreg, 'CreateKey') as create, mock.patch.object(winreg, 'SetValueEx') as write, \
                mock.patch.object(winreg, 'DeleteValue') as remove, mock.patch.object(sys, 'frozen', True, create=True):
            base = self.profiles.base / 'shared profile'
            login(True, base)
            login(False, base)
            key = create.return_value.__enter__.return_value
            write.assert_called_once_with(key, 'FDBDesktop', 0, winreg.REG_SZ,
                                          subprocess.list2cmdline([sys.executable, '--home', str(base)]))
            remove.assert_called_once_with(key, 'FDBDesktop')

    def test_tray_assets_and_minimise_choices(self):
        from desktop.app import Window
        from desktop.theme import brand

        for dark in (True, False):
            self.assertEqual({size.width() for size in brand(dark, True).availableSizes()}, {16, 20, 24, 32})
        win = Window()
        try:
            with mock.patch.object(win, 'isMinimized', return_value=True), \
                    mock.patch.object(win, 'tray_available', return_value=True) as available, \
                    mock.patch.object(win, 'hide') as hide:
                win.opts['tray'] = True
                win.hide_if_minimised()
                hide.assert_called_once()
                hide.reset_mock()
                win.opts['minimise_tray'] = False
                win.hide_if_minimised()
                hide.assert_not_called()
                available.return_value = False
                win.opts['minimise_tray'] = True
                win.hide_if_minimised()
                hide.assert_not_called()
        finally:
            win.quit()

    def test_navigation_catalogue_preserves_default_keys(self):
        from desktop.app import PAGES
        from desktop.artwork import PATHS
        from desktop.catalogue import DEFAULTS, PAGE_KEYS, RESERVED
        from desktop.preview import sample_data

        data = sample_data()
        self.assertEqual(set(PAGES), set(PAGE_KEYS))
        self.assertEqual(data['pages'], list(PAGE_KEYS))
        self.assertTrue(set(PAGES).issubset(PATHS))
        self.assertEqual(set(data['reservedKeys']), set(RESERVED))
        self.assertEqual(DEFAULTS['Action centre'], 'Ctrl+9')
        self.assertEqual(DEFAULTS['Privacy'], 'Ctrl+0')
        self.assertEqual(DEFAULTS['Credits'], '')
        assigned = [value for value in DEFAULTS.values() if value]
        self.assertEqual(len(set(assigned)), len(assigned))

    def test_mailbox_picker_uses_provider_data_without_signing_in(self):
        from desktop.app import Window
        from PySide6.QtWidgets import QComboBox, QPushButton

        win = Window()
        try:
            win.go('Settings')
            page = win.viewport_area.widget()
            providers = next(w for w in page.findChildren(QComboBox) if w.accessibleName() == 'Connection')
            configure = next(w for w in page.findChildren(QPushButton) if w.text() == 'Configure mailbox')
            with mock.patch.object(win, 'run') as run:
                for title, code in [('SMTP and IMAP', 'smtp'), ('Gmail', 'gmail'),
                                    ('Microsoft Graph', 'graph'), ('Proton Mail Bridge', 'bridge')]:
                    providers.setCurrentText(title)
                    configure.click()
                    run.assert_called_with('setup', '--mail', code)
        finally:
            win.quit()

    def test_shared_controls_preserve_table_state_and_plain_text(self):
        from desktop.widgets import filter_rows, populate, table, text_view

        grid = table(['Name'], 'Filter test')
        populate(grid, [('a', 'First'), ('b', 'Second')])
        grid.setUpdatesEnabled(False)
        filter_rows(grid, {'a'})
        self.assertFalse(grid.updatesEnabled())
        self.assertTrue(grid.isRowHidden(1))
        view = text_view('Letter', '<b>sample</b>')
        self.assertEqual(view.toPlainText(), '<b>sample</b>')
        self.assertTrue(view.isReadOnly())
        self.assertTrue(view.tabChangesFocus())
        self.assertEqual(view.accessibleName(), 'Letter')

    def test_icon_cache_keeps_theme_colours_separate(self):
        from desktop import theme

        with mock.patch.object(theme, 'QSvgRenderer', wraps=theme.QSvgRenderer) as renderer:
            for colour in ('#112233', '#112233', '#aabbcc'):
                self.assertFalse(theme.glyph('Privacy', colour).isNull())
            self.assertLessEqual(renderer.call_count, 2)
        light = theme.glyph('Privacy', '#112233').pixmap(24, 24).toImage()
        dark = theme.glyph('Privacy', '#aabbcc').pixmap(24, 24).toImage()
        self.assertNotEqual(light, dark)

    def test_profile_display_settings_survive_restart_without_changing_mail(self):
        from pathlib import Path
        from desktop.avatars import portrait, thumbnail
        from desktop.profiles import Profiles
        from fuck_data_brokers import errors, storage, tracker
        email = self.fields['email']
        self.profiles.setup('', self.fields)
        self.assertEqual(self.profiles.options['names']['default'], email)
        state = storage.load()
        tracker.prepare(state, 1)
        storage.save(state)
        before = storage.load()
        icon = Path(__file__).resolve().parents[1] / 'desktop/icons/FDB-Desktop-Dark-96px.png'
        photo = thumbnail(icon)
        self.profiles.personalise('My account', email, photo)
        self.assertEqual(storage.load(), before)
        self.assertNotIn(icon.name, self.profiles.file.read_text('utf8'))
        restarted = Profiles()
        self.assertEqual(restarted.options['names']['default'], 'My account')
        self.assertEqual(portrait(restarted.options['pictures']['default']).width(), 160)
        self.assertTrue(portrait('broken').isNull())
        with self.assertRaises(errors.Oops):
            thumbnail(restarted.file)
        restarted.personalise(' ', email, '')
        self.profiles.options['zoom'] = 120
        self.profiles.save()
        self.assertEqual(Profiles().options['pictures'], {})
        self.assertEqual(Profiles().options['names']['default'], email)

    def test_palette_contrast_in_normal_and_high_contrast_modes(self):
        """Check text and icon contrast against every surface they appear on."""
        from desktop.colours import ICON_ROLES, colours

        def luminance(hex_colour):
            # Convert sRGB channels to linear light before weighting them.
            channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
            return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722)))

        for dark in (False, True):
            for high in (False, True):
                palette = colours(dark, high)

                def check(foreground, background, minimum=4.5):
                    low, top = sorted(luminance(palette[k]) for k in (foreground, background))
                    self.assertGreaterEqual((top + .05) / (low + .05), minimum,
                                            (dark, high, foreground, background))

                for surface in ('card', 'bg', 'rail', 'wash'):
                    for role in ('ink', 'sub', 'accent'):
                        check(role, surface)
                    for role in set(ICON_ROLES.values()) | {'focus'}:
                        check(role, surface, 3)
                for role in ('draft', 'sent', 'done', 'rose'):
                    check(role, role + '_bg')
                    check(role, 'card')
                    check(role, 'wash')
                check('outline', 'card', 3)

    def test_company_icons_are_local_and_follow_sorted_keys(self):
        from desktop.logos import CompanyColumn, badge, company_host, pack
        from desktop.widgets import populate, table
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QStyleOptionViewItem
        self.assertEqual(company_host('WWW.Experian.com/privacy'), 'experian.com')
        self.assertEqual(company_host('https://risk.lexisnexis.com/'), 'lexisnexis.com')
        for invalid in ('', 'file:///example', 'https://[', 'experian.com@other.example',
                        'experian.com.evil.example', 'experian.com,another.example'):
            self.assertNotIn(company_host(invalid), pack())
        self.assertIn('experian.com', pack())
        grid = table(['Broker'], 'Sample')
        try:
            populate(grid, [('one', 'Zeta'), ('two', 'Alpha')])
            delegate = CompanyColumn(grid, {'one': 'experian.com', 'two': ''})
            grid.setItemDelegateForColumn(0, delegate)
            for order in (Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder):
                grid.sortItems(0, order)
                for i in range(2):
                    option = QStyleOptionViewItem()
                    delegate.initStyleOption(option, grid.model().index(i, 0))
                    host = 'experian.com' if option.text == 'Zeta' else ''
                    self.assertEqual(option.icon.cacheKey(), badge(host, option.text[0]).cacheKey())
        finally:
            grid.deleteLater()

    def test_browser_preview_includes_each_feature_and_style_once(self):
        """Keep the offline manifest complete without automatically exporting new files."""
        from pathlib import Path
        from desktop import preview

        web = Path(preview.__file__).parent / 'web'
        html = preview.render()
        for extension, names in [('js', preview.SCRIPTS), ('css', preview.STYLES)]:
            self.assertCountEqual(names, [path.stem for path in web.glob('*.' + extension)])
            for name in names:
                self.assertEqual(html.count('/* ' + name + '.' + extension + ' */'), 1)
        self.assertEqual(html.count('<script type="module">'), 1)
        self.assertEqual(html.count('<style>'), 1)
        self.assertLess(html.index('<meta name="darkreader-lock">'), html.index('<style>'))
        self.assertNotIn('@@', html)
        for dark in (False, True):
            for high in (False, True):
                for key, value in preview.browser_colours(dark, high).items():
                    self.assertIn('--' + key + ':' + value, html)

    def test_language_picker_retains_identity_and_setup_fields(self):
        """Change the interface from inside the wizard without restarting setup."""
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QComboBox, QPushButton
        from desktop.app import Window
        from desktop.dialogs import Wizard
        from desktop.i18n import configure_language, tr
        from desktop.profiles import Profiles

        win = Window()
        wizard = Wizard(win, False)
        wizard.inputs['name'].setText('Settings')
        original = win.state['profile'].copy()

        def choose_spanish():
            dialog = self.app.activeModalWidget()
            picker = dialog.findChild(QComboBox, 'language')
            picker.setCurrentIndex(picker.findData('es-ES'))
            dialog.findChild(QPushButton, 'primary').click()

        try:
            QTimer.singleShot(0, choose_spanish)
            wizard.change_language(win)
            self.assertEqual(wizard.inputs['name'].text(), 'Settings')
            self.assertEqual(wizard.inputs['name'].accessibleName(), 'Nombre completo')
            self.assertEqual(win.state['profile'], original)
            self.assertEqual(win.nav['Settings'].accessibleName(), 'Configuración')
            self.assertEqual(Profiles().options['language'], 'es-ES')
            self.assertEqual(tr('unknown string'), 'unknown string')
        finally:
            wizard.deleteLater()
            win.close()
            configure_language('system')

    def test_language_system_fallback_scripts_and_dates(self):
        """Display language and date sorting stay independent of user data."""
        from desktop.i18n import configure_language, language, regions, tr
        from desktop.requests import CalendarItem

        try:
            with mock.patch('desktop.i18n.system_language', return_value='ar-EG'):
                configure_language('system')
                self.assertEqual(language(), 'ar-EG')
                self.assertTrue(self.app.isRightToLeft())
            self.assertEqual(regions()['zh-Hant-TW']['pack'], 'zh-Hant')
            configure_language('fr-CA')
            self.assertFalse(self.app.isRightToLeft())
            self.assertEqual(tr('Settings'), 'Paramètres')
            configure_language('en-GB')
            self.assertLess(CalendarItem('2026-12-31'), CalendarItem('2027-01-01'))
            configure_language('unknown')
            self.assertEqual(language(), 'en')
            self.assertEqual(tr('Settings'), 'Settings')
        finally:
            configure_language('system')

    def test_protected_workspace_and_worker(self):
        """Exercise real storage, rotation, mail settings, reports and the worker pipe."""
        import json
        import subprocess
        import sys
        from pathlib import Path
        from desktop.profiles import Profiles
        from desktop.protection import unlock, FILE
        from fuck_data_brokers import errors, pages, storage, tracker

        home = storage.home()
        root = storage.private_folder(home / 'Protected')
        secret = 'fictional passphrase for tests'
        protection = unlock(root, secret, create=True)
        with self.assertRaises(errors.Oops):
            unlock(root, secret + 'x')
        with self.assertRaises(errors.Oops):
            unlock(root, secret, create=True)
        with mock.patch.dict(os.environ, FDB_HOME=str(root)), mock.patch.object(storage, 'protection', protection):
            manager = Profiles()
            manager.setup('Local test', self.fields)
            state = storage.load()
            tracker.prepare(state, 1)
            storage.save(state)
            page = Path(pages.write_send_page(state))
            with storage.private_output(storage.record_file('mail.json')) as stream:
                stream.write(b'{"sort":{"enabled":false}}')
            from fuck_data_brokers import mailsettings
            self.assertFalse(mailsettings.load()['sort']['enabled'])
            self.assertIn(b'example.com', storage.read_record(page))
            self.assertTrue(list(root.rglob('*.eml')))
            for record in [root / name for name in ['state.bak', 'state.json', 'desktop.json', 'mail.json']] + list((root / 'outbox').iterdir()):
                raw = record.read_bytes()
                self.assertTrue(raw.startswith(FILE))
                self.assertNotIn(b'Exampleton', raw)
                self.assertNotIn(b'example.com', raw)
            storage.protection = unlock(root, secret)
            self.assertEqual(storage.load(), state)
            self.assertEqual(Profiles().options['names']['default'], 'Local test')
            blob = (root / 'state.json').read_bytes()
            with self.assertRaises(errors.Oops):
                protection.decode(root / 'state.json', blob[:-1] + bytes([blob[-1] ^ 1]))
            with self.assertRaises(errors.Oops):
                protection.decode(root / 'mail.json', blob)
            worker = subprocess.run([sys.executable, '-m', 'desktop.runner', 'status'],
                                    env=dict(os.environ, FDBUI_PROTECTED=str(root)),
                                    input=protection.key.hex().encode()+b'\n', capture_output=True, timeout=25)
            self.assertEqual(worker.returncode, 0, worker.stderr)
            self.assertEqual(json.loads(worker.stdout)['requests'], 1)
            self.assertNotIn(protection.key.hex().encode(), worker.stdout + worker.stderr)
            storage.protection = None
            with self.assertRaises(errors.Oops):
                storage.load()

    def test_backup_restore_never_replaces_existing_profile(self):
        from desktop.backups import seal, unseal, restore
        from fuck_data_brokers import errors, storage

        state = storage.load()
        secret = 'test backup words only'
        archive = seal(state, secret)
        self.assertNotIn(b'example.com', archive)
        for data, password in [(archive, secret+'!'), (archive[:-1], secret)]:
            with self.assertRaises(errors.Oops):
                unseal(data, password)
        restore(self.profiles, unseal(archive, secret))
        self.assertNotEqual(self.profiles.options['active'], 'default')
        self.assertEqual(storage.load()['profile'], state['profile'])
        self.profiles.activate('default')
        self.assertEqual(storage.load(), state)

    def test_message_confirmation_requires_explicit_approval(self):
        import io
        from desktop.runner import review_message
        from fuck_data_brokers import errors, outbound

        item = dict(to='office@example.org', subject='Subject', body='Sample letter',
                    sender='other@example.org')
        message = outbound.ready_message(self.fields, item, copy=True)
        with mock.patch('sys.stdout', new_callable=io.StringIO) as output:
            with mock.patch('desktop.runner.ask', return_value=''):
                with self.assertRaises(errors.Oops):
                    review_message(message)
            self.assertIn('Bcc: avery@example.com', output.getvalue())
            self.assertIn('Sample letter', output.getvalue())
            with mock.patch('desktop.runner.ask', return_value='SEND'):
                self.assertIs(review_message(message), message)

    def test_clickable_totals_and_session_screen(self):
        from desktop.app import Window
        from desktop.demo import sandbox
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QLineEdit, QPushButton, QTableWidget

        with sandbox():
            win = Window(demo=True)
            try:
                for role, count in [('draft', 2), ('sent', 2), ('done', 1)]:
                    win.go('Overview')
                    win.viewport_area.widget().findChild(QPushButton, role).click()
                    grid = win.viewport_area.widget().findChild(QTableWidget, 'requestRows')
                    self.assertEqual(sum(not grid.isRowHidden(i) for i in range(grid.rowCount())), count)
                win.toggle_sidebar()
                self.assertTrue(win.rail.isHidden())
                win.toggle_sidebar()
                win.attention.arm(1, 'test screen only')
                def unlock():
                    modal = self.app.activeModalWidget()
                    entry = modal.findChild(QLineEdit)
                    entry.setText('test screen only')
                    entry.returnPressed.emit()
                QTimer.singleShot(0, unlock)
                win.attention.lock()
                self.assertFalse(win.attention.locked)
                self.assertFalse(win.centralWidget().isHidden())
            finally:
                win.close()
                win.deleteLater()

    def test_setup_can_exit_for_encrypted_workspace_without_final_validation(self):
        from desktop.app import Window
        from desktop.dialogs import Wizard
        from PySide6.QtWidgets import QPushButton
        from PySide6.QtCore import QTimer

        win = Window()
        win.state['profile'] = None
        setup = Wizard(win, False)
        try:
            protect = next(b for b in setup.findChildren(QPushButton)
                           if b.text() == 'Use encrypted workspace')
            QTimer.singleShot(0, protect.click)
            QTimer.singleShot(2000, setup.reject)
            self.assertEqual(setup.exec(), 0)
            self.assertTrue(setup.protect_requested)
        finally:
            setup.deleteLater()
            win.close()
            win.deleteLater()

    def test_unencrypted_restore_requires_explicit_consent(self):
        from desktop.backups import transfer

        with mock.patch('desktop.backups.confirm', return_value=False) as confirm, \
                mock.patch('desktop.backups.QFileDialog.getOpenFileName') as choose:
            transfer(mock.Mock(demo=False), importing=True)
        confirm.assert_called_once()
        choose.assert_not_called()

    def test_missing_header_never_initialises_over_existing_records(self):
        from desktop.protection import unlock
        from fuck_data_brokers import errors, storage

        root = storage.private_folder(storage.home() / 'Protected')
        previous = root / 'state.json'
        previous.write_bytes(b'example record')
        for create in (False, True):
            with self.assertRaises(errors.Oops):
                unlock(root, 'fictional example', create=create)
        self.assertEqual(previous.read_bytes(), b'example record')
        self.assertFalse((root / 'workspace.fdb').exists())

    def test_preview_pins_its_single_module(self):
        import base64
        import hashlib
        from desktop.preview import render

        html = render()
        module = html.split('<script type="module">', 1)[1].split('</script>', 1)[0]
        digest = base64.b64encode(hashlib.sha256(module.encode()).digest()).decode('ascii')
        self.assertIn("script-src 'sha256-" + digest + "'", html)
        self.assertNotIn("script-src 'unsafe-inline'", html)
        self.assertIn("connect-src 'none'", html)

    @unittest.skipUnless(os.name == 'nt', 'Windows startup registration')
    def test_windows_protected_startup_round_trip(self):
        """Exercise Windows string storage without registering a real startup task."""
        import subprocess
        import sys
        import uuid
        import winreg
        from desktop.system import login
        from fuck_data_brokers import storage

        shared = self.profiles.base / 'shared profile'
        root = shared / 'Protected'
        sandbox = 'Software\\FDBTest-' + uuid.uuid4().hex
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, sandbox):
            pass
        self.addCleanup(winreg.DeleteKey, winreg.HKEY_CURRENT_USER, sandbox)

        def isolated_key(hive, name):
            self.assertEqual(hive, winreg.HKEY_CURRENT_USER)
            self.assertEqual(name, r'Software\Microsoft\Windows\CurrentVersion\Run')
            return winreg.OpenKey(hive, sandbox, 0, winreg.KEY_SET_VALUE)

        with mock.patch.object(winreg, 'CreateKey', isolated_key), \
                mock.patch.object(sys, 'frozen', True, create=True), \
                mock.patch.object(storage, 'protection', mock.Mock(root=root)), \
                winreg.OpenKey(winreg.HKEY_CURRENT_USER, sandbox) as key:
            login(True, root)
            command, kind = winreg.QueryValueEx(key, 'FDBDesktop')
            self.assertEqual(kind, winreg.REG_SZ)
            self.assertEqual(command, subprocess.list2cmdline([sys.executable, '--home', str(shared)]))
            login(False, root)
            login(False, root)
            with self.assertRaises(FileNotFoundError):
                winreg.QueryValueEx(key, 'FDBDesktop')

    def test_workspace_passphrase_accessibility(self):
        """Inspect both fields while the real setup dialog is open, using only fake text."""
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QAccessible
        from PySide6.QtWidgets import QLineEdit
        from desktop.unlock import choose

        fields = []

        def inspect_dialog():
            dialog = self.app.activeModalWidget()
            try:
                for entry in dialog.findChildren(QLineEdit):
                    entry.setText('fictional sample')
                    interface = QAccessible.queryAccessibleInterface(entry)
                    fields.append((interface.text(QAccessible.Text.Name), interface.state().passwordEdit,
                                   interface.state().focusable, interface.text(QAccessible.Text.Value)))
            finally:
                dialog.reject()

        QTimer.singleShot(0, inspect_dialog)
        self.assertFalse(choose(self.profiles.base))
        self.assertEqual(len(fields), 2)
        self.assertEqual(len({name for name, *_ in fields}), 2)
        for name, password, focusable, value in fields:
            self.assertTrue(name and password and focusable)
            self.assertNotIn('fictional sample', value)

    def test_distinct_regional_navigation_and_choices(self):
        """Validate the effective labels, including regions using English fallback."""
        from desktop.catalogue import PAGE_KEYS
        from desktop.i18n import regions, translations

        for tag, region in regions().items():
            pack = translations().get(region['pack'], {})
            for group in (PAGE_KEYS, ('Accept', 'Cancel'), ('Yes', 'No'), ('Back', 'Next')):
                labels = [pack.get(key, key).strip().casefold() for key in group]
                self.assertTrue(all(labels), tag)
                self.assertEqual(len(set(labels)), len(group), tag)
