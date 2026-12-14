from screens import ready, expiry
from widgets import Button, font
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QLineEdit,
    QMessageBox,
)
from PySide6.QtCore import Qt, QTimer


class Dialogs:
    def popup(self, title, a, width):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setFixedWidth(width)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        def text(value, size=12, weight=400):
            label = QLabel(dialog)
            label.setTextFormat(Qt.PlainText)
            label.setText(value)
            label.setFont(font(size, weight))
            label.setWordWrap(True)
            layout.addWidget(label)
            return label

        text(title, 16, 600)
        text(a["name"]).setStyleSheet("color:" + self.t.sub)
        return dialog, layout, text

    @staticmethod
    def alias_key(a):
        return "alias/" + (a["id"] + " " + a["name"]).encode().hex()

    def edit(self, a):
        key = self.alias_key(a)
        old = self.prefs.value(key, "")
        d, col, text = self.popup("Account name", a, 322)
        entry = QLineEdit(old, d)
        entry.setAccessibleName("Name in Realm")
        entry.setPlaceholderText(a.get("signInName") or "Account")
        entry.setFixedHeight(37)
        col.addWidget(entry)
        row = QHBoxLayout()
        col.addLayout(row)
        default = Button(
            d, entry.clear, self.t, "Default", symbol="reset", size=12, quiet=True
        )
        row.addWidget(default)
        row.addStretch()
        cancel = Button(d, d.reject, self.t, "Cancel", size=12)
        save = Button(d, d.accept, self.t, "Save", size=12, primary=True)
        for b in (cancel, save):
            b.setFixedSize(72, 31)
            row.addWidget(b)
        default.setFixedSize(80, 31)

        def change(value):
            save.setEnabled(value.strip() != old)
            default.setEnabled(bool(value))

        change(old)
        entry.textChanged.connect(change)
        entry.returnPressed.connect(save.click)
        entry.setFocus()
        if d.exec() and entry.text().strip() != old:
            self.prefs.setValue(key, entry.text().strip())
            self.draw(180)
        d.deleteLater()

    def review(self, a):
        if self.busy or not ready(a):
            return
        d, col, text = self.popup("Use one reset?", a, 304)
        count = a["banked"]
        text(
            f"Banked resets                     {count}   →   {count - 1}", 12, 500
        ).setStyleSheet("padding:10px;border-radius:9px;background:" + self.t.soft)
        if expiry(a):
            text("Expires " + expiry(a), 11)
        copy = "This resets the account’s Codex limits now. You can’t undo it."
        info = text(copy)
        row = QHBoxLayout()
        col.addLayout(row)
        row.addStretch()
        cancel = Button(d, d.reject, self.t, "Cancel", size=12)
        use = Button(d, d.accept, self.t, "Use 1 reset", size=12, primary=True)
        for b in (cancel, use):
            b.setFixedSize(94, 30)
            row.addWidget(b)
        cancel.setDefault(True)

        def valid():
            return not self.busy and any(
                ready(b)
                and all(
                    a.get(k) == b.get(k) for k in ("id", "creditID", "email", "banked")
                )
                for b in self.rows
            )

        def update():
            use.setEnabled(valid())
            info.setText(
                copy
                if valid()
                else "Account or balance changed. Check the latest balance."
            )

        timer = QTimer(d)
        timer.timeout.connect(update)
        timer.start(250)
        update()
        if d.exec() and valid():
            self.send(
                "redeem",
                id=a["id"],
                email=a["email"],
                creditID=a.get("creditID") or "",
                banked=count,
            )
        d.deleteLater()

    def remove(self, a):
        if self.busy or a["id"] in ("first", self.selected):
            return
        confirm = QMessageBox(self)
        confirm.setTextFormat(Qt.PlainText)
        confirm.setWindowTitle("Realm")
        confirm.setText("Remove account?")
        confirm.setInformativeText(
            a["name"]
            + " will disappear from Realm. Its saved profile will stay on this computer for recovery."
        )
        confirm.addButton(QMessageBox.Cancel)
        discard = confirm.addButton("Remove", QMessageBox.DestructiveRole)
        confirm.setDefaultButton(QMessageBox.Cancel)
        confirm.exec()
        if confirm.clickedButton() == discard:
            self.send("remove", id=a["id"])
        confirm.deleteLater()
