from datetime import datetime
import time
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QLineEdit, QScrollArea, QMenu
from widgets import (
    Gauge,
    Canvas,
    Spinner,
    LIMIT_LABELS,
    download_icon,
    limits,
    icon,
    font,
    animate,
    CENTER,
    LEFT,
    RIGHT,
    Qt,
)


def sample(name, plan, h, w):
    return dict(
        id=name,
        name=name + "@example.com",
        plan=plan,
        limits=[dict(label="5-hour", remaining=h), dict(label="Weekly", remaining=w)],
    )


SAMPLES = [
    sample("studio", "Plus", 74, 38),
    sample("marin", "Pro", 92, 81),
    sample("design", "Free", 26, 63),
]


def pct(limit):
    return str(limit["remaining"]) + "%" if limit else "—"


def reading_description(i, limit):
    return LIMIT_LABELS[i] + " remaining, " + (pct(limit) if limit else "unavailable")


def expiry(a):
    return (
        datetime.fromtimestamp(a["expiresAt"]).strftime("%b %d, %Y %H:%M")
        if a.get("expiresAt")
        else ""
    )


def detail_height(a):
    return 140 if a.get("banked") else 92


def ready(a):
    return (
        a.get("canRedeem")
        and a.get("signedIn") is not False
        and a.get("email") == a["name"]
        and not a.get("stale")
        and not a.get("loading")
        and (a.get("expiresAt") or float("inf")) > time.time()
    )


class Screens:
    def ring(self, c, x, y, s, a, cb=None, name=None, main=False):
        key = "main" if main else a["id"]
        g = Gauge(
            c,
            a,
            name or a["name"],
            self.mono,
            s,
            self.t,
            self.values.get(key) if self.motion else None,
            cb,
        )
        self.values[key] = g.amounts
        g.move(x - 3, y - 3)
        return g

    def picker(self, c, small):
        t = self.t
        mid = self.width() // 2
        w = min(404 if small else 436, self.width() - 36)
        x = mid - w // 2
        if small:
            c.button(x, 8, 32, 32, self.back, symbol="left", tip="Back (Esc)")
            c.label(x + 38, 8, 200, 32, "Settings", 18, 600)
            self.update_control = c.button(
                x + w - 181,
                9,
                135,
                30,
                self.update_clicked,
                self.update_label,
                "download" if self.update_state in ("ready", "downloading") else "reset",
                size=11,
                ico=14,
                tip="Review update" if self.update_state == "ready"
                else self.update_label if self.update_job else "Check for updates",
                quiet=True,
                disabled=self.update_job is not None,
            )
            c.button(
                x + w - 35,
                9,
                32,
                30,
                self.toggle_updates,
                symbol="autoOn" if self.update_enabled else "autoOff",
                ico=21,
                tip="Automatic updates on"
                if self.update_enabled
                else "Automatic updates off",
                quiet=not self.update_enabled,
                disabled=self.update_job is not None,
            )
            y = 54
        else:
            c.label(x, 22, w, 28, "Choose your layout", 23, 600, CENTER)
            c.label(
                x,
                56,
                w,
                16,
                "Try the sample accounts. Switch layouts anytime in Settings.",
                12,
                400,
                CENTER,
                t.sub,
            )
            y = 90
        c.box(mid - 142, y, 284, 36, t.soft, 18)
        start = mid - 139 + 140 * (not self.mono)
        slider = c.box(start, y + 3, 138, 30, t.accent, 15)
        if self.motion and self.previous_layout != self.draft:
            old = start + (140 if self.mono else -140)
            slider.slide = animate(
                slider,
                420,
                lambda k: slider.move(round(old + (start - old) * k), slider.y()),
            )
        self.previous_layout = self.draft
        for i, layout in enumerate(["Mono", "Classic"]):
            btn = c.button(
                mid - 139 + 140 * i,
                y + 3,
                138,
                30,
                lambda l=layout: self.layout_changed(l),
                layout,
                layout,
                primary=self.draft == layout,
                size=12,
                radius=15,
                ico=14,
            )
            btn.primary = False
            btn.setFont(font(12, 600))
        y += 50
        h = 228 if small else 285
        c.box(x, y, w, h, t.card, 16, t.line)
        c.label(x + 16, y + 13, 200, 22, "Sample accounts", 11, 500, LEFT, t.sub)
        if self.motion:
            c.button(
                x + w - 46,
                y + 9,
                30,
                30,
                self.pause,
                symbol="play" if self.paused else "pause",
                tip="Play preview" if self.paused else "Pause preview",
                quiet=True,
                ico=13,
            )
        a = SAMPLES[self.index]
        cy = y + (42 if small else 58)
        if not self.mono:
            cy += 7
            c.box(
                x + 16,
                cy - 6,
                w - 32,
                96 if small else 116,
                "#3b3b3e" if t.dark else "#f5f5f5",
                12,
            )
        tx = mid - 120 if self.mono else x + 31
        align = CENTER if self.mono else LEFT
        c.label(tx, cy, 240, 18, a["id"], 13 if small else 15, 600, align)
        c.label(
            tx, cy + 19, 240, 16, a["name"] + "  ·  " + a["plan"], 11, 400, align, t.sub
        )
        gy = cy + (72 if small else 92)
        s = (62 if small else 82) if self.mono else (36 if small else 50)
        if not self.mono:
            gy -= 10
        self.ring(c, (mid - s // 2 if self.mono else tx), gy - s // 2, s, a, main=True)
        for i, b in limits(a).items():
            center = (
                mid + (1 if i else -1) * w * 0.28
                if self.mono
                else mid + (100 if i else -32)
            )
            c.label(
                round(center) - 42, gy - 21, 84, 15, b["label"], 11, 400, CENTER, t.sub
            )
            c.label(
                round(center) - 42,
                gy - 6,
                84,
                31,
                pct(b),
                20 if small else 25,
                600,
                CENTER,
            )
        rh = 29 if small else 38
        ry = y + h - (22 if small else 21) - rh * (1 if self.mono else 2)
        if self.mono:
            c.box(x + 16, ry - (9 if small else 14), w - 32, 1, t.line)
        else:
            ry += 8
        col = 0
        for i, b in enumerate(SAMPLES):
            if not self.mono and i == self.index:
                continue
            bw = (w - 40) // 3 if self.mono else w - 32
            bx = x + 16 + (col * (bw + 4) if self.mono else 0)
            by = ry + (0 if self.mono else col * (rh + 3))
            col += 1
            if i == self.index:
                c.box(bx, by, bw, rh, t.active if not t.dark else "#49494c", 10)
            btn = c.button(
                bx,
                by,
                bw,
                rh,
                lambda j=i: self.sample(j, manual=True),
                tip="Preview " + b["id"],
            )
            s = 19 if small else 23
            left = bx + ((bw - 72) // 2 if self.mono else 10)
            self.ring(c, left, by + (rh - s) // 2, s, b)
            parts = [c.label(left + s + 7, by, 60, rh, b["id"], 11, 500)]
            if not self.mono:
                for j, v in limits(b).items():
                    parts.append(
                        c.label(
                            bx + bw - 126 + 49 * j, by, 44, rh, pct(v), 11, 500, RIGHT
                        )
                    )
                parts.append(
                    c.label(bx + bw - 24, by, 14, rh, "›", 14, 400, RIGHT, t.sub)
                )
            for l in parts:
                l.setAttribute(Qt.WA_TransparentForMouseEvents)
        y += h + 14
        if not small:
            c.button(
                mid - 75,
                y + 4,
                150,
                32,
                self.accept_layout,
                "Use " + self.draft + "  →",
                primary=True,
                radius=14,
            )
            return y + 58
        c.box(x, y, w, 140, t.card, 15, t.line)
        for i, (title, key, iconName, options) in enumerate(
            [
                ("Appearance", "theme", "appearance", ["system", "light", "dark"]),
                (
                    "Density",
                    "density",
                    "density",
                    ["automatic", "comfortable", "compact"],
                ),
                ("Auto-refresh", "interval", "clock", ["30", "60", "300"]),
            ]
        ):
            by = y + 7 + i * 47
            if i:
                c.box(x + 13, by - 7, w - 26, 1, t.line)
            c.label(x + 14, by + 9, 16, 16, "").setPixmap(
                icon(iconName, t.sub).pixmap(16, 16)
            )
            c.label(x + 41, by, 150, 32, title, 13, 500)
            bx = x + w - 137
            c.box(bx, by, 124, 32, t.soft, 8)
            for j, v in enumerate(options):
                label = ["30s", "1m", "5m"][j] if i == 2 else ""
                c.button(
                    bx + 3 + 40 * j,
                    by + 3,
                    38,
                    26,
                    lambda k=key, z=v: self.pref(k, z),
                    label,
                    "" if label else v,
                    tip=title + " " + (label or v),
                    primary=self.prefval(key) == v,
                    quiet=True,
                    size=11,
                    radius=6,
                    ico=15,
                )
        y += 154
        c.label(x, y, 100, 32, "Codex", 11, 500, LEFT, t.sub).setToolTip(
            self.state["connection"]
        )
        c.button(
            x + w - 116,
            y,
            32,
            32,
            self.locate,
            symbol="folder",
            tip="Choose ChatGPT application",
        )
        c.button(x + w - 74, y, 32, 32, self.logs, symbol="log", tip="Launcher Log")
        c.button(
            x + w - 32,
            y,
            32,
            32,
            lambda: self.launch(True),
            symbol="open",
            tip="Open Standard Codex",
            disabled=bool(self.busy or self.state["connection"] != "closed"),
        )
        return y + 44

    def header(self, c):
        w = self.width() - 36
        updating = self.update_state in ("downloading", "installing")
        available = self.update_state in ("ready", "failed") or updating
        launching = self.busy in ("open", "standard")
        if launching:
            Spinner(c, 30, 16, 16)
        c.button(
            18,
            8,
            40,
            32,
            self.launch,
            symbol="" if launching else "codex",
            tip="Open Codex · " + self.state["connection"],
            ico=22,
            disabled=bool(self.busy),
        )
        if self.searching:
            # Preserve the editor's selection, caret and undo stack across updates.
            if self.field is None:
                self.field = QLineEdit(c)
                self.field.textEdited.connect(self.filter)
            else:
                start = self.field.selectionStart()
                end = self.field.selectionEnd()
                cursor = self.field.cursorPosition()
                self.field.setParent(c)
                self.field.show()
                if start >= 0:
                    if cursor == start:
                        self.field.setSelection(end, start - end)
                    else:
                        self.field.setSelection(start, end - start)
            extra = 38 if available else 0
            self.field.setGeometry(64, 8, w - 126 - extra, 33)
            self.field.setPlaceholderText("Search name, email or plan")
            self.field.setTextMargins(16, 0, 24, 0)
            self.field.setAccessibleName("Search accounts by name, email or plan")
            c.label(73, 17, 15, 15, "").setPixmap(
                icon("find", self.t.sub).pixmap(15, 15)
            )
            c.button(
                w - 90 - extra,
                11,
                26,
                26,
                self.back,
                symbol="cross",
                tip="Close search",
                quiet=True,
                ico=14,
            )
            if self.field.text() != self.query:
                self.field.setText(self.query)
        else:
            multiple = len(self.rows) > 1
            b = c.button(
                64,
                8,
                110,
                32,
                self.fold,
                "Accounts",
                "down" if multiple and not self.folded else "right" if multiple else "",
                tip="Expand accounts" if self.folded else "Collapse accounts",
                size=17,
                ico=14,
                disabled=not multiple,
            )
            b.setLayoutDirection(Qt.RightToLeft)
            b.setFont(font(17, 600))
            if not multiple:
                b.setStyleSheet(
                    "color:" + self.t.ink + ";background:transparent;border:none"
                )
            c.button(
                w - 92,
                8,
                32,
                32,
                self.search,
                symbol="find",
                tip="Find accounts (Ctrl+F)",
                ico=18,
            )
        if available:
            x = w - (92 if self.searching else 130)
            installing = self.update_state == "installing"
            self.update_control = c.button(
                x, 8, 32, 32, self.toggle_update_details,
                symbol="download" if not installing else "",
                tip="Review update" if self.update_state == "ready" else self.update_label,
                ico=19, disabled=installing,
            )
            if installing:
                Spinner(c, x + 8, 16, 16)
            elif self.update_state == "failed":
                self.update_control.setIcon(icon("download", self.t.low))
            else:
                self.update_control.setIcon(download_icon(self.t, self.update_percent if updating else None))
        c.button(
            w - 54,
            8,
            32,
            32,
            self.settings,
            symbol="settings",
            tip="Settings (Ctrl+,)",
            ico=18,
        )
        c.button(
            w - 16,
            8,
            34,
            32,
            self.add,
            symbol="add",
            tip="Add account (Ctrl+N)",
            primary=True,
            radius=14,
            ico=20,
            disabled=bool(self.busy),
        )

    def update_prompt(self, c, y):
        t = self.t
        w = self.width() - 36
        state = self.update_state
        ready = state == "ready"
        failed = state == "failed"
        installing = state == "installing"
        blocked = ready and not self.safe_update()
        height = 60
        c.box(18, y, w, height, t.card, 14, t.line)
        tint = t.low if failed else t.arcs[1]
        c.label(31, y + 19, 22, 22, "").setPixmap(icon("download", tint).pixmap(22, 22))
        title = "Update failed" if failed else self.update_label
        detail = ""
        if ready:
            detail = "Realm " + self.pending_version
            if blocked:
                detail = ("Waiting for Codex to close" if self.state["connection"] != "closed"
                          else "Finishing account activity…")
        elif failed:
            detail = "Check your connection and retry."
        elif installing:
            detail = "Realm will reopen automatically."
        width = w - (250 if ready else 192 if failed else 142)
        self.update_title = c.label(62, y + (10 if detail else 20), width, 20, title, 13, 600)
        if detail:
            c.label(62, y + 30, width, 18, detail, 11, 400, LEFT, t.sub)
        if not installing:
            x = w - (182 if ready else 122 if failed else 42)
            c.button(x, y + 14, 54, 32, self.later, "Hide" if state == "downloading" else "Later",
                     size=12, quiet=True)
        if ready:
            c.button(w - 122, y + 14, 128, 32, self.restart_to_update, "Restart to Update",
                     size=12, primary=True, disabled=blocked)
        elif failed:
            c.button(w - 62, y + 14, 68, 32, self.update_clicked, "Retry", size=12, primary=True)
        return y + height + 8

    def focus_account(self, c, a, y):
        t = self.t
        w = self.width() - 36
        mid = self.width() // 2
        mono = self.mono
        balance = a.get("banked") or 0
        h = (157 if mono else 152) + (42 if mono and balance else 0)
        notice = a.get("notice") or ("Retrying automatically" if a.get("stale") else "")
        if notice:
            h += 24
        if not mono:
            c.box(18, y, w, h, t.card, 15, t.line)
        x = 18 if mono else 34
        tw = w if mono else w - 32 - (70 if balance else 0)
        align = CENTER if mono else LEFT
        name = (
            a.get("displayName")
            or self.prefs.value(self.alias_key(a), "")
            or a.get("signInName")
            or ("Account" if "@" in a["name"] else a["name"])
        )
        ny = y + (9 if mono else 14)
        label = c.label(x, ny, tw, 22, name, 18 if mono else 15, 600, align)
        if not a.get("displayName"):
            b = c.button(
                x, ny, tw, 22, lambda: self.edit(a), tip="Edit account name in Realm"
            )
            b.stackUnder(label)
            label.setAttribute(Qt.WA_TransparentForMouseEvents)
        signed = a.get("signedIn") is False
        plan = "Signed out" if signed else (a.get("plan") or "Account").capitalize()
        email = a["name"] if "@" in a["name"] else ""
        size = 12 if mono else 11
        pw = min(tw // 2, QFontMetrics(font(11, 500)).horizontalAdvance(plan) + 2)
        indicator = 16 if not signed else 0
        ew = min(
            tw - pw - indicator - 14,
            QFontMetrics(font(size)).horizontalAdvance(email) + 2,
        )
        dx = x + (tw - pw - indicator - (ew + 14 if email else 0)) // 2 if mono else x
        dy = ny + 24 if mono else ny + 25
        if email:
            c.label(dx, dy, ew, 17, email, size, 400, LEFT, t.sub).setToolTip(email)
            c.label(dx + ew, dy, 14, 17, "·", 11, 500, CENTER, t.sub)
            dx += ew + 14
        if a.get("loading") and not signed and not a.get("limits"):
            Spinner(c, dx, dy + 3, 11)
        elif not signed:
            c.box(dx, dy + 3, 11, 11, t.sub, 5)
            mark = c.label(dx, dy + 3, 11, 11, "", 9, 500, CENTER)
            mark.setPixmap(icon("tick", t.bg if mono else t.card).pixmap(8, 8))
            mark.setAccessibleName("Active account")
        c.label(
            dx + indicator, dy, pw, 17, plan, 11, 500, LEFT, t.low if signed else t.sub
        )
        gy = y + (106 if mono else 102)
        s = 84 if mono else 50
        values = limits(a)
        single = len(values) == 1
        meter = (114 if mono else 104) if single else 116
        gap = 24 if mono else 18
        ring_x = mid - s // 2 if mono else x + 3
        if single:
            ring_x = mid - (s + gap + meter) // 2
        cb = self.toggle_count if any(v.get("resetsAt") for v in values.values()) else None
        ring = self.ring(
            c,
            ring_x,
            gy - s // 2,
            s,
            a,
            cb,
            name if name != "Account" else a["name"],
            True,
        )
        if cb:
            ring.setToolTip("Show renewal times" if self.countdown else "Show countdowns")
        if not mono and not single:
            c.box(mid + 30, gy - 18, 1, 37, t.line)
        for i, v in values.items():
            if single:
                cx = ring_x + s + gap + meter // 2
            elif mono:
                cx = mid + (1 if i else -1) * (w // 4 + 26)
            else:
                cx = mid + 30 + (1 if i else -1) * (w - 90) // 4
            left = cx - meter // 2
            c.label(
                left,
                gy - 37 if mono else gy - 34,
                meter,
                17,
                LIMIT_LABELS[i],
                12,
                500,
                CENTER,
                t.sub,
            )
            color = (
                t.sub
                if a.get("stale")
                else t.low
                if v.get("remaining", 100) <= 10
                else t.ink
            )
            number = str(v.get("remaining", "—"))
            # Inter has taller figures than SF Rounded in the same metric frame.
            size = min(34, 26 + (self.width() - 440) // 10) if mono else 26
            l = c.label(left, gy - 22, meter, 44, "", size, 500, CENTER, color)
            l.setAccessibleName(reading_description(i, v))
            l.setTextFormat(Qt.RichText)
            l.setText(
                number
                + (
                    f'<span style="font-size:{round(size * 0.62)}px">%</span>'
                    if v
                    else ""
                )
            )
            reset = v.get("reset") or (
                "Loading…" if a.get("loading") else "Unavailable"
            )
            l = c.label(left, gy + 20, meter, 17, reset, 11, 400, CENTER, t.sub)
            if self.countdown and v.get("resetsAt"):
                self.timers.append((l, v["resetsAt"]))
        if balance:
            self.reset_button(
                c,
                a,
                mid - 56 if mono else x + w - 92,
                y + 161 if mono else y + 22,
                112 if mono else 60,
                str(balance)
                + ((" reset" if balance == 1 else " resets") if mono else ""),
            )
        if notice:
            c.label(18, y + h - 24, w, 18, notice, 11, 400, CENTER, t.sub)
        return y + h

    def reset_button(self, c, a, x, y, w, text):
        fill = "#48484b" if self.t.dark else "#e4e4e5"
        c.box(x, y, w, 28, fill, 8)
        c.button(
            x,
            y,
            w,
            28,
            lambda: self.review(a),
            text,
            "reset",
            tip="Review one reset for " + a["name"],
            size=12,
            ico=14,
            disabled=bool(self.busy or not ready(a)),
        )

    def context(self, button, a):
        button.setContextMenuPolicy(Qt.CustomContextMenu)

        def popup(pos):
            menu = QMenu(self)
            menu.addAction(
                "Collapse" if a["id"] in self.expanded else "Expand",
                lambda: self.expand(a),
            )
            if a["id"] != "first":
                menu.addAction("Remove Account…", lambda: self.remove(a)).setEnabled(
                    not self.busy and not a.get("loading")
                )
            menu.exec(button.mapToGlobal(pos))

        button.customContextMenuRequested.connect(popup)

    def strip(self, c, y, rows):
        width = self.width() - 36
        c.box(18, y + 12, width, 1, self.t.line)
        y += 25
        overflow = 124 * len(rows) > width
        width -= 52 if overflow else 0
        cap = min(len(rows), max(1, width // 115))
        cell = min(158, (width + 4) // cap - 4)
        self.capacity = cap
        self.offset = min(max(0, self.offset), len(rows) - cap)
        if overflow:
            for j in (-1, 1):
                c.button(
                    18 if j < 0 else self.width() - 44,
                    y,
                    26,
                    48,
                    lambda d=j: self.shift(d),
                    symbol="left" if j < 0 else "right",
                    tip="Previous accounts" if j < 0 else "More accounts",
                    disabled=self.offset == (0 if j < 0 else len(rows) - cap),
                )
        self.stripY = y
        for col, a in enumerate(rows[self.offset : self.offset + cap]):
            x = (self.width() - (cell + 4) * cap + 4) // 2 + col * (cell + 4)
            current = a["id"] == self.selected
            opened = a["id"] in self.expanded
            if current or opened:
                c.box(x, y, cell, 44, self.t.active if current else self.t.soft, 13)
            end = cell if current else cell - 23
            b = c.button(
                x, y, end, 44, lambda r=a: self.activate(r), tip=a["name"],
                disabled=bool(self.busy or a.get("signedIn") is False),
            )
            if not current:
                self.context(b, a)
                c.button(
                    x + end,
                    y + 4,
                    23,
                    36,
                    lambda r=a: self.expand(r),
                    symbol="up" if opened else "down",
                    tip="Details for " + a["name"],
                    quiet=True,
                    ico=13,
                )
            name = a["name"].split("@")[0]
            if sum(r["name"].split("@")[0] == name for r in rows) > 1:
                name = a["name"]
            title = name + ("  ✓" if current else "")
            text_width = QFontMetrics(font(12, 500)).horizontalAdvance(title)
            left = x + max(8, (end - 32 - text_width) // 2)
            self.ring(c, left, y + 10, 25, a)
            if a["id"] == self.busy:
                Spinner(c, left + 16, y + 23, 14)
            elif a.get("stale") or a.get("signedIn") is False:
                c.label(
                    left + 20, y + 23, 10, 17, "!", 12, 600, CENTER, self.t.low
                ).setAttribute(Qt.WA_TransparentForMouseEvents)
            l = c.label(
                left + 32,
                y,
                x + end - left - 34,
                44,
                title,
                12,
                500,
            )
            l.setAttribute(Qt.WA_TransparentForMouseEvents)
        return y + 48

    def row(self, c, a, y, w, rh, columns):
        t = self.t
        bank = a.get("banked") or 0
        open_ = a["id"] in self.expanded
        if open_:
            c.box(0, y, w, rh + detail_height(a), t.card, 15, t.line)
        b = c.button(
            0, y, w - 32, rh, lambda: self.activate(a), tip="Switch to " + a["name"],
            disabled=bool(self.busy or a.get("signedIn") is False),
        )
        self.context(b, a)
        self.ring(c, 10, y + (rh - 30) // 2, 30, a)
        if a["id"] == self.busy or (a.get("loading") and not a.get("limits")):
            Spinner(c, 31, y + rh // 2 + 4, 13)
        elif a.get("stale"):
            c.label(33, y + rh // 2, 14, 16, "!", 12, 600, CENTER, t.low).setAttribute(
                Qt.WA_TransparentForMouseEvents
            )
        text_width = w - 89 if open_ else min(columns.values()) - 60
        l = c.label(50, y + rh // 2 - 18, text_width, 19, a["name"], 13, 500)
        l.setAttribute(Qt.WA_TransparentForMouseEvents)
        signed = a.get("signedIn") is False
        detail = (
            "Signed out"
            if signed
            else (a.get("plan") or "Account").capitalize()
            + ("   ↺ " + str(bank) if bank and not open_ else "")
        )
        c.label(
            50,
            y + rh // 2 + 2,
            text_width,
            16,
            detail,
            11,
            400,
            LEFT,
            t.low if signed else t.sub,
        ).setAttribute(Qt.WA_TransparentForMouseEvents)
        c.button(
            w - 29,
            y + (rh - 32) // 2,
            24,
            32,
            lambda: self.expand(a),
            symbol="down" if open_ else "right",
            tip="Collapse" if open_ else "Expand",
            quiet=True,
            ico=14,
        )
        values = limits(a)
        if not open_:
            for i, v in values.items():
                value = c.label(
                    columns[i], y, 44, rh, pct(v), 12, 500, RIGHT,
                    self.reading_color(a, v),
                )
                value.setAccessibleName(reading_description(i, v))
                value.setAttribute(Qt.WA_TransparentForMouseEvents)
            return y + rh
        y += rh
        c.box(16, y, w - 32, 1, t.line)
        if a.get("limits") and not signed:
            single = len(values) == 1
            if not single:
                c.box(w // 2, y + 13, 1, 30, t.line)
            for i, v in values.items():
                left = 16 if single else 16 + i * (w // 2)
                span = w // len(values) - 32
                tint = t.arcs[i] if (self.mono or single) and v and not a.get("stale") else t.sub
                c.label(left, y + 11, 14, 14, "").setPixmap(
                    icon("calendar" if i else "clock", tint).pixmap(14, 14)
                )
                label = LIMIT_LABELS[i]
                c.label(left + 19, y + 8, span - 79, 20, label, 12, 500, LEFT, t.sub)
                value = c.label(
                    left + span - 56, y + 8, 56, 20, pct(v), 16, 600, RIGHT,
                    self.reading_color(a, v),
                )
                value.setAccessibleName(reading_description(i, v))
                reset = v.get("reset")
                renewal = "Resets " + reset if reset else "Time unavailable" if v else "Unavailable"
                c.label(
                    left, y + 30, span, 17, renewal, 12, 400, LEFT,
                    t.sub if a.get("stale") or not reset else t.ink,
                )
        else:
            c.label(
                16,
                y,
                w - 32,
                55,
                "Sign-in expired"
                if signed
                else "Loading limits…"
                if a.get("loading")
                else "Limits unavailable",
                12,
                400,
                CENTER,
                t.sub,
            )
        y += 55
        if bank:
            c.label(16, y + 15, 18, 18, "").setPixmap(icon("reset", t.accent).pixmap(18, 18))
            c.label(
                42,
                y + (3 if expiry(a) else 14),
                w - 172,
                20,
                f"{bank} banked reset" + ("s" if bank != 1 else ""),
                12,
                500,
            )
            if expiry(a):
                c.label(
                    42,
                    y + 23,
                    w - 172,
                    16,
                    "Expires " + expiry(a),
                    11,
                    400,
                    LEFT,
                    t.sub,
                )
            if a.get("canRedeem") and a.get("email") == a["name"]:
                self.reset_button(c, a, w - 126, y + 10, 110, "Use reset…")
            y += 48
        c.box(16, y, w - 32, 1, t.line)
        status = a.get("notice") or (
            "Refresh failed · Retrying automatically"
            if a.get("stale")
            else "Sign in again to refresh limits"
            if signed
            else "Updated "
            + datetime.fromtimestamp(a["updated"] / 1000).strftime("%H:%M")
            if a.get("updated")
            else ""
        )
        c.label(16, y + 1, w - 64, 36, status, 11, 400, LEFT, t.sub)
        if a["id"] != "first":
            c.button(
                w - 44,
                y + 5,
                28,
                28,
                lambda: self.remove(a),
                quiet=True,
                symbol="trash",
                tip="Remove account",
                disabled=bool(self.busy or a.get("loading")),
            )
        return y + 37

    def reading_color(self, account, window):
        if account.get("stale") or not window:
            return self.t.sub
        return self.t.low if window["remaining"] <= 10 else self.t.ink

    def accounts(self, c):
        self.header(c)
        width = self.width() - 36
        y = 52 if self.mono else 54
        if self.show_update:
            y = self.update_prompt(c, y)
        query = self.query.strip().casefold()
        rows = [
            a
            for a in self.rows
            if query in a["name"].casefold()
            or query in (a.get("plan") or "").casefold()
            or query in (a.get("displayName") or self.prefs.value(self.alias_key(a), "")
                         or a.get("signInName") or "").casefold()
        ]
        if (
            len(rows) == 1
            and rows[0]["id"] == "first"
            and rows[0]["name"] == "ChatGPT account"
            and not rows[0].get("loading")
            and not rows[0].get("limits")
            and not query
        ):
            rows = []
        if not rows:
            c.label(
                18,
                y + 33,
                width,
                30,
                "No matching accounts" if query else "Add your first account",
                14,
                500,
                CENTER,
                self.t.sub,
            )
            if query:
                c.button(
                    self.width() // 2 - 60,
                    y + 62,
                    120,
                    32,
                    lambda: self.filter(""),
                    "Clear search",
                    size=12,
                )
            if not query:
                c.button(
                    self.width() // 2 - 93,
                    y + 67,
                    186,
                    32,
                    self.launch,
                    "Open Codex",
                    "codex",
                    size=13,
                    disabled=bool(self.busy),
                )
            y += 124
        for a in rows:
            if a["id"] == self.selected:
                y = self.focus_account(c, a, y)
        others = [a for a in rows if a["id"] != self.selected]
        if others and (not self.folded or self.searching):
            rh = (
                48
                if self.prefval("density") == "compact"
                or (self.prefval("density") == "automatic" and len(self.rows) > 5)
                else 58
            )
            if self.mono and not self.searching:
                y = self.strip(c, y, rows)
                others = [a for a in others if a["id"] in self.expanded]
                if others:
                    y += 6
            else:
                y += 16
                c.label(
                    28,
                    y,
                    180,
                    15,
                    "Accounts" if self.searching else "Other accounts",
                    11,
                    500,
                    LEFT,
                    self.t.sub,
                )
                y += 19
            if others:
                area = QScrollArea(c)
                area.setFrameShape(QScrollArea.NoFrame)
                area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                body = Canvas(self.t)
                n = 0
                bar = (
                    14
                    if sum(
                        rh
                        + (
                            detail_height(a)
                            if a["id"] in self.expanded
                            else 0
                        )
                        for a in others
                    )
                    > 325
                    else 0
                )
                # Mixed lists keep their two fixed columns. An all-weekly list
                # needs only one heading, aligned with the numbers below it.
                visible = sorted({i for a in others for i in limits(a)})
                start = width - bar - 83 - 54 * (len(visible) - 1)
                columns = {i: start + 54 * j for j, i in enumerate(visible)}
                if not self.mono or self.searching:
                    for i, left in columns.items():
                        c.label(
                            18 + left, y - 19, 44, 15, ("5h", "Week")[i],
                            11, 500, RIGHT, self.t.sub,
                        )
                for a in others:
                    n = self.row(body, a, n, width - bar, rh, columns)
                    if self.scroll_to == a["id"]:
                        self.scroll = n - 325
                self.scroll_to = None
                body.setFixedSize(width - bar, n)
                area.setWidget(body)
                area.setGeometry(18, y, width, min(325, n))
                area.verticalScrollBar().setValue(self.scroll)
                self.list_area = area
                y += min(325, n)
        if self.busy in ("add", "cancelling"):
            y += 12
            c.box(18, y, width, 48, self.t.soft, 10)
            Spinner(c, 28, y + 17)
            cancelling = self.busy == "cancelling"
            can_copy = not cancelling and bool(self.login_url)
            c.label(
                50, y, width - (182 if can_copy else 84), 48,
                "Cancelling sign-in…" if cancelling else "Finish sign-in in your browser",
            )
            if can_copy:
                c.button(
                    width - 128, y + 8, 94, 32, self.copy_login_link,
                    "Copied" if self.link_copied else "Copy link",
                    "tick" if self.link_copied else "link",
                    tip="Sign-in link copied" if self.link_copied else "Copy sign-in link",
                    primary=True, size=12, ico=14,
                )
            c.button(
                width - 26, y + 8, 32, 32,
                lambda: self.send("cancel"),
                symbol="cross", tip="Cancel browser sign-in (Esc)",
                primary=True, disabled=cancelling,
            )
            y += 48
        return y + 14
