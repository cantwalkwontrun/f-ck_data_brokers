"""Lifecycle and prompt protocol for one isolated FDB operation."""

import json
import os
import secrets
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment
from PySide6.QtWidgets import QDialog, QLineEdit, QVBoxLayout

from .system import ROOT
from .widgets import button, confirm, label, row, text_view


class Session(QDialog):
    """Manage one child process and its interactive prompt stream."""

    def __init__(self, parent, args):
        """Set up isolated process channels before starting the worker."""
        if parent.demo:
            raise RuntimeError('Demo mode cannot start a worker.')
        super().__init__(parent)
        self.setWindowTitle(
            'Mailbox connection test' if args[0] == 'desktop-mail-check' else 'FDB  /  ' + args[0]
        )
        self.resize(760, 530)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(22, 22, 22, 22)
        self.status = label('Working…', 'heading')
        self.box.addWidget(self.status)
        self.view = text_view('Activity and results')
        self.box.addWidget(self.view)
        self.prompt = label('', '', True)
        self.box.addWidget(self.prompt)
        self.answer = QLineEdit()
        self.answer.returnPressed.connect(self.submit)
        self.next = button('Continue', self.submit, True)
        self.close_btn = button('Cancel', self.reject)
        self.box.addLayout(row(self.answer, self.next, self.close_btn))
        self.answer.hide()
        self.next.hide()
        self.buffer = b''
        self.stopping = False
        self.success = False
        self.protocol_error = False
        # Only lines carrying this per-job prefix can open an input field. Keep the framing in
        # sync with runner.ask().
        self.marker = b'\x1e' + secrets.token_hex(16).encode()
        self.process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert('FDBUI_PROMPT', self.marker[1:].decode())
        env.insert('PYTHONPATH', str(ROOT / 'src'))
        env.insert('PYTHONUTF8', '1')
        env.insert('PYTHONDONTWRITEBYTECODE', '1')
        if parent.portable:
            for key in env.keys():
                if key.startswith('FDB_') and key != 'FDB_HOME':
                    env.remove(key)
            env.insert('FDB_PORTABLE', '1')
        from fuck_data_brokers import storage

        self.awaiting_key = storage.protection is not None
        env.remove('FDBUI_PROTECTED')
        if storage.protection:
            env.insert('FDBUI_PROTECTED', str(storage.protection.root))
        env.insert('PYINSTALLER_RESET_ENVIRONMENT', '1')
        self.process.setProcessEnvironment(env)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.consume)
        self.process.finished.connect(self.worker_finished)
        self.process.errorOccurred.connect(self.failed)
        exe = sys.executable
        if os.path.basename(exe).lower() == 'pythonw.exe':
            exe = os.path.join(os.path.dirname(exe), 'python.exe')
        if getattr(sys, 'frozen', False):
            self.process.start(os.path.join(os.path.dirname(exe), 'FDB Worker.exe'), args)
        else:
            self.process.start(exe, ['-u', '-m', 'desktop.runner', *args])

    def failed(self, reason: QProcess.ProcessError) -> None:
        """Report launch failures that cannot emit a finished signal."""
        if reason == QProcess.ProcessError.FailedToStart:
            self.view.appendPlainText(self.process.errorString())
            self.worker_finished(1)

    def consume(self) -> None:
        """Parse complete output lines and retain partial UTF-8 input."""
        # QProcess can split a UTF-8 character or a prompt across reads. Decode complete lines
        # only and leave the final fragment for worker_finished().
        self.buffer += self.process.readAllStandardOutput().data()
        lines = self.buffer.split(b'\n')
        self.buffer = lines.pop()
        for raw in lines:
            # An older worker must never interpret a workspace key as a normal prompt answer.
            if getattr(self, 'awaiting_key', False):
                from fuck_data_brokers import storage

                if raw.rstrip(b'\r') == self.marker + b'key-v1' and storage.protection:
                    self.awaiting_key = False
                    self.process.write(storage.protection.key.hex().encode() + b'\n')
                else:
                    self.protocol_error = True
                    self.process.closeWriteChannel()
                    self.view.appendPlainText('Protected worker unavailable. Check the installed build.')
                continue
            if raw.startswith(self.marker):
                try:
                    prompt = json.loads(raw[len(self.marker) :])
                    if not (
                        isinstance(prompt, list)
                        and len(prompt) == 2
                        and isinstance(prompt[0], str)
                        and isinstance(prompt[1], bool)
                    ):
                        raise ValueError('Unexpected prompt fields')
                    question, password = prompt
                except ValueError:
                    self.protocol_error = True
                    self.process.closeWriteChannel()
                    self.view.appendPlainText('Worker sent an invalid prompt. Stopping input.')
                    continue
                self.prompt.setText(question)
                self.answer.setAccessibleName(question)
                self.answer.setEchoMode(
                    QLineEdit.EchoMode.Password if password else QLineEdit.EchoMode.Normal
                )
                self.answer.show()
                self.next.show()
                self.status.setText('Your input is needed')
                self.answer.setFocus()
            else:
                self.view.appendPlainText(raw.decode('utf8', 'replace').rstrip('\r'))

    def submit(self) -> None:
        """Write one answer to stdin and clear the input control."""
        if self.answer.isHidden():
            return
        if '\n' in self.answer.text() or '\r' in self.answer.text():
            self.status.setText('Enter one line at a time')
            return
        self.process.write((self.answer.text() + '\n').encode())
        self.answer.clear()
        self.answer.hide()
        self.next.hide()
        self.prompt.clear()
        self.status.setText('Working…')

    def worker_finished(self, code: int, status: QProcess.ExitStatus = QProcess.ExitStatus.NormalExit):
        """Drain final output before deciding whether the command succeeded."""
        self.consume()
        self.success = (
            not self.protocol_error
            and not self.stopping
            and code == 0
            and status == QProcess.ExitStatus.NormalExit
        )
        if self.buffer:
            self.view.appendPlainText(self.buffer.decode('utf8', 'replace'))
        self.status.setText('Completed' if self.success else 'Stopped. Review the message below')
        self.answer.hide()
        self.next.hide()
        self.prompt.clear()
        self.close_btn.setText('Close')
        self.close_btn.setAccessibleName('Close')
        self.close_btn.setFocus()
        if self.stopping:
            super().reject()

    def reject(self) -> None:
        """Close input gracefully or confirm interruption of an active job."""
        if self.process.state() != QProcess.ProcessState.NotRunning:
            if not self.answer.isHidden():
                # At an input prompt, EOF gives the CLI a chance to unwind and release its locks
                # before considering a forced stop.
                self.process.closeWriteChannel()
                self.answer.hide()
                self.next.hide()
                return
            if not confirm(
                self,
                'Interrupt operation?',
                'Stopping a running operation may leave partial results. If sending mail, check your Sent folder before retrying.',
            ):
                return
            if self.process.state() != QProcess.ProcessState.NotRunning:
                self.stopping = True
                self.close_btn.setEnabled(False)
                self.process.kill()
                return
        super().reject()
