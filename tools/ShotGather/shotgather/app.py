from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QThread, QTimer, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPalette
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import __version__, core

STYLE = """
QMainWindow, QWidget { background: #181d24; color: #e6ebf2; font-size: 13px; }
QLabel#title { font-size: 27px; font-weight: 750; letter-spacing: 2px; }
QLabel#subtitle, QLabel#muted { color: #9daabd; }
QLabel#section { font-size: 11px; font-weight: 700; color: #9daabd; }
QFrame#panel { background: #212833; border: 1px solid #333e4d; border-radius: 9px; }
QFrame#panel QLabel { background: transparent; }
QLabel#statValue { font-size: 26px; font-weight: 700; color: #b1e681; }
QLineEdit, QComboBox { background: #11171f; border: 1px solid #3a4657; border-radius: 5px; padding: 8px; }
QLineEdit:focus, QComboBox:focus { border-color: #9bd964; }
QComboBox::drop-down { border: none; border-left: 1px solid #46566b; background: #344457; width: 26px; }
QPushButton { background: #303d4c; border: 1px solid #48576b; border-radius: 5px; padding: 9px 14px; font-weight: 600; }
QPushButton:hover { background: #3c4d60; }
QPushButton:disabled { color: #737e8c; background: #232b35; border-color: #303b47; }
QPushButton#primary { background: #9bd964; color: #16200d; border: none; font-size: 14px; padding: 12px 23px; }
QPushButton#primary:hover { background: #b1ed7e; }
QPushButton#primary:disabled { background: #3b5130; color: #91a185; }
QTableWidget { background: #161d26; alternate-background-color: #1d2631; border: 1px solid #354152; border-radius: 5px; gridline-color: #2b3644; selection-background-color: #364d46; }
QTableWidget::item { padding: 7px; }
QHeaderView::section { background: #26313f; color: #b9c6d7; padding: 10px; border: none; border-right: 1px solid #364455; font-weight: 600; }
QPlainTextEdit { background: #10161e; border: 1px solid #354152; border-radius: 5px; color: #b3c2d5; font-family: Consolas; font-size: 12px; }
QProgressBar { background: #11171f; border: none; border-radius: 3px; height: 7px; }
QProgressBar::chunk { background: #9bd964; border-radius: 3px; }
QCheckBox { spacing: 7px; }
QCheckBox#gatherOption { font-size: 11px; color: #9daabd; }
QToolTip { background: #303d4c; border: 1px solid #617080; color: white; padding: 5px; }
"""
_arrow_path = (Path(__file__).parent / "assets" / "arrow-down.png").as_posix().replace('"', '\\"')
STYLE += f'QComboBox::down-arrow {{ image: url("{_arrow_path}"); width: 10px; height: 6px; }}'


class Worker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)
    cancelled = Signal()
    progress_changed = Signal(int, int, str)

    def __init__(self, function: Callable, parent=None):
        super().__init__(parent)
        self.function = function

    def run(self):
        try:
            value = self.function(self.progress_changed.emit, self.isInterruptionRequested)
        except core._Cancelled:
            self.cancelled.emit()
        except Exception as error:
            logging.exception("ShotGather operation failed")
            self.failed.emit(str(error))
        else:
            self.result_ready.emit(value)


class NumberItem(QTableWidgetItem):
    def __lt__(self, other):
        return int(self.text()) < int(other.text())


class MainWindow(QMainWindow):
    def __init__(self, state_directory: Path, initial_root=None, initial_show=None, initial_format="mp4",
                 initial_bypass=False, initial_report=False):
        super().__init__()
        self.state_directory = state_directory
        self.settings_path = state_directory / "settings.json"
        try:
            self.settings = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if not isinstance(self.settings, dict):
                self.settings = {}
        except (OSError, ValueError):
            self.settings = {}
        self.manifest: core.ShowManifest | None = None
        self.plan: core.GatherPlan | None = None
        self.worker: Worker | None = None
        self.last_output: Path | None = None
        self._closing = False
        self._preferred_show = initial_show or self.settings.get("show", "pvplaunch")
        self.setWindowTitle("ShotGather")
        self.resize(1220, 820)
        self.setMinimumSize(920, 640)
        root_widget = QWidget()
        self.setCentralWidget(root_widget)
        layout = QVBoxLayout(root_widget)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(16)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("SHOT GATHER")
        title.setObjectName("title")
        subtitle = QLabel("Active show renders, together in shot order.")
        self.subtitle = subtitle
        subtitle.setObjectName("subtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch()
        self.details_button = QPushButton("Details")
        self.details_button.setCheckable(True)
        header.addWidget(self.details_button)
        layout.addLayout(header)
        panel = QFrame()
        panel.setObjectName("panel")
        panel_grid = QGridLayout(panel)
        panel_grid.setContentsMargins(16, 15, 16, 15)
        root_label = QLabel("DEFECT DROPBOX ROOT")
        root_label.setObjectName("section")
        panel_grid.addWidget(root_label, 0, 0, 1, 4)
        selected_root = initial_root or self.settings.get("root")
        if not selected_root:
            selected_root = "K:\\Defect Dropbox\\defect" if Path("K:/Defect Dropbox/defect").is_dir() else ""
        self.root_edit = QLineEdit(str(selected_root))
        self.root_edit.setPlaceholderText("Choose the defect Dropbox folder on this computer")
        panel_grid.addWidget(self.root_edit, 1, 0, 1, 2)
        self.browse_button = QPushButton("Browse…")
        self.find_shows_button = QPushButton("Find shows")
        panel_grid.addWidget(self.browse_button, 1, 2)
        panel_grid.addWidget(self.find_shows_button, 1, 3)
        show_label = QLabel("SHOW")
        show_label.setObjectName("section")
        panel_grid.addWidget(show_label, 2, 0)
        format_label = QLabel("RENDER FORMAT")
        format_label.setObjectName("section")
        panel_grid.addWidget(format_label, 2, 1)
        self.show_combo = QComboBox()
        self.show_combo.setMinimumWidth(260)
        self.format_combo = QComboBox()
        self.format_combo.addItem("MP4", "mp4")
        self.format_combo.addItem("MOV", "mov")
        selected_format = self.settings.get("format", initial_format)
        self.format_combo.setCurrentIndex(1 if selected_format == "mov" else 0)
        self._normal_format = self.format_combo.currentData()
        self.reload_button = QPushButton("Reload manifests")
        self.scan_button = QPushButton("Scan renders")
        panel_grid.addWidget(self.show_combo, 3, 0)
        panel_grid.addWidget(self.format_combo, 3, 1)
        panel_grid.addWidget(self.reload_button, 3, 2)
        panel_grid.addWidget(self.scan_button, 3, 3)
        panel_grid.setColumnStretch(0, 3)
        panel_grid.setColumnStretch(1, 2)
        layout.addWidget(panel)
        summary = QHBoxLayout()
        self.stat_values = {}
        self.stat_captions = {}
        for key, label in (("sequences", "SEQUENCES"), ("shots", "TOTAL SHOTS"), ("active", "ACTIVE"), ("ready", "READY TO GATHER")):
            card = QFrame()
            card.setObjectName("panel")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(15, 12, 15, 12)
            caption = QLabel(label)
            caption.setObjectName("section")
            value = QLabel("—")
            value.setObjectName("statValue")
            card_layout.addWidget(caption)
            card_layout.addWidget(value)
            self.stat_values[key] = value
            self.stat_captions[key] = caption
            summary.addWidget(card)
        layout.addLayout(summary)
        filters = QHBoxLayout()
        self.sequence_combo = QComboBox()
        self.sequence_combo.addItem("All sequences", "")
        self.sequence_combo.setToolTip("Filter the table. Gather Show includes every active sequence.")
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Find a shot…")
        self.inactive_check = QCheckBox("Show inactive")
        filters.addWidget(self.sequence_combo)
        filters.addWidget(self.search_edit, 1)
        filters.addWidget(self.inactive_check)
        layout.addLayout(filters)
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Order", "Sequence", "Shot", "Active", "Latest beauty render", "Status"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for column, width in enumerate((80, 95, 180, 90, 360, 160)):
            self.table.setColumnWidth(column, width)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.splitter.addWidget(self.table)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.hide()
        self.splitter.addWidget(self.details)
        self.splitter.setSizes([500, 150])
        layout.addWidget(self.splitter, 1)
        self.output_label = QLabel("Choose a show to read its sequence manifests.")
        self.output_label.setObjectName("muted")
        self.output_label.setWordWrap(True)
        self.output_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.output_label)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        gather_options = QHBoxLayout()
        self.bypass_check = QCheckBox("Bypass and Gather All Shots")
        self.bypass_check.setObjectName("gatherOption")
        self.bypass_check.setToolTip("Skip ZZZ and ignore manifest active flags. Gather the newest beauty MP4 directly from each shot's _output folder, keeping its original filename.")
        self.bypass_check.setChecked(bool(initial_bypass))
        self.report_check = QCheckBox("Write gather report")
        self.report_check.setObjectName("gatherOption")
        self.report_check.setToolTip("Optional: write a _ShotGather_report.json file into the gather folder. Off by default.")
        self.report_check.setChecked(bool(initial_report))
        gather_options.addWidget(self.bypass_check)
        gather_options.addStretch()
        gather_options.addWidget(self.report_check)
        layout.addLayout(gather_options)
        if self.bypass_check.isChecked():
            self.format_combo.setCurrentIndex(0)
        bottom = QHBoxLayout()
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("muted")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.open_button = QPushButton("Open output")
        self.open_button.setEnabled(False)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.gather_button = QPushButton("Gather Show MOV/MP4")
        self.gather_button.setObjectName("primary")
        self.gather_button.setToolTip("Gather all active shots from the latest manifests. Copies newest beauty files by modification time.")
        self._publish_request = None
        self.publish_button = QPushButton("Publish to Ftrack")
        self.dailies_button = QPushButton("Create Dailys")
        self.publish_button.setToolTip("Gather MP4s first.")
        self.dailies_button.setToolTip("Gather MP4s first.")
        bottom.addWidget(self.gather_button)
        bottom.addWidget(self.publish_button)
        bottom.addWidget(self.dailies_button)
        bottom.addStretch(1)
        bottom.addWidget(self.open_button)
        bottom.addWidget(self.cancel_button)
        layout.addLayout(bottom)
        self.browse_button.clicked.connect(self._browse)
        self.find_shows_button.clicked.connect(self._find_shows)
        self.root_edit.returnPressed.connect(self._find_shows)
        self.root_edit.textChanged.connect(self._root_changed)
        self.show_combo.currentIndexChanged.connect(self._load_show)
        self.format_combo.currentIndexChanged.connect(self._format_changed)
        self.reload_button.clicked.connect(self._load_show)
        self.scan_button.clicked.connect(self._scan)
        self.sequence_combo.currentIndexChanged.connect(self._fill_table)
        self.search_edit.textChanged.connect(self._fill_table)
        self.inactive_check.toggled.connect(self._fill_table)
        self.details_button.toggled.connect(self.details.setVisible)
        self.gather_button.clicked.connect(self._gather)
        self.publish_button.clicked.connect(lambda: self._preview_ftrack("publish"))
        self.dailies_button.clicked.connect(lambda: self._preview_ftrack("dailies"))
        self.cancel_button.clicked.connect(self._cancel)
        self.open_button.clicked.connect(self._open_output)
        self.bypass_check.toggled.connect(self._mode_changed)
        self._update_controls()
        if self.root_edit.text():
            QTimer.singleShot(0, self._find_shows)

    def _save_settings(self):
        self.state_directory.mkdir(parents=True, exist_ok=True)
        settings = {"root": self.root_edit.text().strip(), "show": self.show_combo.currentText(),
                    "format": self._normal_format if self.bypass_check.isChecked() else self.format_combo.currentData()}
        temporary = self.settings_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        temporary.replace(self.settings_path)

    def _update_controls(self):
        busy = self.worker is not None
        for control in (self.root_edit, self.browse_button, self.find_shows_button, self.show_combo,
                        self.bypass_check, self.report_check):
            control.setEnabled(not busy)
        self.format_combo.setEnabled(not busy and not self.bypass_check.isChecked())
        self.inactive_check.setEnabled(not self.bypass_check.isChecked())
        self.reload_button.setEnabled(not busy and self.show_combo.currentData() is not None)
        self.scan_button.setEnabled(not busy and self.manifest is not None)
        can_gather = (self.plan is not None and bool(self.plan.active_entries)
                      and (not self.plan.scanned or self.plan.ready_count > 0))
        self.gather_button.setEnabled(not busy and can_gather)
        ready = not busy and self._publish_request is not None
        self.publish_button.setEnabled(ready)
        self.dailies_button.setEnabled(ready)
        self.cancel_button.setEnabled(busy)

    def _mode_changed(self, checked):
        if self.worker:
            return
        self.format_combo.blockSignals(True)
        if checked:
            self._normal_format = self.format_combo.currentData()
            self.format_combo.setCurrentIndex(0)
        else:
            self.format_combo.setCurrentIndex(1 if self._normal_format == "mov" else 0)
        self.format_combo.blockSignals(False)
        self._clear_show()
        self._load_show()

    def _log(self, text):
        self.details.appendPlainText(str(text))
        logging.info("%s", text)

    def _start(self, function, callback, label):
        if self.worker is not None:
            return
        self.status_label.setText(label)
        self.progress.setRange(0, 0)
        worker = Worker(function, self)
        self.worker = worker
        self._pending_result = None
        self._pending_error = None
        self._pending_cancelled = False
        worker.result_ready.connect(lambda result: setattr(self, "_pending_result", result))
        worker.failed.connect(lambda text: setattr(self, "_pending_error", text))
        worker.cancelled.connect(lambda: setattr(self, "_pending_cancelled", True))
        worker.progress_changed.connect(self._progress_changed)
        worker.finished.connect(lambda: self._finished(callback, worker))
        self._update_controls()
        worker.start()

    def _finished(self, callback, worker):
        self.worker = None
        worker.deleteLater()
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self._update_controls()
        if self._pending_error is not None:
            self.status_label.setText("Could not complete the operation. See Details.")
            self._log(self._pending_error)
            self.details_button.setChecked(True)
            QMessageBox.warning(self, "ShotGather", self._pending_error)
        elif self._pending_cancelled:
            self.status_label.setText("Cancelled")
        else:
            callback(self._pending_result)
        if self._closing:
            self.close()

    def _progress_changed(self, current, total, name):
        self.progress.setRange(0, max(total, 1))
        self.progress.setValue(current)
        self.status_label.setText(f"{current} / {total}  ·  {name}")

    def _cancel(self):
        if self.worker:
            self.worker.requestInterruption()
            self.cancel_button.setEnabled(False)
            self.status_label.setText("Cancelling… completed copies will be kept.")

    def _browse(self):
        path = QFileDialog.getExistingDirectory(self, "Select the defect Dropbox root", self.root_edit.text())
        if path:
            self.root_edit.setText(path)
            self._find_shows()

    def _clear_show(self):
        self._set_publish_source(None)
        self.manifest = None
        self.plan = None
        self.table.setRowCount(0)
        for value in self.stat_values.values():
            value.setText("—")
        self._update_controls()

    def _root_changed(self, *_):
        if self.worker:
            return
        self._preferred_show = self.show_combo.currentText() or self._preferred_show
        self._clear_show()
        self.show_combo.blockSignals(True)
        self.show_combo.clear()
        self.show_combo.blockSignals(False)
        self.output_label.setText("Root changed. Click Find shows to load this Dropbox folder.")
        self.status_label.setText("Choose Find shows to refresh the show list.")
        self._update_controls()

    def _selected_show_root(self):
        selected = self.show_combo.currentData()
        if selected is None:
            return None
        root = Path(self.root_edit.text().strip()).expanduser().resolve()
        show = Path(selected)
        if show.parent.resolve() != root:
            self._root_changed()
            return None
        return show

    def _find_shows(self):
        if self.worker:
            return
        root = self.root_edit.text().strip()
        if not root:
            self.status_label.setText("Choose your defect Dropbox root first.")
            return
        self._preferred_show = self.show_combo.currentText() or self._preferred_show
        self._clear_show()
        self.show_combo.blockSignals(True)
        self.show_combo.clear()
        self.show_combo.blockSignals(False)
        self._start(lambda progress, cancel: core.discover_shows(root), self._shows_found, "Finding shows…")

    def _shows_found(self, shows):
        self.show_combo.blockSignals(True)
        for show in shows:
            self.show_combo.addItem(show.name, str(show))
        index = self.show_combo.findText(self._preferred_show)
        self.show_combo.setCurrentIndex(max(index, 0) if shows else -1)
        self.show_combo.blockSignals(False)
        if shows:
            self._load_show()
        else:
            self.status_label.setText("No show folders with a sequences folder were found.")
        self._update_controls()

    def _load_show(self, *_):
        if self.worker or self.show_combo.currentData() is None:
            return
        show_root = self._selected_show_root()
        if show_root is None:
            return
        bypass = self.bypass_check.isChecked()
        extension = "mp4" if bypass else self.format_combo.currentData()
        self._clear_show()
        self._save_settings()
        self._start(lambda progress, cancel: core.prepare_plan(
                    core.load_show(show_root, bypass_manifests=bypass), extension), self._set_plan,
                    "Loading shot folders…" if bypass else "Reading shot manifests…")

    def _format_changed(self, *_):
        self._set_publish_source(None)
        if self.worker or self.manifest is None:
            return
        extension = "mp4" if self.bypass_check.isChecked() else self.format_combo.currentData()
        self._set_plan(core.prepare_plan(self.manifest, extension))
        self._save_settings()

    def _scan(self, *_):
        if self.worker or self.manifest is None or self._selected_show_root() is None:
            return
        manifest = self.manifest
        extension = "mp4" if manifest.bypass_manifests else self.format_combo.currentData()
        # Keep the loaded rows visible while the explicit render scan runs.
        self._set_plan(core.prepare_plan(manifest, extension))
        self._start(lambda progress, cancel: core.scan_renders(
                    manifest, extension, progress=progress, cancel=cancel), self._set_plan,
                    "Scanning render folders…")

    def _set_plan(self, plan):
        self.plan = plan
        self.manifest = plan.manifest
        bypass = plan.bypass_manifests
        self.subtitle.setText("All shots except ZZZ, keeping their original filenames." if bypass else "Active show renders, together in shot order.")
        self.stat_captions["active"].setText("SHOTS TO GATHER" if bypass else "ACTIVE")
        sequence_count = len({shot.sequence for shot in self.manifest.shots}) if bypass else len(self.manifest.manifests)
        self.stat_values["sequences"].setText(str(sequence_count))
        self.stat_values["shots"].setText(str(len(self.manifest.shots)))
        self.stat_values["active"].setText(str(self.manifest.active_count))
        self.stat_values["ready"].setText(f"{plan.ready_count} / {self.manifest.active_count}"
                                           if plan.scanned else "Not scanned")
        self.stat_values["ready"].setStyleSheet("" if plan.scanned else "color: #9daabd;")
        self.progress.setRange(0, 1)
        self.progress.setValue(1 if plan.scanned else 0)
        previous = self.sequence_combo.currentData()
        self.sequence_combo.blockSignals(True)
        self.sequence_combo.clear()
        self.sequence_combo.addItem("All sequences", "")
        for sequence in sorted({shot.sequence for shot in self.manifest.shots}):
            self.sequence_combo.addItem(sequence, sequence)
        self.sequence_combo.setCurrentIndex(max(self.sequence_combo.findData(previous), 0))
        self.sequence_combo.blockSignals(False)
        self._fill_table()
        self.details.clear()
        if bypass:
            self._log("Bypass mode: shot folders discovered directly. No manifests were read; filenames will be preserved.")
        for manifest in self.manifest.manifests:
            self._log(f"Manifest: {manifest}")
        for warning in plan.warnings:
            self._log(f"Warning: {warning}")
        missing = [entry for entry in plan.active_entries if plan.scanned and entry.source is None]
        for entry in missing:
            self._log(f"{entry.shot.name}: {entry.message}")
        if plan.scanned:
            ready_text = (f"{plan.ready_count} beauty MP4s ready · all shots" if bypass
                          else f"{plan.ready_count} active beauty {plan.extension.upper()}s ready")
        else:
            ready_text = (f"{len(self.manifest.shots)} shot folders loaded · render folders not scanned" if bypass
                          else f"{len(self.manifest.shots)} shots loaded ({self.manifest.active_count} active) · render folders not scanned")
        self.status_label.setText(ready_text
                                  + (f" · {len(missing)} missing" if missing else "")
                                  + (f" · {len(plan.warnings)} manifest warning{'s' if len(plan.warnings) != 1 else ''}" if plan.warnings else ""))
        self.output_label.setText(f"Gather destination: {self.manifest.show_root / 'sequences' / '_output'}  /  timestamped hero{plan.extension.upper()}s folder"
                                  + (" · original filenames" if bypass else ""))
        self.gather_button.setToolTip("Gather every discovered shot's newest beauty MP4, keeping original filenames. ZZZ is always skipped."
                                      if bypass else "Gather all active shots from the latest manifests. Copies newest beauty files by modification time.")
        self._update_controls()

    def _fill_table(self, *_):
        if not self.plan:
            return
        sequence = self.sequence_combo.currentData()
        search = self.search_edit.text().strip().casefold()
        show_inactive = self.inactive_check.isChecked()
        bypass = self.plan.bypass_manifests
        entries = [entry for entry in self.plan.entries
                   if (show_inactive or entry.shot.active)
                   and (not sequence or entry.shot.sequence == sequence)
                   and (not search or search in entry.shot.name.casefold())]
        self.table.setSortingEnabled(False)
        self.table.setColumnHidden(0, bypass)
        self.table.horizontalHeaderItem(3).setText("Included" if bypass else "Active")
        self.table.setRowCount(len(entries))
        statuses = {"ready": "Ready", "unscanned": "Not scanned", "inactive": "Inactive", "missing_folder": "Folder missing",
                    "missing_media": f"No beauty {self.plan.extension.upper()}", "error": "Read error"}
        for row, entry in enumerate(entries):
            values = ("—" if bypass else str(entry.shot.order), entry.shot.sequence, entry.shot.name,
                      "Yes" if bypass else ("Active" if entry.shot.active else "Inactive"),
                      entry.source.name if entry.source else "—", statuses.get(entry.status, entry.status))
            for column, text in enumerate(values):
                item = NumberItem(text) if column == 0 and not bypass else QTableWidgetItem(text)
                if not entry.shot.active:
                    item.setForeground(QColor("#7d8999"))
                elif column == 5:
                    color = "#b1e681" if entry.status == "ready" else ("#9daabd" if entry.status == "unscanned" else "#edbf76")
                    item.setForeground(QColor(color))
                if column == 4:
                    item.setToolTip("Click Scan renders or Gather to check this shot's render folder."
                                    if entry.status == "unscanned" else (str(entry.source) if entry.source else entry.message))
                self.table.setItem(row, column, item)
        self.table.setSortingEnabled(True)
        self.table.sortItems(2 if bypass else 0, Qt.SortOrder.AscendingOrder)

    def _gather(self):
        self._set_publish_source(None)
        if self.worker or not self.plan:
            return
        show_root = self._selected_show_root()
        if show_root is None:
            return
        bypass = self.bypass_check.isChecked()
        write_report = self.report_check.isChecked()
        extension = "mp4" if bypass else self.format_combo.currentData()
        self._save_settings()
        def operation(progress, cancel):
            # Refresh the selected mode's inventory before copying, not a stale preview.
            plan = core.scan_renders(core.load_show(show_root, bypass_manifests=bypass), extension,
                                     cancel=cancel, progress=progress)
            return core.gather(plan, cancel=cancel, progress=progress, write_report=write_report)
        self._start(operation, self._gathered, "Gathering all shot beauty MP4s…" if bypass else "Gathering active show renders…")

    def _gathered(self, result):
        self._set_plan(result.plan)
        self._set_publish_source(result)
        for issue in result.issues:
            self._log(f"{issue.shot_name}: {issue.message}")
        self.last_output = result.output_folder if result.output_folder.is_dir() else None
        self.open_button.setEnabled(self.last_output is not None)
        if result.cancelled:
            message = f"Cancelled · {len(result.copied)} completed copies kept."
        elif result.copied:
            message = f"Gathered {len(result.copied)} beauty {result.plan.extension.upper()}s"
            if result.issues:
                message += f" · {len(result.issues)} skipped / reported"
        else:
            message = "No renders were copied. See Details for missing files or copy errors."
        self.status_label.setText(message)
        self.output_label.setText(str(result.output_folder))
        self._log(message)
        self._log(f"Output: {result.output_folder}")
        if result.report_path:
            self._log(f"Report: {result.report_path}")
        if result.issues:
            self.details_button.setChecked(True)
        if result.copied:
            self._open_output()

    def _set_publish_source(self, result):
        from . import ftrack_publish

        self._publish_request = None
        hint = "Gather MP4s first."
        if result is not None:
            try:
                self._publish_request = ftrack_publish.request_for(result)
            except (ValueError, OSError) as exc:
                hint = str(exc)
                if result.copied and result.plan.extension == "mp4" and not result.cancelled:
                    self._log(hint)
            else:
                hint = ""
        self.publish_button.setToolTip(hint or "Preview publishing this gather to Nightly in ftrack.")
        self.dailies_button.setToolTip(hint or "Preview a Dailies list using this gather's published Nightly versions.")
        self._update_controls()

    def _preview_ftrack(self, action):
        from . import ftrack_publish

        source = self._publish_request
        if self.worker is not None or not source:
            return

        label = self.publish_button.text() if action == "publish" else self.dailies_button.text()
        preview = "preview" if action == "publish" else "preview_dailies"

        def report(response):
            for line in response.get("details", []):
                self._log(line)
            self._log(response["summary"])
            if response.get("url"):
                self._log(response["url"])
            self.status_label.setText(response["summary"].splitlines()[0])

        def finished(response):
            report(response)
            if response.get("cancelled") or self._closing:
                return
            url = QUrl(response.get("url", ""))
            if response["ok"] and url.isValid() and url.scheme() == "https" and url.host():
                if QMessageBox.question(self, label, response["summary"] + "\n\nOpen the review list?") == QMessageBox.StandardButton.Yes:
                    QDesktopServices.openUrl(url)
            else:
                show = QMessageBox.information if response["ok"] else QMessageBox.warning
                show(self, label, response["summary"])

        def confirm(response):
            report(response)
            if response.get("cancelled") or source is not self._publish_request or self._closing:
                return
            if not (response["ok"] and response.get("eligible") and response.get("token")):
                QMessageBox.warning(self, label, response["summary"])
                return
            answer = QMessageBox.question(
                self, label, response["summary"] + "\n\nContinue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes or source is not self._publish_request:
                self.status_label.setText("Cancelled before making changes to ftrack.")
                return
            request = dict(source, token=response["token"])

            def operation(progress, cancel):
                return ftrack_publish.run(action, request, progress, cancel)

            self._start(operation, finished, "Publishing Nightly MP4s…" if action == "publish" else "Creating Nightly Review list…")

        def check(progress, cancel):
            return ftrack_publish.run(preview, source, progress, cancel)

        self._start(check, confirm, "Checking Nightly versions in ftrack…")

    def _open_output(self):
        if self.last_output:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_output)))

    def closeEvent(self, event):
        if self.worker:
            self._closing = True
            self._cancel()
            event.ignore()
        else:
            try:
                self._save_settings()
            except OSError:
                logging.exception("Could not save settings")
            event.accept()


def run(state_directory: Path, **options) -> int:
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("ShotGather")
    app.setOrganizationName("DefectTools")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e6ebf2"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#e6ebf2"))
    app.setPalette(palette)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    window = MainWindow(state_directory, **options)
    window.show()
    return app.exec()
