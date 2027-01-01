"""Setup, command options and asynchronous command output."""

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from fuck_data_brokers import cli, coverage, errors, laws, regions

from .i18n import tr
from .profiles import name_taken
from .widgets import button, dialog, field, label, row, select, show_issue


class Wizard(QWizard):
    """Collect identity and jurisdiction before saving a profile."""

    def __init__(self, parent, create):
        """Prepare three steps without writing to the current profile."""
        super().__init__(parent)
        self.manager = parent.manager
        self.create = create
        self.protect_requested = False
        current = {} if create else parent.state.get('profile') or {}
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setWindowTitle(tr('Set up your FDB profile'))
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage)
        self.resize(620, 580)
        self.messages = []
        self.invalid = None
        self.original = current
        self.inputs = {}
        self.contact_page()
        self.region_page()
        self.review_page()
        self.currentIdChanged.connect(self.changed)
        self.setOption(QWizard.WizardOption.HaveCustomButton1)
        self.setButtonText(QWizard.WizardButton.CustomButton1, 'Language')
        self.button(QWizard.WizardButton.CustomButton1).setIcon(parent.globe.icon())
        self.customButtonClicked.connect(lambda _: self.change_language(parent))
        self.refresh_language()

    def change_language(self, window):
        """Retain all typed values, jurisdiction and the current page during setup."""
        from .preferences import choose_language

        if choose_language(window, self):
            self.refresh_language()

    def refresh_language(self):
        """Refresh captions in place so setup never needs to restart."""
        self.setWindowTitle(tr('Set up your FDB profile'))
        for i, title in enumerate(('Your contact details', 'Where do you live?', 'Check your details')):
            self.page(i).setTitle(tr(title))
        for kind, key in [
            (QWizard.WizardButton.FinishButton, 'Save profile'),
            (QWizard.WizardButton.NextButton, 'Continue'),
            (QWizard.WizardButton.BackButton, 'Back'),
            (QWizard.WizardButton.CancelButton, 'Cancel'),
        ]:
            self.setButtonText(kind, tr(key))
        for caption in self.findChildren(QLabel):
            key = caption.property('fieldKey')
            if key:
                caption.setText(tr(key))
                caption.buddy().setAccessibleName(tr(key))
        self.profile_name.setPlaceholderText(tr('Leave blank to use your email'))
        self.reply_only.setText(tr('Use my first email only for replies'))
        self.reviewed.setText(tr('I have checked my details and region'))

    def contact_page(self) -> None:
        """Collect basic identity first and reveal secondary addresses only when needed."""
        current = self.original
        first = QWizardPage()
        first.setTitle(tr('Your contact details'))
        first.setSubTitle('Step 1 of 3   ·   Profile')
        box = self.form(first)
        from fuck_data_brokers import storage

        if not current and not self.create and not storage.protection:
            box.addWidget(
                label(
                    'Regular profiles use readable local files. To encrypt your records, choose a separate workspace before entering details.',
                    'sub',
                    True,
                )
            )

            def protect():
                """Leave setup without triggering QWizard's final-page validation."""
                from .widgets import confirm

                if any(e.text() for e in (self.profile_name, *self.inputs.values())) and not confirm(
                    self,
                    'Restart setup?',
                    'Switching workspaces clears unsaved details from this form. Continue?',
                ):
                    return
                self.protect_requested = True
                self.reject()

            box.addWidget(button('Use encrypted workspace', protect))
        elif storage.protection:
            box.addWidget(label('Encrypted workspace · Files are protected on disk.', 'sub', True))
        box.addWidget(
            label(
                'Your name and email go into your request letters. Nothing is sent during setup. You can connect a mailbox later.',
                'sub',
                True,
            )
        )
        opts = self.manager.options
        name = '' if self.create or not current else opts['names'][opts['active']]
        # An empty field follows the email during setup. Pre-filling it with the
        # old address would turn that address into a fixed label after an edit.
        if name == current.get('email'):
            name = ''
        self.profile_name = field(box, 'Profile name (optional)', QLineEdit(name))
        self.profile_name.setPlaceholderText(tr('Leave blank to use your email'))
        for key, title in [
            ('name', 'Full name'),
            ('email', 'Email for replies'),
        ]:
            self.inputs[key] = field(box, title, QLineEdit(current.get(key, '')))
        self.more = QPushButton('Show other email options')
        self.more.toggled.connect(
            lambda opened: self.more.setText(
                'Hide other email options' if opened else 'Show other email options'
            )
        )
        self.more.setCheckable(True)
        self.more.setAutoDefault(False)
        box.addWidget(self.more)
        more_fields = QWidget()
        advanced = QVBoxLayout(more_fields)
        advanced.setContentsMargins(0, 4, 0, 0)
        self.inputs['email2'] = field(
            advanced,
            'Other emails brokers may know, separated by commas',
            QLineEdit(current.get('email2', '')),
        )
        self.reply_only = QCheckBox(tr('Use my first email only for replies'))
        self.reply_only.setChecked(current.get('reply_only', False))
        advanced.addWidget(self.reply_only)
        advanced.addWidget(
            label(
                'Select this if you created a new email for requests. Brokers will search for the other addresses instead.',
                'sub',
                True,
            )
        )
        box.addWidget(more_fields)
        more_fields.hide()
        self.more.toggled.connect(more_fields.setVisible)
        self.more.setChecked(bool(current.get('email2') or current.get('reply_only')))
        box.addStretch()
        self.addPage(first)

    def region_page(self) -> None:
        """Keep jurisdiction codes independent of the alphabetically sorted labels."""
        current = self.original
        second = QWizardPage()
        second.setTitle(tr('Where do you live?'))
        second.setSubTitle('Step 2 of 3   ·   Region')
        box = self.form(second)
        box.addWidget(
            label(
                'Choose where you live so FDB can select the right brokers and wording for your letters. Type the first letters to jump through the list.',
                'sub',
                True,
            )
        )
        self.place = field(box, 'Privacy region', select([]))
        self.place.addItem('Choose a region…', '')
        for code, (title, _) in sorted(laws.PLACES.items(), key=lambda x: x[1][0]):
            self.place.addItem(title, code)
        self.place.setCurrentIndex(max(0, self.place.findData(current.get('place', ''))))
        box.addWidget(label('Optional location details', 'heading'))
        box.addWidget(
            label('Add only what you want to share in requests. Leave out your street address.', 'sub', True)
        )
        for key, title in [
            ('country', 'Country or territory'),
            ('region', 'State, province or region'),
            ('city', 'City or town'),
        ]:
            self.inputs[key] = field(box, title, QLineEdit(current.get(key, '')))
        box.addStretch()
        self.addPage(second)

    def review_page(self) -> None:
        """Require fresh confirmation after returning from an earlier step."""
        last = QWizardPage()
        last.setTitle(tr('Check your details'))
        last.setSubTitle('Step 3 of 3   ·   Review')
        box = self.form(last)
        self.summary = label('', '', True)
        box.addWidget(self.summary)
        box.addWidget(
            label(
                'Changing this profile updates eligible unsent drafts. Use a separate profile for a different identity.'
                if self.original
                else 'Saving keeps your profile on this device. Next, choose a broker and preview your first request. You decide when to send it.',
                'sub',
                True,
            )
        )
        self.reviewed = QCheckBox(tr('I have checked my details and region'))
        box.addWidget(self.reviewed)
        box.addStretch()
        last.registerField('confirmed*', self.reviewed)
        self.addPage(last)

    def form(self, page: QWizardPage) -> QVBoxLayout:
        """Keep navigation and validation visible when a large font needs scrolling."""
        layout = QVBoxLayout(page)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setAccessibleName(page.title())
        contents = QWidget()
        area.setWidget(contents)
        layout.addWidget(area)
        message = label('', 'issue', True)
        message.hide()
        layout.addWidget(message)
        self.messages.append(message)
        box = QVBoxLayout(contents)
        box.setContentsMargins(4, 4, 12, 4)
        box.setSpacing(9)
        return box

    def clear_issue(self) -> None:
        """Remove previous feedback before validation or a step change."""
        if self.invalid is not None:
            self.invalid.setAccessibleDescription('')
            self.invalid = None
        for message in self.messages:
            message.hide()

    def issue(self, widget: QWidget, text: str) -> bool:
        """Show and announce a correction without opening another dialog."""
        self.invalid = widget
        show_issue(self.messages[self.currentId()], widget, text)
        return False

    def changed(self, index: int) -> None:
        """Restore the step's starting focus and refresh the final review."""
        self.clear_issue()
        if index == 0:
            self.inputs['name'].setFocus()
        elif index == 1:
            self.place.setFocus()
        elif index == 2:
            self.reviewed.setFocus()
            self.reviewed.setChecked(False)
            extra = []
            if self.reply_only.isChecked():
                extra.append('Only the additional addresses are used for lookup.')
            for key, title in (('alias_domain', 'Per-broker aliases'), ('own_domain', 'Domain-wide lookup')):
                if self.original.get(key):
                    extra.append(title + ': ' + self.original[key])
            if self.place.currentData() == 'other' and not self.inputs['country'].text().strip():
                extra.append('Regional batch requests will need a country.')
            self.summary.setText(
                '\n\n'.join(
                    [
                        'Profile   ·   '
                        + (self.profile_name.text().strip() or self.inputs['email'].text().strip()),
                        'Region   ·   ' + self.place.currentText(),
                    ]
                    + [
                        w.accessibleName().split(',')[0] + '   ·   ' + w.text().strip()
                        for w in self.inputs.values()
                        if w.text().strip()
                    ]
                    + extra
                )
            )

    def validateCurrentPage(self) -> bool:
        """Validate each step and save only when the review is confirmed."""
        self.clear_issue()
        if self.currentId() == 0:
            return self.validate_contact()
        if self.currentId() == 1:
            return self.validate_region()
        return self.currentId() == 2 and self.save_review()

    def validate_contact(self) -> bool:
        """Check profile uniqueness and reveal optional fields before focusing errors."""
        from fuck_data_brokers import person

        name = self.profile_name.text().strip() or self.inputs['email'].text().strip()
        options = self.manager.options
        if name_taken(options['names'], name, None if self.create else options['active']):
            return self.issue(self.profile_name, 'This profile name is already used. Choose another name.')
        for key in ('name', 'email', 'email2'):
            problem = person.slip(key, self.inputs[key].text().strip(), self.inputs['email'].text())
            if problem:
                if key == 'email2':
                    self.more.setChecked(True)
                return self.issue(self.inputs[key], problem)
        if self.reply_only.isChecked() and not self.inputs['email2'].text().strip(' ,'):
            self.more.setChecked(True)
            return self.issue(
                self.inputs['email2'], 'Add an email brokers know or clear the replies-only option.'
            )
        return True

    def validate_region(self) -> bool:
        """Check region and country together before generating the review."""
        place = self.place.currentData()
        if not place:
            return self.issue(self.place, 'Choose a privacy region to continue.')
        country = self.inputs['country'].text().strip()
        region = self.inputs['region'].text().strip()
        alias = regions.alias(country)
        if alias and alias != place:
            return self.issue(self.inputs['country'], 'Check that the country matches your privacy region.')
        if place in laws.US_PLACES or place in ('canada_other', 'quebec', 'eu'):
            try:
                coverage.resolve(place, country, region)
            except errors.Oops:
                return self.issue(
                    self.inputs['region'],
                    'Check that the state or province and country match the region.',
                )
        return True

    def save_review(self) -> bool:
        """Commit only after confirmation and keep the form open on a failed save."""
        if not self.reviewed.isChecked():
            return self.issue(self.reviewed, 'Confirm your details before saving.')
        fields = {key: edit.text().strip() for key, edit in self.inputs.items()}
        fields['place'] = self.place.currentData()
        fields['reply_only'] = self.reply_only.isChecked()
        try:
            self.manager.setup(self.profile_name.text(), fields, self.create)
        except (errors.Oops, OSError, ValueError) as error:
            return self.issue(self.reviewed, str(error))
        return True


# Use the CLI command definitions as the source of available flags. The result is an argument
# list for the worker. Passwords belong in its masked prompt.
def options(parent, command):
    """Collect CLI arguments for the selected action."""
    _, description, args = next(c for c in cli.COMMANDS if c[0] == command)
    if not args:
        return [command]
    win, box = dialog(parent, command.title() + ' options')
    box.addWidget(label(description, 'sub', True))
    area = QScrollArea()
    area.setWidgetResizable(True)
    contents = QWidget()
    form = QVBoxLayout(contents)
    area.setWidget(contents)
    box.addWidget(area)
    controls = []
    for flag, spec in args:
        if parent.portable and flag == '--remember':
            continue
        name = flag.lstrip('-').replace('-', ' ').capitalize()
        if spec.get('action') == 'store_true':
            widget = QCheckBox(name)
            form.addWidget(widget)
        elif 'choices' in spec:
            widget = field(form, name, select([''] + [str(s) for s in spec['choices'] if s]))
        else:
            widget = field(form, name, QLineEdit())
            widget.setPlaceholderText(str(spec.get('default') or spec.get('metavar') or ''))
        if spec.get('help'):
            form.addWidget(label(spec['help'], 'sub', True))
        controls.append((flag, spec, widget))
    form.addStretch()
    box.addLayout(row(None, button('Cancel', win.reject), button('Continue', win.accept, True)))
    win.resize(590, 520)
    if win.exec() != QDialog.DialogCode.Accepted:
        return []
    result = [command]
    for flag, spec, widget in controls:
        if isinstance(widget, QCheckBox):
            if widget.isChecked():
                result.append(flag)
        else:
            value = widget.currentText() if hasattr(widget, 'currentText') else widget.text()
            if not value and not flag.startswith('--') and spec.get('nargs') not in ('?', '*'):
                raise errors.Oops('Enter a value for ' + flag + '.')
            if value:
                if value.startswith('-') and value != '-':
                    raise errors.Oops(
                        'Use the option controls instead of entering command switches in a text field.'
                    )
                if flag.startswith('--'):
                    result.append(flag)
                if spec.get('nargs') == 2:
                    pair = value.split(maxsplit=1)
                    if len(pair) != 2:
                        raise errors.Oops('Enter both a reference and a broker case number.')
                    result.extend(pair)
                else:
                    result.extend(value.split() if spec.get('nargs') == '+' else [value])
    return result
