import base64
import getpass
import html
import json
import os
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QIcon, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

CONFIG_PATH = Path.home() / ".obsidian_git_sync.json"
MAX_HISTORY = 10

DEFAULT_GITIGNORE = """# Obsidian локальное состояние (часто вызывает конфликты между ОС)
.obsidian/workspace.json
.obsidian/workspace-mobile.json
.obsidian/cache

# Системные файлы Windows / macOS / Linux
.DS_Store
Thumbs.db
desktop.ini
"""

DARK_STYLESHEET = """
QMainWindow, QDialog, QWidget {
    background-color: #1e1e1e;
    color: #dcddde;
    font-family: "Segoe UI", "Inter", "SF Pro Text", sans-serif;
    font-size: 13px;
}

QLabel#Title {
    font-size: 18px;
    font-weight: 700;
    color: #ffffff;
}

QLabel#SectionLabel {
    color: #9e9ea7;
    font-size: 12px;
    font-weight: 600;
}

QLabel#StatusBadge {
    background-color: #262626;
    border: 1px solid #383838;
    border-radius: 6px;
    padding: 6px 10px;
    color: #b9bbbe;
}

QLineEdit, QComboBox {
    background-color: #262626;
    border: 1px solid #3a3a3a;
    border-radius: 6px;
    padding: 7px 10px;
    color: #ececec;
    selection-background-color: #7f6df2;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #7f6df2;
}

QComboBox QLineEdit {
    background-color: transparent;
    border: none;
    padding: 0px;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #9e9ea7;
}

QComboBox QAbstractItemView, QListWidget {
    background-color: #18181b;
    border: 1px solid #3a3a3a;
    border-radius: 6px;
    color: #ececec;
    selection-background-color: #6c5ce7;
    selection-color: #ffffff;
    outline: 0;
}

QListWidget::item {
    padding: 6px 8px;
}

QPushButton {
    background-color: #323236;
    border: 1px solid #44444a;
    border-radius: 6px;
    padding: 8px 14px;
    color: #ececec;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #3f3f46;
}

QPushButton:pressed {
    background-color: #2a2a2e;
}

QPushButton:disabled {
    background-color: #262629;
    color: #66666e;
    border-color: #303034;
}

QPushButton#SmallBtn {
    padding: 4px 12px;
    font-size: 12px;
}

QPushButton#DangerBtn {
    background-color: #5c2630;
    border: 1px solid #7a3340;
}

QPushButton#DangerBtn:hover {
    background-color: #702e3a;
}

QPushButton#PullBtn {
    background-color: #256f4d;
    border: 1px solid #2f8a60;
    font-size: 14px;
    padding: 12px;
}

QPushButton#PullBtn:hover {
    background-color: #2d845c;
}

QPushButton#PushBtn {
    background-color: #6c5ce7;
    border: 1px solid #7f6df2;
    font-size: 14px;
    padding: 12px;
}

QPushButton#PushBtn:hover {
    background-color: #7d6ef0;
}

QTextEdit#LogBox {
    background-color: #141416;
    border: 1px solid #2e2e32;
    border-radius: 6px;
    padding: 8px;
    font-family: "JetBrains Mono", "Cascadia Code", "SF Mono", "Consolas", monospace;
    font-size: 12px;
    color: #d0d0d5;
}

QFrame#Divider {
    background-color: #2f2f34;
    max-height: 1px;
}
"""


def resolve_git_environment() -> tuple[str | None, dict[str, str], bool]:
    """Ищет встроенный bundled_git рядом с приложением, иначе берет системный git."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"

    # Фикс конфликта OpenSSL/libcurl в Linux AppImage (PyInstaller подменяет LD_LIBRARY_PATH)
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        lp_orig = env.get("LD_LIBRARY_PATH_ORIG")
        if lp_orig:
            env["LD_LIBRARY_PATH"] = lp_orig
        else:
            env.pop("LD_LIBRARY_PATH", None)

    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates = [
            exe_dir / "bundled_git",
            exe_dir.parent / "Resources" / "bundled_git",
        ]
    else:
        candidates = [Path(__file__).resolve().parent / "bundled_git"]

    for git_root in candidates:
        if not git_root.is_dir():
            continue

        if sys.platform == "win32":
            git_bin = git_root / "cmd" / "git.exe"
            if git_bin.is_file():
                env["PATH"] = f"{git_root / 'cmd'};{env.get('PATH', '')}"
                return str(git_bin), env, True
        else:
            git_bin = git_root / "bin" / "git"
            if git_bin.is_file():
                env["PATH"] = f"{git_root / 'bin'}:{env.get('PATH', '')}"
                exec_path = git_root / "libexec" / "git-core"
                if exec_path.is_dir():
                    env["GIT_EXEC_PATH"] = str(exec_path)
                tmpl_dir = git_root / "share" / "git-core" / "templates"
                if tmpl_dir.is_dir():
                    env["GIT_TEMPLATE_DIR"] = str(tmpl_dir)
                ca_file = git_root / "ssl" / "cacert.pem"
                if ca_file.is_file():
                    env["GIT_SSL_CAINFO"] = str(ca_file)
                env["GIT_CONFIG_NOSYSTEM"] = "1"
                return str(git_bin), env, True

    return shutil.which("git"), env, False


GIT_BIN, BASE_GIT_ENV, IS_BUNDLED_GIT = resolve_git_environment()


def run_git(
    cwd: Path, args: list[str], token: str = ""
) -> tuple[int, str, str]:
    """Запускает встроенный или системный git без окна консоли и с поддержкой кириллицы."""
    if not GIT_BIN:
        return 1, "", "Git не найден."

    env = BASE_GIT_ENV.copy()
    cmd = [GIT_BIN, "-c", "core.quotepath=false"]

    if token:
        b64 = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
        cmd.extend(["-c", f"http.extraHeader=AUTHORIZATION: basic {b64}"])
        env["GCM_INTERACTIVE"] = "never"

    cmd.extend(args)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        creationflags=creationflags,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def is_auth_error(err: str) -> bool:
    markers = (
        "Authentication failed",
        "Permission denied",
        "could not read Username",
        "terminal prompts disabled",
        "Repository not found",
        "403",
    )
    return any(m in err for m in markers)


def ensure_git_identity(vault: Path, log):
    """Если на ПК не заданы user.name / user.email, прописывает их локально в репо."""
    _, name, _ = run_git(vault, ["config", "user.name"])
    _, email, _ = run_git(vault, ["config", "user.email"])

    user = getpass.getuser() or "obsidian"
    if not name:
        run_git(vault, ["config", "user.name", user])
        log(f"Локально задан git user.name = {user}", "info")
    if not email:
        default_email = f"{user}@obsidian.local"
        run_git(vault, ["config", "user.email", default_email])
        log(f"Локально задан git user.email = {default_email}", "info")


class GitIgnoreDialog(QDialog):
    def __init__(self, vault: Path, log_cb, parent=None):
        super().__init__(parent)
        self.vault = vault.resolve()
        self.gitignore_path = self.vault / ".gitignore"
        self.log_cb = log_cb
        self.setWindowTitle("Исключения (.gitignore)")
        self.setMinimumSize(520, 440)
        self._build_ui()
        self._reload_list()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        hint = QLabel(
            "Файлы и папки из этого списка не будут выгружаться в Git-репозиторий."
        )
        hint.setObjectName("SectionLabel")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # Кнопки выбора файла / папки
        pick_row = QHBoxLayout()
        btn_file = QPushButton("+ Добавить файл...")
        btn_file.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_file.clicked.connect(self._add_file)
        pick_row.addWidget(btn_file)

        btn_folder = QPushButton("+ Добавить папку...")
        btn_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_folder.clicked.connect(self._add_folder)
        pick_row.addWidget(btn_folder)
        layout.addLayout(pick_row)

        # Ручной ввод маски
        manual_row = QHBoxLayout()
        self.manual_input = QLineEdit()
        self.manual_input.setPlaceholderText("Или введите шаблон вручную (например: *.pdf, temp/)...")
        self.manual_input.returnPressed.connect(self._add_manual)
        manual_row.addWidget(self.manual_input)

        btn_add = QPushButton("Добавить")
        btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add.clicked.connect(self._add_manual)
        manual_row.addWidget(btn_add)
        layout.addLayout(manual_row)

        # Галочка отвязки уже отслеживаемых файлов
        self.untrack_cb = QCheckBox(
            "Убрать уже залитые файлы из Git (git rm --cached; файлы на диске останутся)"
        )
        self.untrack_cb.setChecked(True)
        layout.addWidget(self.untrack_cb)

        # Список текущих правил
        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        layout.addWidget(self.list_widget, stretch=1)

        # Нижние кнопки
        bottom_row = QHBoxLayout()
        btn_remove = QPushButton("Удалить выбранное")
        btn_remove.setObjectName("DangerBtn")
        btn_remove.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_remove.clicked.connect(self._remove_selected)
        bottom_row.addWidget(btn_remove)

        bottom_row.addStretch()

        btn_close = QPushButton("Готово")
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        bottom_row.addWidget(btn_close)
        layout.addLayout(bottom_row)

    def _read_lines(self) -> list[str]:
        if not self.gitignore_path.exists():
            return DEFAULT_GITIGNORE.splitlines()
        return self.gitignore_path.read_text(encoding="utf-8", errors="replace").splitlines()

    def _write_lines(self, lines: list[str]):
        content = "\n".join(lines).rstrip() + "\n"
        self.gitignore_path.write_text(content, encoding="utf-8")

    def _reload_list(self):
        self.list_widget.clear()
        for line in self._read_lines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                self.list_widget.addItem(stripped)

    def _append_pattern(self, pattern: str):
        pattern = pattern.strip().replace("\\", "/")
        if not pattern:
            return
        lines = self._read_lines()
        existing = {l.strip() for l in lines if l.strip() and not l.strip().startswith("#")}
        if pattern in existing:
            self.log_cb(f".gitignore уже содержит: {pattern}", "info")
            return

        lines.append(pattern)
        self._write_lines(lines)
        self._reload_list()
        self.log_cb(f"Добавлено в .gitignore: {pattern}", "ok")

        if self.untrack_cb.isChecked() and (self.vault / ".git").exists():
            target = pattern.rstrip("/")
            if target and not any(ch in target for ch in ("*", "?", "[")):
                c, out, err = run_git(
                    self.vault,
                    ["rm", "-r", "--cached", "--ignore-unmatch", "--", target],
                )
                if c == 0 and out:
                    self.log_cb(f"Убрано из отслеживания Git:\n{out}", "info")
                elif c != 0 and err:
                    self.log_cb(f"git rm --cached: {err}", "err")

    def _add_file(self):
        selected, _ = QFileDialog.getOpenFileName(
            self, "Выберите файл для исключения", str(self.vault)
        )
        if not selected:
            return
        path = Path(selected).resolve()
        try:
            rel = path.relative_to(self.vault)
        except ValueError:
            QMessageBox.warning(
                self, "Ошибка", "Нужно выбрать файл внутри папки хранилища Obsidian."
            )
            return
        if rel.parts and rel.parts[0] == ".git":
            return
        self._append_pattern(rel.as_posix())

    def _add_folder(self):
        selected = QFileDialog.getExistingDirectory(
            self, "Выберите папку для исключения", str(self.vault)
        )
        if not selected:
            return
        path = Path(selected).resolve()
        if path == self.vault:
            QMessageBox.warning(
                self, "Ошибка", "Нельзя добавить в .gitignore саму корневую папку хранилища."
            )
            return
        try:
            rel = path.relative_to(self.vault)
        except ValueError:
            QMessageBox.warning(
                self, "Ошибка", "Нужно выбрать папку внутри хранилища Obsidian."
            )
            return
        if rel.parts and rel.parts[0] == ".git":
            return
        self._append_pattern(rel.as_posix().rstrip("/") + "/")

    def _add_manual(self):
        val = self.manual_input.text().strip()
        if val:
            self._append_pattern(val)
            self.manual_input.clear()

    def _remove_selected(self):
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            return
        to_remove = {item.text() for item in selected_items}
        lines = [l for l in self._read_lines() if l.strip() not in to_remove]
        self._write_lines(lines)
        self._reload_list()
        self.log_cb(f"Удалено из .gitignore: {', '.join(sorted(to_remove))}", "info")


class GitWorker(QThread):
    log_signal = Signal(str, str)
    done_signal = Signal(bool)

    def __init__(self, task_fn):
        super().__init__()
        self.task_fn = task_fn

    def run(self):
        try:
            ok = self.task_fn(self.log_signal.emit)
            self.done_signal.emit(bool(ok))
        except Exception as exc:
            self.log_signal.emit(f"Критическая ошибка: {exc}", "err")
            self.done_signal.emit(False)


class ObsidianSyncWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Obsidian Git Sync")
        self.setMinimumSize(660, 580)
        self.worker: GitWorker | None = None
        self._loading_config = False
        self.recent_paths: list[str] = []
        self.recent_remotes: list[str] = []

        self._build_ui()
        self._load_config()
        self._check_git_installed()
        self.refresh_status()

    def _make_history_combo(self, placeholder: str) -> QComboBox:
        combo = QComboBox()
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        combo.setMinimumContentsLength(10)
        if combo.lineEdit() is not None:
            combo.lineEdit().setPlaceholderText(placeholder)
        return combo

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(11)

        # Заголовок
        header_row = QHBoxLayout()
        title = QLabel("Obsidian Git Sync")
        title.setObjectName("Title")
        header_row.addWidget(title)
        header_row.addStretch()

        self.ignore_btn = QPushButton(".gitignore")
        self.ignore_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ignore_btn.setToolTip("Добавить или убрать файлы и папки из .gitignore")
        self.ignore_btn.clicked.connect(self.open_gitignore_dialog)
        header_row.addWidget(self.ignore_btn)

        self.refresh_btn = QPushButton("Обновить статус")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh_status)
        header_row.addWidget(self.refresh_btn)
        layout.addLayout(header_row)

        # Статус репозитория
        self.status_badge = QLabel("Статус: папка не выбрана")
        self.status_badge.setObjectName("StatusBadge")
        layout.addWidget(self.status_badge)

        # Выбор папки хранилища
        lbl_folder = QLabel("Папка хранилища Obsidian")
        lbl_folder.setObjectName("SectionLabel")
        layout.addWidget(lbl_folder)

        folder_row = QHBoxLayout()
        self.path_input = self._make_history_combo("Путь к папке с конспектами...")
        self.path_input.editTextChanged.connect(lambda _: self._save_config())
        self.path_input.activated.connect(lambda _: self._on_path_changed())
        if self.path_input.lineEdit() is not None:
            self.path_input.lineEdit().editingFinished.connect(self._on_path_changed)
        folder_row.addWidget(self.path_input, stretch=1)

        self.browse_btn = QPushButton("Обзор...")
        self.browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_btn.clicked.connect(self.browse_folder)
        folder_row.addWidget(self.browse_btn)
        layout.addLayout(folder_row)

        # URL репозитория, ветка и кнопка инициализации
        repo_grid = QGridLayout()
        repo_grid.setHorizontalSpacing(8)
        repo_grid.setVerticalSpacing(6)
        repo_grid.setColumnStretch(0, 1)

        lbl_remote = QLabel("Git-репозиторий (HTTPS или SSH)")
        lbl_remote.setObjectName("SectionLabel")
        lbl_branch = QLabel("Ветка")
        lbl_branch.setObjectName("SectionLabel")

        self.remote_input = self._make_history_combo(
            "https://github.com/user/obsidian-notes.git"
        )
        self.remote_input.editTextChanged.connect(lambda _: self._save_config())
        self.remote_input.activated.connect(lambda _: self._save_config())

        self.branch_input = QLineEdit("main")
        self.branch_input.setFixedWidth(110)
        self.branch_input.textChanged.connect(lambda _: self._save_config())

        self.init_btn = QPushButton("Инициализировать")
        self.init_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.init_btn.clicked.connect(self.start_init)

        repo_grid.addWidget(lbl_remote, 0, 0)
        repo_grid.addWidget(lbl_branch, 0, 1)
        repo_grid.addWidget(self.remote_input, 1, 0)
        repo_grid.addWidget(self.branch_input, 1, 1)
        repo_grid.addWidget(self.init_btn, 1, 2)
        layout.addLayout(repo_grid)

        # Токен GitHub
        lbl_token = QLabel("Токен GitHub (опционально — нужен для приватного HTTPS-репо на новом ПК)")
        lbl_token.setObjectName("SectionLabel")
        layout.addWidget(lbl_token)

        self.token_input = QLineEdit()
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_input.setPlaceholderText("ghp_... или github_pat_... (можно оставить пустым, если Git уже авторизован)")
        self.token_input.textChanged.connect(lambda _: self._save_config())
        layout.addWidget(self.token_input)

        # Разделитель
        divider = QFrame()
        divider.setObjectName("Divider")
        layout.addWidget(divider)

        # Комментарий коммита
        self.commit_input = QLineEdit()
        self.commit_input.setPlaceholderText(
            "Комментарий к коммиту (оставьте пустым для авто-даты и имени ПК)"
        )
        layout.addWidget(self.commit_input)

        # Главные кнопки
        actions_row = QHBoxLayout()
        actions_row.setSpacing(12)

        self.pull_btn = QPushButton("↓  Загрузить (Pull)")
        self.pull_btn.setObjectName("PullBtn")
        self.pull_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pull_btn.clicked.connect(self.start_pull)
        actions_row.addWidget(self.pull_btn)

        self.push_btn = QPushButton("↑  Выгрузить (Commit + Push)")
        self.push_btn.setObjectName("PushBtn")
        self.push_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.push_btn.clicked.connect(self.start_push)
        actions_row.addWidget(self.push_btn)
        layout.addLayout(actions_row)

        # Лог операций
        log_header = QHBoxLayout()
        lbl_log = QLabel("Лог Git")
        lbl_log.setObjectName("SectionLabel")
        log_header.addWidget(lbl_log)
        log_header.addStretch()

        clear_btn = QPushButton("Очистить")
        clear_btn.setObjectName("SmallBtn")
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(lambda: self.log_box.clear())
        log_header.addWidget(clear_btn)
        layout.addLayout(log_header)

        self.log_box = QTextEdit()
        self.log_box.setObjectName("LogBox")
        self.log_box.setReadOnly(True)
        layout.addWidget(self.log_box, stretch=1)

    def append_log(self, text: str, level: str = "info"):
        colors = {
            "cmd": "#7aa2f7",
            "info": "#c0caf5",
            "ok": "#73daca",
            "err": "#f7768e",
        }
        color = colors.get(level, "#c0caf5")
        safe_text = html.escape(text).replace("\n", "<br>")
        self.log_box.append(f'<span style="color:{color};">{safe_text}</span>')
        cursor = self.log_box.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.log_box.setTextCursor(cursor)

    def _check_git_installed(self):
        if not GIT_BIN:
            self.append_log(
                "Git не найден ни внутри приложения, ни в системе.",
                "err",
            )
            self._set_busy(True)
        elif IS_BUNDLED_GIT:
            self.append_log("Режим автономии: используется встроенный Git.", "ok")

    def _push_history(self, items: list[str], value: str) -> list[str]:
        val = value.strip()
        if not val:
            return items
        cleaned = [x for x in items if x != val]
        cleaned.insert(0, val)
        return cleaned[:MAX_HISTORY]

    def _sync_combo_items(self, combo: QComboBox, items: list[str], current: str):
        self._loading_config = True
        try:
            combo.clear()
            combo.addItems(items)
            combo.setCurrentText(current)
        finally:
            self._loading_config = False

    def _remember_current_inputs(self):
        path_val = self.path_input.currentText().strip()
        remote_val = self.remote_input.currentText().strip()

        self.recent_paths = self._push_history(self.recent_paths, path_val)
        self.recent_remotes = self._push_history(self.recent_remotes, remote_val)

        self._sync_combo_items(self.path_input, self.recent_paths, path_val)
        self._sync_combo_items(self.remote_input, self.recent_remotes, remote_val)
        self._save_config()

    def _load_config(self):
        if not CONFIG_PATH.exists():
            return
        self._loading_config = True
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            vault_path = data.get("vault_path", "").strip()
            remote_url = data.get("remote_url", "").strip()
            branch = (data.get("branch", "main") or "main").strip()
            token = data.get("token", "").strip()

            self.recent_paths = [
                p for p in data.get("recent_paths", []) if isinstance(p, str) and p.strip()
            ]
            self.recent_remotes = [
                r for r in data.get("recent_remotes", []) if isinstance(r, str) and r.strip()
            ]

            self.recent_paths = self._push_history(self.recent_paths, vault_path)
            self.recent_remotes = self._push_history(self.recent_remotes, remote_url)

            self.path_input.clear()
            self.path_input.addItems(self.recent_paths)
            self.path_input.setCurrentText(vault_path)

            self.remote_input.clear()
            self.remote_input.addItems(self.recent_remotes)
            self.remote_input.setCurrentText(remote_url)

            self.branch_input.setText(branch)
            self.token_input.setText(token)
        except Exception as exc:
            self.append_log(f"Не удалось прочитать настройки: {exc}", "err")
        finally:
            self._loading_config = False

    def _save_config(self):
        if self._loading_config:
            return
        data = {
            "vault_path": self.path_input.currentText().strip(),
            "remote_url": self.remote_input.currentText().strip(),
            "branch": self.branch_input.text().strip() or "main",
            "token": self.token_input.text().strip(),
            "recent_paths": self.recent_paths,
            "recent_remotes": self.recent_remotes,
        }
        try:
            CONFIG_PATH.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            if sys.platform != "win32":
                os.chmod(CONFIG_PATH, 0o600)
        except Exception as exc:
            self.append_log(f"Не удалось сохранить настройки: {exc}", "err")

    def closeEvent(self, event):
        self._remember_current_inputs()
        super().closeEvent(event)

    def _set_busy(self, busy: bool):
        for btn in (
            self.pull_btn,
            self.push_btn,
            self.init_btn,
            self.browse_btn,
            self.refresh_btn,
            self.ignore_btn,
        ):
            btn.setDisabled(busy)

    def open_gitignore_dialog(self):
        raw_path = self.path_input.currentText().strip()
        if not raw_path or not Path(raw_path).expanduser().is_dir():
            self.append_log("Сначала выберите существующую папку хранилища.", "err")
            return
        dlg = GitIgnoreDialog(Path(raw_path).expanduser(), self.append_log, self)
        dlg.exec()
        self.refresh_status()

    def browse_folder(self):
        start_dir = self.path_input.currentText().strip() or str(Path.home())
        selected = QFileDialog.getExistingDirectory(
            self, "Выберите папку хранилища Obsidian", start_dir
        )
        if selected:
            self.path_input.setCurrentText(selected)
            self._on_path_changed()

    def _on_path_changed(self):
        raw_path = self.path_input.currentText().strip()
        if raw_path:
            vault = Path(raw_path).expanduser()
            if vault.is_dir() and (vault / ".git").exists():
                code, url, _ = run_git(vault, ["remote", "get-url", "origin"])
                if code == 0 and url:
                    self.remote_input.setCurrentText(url)
                code, br, _ = run_git(vault, ["symbolic-ref", "--short", "HEAD"])
                if code == 0 and br:
                    self.branch_input.setText(br)
        self._remember_current_inputs()
        self.refresh_status()

    def refresh_status(self):
        raw_path = self.path_input.currentText().strip()
        if not raw_path:
            self.status_badge.setText("Статус: папка не выбрана")
            return

        vault = Path(raw_path).expanduser()
        if not vault.is_dir():
            self.status_badge.setText("Статус: папка не существует")
            return

        if not (vault / ".git").exists():
            self.status_badge.setText(
                "Статус: Git не инициализирован — нажмите «Инициализировать»"
            )
            return

        _, branch, _ = run_git(vault, ["symbolic-ref", "--short", "HEAD"])
        branch = branch or self.branch_input.text().strip() or "main"
        _, porcelain, _ = run_git(vault, ["status", "--porcelain"])
        changed = len([line for line in porcelain.splitlines() if line.strip()])

        if changed == 0:
            self.status_badge.setText(
                f"Статус: готово | Ветка: {branch} | Все изменения сохранены"
            )
        else:
            self.status_badge.setText(
                f"Статус: есть несохраненные файлы ({changed}) | Ветка: {branch}"
            )

    def _run_task(self, task_fn):
        self._remember_current_inputs()
        self._set_busy(True)
        self.worker = GitWorker(task_fn)
        self.worker.log_signal.connect(self.append_log)
        self.worker.done_signal.connect(self._on_task_done)
        self.worker.start()

    def _on_task_done(self, _ok: bool):
        self._set_busy(False)
        self.refresh_status()

    def _validate_inputs(
        self, require_git: bool = True
    ) -> tuple[Path, str, str, str] | None:
        raw_path = self.path_input.currentText().strip()
        if not raw_path:
            self.append_log("Укажите папку хранилища Obsidian.", "err")
            return None

        vault = Path(raw_path).expanduser()
        if require_git and not (vault / ".git").exists():
            self.append_log(
                "В выбранной папке нет Git-репозитория. Сначала нажмите «Инициализировать».",
                "err",
            )
            return None

        remote = self.remote_input.currentText().strip()
        branch = self.branch_input.text().strip() or "main"
        token = self.token_input.text().strip()
        return vault, remote, branch, token

    def _log_auth_hint_if_needed(self, log, err: str):
        if is_auth_error(err):
            log(
                "Нет доступа к приватному репозиторию. Вставьте Personal Access Token "
                "в поле «Токен GitHub» (или настройте SSH-ключ).",
                "err",
            )

    def start_init(self):
        parsed = self._validate_inputs(require_git=False)
        if not parsed:
            return
        vault, remote, branch, token = parsed

        def task(log):
            vault.mkdir(parents=True, exist_ok=True)
            is_git = (vault / ".git").exists()

            if is_git:
                log("Папка уже является Git-репозиторием.", "info")
                if remote:
                    code, cur_url, _ = run_git(vault, ["remote", "get-url", "origin"])
                    if code == 0:
                        if cur_url != remote:
                            log(f"$ git remote set-url origin {remote}", "cmd")
                            c, _, err = run_git(
                                vault, ["remote", "set-url", "origin", remote]
                            )
                            if c != 0:
                                log(err, "err")
                                return False
                            log("URL origin обновлен.", "ok")
                        else:
                            log("Remote origin уже совпадает.", "ok")
                    else:
                        log(f"$ git remote add origin {remote}", "cmd")
                        c, _, err = run_git(vault, ["remote", "add", "origin", remote])
                        if c != 0:
                            log(err, "err")
                            return False
                        log("Remote origin добавлен.", "ok")
                return True

            folder_is_empty = not any(vault.iterdir())
            if folder_is_empty and remote:
                log("Папка пуста — клонирую существующий репозиторий...", "info")
                log(f"$ git clone {remote} .", "cmd")
                c, out, err = run_git(vault, ["clone", remote, "."], token=token)
                if out:
                    log(out, "info")
                if c != 0:
                    log(err, "err")
                    self._log_auth_hint_if_needed(log, err)
                    return False
                log("Репозиторий успешно клонирован.", "ok")
                return True

            log("$ git init", "cmd")
            c, out, err = run_git(vault, ["init"])
            if c != 0:
                log(err, "err")
                return False
            if out:
                log(out, "info")

            run_git(vault, ["symbolic-ref", "HEAD", f"refs/heads/{branch}"])

            gitignore = vault / ".gitignore"
            if not gitignore.exists():
                gitignore.write_text(DEFAULT_GITIGNORE, encoding="utf-8")
                log(
                    "Создан .gitignore для исключения системных файлов и workspace.json.",
                    "ok",
                )

            if remote:
                log(f"$ git remote add origin {remote}", "cmd")
                c, _, err = run_git(vault, ["remote", "add", "origin", remote])
                if c != 0:
                    log(err, "err")
                    return False

                log("$ git fetch origin", "cmd")
                c, out, err = run_git(vault, ["fetch", "origin"], token=token)
                if c != 0:
                    log(f"Предупреждение при fetch: {err}", "err")
                    self._log_auth_hint_if_needed(log, err)
                    return False
                if out:
                    log(out, "info")

            log(
                "Инициализация завершена. Теперь можно нажать «Выгрузить» или «Загрузить».",
                "ok",
            )
            return True

        self._run_task(task)

    def start_push(self):
        parsed = self._validate_inputs(require_git=True)
        if not parsed:
            return
        vault, _, branch, token = parsed
        custom_msg = self.commit_input.text().strip()

        def task(log):
            ensure_git_identity(vault, log)

            log("$ git add -A", "cmd")
            c, _, err = run_git(vault, ["add", "-A"])
            if c != 0:
                log(err, "err")
                return False

            _, status_out, _ = run_git(vault, ["status", "--porcelain"])
            if status_out:
                now = datetime.now().strftime("%Y-%m-%d %H:%M")
                host = socket.gethostname()
                msg = custom_msg or f"Sync {now} ({host})"

                log(f'$ git commit -m "{msg}"', "cmd")
                c, out, err = run_git(vault, ["commit", "-m", msg])
                if out:
                    log(out, "info")
                if c != 0:
                    log(err, "err")
                    return False
            else:
                log(
                    "Локальных изменений для нового коммита нет. Проверяю синхронизацию...",
                    "info",
                )

            head_code, _, _ = run_git(vault, ["rev-parse", "--verify", "HEAD"])
            if head_code != 0:
                log("В папке пока нет файлов/коммитов для выгрузки.", "err")
                return False

            run_git(vault, ["branch", "-M", branch])

            # Если ветка уже есть на сервере — сначала подтягиваем новые коммиты без перезаписи
            ls_code, ls_out, ls_err = run_git(
                vault, ["ls-remote", "--heads", "origin", branch], token=token
            )
            if ls_code != 0:
                log(ls_err, "err")
                self._log_auth_hint_if_needed(log, ls_err)
                return False

            if ls_out.strip():
                log(f"$ git pull --rebase --autostash origin {branch}", "cmd")
                c, out, err = run_git(
                    vault,
                    ["pull", "--rebase", "--autostash", "origin", branch],
                    token=token,
                )
                if out:
                    log(out, "info")
                if c != 0:
                    log(err, "err")
                    if "CONFLICT" in out or "CONFLICT" in err:
                        log(
                            "Обнаружен конфликт с изменениями с другого устройства. "
                            "Решите его в заметках или откатите через `git rebase --abort`.",
                            "err",
                        )
                    return False

            log(f"$ git push -u origin {branch}", "cmd")
            c, out, err = run_git(
                vault, ["push", "-u", "origin", branch], token=token
            )
            if out:
                log(out, "info")
            if c != 0:
                log(err, "err")
                self._log_auth_hint_if_needed(log, err)
                return False
            if err:
                log(err, "info")

            log("Конспекты успешно выгружены.", "ok")
            return True

        self.commit_input.clear()
        self._run_task(task)

    def start_pull(self):
        parsed = self._validate_inputs(require_git=True)
        if not parsed:
            return
        vault, _, branch, token = parsed

        def task(log):
            log(f"$ git fetch origin {branch}", "cmd")
            c, out, err = run_git(vault, ["fetch", "origin", branch], token=token)
            if out:
                log(out, "info")
            if c != 0:
                log(err, "err")
                self._log_auth_hint_if_needed(log, err)
                return False

            _, porcelain, _ = run_git(vault, ["status", "--porcelain"])
            has_local_changes = bool(porcelain.strip())
            has_head = run_git(vault, ["rev-parse", "--verify", "HEAD"])[0] == 0

            if not has_head and not has_local_changes:
                log(f"$ git checkout -B {branch} origin/{branch}", "cmd")
                c, out, err = run_git(
                    vault, ["checkout", "-B", branch, f"origin/{branch}"]
                )
            elif not has_head:
                log(f"$ git pull --allow-unrelated-histories origin {branch}", "cmd")
                c, out, err = run_git(
                    vault,
                    ["pull", "--allow-unrelated-histories", "origin", branch],
                    token=token,
                )
            else:
                log(f"$ git pull --rebase --autostash origin {branch}", "cmd")
                c, out, err = run_git(
                    vault,
                    ["pull", "--rebase", "--autostash", "origin", branch],
                    token=token,
                )

            if out:
                log(out, "info")
            if c != 0:
                log(err, "err")
                if "CONFLICT" in out or "CONFLICT" in err:
                    log(
                        "Обнаружен конфликт с локальными правками. Решите его в заметках или откатите через `git rebase --abort`.",
                        "err",
                    )
                return False
            if err:
                log(err, "info")

            log("Конспекты успешно загружены и обновлены.", "ok")
            return True

        self._run_task(task)


def resolve_icon_path() -> Path | None:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for candidate in (
        base / "icon.png",
        Path(__file__).resolve().parent / "icon.png",
    ):
        if candidate.is_file():
            return candidate
    return None


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "obsidian.git.sync.app"
            )
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)

    icon_path = resolve_icon_path()
    if icon_path:
        app.setWindowIcon(QIcon(str(icon_path)))

    window = ObsidianSyncWindow()
    if icon_path:
        window.setWindowIcon(QIcon(str(icon_path)))
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
