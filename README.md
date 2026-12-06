<p align="center">
  <img src="icon.png" alt="Obsidian Git Sync" width="128" />
</p>

<h1 align="center">Obsidian Git Sync</h1>

<p align="center">
  Кроссплатформенное приложение с тёмной темой для синхронизации хранилища Obsidian через Git-репозиторий (включая приватные) на <b>Windows, Linux, macOS и Android</b>.
</p>

<p align="center">
  <a href="https://github.com/krysss1/obsidian-sync-app/releases">
    <img src="https://img.shields.io/github/v/release/krysss1/obsidian-sync-app?style=flat-square&color=6c5ce7&label=Release" alt="Release" />
  </a>
  <img src="https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=flat-square&logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/Linux-AppImage-FCC624?style=flat-square&logo=linux&logoColor=black" alt="Linux" />
  <img src="https://img.shields.io/badge/macOS-Apple%20Silicon-000000?style=flat-square&logo=apple&logoColor=white" alt="macOS" />
  <img src="https://img.shields.io/badge/Android-8.0%2B-3DDC84?style=flat-square&logo=android&logoColor=white" alt="Android" />
</p>

<p align="center">
  <a href="#возможности">Возможности</a> •
  <a href="#установка">Установка</a> •
  <a href="#первичная-настройка">Настройка</a> •
  <a href="#управление-gitignore">.gitignore</a> •
  <a href="#решение-частых-проблем">FAQ</a> •
  <a href="#запуск-из-исходников">Исходники</a>
</p>

---

## Возможности

- **Полная автономность** — установщики на ПК уже содержат Python, PySide6 и портативный Git (`dugite-native`), а Android-версия включает встроенный движок `JGit`. Ставить Git или зависимости вручную не нужно.
- **Безопасная синхронизация в два клика:**
  - **Загрузить (Pull)** — подтягивает свежие конспекты из репозитория с сохранением локальных правок (`rebase + autostash`).
  - **Выгрузить (Commit + Push)** — автоматически индексирует изменения, создаёт коммит, аккуратно подтягивает новые коммиты с других устройств и отправляет ваши правки без перезаписи истории (`force push` не используется).
- **Менеджер `.gitignore` в интерфейсе** — добавляйте отдельные файлы, папки или маски (например, `*.pdf`, `temp/`) в исключения прямо из приложения с автоматической отвязкой уже залитых файлов из Git (`git rm --cached`, без удаления с диска).
- **Автоинициализация хранилища** — сама делает `git init` (если заметки уже есть на устройстве) или `git clone` (если папка пуста), создаёт базовый `.gitignore` (исключает `.obsidian/workspace.json`, `.DS_Store`, `Thumbs.db`) и локальный Git-профиль.
- **Приватные репозитории без сложной настройки** — авторизация по GitHub Personal Access Token прямо в окне программы (или через уже настроенный SSH / Git Credential Manager на ПК).
- **История и сохранение настроек** — пути к хранилищам, ссылки на репозитории, ветка и токен запоминаются автоматически.

---

## Установка

Скачайте файл для вашей ОС на странице **[Releases](https://github.com/krysss1/obsidian-sync-app/releases)** (или из артефактов последней сборки во вкладке **[Actions](https://github.com/krysss1/obsidian-sync-app/actions)**).

| Платформа | Файл | Требования |
|---|---|---|
| **Windows** | `ObsidianSync-Setup-Windows.exe` | Windows 10 / 11 (x64) |
| **Linux** | `ObsidianSync-Linux-x86_64.AppImage` | x86_64, `glibc 2.35+` |
| **macOS** | `ObsidianSync-macOS-arm64.dmg` | Apple Silicon (M1–M5) |
| **Android** | `ObsidianSync-Android.apk` | Android 8.0+ |

<details>
<summary><b>Windows (10 / 11, x64)</b></summary>

1. Запустите **`ObsidianSync-Setup-Windows.exe`**.
2. Если появится окно **Windows SmartScreen** (*«Система Windows защитила ваш компьютер»*), нажмите **Подробнее → Выполнить в любом случае** — предупреждение возникает из-за отсутствия платной цифровой подписи.
3. Пройдите мастер установки (права администратора не требуются, программа ставится в профиль пользователя и создаёт ярлык).

</details>

<details>
<summary><b>Linux (x86_64)</b></summary>

1. Выдайте права на запуск и откройте файл:
   ```bash
   chmod +x ObsidianSync-Linux-x86_64.AppImage
   ./ObsidianSync-Linux-x86_64.AppImage
   ```
2. Если на Ubuntu 24.04+ или минимальном дистрибутиве AppImage не открывается из-за отсутствия `libfuse2`:
   - Запустите с флагом:
     ```bash
     ./ObsidianSync-Linux-x86_64.AppImage --appimage-extract-and-run
     ```
   - Или установите пакет: `sudo apt install libfuse2` (Ubuntu/Debian) / `sudo pacman -S fuse2` (Arch / CachyOS).

</details>

<details>
<summary><b>macOS (Apple Silicon — M1 / M2 / M3 / M4 / M5)</b></summary>

1. Откройте **`ObsidianSync-macOS-arm64.dmg`** и перетащите **Obsidian Git Sync** в папку **Applications**.
2. Снимите карантин Gatekeeper для неподписанного приложения в **Терминале**:
   ```bash
   xattr -cr "/Applications/Obsidian Git Sync.app"
   ```
3. Если система всё равно жалуется на повреждённую подпись, выполните локальную подпись:
   ```bash
   codesign --force --deep --sign - "/Applications/Obsidian Git Sync.app"
   ```
4. После этого приложение будет открываться обычным двойным кликом.

> На старых Mac с процессором Intel запускайте приложение из исходников (раздел ниже).

</details>

<details>
<summary><b>Android (8.0+)</b></summary>

1. Скачайте и установите **`ObsidianSync-Android.apk`** (разрешите установку из неизвестных источников при запросе).
2. При первом запуске нажмите кнопку **«Выдать доступ ко всем файлам»** и включите тумблер для **Obsidian Git Sync** — без этого разрешения Android 11+ не даст читать и синхронизировать папку хранилища Obsidian.
3. Выберите папку хранилища (или введите путь, например `/storage/emulated/0/Documents/Obsidian`), вставьте HTTPS-ссылку на репозиторий и токен GitHub.

</details>

> **Для iPhone (iOS):** так как приложение больше не использует `force push`, ваш репозиторий полностью совместим с плагином **Obsidian Git** из магазина плагинов внутри мобильного Obsidian — достаточно указать в нём ту же HTTPS-ссылку и токен GitHub (хранилище при этом должно лежать в *«На iPhone»*, а не в iCloud).

---

## Первичная настройка

### 1. Создайте приватный репозиторий под заметки

1. На GitHub нажмите **`+`** → **New repository**.
2. Задайте имя (например, `obsidian-notes`), выберите **Private** и нажмите **Create repository**.
3. Скопируйте HTTPS-ссылку вида `https://github.com/<ваш_ник>/obsidian-notes.git`.

### 2. Получите токен GitHub (для приватного репозитория)

> Если на компьютере уже настроен SSH-ключ (`git@github.com:...`) или Git Credential Manager, на ПК поле токена можно оставить пустым. Для Android токен обязателен.

1. Откройте **[github.com/settings/tokens/new](https://github.com/settings/tokens/new)**.
2. В поле **Note** напишите любое название (например, `obsidian-sync`).
3. В **Expiration** выберите **No expiration** (или нужный срок).
4. Поставьте галочку **`repo`** (вложенные права отметятся сами).
5. Нажмите **Generate token** и сразу скопируйте строку (начинается на `ghp_...`).

### 3. Подключите устройства

- **Первое устройство (где уже лежат заметки):** выберите папку хранилища Obsidian, вставьте ссылку на репозиторий и токен → нажмите **Инициализировать** → затем **Выгрузить (Commit + Push)**.
- **Остальные устройства (ПК / Android):** создайте пустую папку, выберите её в приложении, вставьте ту же ссылку и токен → нажмите **Инициализировать** (заметки склонируются автоматически) → откройте эту папку как хранилище в Obsidian.

---

## Управление `.gitignore`

Нажмите кнопку **`.gitignore`** в правом верхнем углу приложения (доступно и на ПК, и на Android):

- **Добавить файл / папку** — выберите нужные элементы внутри хранилища; относительный путь добавится в `.gitignore` автоматически.
- **Добавить маску вручную** — например, `*.pdf`, `*.mp4` или `private/`.
- **Опция «Убрать уже залитые файлы из Git»** — выполняет `git rm --cached`, чтобы репозиторий перестал синхронизировать выбранные файлы, **оставляя их на вашем устройстве**. После изменения списка нажмите **Выгрузить**, чтобы применить обновления в репозитории.

---

## Ежедневная работа

1. **Перед началом работы** нажмите **↓ Загрузить (Pull)**.
2. Редактируйте конспекты в Obsidian.
3. **После завершения** нажмите **↑ Выгрузить (Commit + Push)** — изменения закоммитятся, синхронизируются с удалённой веткой и отправятся в репозиторий.

---

## Хранение настроек и приватность

Все настройки (пути, история ссылок, ветка и токен) хранятся **только локально** и никогда не попадают в репозиторий с заметками:

- **Windows:** `C:\Users\<Имя_пользователя>\.obsidian_git_sync.json`
- **Linux / macOS:** `~/.obsidian_git_sync.json` (права доступа `600`)
- **Android:** приватное хранилище приложения (`SharedPreferences`)

На ПК токен передаётся процессу `git` только в момент выполнения команды через временный HTTP-заголовок и не сохраняется в `.git/config`.

---

## Решение частых проблем

| Проблема | Решение |
|---|---|
| `Authentication failed` / `Repository not found` | Проверьте ссылку на репозиторий и вставьте действующий токен с правом `repo` без лишних пробелов. |
| Конфликт (`CONFLICT`) при `Pull` или `Push` | Возникает, если одну и ту же строку в файле одновременно правили на двух устройствах. Откройте файл, уберите маркеры `<<<<<<<`, `=======`, `>>>>>>>`, либо откатите состояние командой `git rebase --abort`. |
| Windows SmartScreen блокирует `.exe` | Нажмите **Подробнее → Выполнить в любом случае**. |
| macOS пишет «Приложение повреждено» | Выполните в терминале `xattr -cr "/Applications/Obsidian Git Sync.app"`. |
| Linux AppImage не запускается | Проверьте `chmod +x` и попробуйте запуск с флагом `--appimage-extract-and-run`. |
| Android не видит папку хранилища | Нажмите кнопку выдачи доступа ко всем файлам в приложении (Настройки → Специальный доступ → Доступ ко всем файлам). |

---

## Запуск из исходников

Для десктопной версии требуется **Python 3.10+** и установленный **Git**:

```bash
git clone [https://github.com/krysss1/obsidian-sync-app.git](https://github.com/krysss1/obsidian-sync-app.git)
cd obsidian-sync-app
pip install PySide6
python obsidian_sync.py
```

*(На Arch / CachyOS можно поставить `sudo pacman -S pyside6` или использовать `venv`.)*

## Самостоятельная сборка инсталлеров

В `.github/workflows/build.yml` настроена автоматическая сборка под все 4 платформы (**Windows**, **Linux**, **macOS** и **Android**):

1. Форкните **[репозиторий](https://github.com/krysss1/obsidian-sync-app)**.
2. Перейдите в **Actions → Build Standalone Installers → Run workflow** (или запушьте тег `v*`).
3. Скачайте готовые сборки из блока **Artifacts**.
