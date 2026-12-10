from __future__ import annotations

import sys
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSpinBox,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)
from pynput import keyboard
import sounddevice as sd

from .config import (
    APP_NAME,
    WHISPER_MODELS,
    AppConfig,
    default_models_root,
    faster_whisper_model_directory,
    is_whisper_engine,
    model_directory,
    model_subfolders,
    models_root,
    set_models_root,
)
from .compute import list_compute_options
from .hotkey import DEFAULT_HOTKEY, to_pynput_hotkey
from .inserter import TextInserter
from .model import (
    download_faster_whisper_model,
    download_model,
    is_faster_whisper_installed,
    is_model_installed,
    move_models,
)
from .toast import ToastPopup
from .worker import TranscriptionWorker


# The same icon packaging/windows/build.bat gives VoiceType.exe.
APP_ICON_PATH = Path(__file__).resolve().parent / "assets" / "app.ico"


def app_icon(fallback: QIcon) -> QIcon:
    icon = QIcon(str(APP_ICON_PATH))
    return fallback if icon.isNull() else icon


def engine_label(engine: str) -> str:
    if is_whisper_engine(engine):
        return WHISPER_MODELS[engine].label
    return "Vosk tiếng Việt"


def is_engine_installed(engine: str) -> bool:
    if is_whisper_engine(engine):
        return is_faster_whisper_installed(engine=engine)
    return is_model_installed()


def engine_model_path(engine: str):
    if is_whisper_engine(engine):
        return faster_whisper_model_directory(engine)
    return model_directory()


class AppSignals(QObject):
    hotkey_pressed = Signal()
    model_progress = Signal(int, int)
    model_finished = Signal(str)
    model_failed = Signal(str)
    models_moved = Signal(list)
    models_move_failed = Signal(str)


class VoiceTypeWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.config = AppConfig.load()
        set_models_root(self.config.models_dir)
        self.inserter = TextInserter()
        self.worker: TranscriptionWorker | None = None
        self._downloading_model = False
        self._moving_models = False
        self._hotkey_listener = None
        self.signals = AppSignals()
        self.signals.hotkey_pressed.connect(self._hotkey_toggle)
        self.signals.model_progress.connect(self._update_download_progress)
        self.signals.model_finished.connect(self._model_downloaded)
        self.signals.model_failed.connect(self._model_download_failed)
        self.signals.models_moved.connect(self._models_moved)
        self.signals.models_move_failed.connect(self._models_move_failed)

        self.setWindowTitle("VoiceType - Đọc tiếng Việt")
        self.app_icon = app_icon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaVolume)
        )
        self.setWindowIcon(self.app_icon)
        self.toast = ToastPopup(APP_NAME, self.app_icon)
        self.setMinimumWidth(440)
        self.setWindowFlag(
            Qt.WindowType.WindowStaysOnTopHint,
            self.config.always_on_top,
        )
        self._build_ui()
        self._build_tray()
        self._refresh_devices()
        self._update_model_state()
        self._apply_hotkey()

    def _build_ui(self) -> None:
        container = QWidget(self)
        layout = QVBoxLayout(container)
        self.status_label = QLabel("Đang kiểm tra mô hình…")
        self.model_button = QPushButton("Tải mô hình tiếng Việt (78 MB)")
        self.model_button.clicked.connect(self._download_model)
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.start_button = QPushButton("Bắt đầu nghe")
        self.start_button.clicked.connect(self.toggle_listening)
        self.preview_label = QLabel("Bản nhận dạng tạm thời sẽ hiện ở đây.")
        self.preview_label.setWordWrap(True)

        form = QFormLayout()
        self.model_combo = QComboBox()
        self.model_combo.addItem("Vosk tiếng Việt — nhanh, nhẹ", "vosk")
        self.model_combo.addItem("Faster-Whisper small — chính xác hơn", "faster-whisper")
        self.model_combo.addItem(
            "PhoWhisper small — tối ưu cho tiếng Việt",
            "phowhisper-small",
        )
        self.model_combo.addItem(
            "PhoWhisper medium — chính xác nhất, chậm hơn",
            "phowhisper-medium",
        )
        selected_model_index = self.model_combo.findData(self.config.model_engine)
        self.model_combo.setCurrentIndex(max(selected_model_index, 0))
        self.model_combo.currentIndexChanged.connect(self._model_changed)
        form.addRow("Mô hình:", self.model_combo)

        self.models_dir_edit = QLineEdit()
        self.models_dir_edit.setReadOnly(True)
        self.models_dir_change_button = QPushButton("Đổi…")
        self.models_dir_change_button.setToolTip("Chọn thư mục khác để lưu mô hình")
        self.models_dir_change_button.clicked.connect(self._choose_models_dir)
        models_dir_open_button = QPushButton("Mở")
        models_dir_open_button.setToolTip("Mở thư mục mô hình")
        models_dir_open_button.clicked.connect(self._open_models_dir)
        self.models_dir_reset_button = QPushButton("Mặc định")
        self.models_dir_reset_button.setToolTip(str(default_models_root()))
        self.models_dir_reset_button.clicked.connect(self._reset_models_dir)
        self.models_dir_edit.setMinimumWidth(240)
        # The path gets its own line; the buttons go under it.
        models_dir_buttons = QHBoxLayout()
        models_dir_buttons.setContentsMargins(0, 0, 0, 0)
        models_dir_buttons.addWidget(self.models_dir_change_button)
        models_dir_buttons.addWidget(models_dir_open_button)
        models_dir_buttons.addWidget(self.models_dir_reset_button)
        models_dir_buttons.addStretch(1)
        models_dir_layout = QVBoxLayout()
        models_dir_layout.setContentsMargins(0, 0, 0, 0)
        models_dir_layout.addWidget(self.models_dir_edit)
        models_dir_layout.addLayout(models_dir_buttons)
        models_dir_widget = QWidget()
        models_dir_widget.setLayout(models_dir_layout)
        form.addRow("Thư mục mô hình:", models_dir_widget)
        self._show_models_dir()

        self.compute_combo = QComboBox()
        for option in list_compute_options():
            self.compute_combo.addItem(option.label, option.key)
        selected_compute_index = self.compute_combo.findData(
            self.config.compute_device
        )
        # A saved GPU that is no longer present shows as "auto".
        self.compute_combo.setCurrentIndex(max(selected_compute_index, 0))
        self.compute_combo.currentIndexChanged.connect(self._compute_changed)
        form.addRow("Xử lý trên:", self.compute_combo)
        self._update_compute_enabled()

        self.device_combo = QComboBox()
        self.device_combo.currentIndexChanged.connect(self._device_changed)
        refresh_button = QPushButton("Làm mới")
        refresh_button.clicked.connect(self._refresh_devices)
        device_row = QHBoxLayout()
        device_row.addWidget(self.device_combo, 1)
        device_row.addWidget(refresh_button)
        device_widget = QWidget()
        device_widget.setLayout(device_row)
        form.addRow("Microphone:", device_widget)

        self.pause_spin = QSpinBox()
        self.pause_spin.setRange(1, 10)
        self.pause_spin.setValue(round(self.config.pause_seconds))
        self.pause_spin.setSuffix(" giây")
        self.pause_spin.valueChanged.connect(self._pause_changed)
        form.addRow("Kết thúc câu sau im lặng:", self.pause_spin)

        self.hotkey_check = QCheckBox("Bật")
        self.hotkey_check.setChecked(self.config.hotkey_enabled)
        self.hotkey_check.toggled.connect(self._hotkey_enabled_changed)
        self.hotkey_edit = QKeySequenceEdit(QKeySequence(self.config.hotkey))
        self.hotkey_edit.setMaximumSequenceLength(1)
        self.hotkey_edit.setToolTip(
            "Bấm vào đây rồi nhấn phím hoặc tổ hợp phím mới, ví dụ Ctrl+Alt+Space."
        )
        self.hotkey_edit.editingFinished.connect(self._hotkey_edited)
        self.hotkey_reset_button = QPushButton(f"Mặc định ({DEFAULT_HOTKEY})")
        self.hotkey_reset_button.clicked.connect(self._reset_hotkey)
        hotkey_row = QHBoxLayout()
        hotkey_row.setContentsMargins(0, 0, 0, 0)
        hotkey_row.addWidget(self.hotkey_check)
        hotkey_row.addWidget(self.hotkey_edit, 1)
        hotkey_row.addWidget(self.hotkey_reset_button)
        hotkey_widget = QWidget()
        hotkey_widget.setLayout(hotkey_row)
        form.addRow("Phím tắt bật/tắt nghe:", hotkey_widget)

        self.close_action_combo = QComboBox()
        self.close_action_combo.addItem("Thu về khay hệ thống", True)
        self.close_action_combo.addItem("Thoát hẳn ứng dụng", False)
        self.close_action_combo.setCurrentIndex(
            self.close_action_combo.findData(self.config.close_to_tray)
        )
        self.close_action_combo.currentIndexChanged.connect(
            self._close_action_changed
        )
        form.addRow("Khi đóng cửa sổ:", self.close_action_combo)

        self.always_on_top_check = QCheckBox("Luôn nổi trên cửa sổ khác")
        self.always_on_top_check.setChecked(self.config.always_on_top)
        self.always_on_top_check.toggled.connect(self._always_on_top_changed)

        self.show_in_tray_check = QCheckBox("Hiện câu đã nhận dạng ở khay hệ thống")
        self.show_in_tray_check.setChecked(self.config.show_recognized_in_tray)
        self.show_in_tray_check.toggled.connect(self._show_in_tray_changed)

        layout.addWidget(self.status_label)
        layout.addWidget(self.model_button)
        layout.addWidget(self.progress)
        layout.addLayout(form)
        layout.addWidget(self.always_on_top_check)
        layout.addWidget(self.show_in_tray_check)
        layout.addWidget(self.start_button)
        layout.addWidget(QLabel("Đang nhận dạng:"))
        layout.addWidget(self.preview_label)
        self.hotkey_label = QLabel()
        layout.addWidget(self.hotkey_label)
        self.setCentralWidget(container)

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip(APP_NAME)
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        show_action = QAction("Mở VoiceType", self)
        show_action.triggered.connect(self.showNormal)
        self.tray_toggle_action = QAction("Bắt đầu nghe", self)
        self.tray_toggle_action.triggered.connect(self.toggle_listening)
        quit_action = QAction("Thoát", self)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(show_action)
        menu.addAction(self.tray_toggle_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _stop_hotkey_listener(self) -> None:
        if self._hotkey_listener:
            self._hotkey_listener.stop()
            self._hotkey_listener = None

    def _apply_hotkey(self) -> None:
        """(Re)start the global hotkey listener from the current settings."""
        self._stop_hotkey_listener()
        enabled = self.config.hotkey_enabled
        self.hotkey_edit.setEnabled(enabled)
        self.hotkey_reset_button.setEnabled(enabled)
        hotkey_text = QKeySequence(self.config.hotkey).toString(
            QKeySequence.SequenceFormat.NativeText
        )
        if not enabled:
            self.hotkey_label.setText("Phím tắt toàn cục đang tắt.")
            return
        try:
            self._hotkey_listener = keyboard.GlobalHotKeys(
                {
                    to_pynput_hotkey(self.config.hotkey): (
                        lambda: self.signals.hotkey_pressed.emit()
                    )
                }
            )
            self._hotkey_listener.start()
        except (OSError, RuntimeError, ValueError) as error:
            self._hotkey_listener = None
            self.hotkey_label.setText(f"Không thể bật phím tắt {hotkey_text}.")
            self.status_label.setText(f"Không thể bật phím tắt {hotkey_text}: {error}")
            return
        self.hotkey_label.setText(
            f"Phím tắt toàn cục: {hotkey_text} bật/tắt nghe"
        )

    def _hotkey_enabled_changed(self, enabled: bool) -> None:
        self.config.hotkey_enabled = enabled
        self._save_config()
        self._apply_hotkey()

    def _hotkey_edited(self) -> None:
        sequence = self.hotkey_edit.keySequence().toString(
            QKeySequence.SequenceFormat.PortableText
        )
        if not sequence or sequence == self.config.hotkey:
            self.hotkey_edit.setKeySequence(QKeySequence(self.config.hotkey))
            return
        try:
            to_pynput_hotkey(sequence)
        except ValueError as error:
            self.hotkey_edit.setKeySequence(QKeySequence(self.config.hotkey))
            QMessageBox.warning(self, "Phím tắt không dùng được", str(error))
            return
        self._set_hotkey(sequence)

    def _reset_hotkey(self) -> None:
        self.hotkey_edit.setKeySequence(QKeySequence(DEFAULT_HOTKEY))
        self._set_hotkey(DEFAULT_HOTKEY)

    def _set_hotkey(self, sequence: str) -> None:
        self.config.hotkey = sequence
        self._save_config()
        self._apply_hotkey()

    def _refresh_devices(self) -> None:
        selected_device = self.config.input_device
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        self.device_combo.addItem("Microphone mặc định", None)
        try:
            for index, device in enumerate(sd.query_devices()):
                if device["max_input_channels"] > 0:
                    self.device_combo.addItem(device["name"], index)
        except Exception as error:
            self.status_label.setText(f"Không lấy được danh sách microphone: {error}")

        selected_index = self.device_combo.findData(selected_device)
        self.device_combo.setCurrentIndex(max(selected_index, 0))
        self.device_combo.blockSignals(False)

    def _device_changed(self, index: int) -> None:
        self.config.input_device = self.device_combo.itemData(index)
        self._save_config()

    def _pause_changed(self, value: int) -> None:
        self.config.pause_seconds = float(value)
        self._save_config()

    def _model_changed(self, index: int) -> None:
        self.config.model_engine = self.model_combo.itemData(index)
        self._save_config()
        self._update_model_state()
        self._update_compute_enabled()

    def _compute_changed(self, index: int) -> None:
        self.config.compute_device = self.compute_combo.itemData(index)
        self._save_config()

    def _update_compute_enabled(self, running: bool = False) -> None:
        whisper = is_whisper_engine(self.config.model_engine)
        self.compute_combo.setEnabled(whisper and not running)
        self.compute_combo.setToolTip(
            "" if whisper else "Vosk chỉ chạy trên CPU; GPU dùng cho các mô hình Whisper."
        )

    def _always_on_top_changed(self, enabled: bool) -> None:
        self.config.always_on_top = enabled
        was_visible = self.isVisible()
        was_minimized = self.isMinimized()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if was_visible:
            if was_minimized:
                self.showMinimized()
            else:
                self.show()
        self._save_config()

    def _show_in_tray_changed(self, enabled: bool) -> None:
        self.config.show_recognized_in_tray = enabled
        self._save_config()

    def _close_action_changed(self, index: int) -> None:
        self.config.close_to_tray = self.close_action_combo.itemData(index)
        self._save_config()

    def _show_models_dir(self) -> None:
        path = str(models_root())
        self.models_dir_edit.setText(path)
        self.models_dir_edit.setToolTip(path)
        self.models_dir_edit.setCursorPosition(0)
        self.models_dir_reset_button.setEnabled(bool(self.config.models_dir))

    def _open_models_dir(self) -> None:
        root = models_root()
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.warning(self, "Không mở được thư mục", str(error))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))

    def _choose_models_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Chọn thư mục lưu mô hình", str(models_root())
        )
        if chosen:
            self._change_models_dir(Path(chosen))

    def _reset_models_dir(self) -> None:
        self._change_models_dir(default_models_root())

    def _change_models_dir(self, new_root: Path) -> None:
        """Use ``new_root`` for the models, offering to move the installed ones."""
        if self._downloading_model or self._moving_models or (
            self.worker and self.worker.isRunning()
        ):
            QMessageBox.information(
                self,
                "Chưa đổi được thư mục",
                "Hãy dừng nghe và chờ tải/chuyển mô hình xong rồi đổi thư mục.",
            )
            return
        old_root = models_root()
        new_root = new_root.resolve()
        if new_root == old_root.resolve():
            return
        try:
            new_root.mkdir(parents=True, exist_ok=True)
            # Fails early, before anything moves, if the folder is read-only.
            with tempfile.TemporaryFile(dir=new_root):
                pass
        except OSError as error:
            QMessageBox.critical(
                self,
                "Không dùng được thư mục",
                f"Không thể ghi vào thư mục:\n{new_root}\n\n{error}",
            )
            return

        installed = [name for name in model_subfolders() if (old_root / name).is_dir()]
        move = False
        if installed:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle("Chuyển mô hình đã tải?")
            box.setText(
                "Chuyển các mô hình đã tải sang thư mục mới?\n\n"
                + "\n".join(f"• {name}" for name in installed)
            )
            box.setInformativeText(
                "Nếu không chuyển, chúng vẫn nằm ở thư mục cũ và cần tải lại "
                "vào thư mục mới."
            )
            move_button = box.addButton("Chuyển", QMessageBox.ButtonRole.AcceptRole)
            keep_button = box.addButton(
                "Không chuyển", QMessageBox.ButtonRole.DestructiveRole
            )
            box.addButton("Hủy", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(move_button)
            box.exec()
            if box.clickedButton() not in (move_button, keep_button):
                return
            move = box.clickedButton() is move_button

        default = new_root == default_models_root().resolve()
        self.config.models_dir = "" if default else str(new_root)
        self._save_config()
        set_models_root(self.config.models_dir)
        self._show_models_dir()
        if not move:
            self._update_model_state()
            return

        self._moving_models = True
        self._set_models_busy(True)
        self.status_label.setText("Đang chuyển mô hình sang thư mục mới…")

        def run_move() -> None:
            try:
                moved = move_models(old_root, new_root)
            except Exception as error:
                self.signals.models_move_failed.emit(str(error))
            else:
                self.signals.models_moved.emit(moved)

        threading.Thread(target=run_move, daemon=True).start()

    def _set_models_busy(self, busy: bool) -> None:
        self.progress.setRange(0, 0)
        self.progress.setVisible(busy)
        for widget in (
            self.start_button,
            self.model_button,
            self.model_combo,
            self.models_dir_change_button,
            self.models_dir_reset_button,
        ):
            widget.setEnabled(not busy)
        self.tray_toggle_action.setEnabled(not busy)

    def _models_moved(self, moved: list) -> None:
        self._moving_models = False
        self._set_models_busy(False)
        self._show_models_dir()
        self._update_model_state()
        self.tray.showMessage(
            APP_NAME, f"Đã chuyển {len(moved)} mô hình sang {models_root()}."
        )

    def _models_move_failed(self, error: str) -> None:
        self._moving_models = False
        self._set_models_busy(False)
        self._show_models_dir()
        self._update_model_state()
        QMessageBox.critical(
            self,
            "Lỗi chuyển mô hình",
            f"Không chuyển hết được mô hình sang {models_root()}:\n{error}\n\n"
            "Mô hình chưa chuyển vẫn nằm ở thư mục cũ.",
        )

    def _save_config(self) -> None:
        try:
            self.config.save()
        except OSError as error:
            QMessageBox.critical(
                self,
                "Lỗi lưu cài đặt",
                f"Không thể lưu cài đặt VoiceType:\n{error}",
            )

    def _update_model_state(self) -> None:
        engine = self.config.model_engine
        installed = is_engine_installed(engine)
        self.model_button.setVisible(not installed)
        if is_whisper_engine(engine):
            spec = WHISPER_MODELS[engine]
            self.model_button.setText(f"Tải {spec.label} ({spec.size_label})")
        else:
            self.model_button.setText("Tải mô hình tiếng Việt (78 MB)")
        self.start_button.setEnabled(installed)
        if installed:
            self.status_label.setText(f"{engine_label(engine)} đã sẵn sàng.")
        else:
            self.status_label.setText("Cần tải mô hình để bắt đầu nhận dạng offline.")

    def _download_model(self) -> None:
        if self._downloading_model:
            return
        self._downloading_model = True
        self.model_button.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.setVisible(True)
        engine = self.config.model_engine
        self.status_label.setText(f"Đang tải mô hình {engine_label(engine)}…")
        # Switching models mid-download would mislabel the result.
        self.model_combo.setEnabled(False)

        def report_progress(downloaded: int, total: int | None) -> None:
            self.signals.model_progress.emit(downloaded, total or 0)

        def run_download() -> None:
            try:
                if is_whisper_engine(engine):
                    path = download_faster_whisper_model(report_progress, engine)
                else:
                    path = download_model(report_progress)
            except Exception as error:
                self.signals.model_failed.emit(str(error))
            else:
                self.signals.model_finished.emit(str(path))

        threading.Thread(target=run_download, daemon=True).start()

    def _update_download_progress(self, downloaded: int, total: int) -> None:
        if total > 0:
            self.progress.setRange(0, 100)
            self.progress.setValue(min(100, downloaded * 100 // total))
        else:
            self.progress.setRange(0, 0)

    def _model_downloaded(self, path: str) -> None:
        self._downloading_model = False
        self.progress.setVisible(False)
        self.model_button.setEnabled(True)
        self.model_combo.setEnabled(True)
        self._update_model_state()
        name = engine_label(self.config.model_engine)
        self.tray.showMessage(APP_NAME, f"Đã cài mô hình {name} offline.")

    def _model_download_failed(self, error: str) -> None:
        self._downloading_model = False
        self.progress.setVisible(False)
        self.model_button.setEnabled(True)
        self.model_combo.setEnabled(True)
        self.status_label.setText("Không tải được mô hình.")
        QMessageBox.critical(
            self,
            "Lỗi tải mô hình",
            f"Không thể tải/cài mô hình "
            f"{engine_label(self.config.model_engine)}:\n{error}",
        )

    def _hotkey_toggle(self) -> None:
        """Toggle listening from the global hotkey and say so in a popup.

        The window is usually hidden or behind the app being dictated into,
        so the user would not otherwise see whether listening started.
        """
        was_running = bool(self.worker and self.worker.isRunning())
        self.toggle_listening()
        if was_running:
            self.toast.show_message("Đã dừng nghe")
        elif self.worker and self.worker.isRunning():
            self.toast.show_message("Bắt đầu nghe — hãy nói")

    def toggle_listening(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.start_button.setEnabled(False)
            self.tray_toggle_action.setEnabled(False)
            self.status_label.setText("Đang dừng và hoàn tất câu hiện tại…")
            return

        engine = self.config.model_engine
        if not is_engine_installed(engine):
            QMessageBox.information(
                self,
                "Chưa có mô hình",
                "Hãy tải mô hình đã chọn trước khi bắt đầu.",
            )
            return

        device = self.device_combo.currentData()
        model_path = engine_model_path(engine)
        self.worker = TranscriptionWorker(
            str(model_path),
            device,
            self.config.pause_seconds,
            self.config.silence_threshold,
            engine=engine,
            compute_device=self.config.compute_device,
        )
        self.worker.status_changed.connect(self._status_changed)
        self.worker.preview_changed.connect(self.preview_label.setText)
        self.worker.sentence_ready.connect(self._insert_sentence)
        self.worker.error_occurred.connect(self._show_worker_error)
        self.worker.finished.connect(self._worker_finished)
        self.start_button.setText("Dừng nghe")
        self.tray_toggle_action.setText("Dừng nghe")
        self.worker.start()

    def _insert_sentence(self, sentence: str) -> None:
        try:
            self.inserter.insert(sentence + " ")
        except Exception as error:
            self._show_worker_error(
                f"Không thể chèn văn bản. Hãy kiểm tra quyền Accessibility/"
                f"clipboard trên macOS hoặc quyền nhập bàn phím: {error}"
            )
            return
        if self.config.show_recognized_in_tray:
            self.tray.showMessage(APP_NAME, f"Đã chèn: {sentence}")

    def _show_worker_error(self, error: str) -> None:
        self.status_label.setText(f"Lỗi: {error}")
        self.tray.showMessage(APP_NAME, error, QSystemTrayIcon.MessageIcon.Warning)

    def _status_changed(self, status: str) -> None:
        self.status_label.setText(status)
        running = status.startswith(("Đang nạp", "Đang nghe"))
        self.start_button.setEnabled(True)
        self.start_button.setText("Dừng nghe" if running else "Bắt đầu nghe")
        self.tray_toggle_action.setEnabled(True)
        self.tray_toggle_action.setText("Dừng nghe" if running else "Bắt đầu nghe")
        self.device_combo.setEnabled(not running)
        self.model_combo.setEnabled(not running)
        self._update_compute_enabled(running)
        self.pause_spin.setEnabled(not running)
        self.tray.setToolTip(f"{APP_NAME} — {status}")

    def _worker_finished(self) -> None:
        self.start_button.setEnabled(True)
        self.start_button.setText("Bắt đầu nghe")
        self.tray_toggle_action.setEnabled(True)
        self.tray_toggle_action.setText("Bắt đầu nghe")

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.showNormal()
            self.activateWindow()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.config.close_to_tray and self.tray.isVisible():
            event.ignore()
            self.hide()
            self.tray.showMessage(APP_NAME, "Ứng dụng tiếp tục chạy nền.")
        else:
            event.accept()
            # The app keeps running after its last window closes (for the
            # tray), so quit explicitly.
            QApplication.instance().quit()

    def shutdown(self) -> None:
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.worker.wait()
        self._stop_hotkey_listener()
        self.toast.hide()
        self.tray.hide()


def main() -> int:
    application = QApplication(sys.argv)
    application.setApplicationName(APP_NAME)
    # Matches voicetype.desktop from the Linux package, so the desktop shows the
    # menu entry's name and icon for the window.
    application.setDesktopFileName("voicetype")
    # Also used by message boxes, including the startup error below.
    application.setWindowIcon(app_icon(application.windowIcon()))
    application.setQuitOnLastWindowClosed(False)
    try:
        window = VoiceTypeWindow()
    except Exception as error:
        QMessageBox.critical(
            None,
            "Không thể khởi động VoiceType",
            str(error),
        )
        return 1
    application.aboutToQuit.connect(window.shutdown)
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
