from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from airpoint.actions.registry import ALL_GESTURES, CATEGORIES, REGISTRY, ActionDef
from airpoint.bindings.model import Binding, Profile
from airpoint.bindings.store import BindingStore

_COL_GESTURE = 0
_COL_ACTION  = 1
_COL_PARAMS  = 2
_COL_ENABLED = 3
_CONFLICT_COLOR = QColor(80, 20, 20)


# ─────────────────────────── Listen dialog ───────────────────────────────────

class _ListenDialog(QDialog):
    """Shows the live-detected pose; user picks Confirm to accept it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Listen — perform a gesture")
        self.setMinimumWidth(300)
        self._pose: str = ""

        layout = QVBoxLayout(self)
        self._label = QLabel("Waiting for pose…")
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setStyleSheet("font-size: 18px; font-weight: bold; padding: 20px;")
        layout.addWidget(self._label)

        hint = QLabel("Hold a gesture for the app to detect it.")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet("color: #9ca3af;")
        layout.addWidget(hint)

        self._btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._btns.button(QDialogButtonBox.StandardButton.Ok).setText("Use this gesture")
        self._btns.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self._btns.accepted.connect(self.accept)
        self._btns.rejected.connect(self.reject)
        layout.addWidget(self._btns)

    def set_pose(self, pose_name: str) -> None:
        self._pose = pose_name
        display = pose_name.replace("_", " ")
        self._label.setText(display)
        self._btns.button(QDialogButtonBox.StandardButton.Ok).setEnabled(bool(pose_name))

    @property
    def selected_gesture(self) -> str:
        return self._pose


# ─────────────────────────── Key capture field ───────────────────────────────

class _KeyCaptureField(QLineEdit):
    """Records the next key combination pressed while focused."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setPlaceholderText("Click here, then press keys…")
        self._capturing = False

    def focusInEvent(self, event) -> None:
        self._capturing = True
        self.setPlaceholderText("Press your key combo now…")
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self._capturing = False
        self.setPlaceholderText("Click here, then press keys…")
        super().focusOutEvent(event)

    def keyPressEvent(self, event) -> None:
        if not self._capturing:
            super().keyPressEvent(event)
            return

        mods = event.modifiers()
        key  = event.key()

        parts: list[str] = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("ctrl")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("alt")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("shift")
        if mods & Qt.KeyboardModifier.MetaModifier:
            parts.append("super")

        bare_mods = {
            Qt.Key.Key_Control, Qt.Key.Key_Alt,
            Qt.Key.Key_Shift, Qt.Key.Key_Meta,
        }
        if key not in bare_mods:
            text = event.text().strip()
            key_name = text if text else Qt.Key(key).name.lower().replace("key_", "")
            parts.append(key_name)
            self.setText("+".join(parts))
            self._capturing = False

        event.accept()


# ─────────────────────────── Params cell ─────────────────────────────────────

class _ParamsWidget(QWidget):
    """Shows the right input for the selected action's parameters."""

    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(2, 0, 2, 0)
        self._action_key = ""
        self._field: QWidget | None = None

    def set_action(self, action_key: str, current_params: dict) -> None:
        if action_key == self._action_key:
            return
        self._action_key = action_key

        if self._field:
            self._layout.removeWidget(self._field)
            self._field.deleteLater()
            self._field = None

        action = REGISTRY.get(action_key)
        if action and action.params:
            p = action.params[0]
            if p.kind == "state":
                combo = QComboBox()
                combo.addItems(["OFF", "ARMED", "LIVE"])
                val = current_params.get(p.name, p.default)
                idx = combo.findText(val)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
                combo.currentTextChanged.connect(self.changed)
                self._field = combo
            else:
                if action_key == "send_hotkey":
                    field = _KeyCaptureField()
                else:
                    field = QLineEdit()
                    field.setPlaceholderText(p.label)
                field.setText(current_params.get(p.name, p.default))
                field.textChanged.connect(self.changed)
                self._field = field
            self._layout.addWidget(self._field)

    def params(self) -> dict:
        action = REGISTRY.get(self._action_key)
        if not action or not action.params or not self._field:
            return {}
        p = action.params[0]
        if isinstance(self._field, QComboBox):
            return {p.name: self._field.currentText()}
        return {p.name: self._field.text()}  # type: ignore[union-attr]


# ─────────────────────────── Main bindings view ───────────────────────────────

class BindingsView(QWidget):
    """Full bindings editor: profile selector, table, Listen mode, conflict detection."""

    def __init__(self, store: BindingStore, parent=None) -> None:
        super().__init__(parent)
        self._store = store
        self._current_profile: Profile = store.all_profiles[0]
        self._last_pose: str = ""
        self._suppress_changes = False
        self._build_ui()
        self._load_profiles_list()
        self._load_profile(self._current_profile)

    # ──────────────────────────── build UI ───────────────────────────────────

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(8)

        # Profile bar
        profile_bar = QHBoxLayout()
        profile_bar.addWidget(QLabel("Profile:"))
        self._profile_combo = QComboBox()
        self._profile_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._profile_combo.currentIndexChanged.connect(self._on_profile_selected)
        profile_bar.addWidget(self._profile_combo)

        add_btn = QPushButton("+ New")
        add_btn.clicked.connect(self._add_profile)
        dup_btn = QPushButton("Duplicate")
        dup_btn.clicked.connect(self._duplicate_profile)
        self._del_btn = QPushButton("Delete")
        self._del_btn.clicked.connect(self._delete_profile)
        for btn in (add_btn, dup_btn, self._del_btn):
            btn.setFixedWidth(80)
            profile_bar.addWidget(btn)
        root.addLayout(profile_bar)

        # Match processes field
        match_bar = QHBoxLayout()
        match_bar.addWidget(QLabel("Auto-activate for:"))
        self._match_field = QLineEdit()
        self._match_field.setPlaceholderText("process names, comma-separated (e.g. Spotify.exe, spotify)")
        self._match_field.textChanged.connect(self._on_match_changed)
        match_bar.addWidget(self._match_field)
        root.addLayout(match_bar)

        # Conflict warning
        self._conflict_label = QLabel()
        self._conflict_label.setStyleSheet("color: #f87171; font-size: 12px;")
        self._conflict_label.hide()
        root.addWidget(self._conflict_label)

        # Table
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["Gesture", "Action", "Parameters", "On"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(3, 36)
        self._table.verticalHeader().hide()
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self._table)

        # Bottom bar
        bottom = QHBoxLayout()
        add_row = QPushButton("+ Add binding")
        add_row.clicked.connect(self._add_binding)
        rem_row = QPushButton("Remove selected")
        rem_row.clicked.connect(self._remove_binding)
        reset_btn = QPushButton("Reset to preset")
        reset_btn.clicked.connect(self._reset_to_preset)
        for btn in (add_row, rem_row, reset_btn):
            bottom.addWidget(btn)
        bottom.addStretch()
        root.addLayout(bottom)

    # ──────────────────────────── profile list ────────────────────────────────

    def _load_profiles_list(self) -> None:
        self._suppress_changes = True
        self._profile_combo.clear()
        for p in self._store.all_profiles:
            self._profile_combo.addItem(p.name)
        self._suppress_changes = False

    def _on_profile_selected(self, index: int) -> None:
        if self._suppress_changes:
            return
        profiles = self._store.all_profiles
        if 0 <= index < len(profiles):
            self._current_profile = profiles[index]
            self._load_profile(self._current_profile)
            # Default profile can't be deleted
            self._del_btn.setEnabled(self._current_profile is not self._store._config.default_profile)

    def _add_profile(self) -> None:
        p = self._store.add_profile()
        self._load_profiles_list()
        self._profile_combo.setCurrentText(p.name)

    def _duplicate_profile(self) -> None:
        p = self._store.duplicate_profile(self._current_profile)
        self._load_profiles_list()
        self._profile_combo.setCurrentText(p.name)

    def _delete_profile(self) -> None:
        if self._current_profile is self._store._config.default_profile:
            return
        answer = QMessageBox.question(self, "Delete profile",
                                      f"Delete '{self._current_profile.name}'?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._store.delete_profile(self._current_profile)
        self._load_profiles_list()
        self._on_profile_selected(0)

    def _on_match_changed(self, text: str) -> None:
        self._current_profile.match = [s.strip() for s in text.split(",") if s.strip()]
        self._store.save()

    # ──────────────────────────── table ──────────────────────────────────────

    def _load_profile(self, profile: Profile) -> None:
        self._suppress_changes = True
        self._table.setRowCount(0)
        self._match_field.setText(", ".join(profile.match))
        for binding in profile.bindings:
            self._append_row(binding)
        self._suppress_changes = False
        self._check_conflicts()

    def _append_row(self, binding: Binding) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)
        self._set_row(row, binding)

    def _set_row(self, row: int, binding: Binding) -> None:
        # Col 0: Gesture selector + Listen button
        gesture_widget = QWidget()
        gh = QHBoxLayout(gesture_widget)
        gh.setContentsMargins(2, 0, 2, 0)
        gesture_combo = QComboBox()
        gesture_combo.addItems(ALL_GESTURES)
        idx = gesture_combo.findText(binding.gesture)
        if idx >= 0:
            gesture_combo.setCurrentIndex(idx)
        gesture_combo.currentTextChanged.connect(lambda t, r=row: self._on_gesture_changed(r, t))
        listen_btn = QPushButton("🎯")
        listen_btn.setFixedWidth(28)
        listen_btn.setToolTip("Listen: detect gesture from camera")
        listen_btn.clicked.connect(lambda _, r=row: self._listen(r))
        gh.addWidget(gesture_combo)
        gh.addWidget(listen_btn)
        self._table.setCellWidget(row, _COL_GESTURE, gesture_widget)

        # Col 1: Action dropdown (grouped by category)
        action_combo = QComboBox()
        for cat in CATEGORIES:
            action_combo.addItem(f"── {cat} ──")
            item_idx = action_combo.count() - 1
            action_combo.model().item(item_idx).setEnabled(False)
            for key, adef in REGISTRY.items():
                if adef.category == cat:
                    action_combo.addItem(adef.label, userData=key)
        # Select current action
        for i in range(action_combo.count()):
            if action_combo.itemData(i) == binding.action:
                action_combo.setCurrentIndex(i)
                break
        action_combo.currentIndexChanged.connect(lambda _, r=row: self._on_action_changed(r))
        self._table.setCellWidget(row, _COL_ACTION, action_combo)

        # Col 2: Parameters
        params_w = _ParamsWidget()
        params_w.set_action(binding.action, binding.params)
        params_w.changed.connect(lambda r=row: self._on_params_changed(r))
        self._table.setCellWidget(row, _COL_PARAMS, params_w)

        # Col 3: Enabled checkbox (centered)
        chk_widget = QWidget()
        ch = QHBoxLayout(chk_widget)
        ch.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ch.setContentsMargins(0, 0, 0, 0)
        chk = QCheckBox()
        chk.setChecked(binding.enabled)
        chk.stateChanged.connect(lambda _, r=row: self._on_enabled_changed(r))
        ch.addWidget(chk)
        self._table.setCellWidget(row, _COL_ENABLED, chk_widget)

    # ──────────────────────────── cell callbacks ──────────────────────────────

    def _on_gesture_changed(self, row: int, gesture: str) -> None:
        if self._suppress_changes:
            return
        b = self._binding_at(row)
        if b:
            b.gesture = gesture
            self._check_conflicts()
            self._store.save()

    def _on_action_changed(self, row: int) -> None:
        if self._suppress_changes:
            return
        action_combo: QComboBox = self._table.cellWidget(row, _COL_ACTION)  # type: ignore
        key = action_combo.currentData()
        if not key:
            return
        b = self._binding_at(row)
        if b:
            b.action = key
            b.params = {}
        params_w: _ParamsWidget = self._table.cellWidget(row, _COL_PARAMS)  # type: ignore
        params_w.set_action(key, {})
        self._store.save()

    def _on_params_changed(self, row: int) -> None:
        if self._suppress_changes:
            return
        b = self._binding_at(row)
        params_w: _ParamsWidget = self._table.cellWidget(row, _COL_PARAMS)  # type: ignore
        if b:
            b.params = params_w.params()
            self._store.save()

    def _on_enabled_changed(self, row: int) -> None:
        if self._suppress_changes:
            return
        b = self._binding_at(row)
        chk_w = self._table.cellWidget(row, _COL_ENABLED)
        chk: QCheckBox = chk_w.findChild(QCheckBox)  # type: ignore
        if b and chk:
            b.enabled = chk.isChecked()
            self._store.save()

    # ──────────────────────────── add / remove ────────────────────────────────

    def _add_binding(self) -> None:
        b = Binding(gesture="POINT", action="left_click")
        self._current_profile.bindings.append(b)
        self._append_row(b)
        self._check_conflicts()
        self._store.save()

    def _remove_binding(self) -> None:
        rows = sorted({i.row() for i in self._table.selectedIndexes()}, reverse=True)
        for row in rows:
            if row < len(self._current_profile.bindings):
                self._current_profile.bindings.pop(row)
            self._table.removeRow(row)
        self._check_conflicts()
        self._store.save()

    def _reset_to_preset(self) -> None:
        answer = QMessageBox.question(
            self, "Reset to preset",
            f"Reset '{self._current_profile.name}' to its default bindings?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._store.reset_to_preset(self._current_profile)
        self._load_profile(self._current_profile)
        self._store.save()

    # ──────────────────────────── Listen mode ────────────────────────────────

    def _listen(self, row: int) -> None:
        dlg = _ListenDialog(self)
        if self._last_pose:
            dlg.set_pose(self._last_pose)
        self._active_listen_dlg = dlg
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_gesture:
            gesture_w = self._table.cellWidget(row, _COL_GESTURE)
            combo: QComboBox = gesture_w.findChild(QComboBox)  # type: ignore
            idx = combo.findText(dlg.selected_gesture)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        self._active_listen_dlg = None

    def on_pose(self, pose_name: str) -> None:
        """Called by app.py whenever a new pose is detected (forwards to Listen dialog)."""
        self._last_pose = pose_name
        dlg = getattr(self, "_active_listen_dlg", None)
        if dlg and dlg.isVisible():
            dlg.set_pose(pose_name)

    # ──────────────────────────── conflict detection ──────────────────────────

    def _check_conflicts(self) -> None:
        dupes = self._store.conflicts(self._current_profile)
        for row in range(self._table.rowCount()):
            b = self._binding_at(row)
            color = _CONFLICT_COLOR if (b and b.gesture in dupes) else QColor()
            for col in range(self._table.columnCount()):
                item = self._table.item(row, col)
                if item:
                    item.setBackground(color)
            # Colour the gesture combo widget row background
            gw = self._table.cellWidget(row, _COL_GESTURE)
            if gw:
                gw.setStyleSheet(
                    "background: #501414;" if (b and b.gesture in dupes) else ""
                )

        if dupes:
            names = ", ".join(sorted(dupes))
            self._conflict_label.setText(f"⚠ Gesture conflict: {names} is bound more than once.")
            self._conflict_label.show()
        else:
            self._conflict_label.hide()

    # ──────────────────────────── helpers ────────────────────────────────────

    def _binding_at(self, row: int) -> Binding | None:
        if 0 <= row < len(self._current_profile.bindings):
            return self._current_profile.bindings[row]
        return None
