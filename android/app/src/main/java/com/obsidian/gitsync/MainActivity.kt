package com.obsidian.gitsync

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.DocumentsContract
import android.provider.Settings
import android.text.Editable
import android.text.InputType
import android.text.SpannableString
import android.text.Spanned
import android.text.TextWatcher
import android.text.style.ForegroundColorSpan
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.eclipse.jgit.api.Git
import org.eclipse.jgit.transport.RefSpec
import org.eclipse.jgit.transport.RemoteRefUpdate
import org.eclipse.jgit.transport.URIish
import org.eclipse.jgit.transport.UsernamePasswordCredentialsProvider
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MainActivity : AppCompatActivity() {

    private val scopeJob = SupervisorJob()
    private val scope = CoroutineScope(Dispatchers.Main + scopeJob)
    private val prefs by lazy { getSharedPreferences("obsidian_git_sync", Context.MODE_PRIVATE) }

    private lateinit var statusBadge: TextView
    private lateinit var pathInput: EditText
    private lateinit var remoteInput: EditText
    private lateinit var branchInput: EditText
    private lateinit var tokenInput: EditText
    private lateinit var commitInput: EditText
    private lateinit var logView: TextView
    private lateinit var logScroll: ScrollView

    private lateinit var permBtn: Button
    private lateinit var initBtn: Button
    private lateinit var pullBtn: Button
    private lateinit var pushBtn: Button
    private lateinit var ignoreBtn: Button
    private lateinit var browseBtn: Button

    private var busy = false
    private var isLoadingConfig = true

    private val defaultGitIgnore = """
        # Obsidian локальное состояние
        .obsidian/workspace.json
        .obsidian/workspace-mobile.json
        .obsidian/cache

        # Системные файлы
        .DS_Store
        Thumbs.db
        desktop.ini
    """.trimIndent() + "\n"

    private val folderPicker =
        registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
            if (uri != null) {
                val realPath = treeUriToFilePath(uri)
                if (realPath != null) {
                    pathInput.setText(realPath)
                    saveConfig()
                    refreshStatus()
                } else {
                    appendLog("Не удалось определить путь к папке. Введите путь вручную.", "#F7768E")
                }
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        System.setProperty("user.home", filesDir.absolutePath)

        window.statusBarColor = Color.parseColor("#1E1E1E")
        window.navigationBarColor = Color.parseColor("#1E1E1E")

        isLoadingConfig = true
        setContentView(buildUi())
        loadConfig()
        isLoadingConfig = false

        updatePermissionBanner()
        refreshStatus()
    }

    override fun onResume() {
        super.onResume()
        updatePermissionBanner()
        refreshStatus()
    }

    override fun onDestroy() {
        super.onDestroy()
        scope.cancel()
    }

    private fun dp(v: Int): Int =
        TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v.toFloat(), resources.displayMetrics).toInt()

    private fun roundedBg(fillHex: String, strokeHex: String? = null, radiusDp: Int = 8): GradientDrawable =
        GradientDrawable().apply {
            setColor(Color.parseColor(fillHex))
            cornerRadius = dp(radiusDp).toFloat()
            if (strokeHex != null) setStroke(dp(1), Color.parseColor(strokeHex))
        }

    private fun makeLabel(text: String): TextView = TextView(this).apply {
        this.text = text
        setTextColor(Color.parseColor("#9E9EA7"))
        textSize = 12f
        setTypeface(null, Typeface.BOLD)
        setPadding(0, dp(8), 0, dp(4))
    }

    private fun makeInput(hintText: String, password: Boolean = false): EditText = EditText(this).apply {
        hint = hintText
        setHintTextColor(Color.parseColor("#6E6E78"))
        setTextColor(Color.parseColor("#ECECEC"))
        textSize = 14f
        background = roundedBg("#262626", "#3A3A3A", 8)
        setPadding(dp(12), dp(10), dp(12), dp(10))
        isSingleLine = true
        if (password) {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
        }
        addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
            override fun afterTextChanged(s: Editable?) {
                saveConfig()
            }
        })
    }

    private fun makeButton(text: String, bgHex: String, strokeHex: String): Button = Button(this).apply {
        this.text = text
        isAllCaps = false
        setTextColor(Color.parseColor("#FFFFFF"))
        textSize = 13f
        setTypeface(null, Typeface.BOLD)
        background = roundedBg(bgHex, strokeHex, 8)
        setPadding(dp(12), dp(10), dp(12), dp(10))
        minHeight = 0
        minimumHeight = 0
    }

    private fun buildUi(): View {
        val outer = ScrollView(this).apply {
            setBackgroundColor(Color.parseColor("#1E1E1E"))
            isFillViewport = true
        }

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(16), dp(16), dp(16))
        }
        outer.addView(root)

        // Header
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        val title = TextView(this).apply {
            text = "Obsidian Git Sync"
            setTextColor(Color.WHITE)
            textSize = 20f
            setTypeface(null, Typeface.BOLD)
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        ignoreBtn = makeButton(".gitignore", "#323236", "#44444A").apply {
            setOnClickListener { showGitIgnoreDialog() }
        }
        header.addView(title)
        header.addView(ignoreBtn)
        root.addView(header)

        // Storage permission banner
        permBtn = makeButton("Выдать доступ ко всем файлам (обязательно)", "#7A3340", "#A64454").apply {
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(10) }
            setOnClickListener { requestStoragePermission() }
        }
        root.addView(permBtn)

        // Status badge
        statusBadge = TextView(this).apply {
            text = "Статус: папка не выбрана"
            setTextColor(Color.parseColor("#B9BBBE"))
            textSize = 12f
            background = roundedBg("#262626", "#383838", 8)
            setPadding(dp(12), dp(8), dp(12), dp(8))
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(10) }
        }
        root.addView(statusBadge)

        // Vault path
        root.addView(makeLabel("Папка хранилища Obsidian"))
        val pathRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        pathInput = makeInput("/storage/emulated/0/Documents/Obsidian").apply {
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        browseBtn = makeButton("Обзор", "#323236", "#44444A").apply {
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { leftMargin = dp(8) }
            setOnClickListener { folderPicker.launch(null) }
        }
        pathRow.addView(pathInput)
        pathRow.addView(browseBtn)
        root.addView(pathRow)

        // Remote URL
        root.addView(makeLabel("Git-репозиторий (HTTPS)"))
        remoteInput = makeInput("https://github.com/user/obsidian-notes.git")
        root.addView(remoteInput)

        // Branch + Init
        root.addView(makeLabel("Ветка и инициализация"))
        val branchRow = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        branchInput = makeInput("main").apply {
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        initBtn = makeButton("Инициализировать", "#323236", "#44444A").apply {
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { leftMargin = dp(8) }
            setOnClickListener { startInit() }
        }
        branchRow.addView(branchInput)
        branchRow.addView(initBtn)
        root.addView(branchRow)

        // Token
        root.addView(makeLabel("Токен GitHub (для приватного репо)"))
        tokenInput = makeInput("ghp_... или github_pat_...", password = true)
        root.addView(tokenInput)

        // Commit message
        root.addView(makeLabel("Комментарий коммита (опционально)"))
        commitInput = makeInput("Пусто = авто-дата и модель телефона")
        root.addView(commitInput)

        // Main actions: Pull / Push
        val actions = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(14) }
        }
        pullBtn = makeButton("↓ Загрузить\n(Pull)", "#256F4D", "#2F8A60").apply {
            textSize = 14f
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                rightMargin = dp(6)
            }
            setOnClickListener { startPull() }
        }
        pushBtn = makeButton("↑ Выгрузить\n(Commit + Push)", "#6C5CE7", "#7F6DF2").apply {
            textSize = 14f
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                leftMargin = dp(6)
            }
            setOnClickListener { startPush() }
        }
        actions.addView(pullBtn)
        actions.addView(pushBtn)
        root.addView(actions)

        // Log header
        val logHeader = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(12) }
        }
        val logTitle = makeLabel("Лог Git").apply {
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
        }
        val clearBtn = makeButton("Очистить", "#323236", "#44444A").apply {
            textSize = 11f
            setPadding(dp(10), dp(4), dp(10), dp(4))
            setOnClickListener { logView.text = "" }
        }
        logHeader.addView(logTitle)
        logHeader.addView(clearBtn)
        root.addView(logHeader)

        // Log box
        logScroll = ScrollView(this).apply {
            background = roundedBg("#141416", "#2E2E32", 8)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                dp(190)
            ).apply { topMargin = dp(4) }
        }
        logView = TextView(this).apply {
            setTextColor(Color.parseColor("#C0CAF5"))
            textSize = 12f
            typeface = Typeface.MONOSPACE
            setPadding(dp(10), dp(8), dp(10), dp(8))
        }
        logScroll.addView(logView)
        root.addView(logScroll)

        return outer
    }

    private fun hasStoragePermission(): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            Environment.isExternalStorageManager()
        } else {
            ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.WRITE_EXTERNAL_STORAGE
            ) == PackageManager.PERMISSION_GRANTED
        }
    }

    private fun updatePermissionBanner() {
        permBtn.visibility = if (hasStoragePermission()) View.GONE else View.VISIBLE
    }

    private fun requestStoragePermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            try {
                val intent = Intent(
                    Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                    Uri.parse("package:$packageName")
                )
                startActivity(intent)
            } catch (_: Exception) {
                startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION))
            }
        } else {
            ActivityCompat.requestPermissions(
                this,
                arrayOf(
                    Manifest.permission.READ_EXTERNAL_STORAGE,
                    Manifest.permission.WRITE_EXTERNAL_STORAGE
                ),
                101
            )
        }
    }

    private fun treeUriToFilePath(uri: Uri): String? {
        val docId = DocumentsContract.getTreeDocumentId(uri) ?: return null
        val parts = docId.split(":")
        val volume = parts.getOrNull(0) ?: return null
        val rel = parts.getOrNull(1).orEmpty().trimStart('/')
        return if (volume.equals("primary", ignoreCase = true)) {
            val base = Environment.getExternalStorageDirectory().absolutePath
            if (rel.isEmpty()) base else "$base/$rel"
        } else {
            if (rel.isEmpty()) "/storage/$volume" else "/storage/$volume/$rel"
        }
    }

    private fun loadConfig() {
        pathInput.setText(prefs.getString("vault_path", ""))
        remoteInput.setText(prefs.getString("remote_url", ""))
        branchInput.setText(prefs.getString("branch", "main").orEmpty().ifBlank { "main" })
        tokenInput.setText(prefs.getString("token", ""))
    }

    private fun saveConfig() {
        if (isLoadingConfig) return
        if (!::pathInput.isInitialized || !::remoteInput.isInitialized ||
            !::branchInput.isInitialized || !::tokenInput.isInitialized
        ) return
        prefs.edit()
            .putString("vault_path", pathInput.text.toString().trim())
            .putString("remote_url", remoteInput.text.toString().trim())
            .putString("branch", branchInput.text.toString().trim().ifBlank { "main" })
            .putString("token", tokenInput.text.toString().trim())
            .apply()
    }

    private fun appendLog(msg: String, colorHex: String = "#C0CAF5") {
        runOnUiThread {
            val prefix = if (logView.text.isEmpty()) "" else "\n"
            val span = SpannableString("$prefix$msg")
            span.setSpan(
                ForegroundColorSpan(Color.parseColor(colorHex)),
                0,
                span.length,
                Spanned.SPAN_EXCLUSIVE_EXCLUSIVE
            )
            logView.append(span)
            logScroll.post { logScroll.fullScroll(View.FOCUS_DOWN) }
        }
    }

    private fun setBusy(isBusy: Boolean) {
        busy = isBusy
        for (b in listOf(initBtn, pullBtn, pushBtn, ignoreBtn, browseBtn)) {
            b.isEnabled = !isBusy
            b.alpha = if (isBusy) 0.5f else 1f
        }
    }

    private fun refreshStatus() {
        val raw = pathInput.text.toString().trim()
        if (raw.isEmpty()) {
            statusBadge.text = "Статус: папка не выбрана"
            return
        }
        val dir = File(raw)
        if (!dir.exists()) {
            statusBadge.text = "Статус: папка не существует"
            return
        }
        if (!File(dir, ".git").exists()) {
            statusBadge.text = "Статус: Git не инициализирован — нажмите «Инициализировать»"
            return
        }
        scope.launch {
            val text = withContext(Dispatchers.IO) {
                try {
                    Git.open(dir).use { git ->
                        val branch = git.repository.branch ?: "main"
                        val status = git.status().call()
                        val changed = status.uncommittedChanges.size + status.untracked.size
                        if (changed == 0) {
                            "Статус: готово | Ветка: $branch | Все сохранено"
                        } else {
                            "Статус: есть изменения ($changed) | Ветка: $branch"
                        }
                    }
                } catch (e: Exception) {
                    "Статус: ошибка чтения Git (${e.message})"
                }
            }
            statusBadge.text = text
        }
    }

    private fun makeCreds(token: String): UsernamePasswordCredentialsProvider? =
        if (token.isNotBlank()) UsernamePasswordCredentialsProvider("x-access-token", token) else null

    private fun runGitTask(block: () -> Unit) {
        if (busy) return
        if (!hasStoragePermission()) {
            appendLog("Сначала выдайте разрешение на доступ ко всем файлам.", "#F7768E")
            requestStoragePermission()
            return
        }
        saveConfig()
        setBusy(true)
        scope.launch {
            withContext(Dispatchers.IO) {
                try {
                    block()
                } catch (e: Exception) {
                    appendLog("Ошибка: ${e.message ?: e.javaClass.simpleName}", "#F7768E")
                }
            }
            setBusy(false)
            refreshStatus()
        }
    }

    private fun startInit() {
        val rawPath = pathInput.text.toString().trim()
        val remote = remoteInput.text.toString().trim()
        val branch = branchInput.text.toString().trim().ifBlank { "main" }
        val token = tokenInput.text.toString().trim()
        if (rawPath.isEmpty()) {
            appendLog("Укажите папку хранилища Obsidian.", "#F7768E")
            return
        }

        runGitTask {
            val vault = File(rawPath)
            if (!vault.exists()) vault.mkdirs()
            val creds = makeCreds(token)

            if (File(vault, ".git").exists()) {
                appendLog("Папка уже является Git-репозиторием.")
                if (remote.isNotBlank()) {
                    Git.open(vault).use { git ->
                        val cfg = git.repository.config
                        val cur = cfg.getString("remote", "origin", "url")
                        if (cur == null) {
                            git.remoteAdd().setName("origin").setUri(URIish(remote)).call()
                            appendLog("Remote origin добавлен.", "#73DACA")
                        } else if (cur != remote) {
                            git.remoteSetUrl().setRemoteName("origin").setRemoteUri(URIish(remote)).call()
                            appendLog("URL origin обновлен.", "#73DACA")
                        } else {
                            appendLog("Remote origin уже совпадает.", "#73DACA")
                        }
                    }
                }
                return@runGitTask
            }

            val isEmpty = vault.listFiles().isNullOrEmpty()
            if (isEmpty && remote.isNotBlank()) {
                appendLog("Папка пуста — клонирую репозиторий...", "#7AA2F7")
                Git.cloneRepository()
                    .setURI(remote)
                    .setDirectory(vault)
                    .setCredentialsProvider(creds)
                    .call()
                    .close()
                appendLog("Репозиторий успешно клонирован.", "#73DACA")
                return@runGitTask
            }

            appendLog("Инициализирую Git ($branch)...", "#7AA2F7")
            Git.init().setDirectory(vault).setInitialBranch(branch).call().use { git ->
                val gi = File(vault, ".gitignore")
                if (!gi.exists()) {
                    gi.writeText(defaultGitIgnore)
                    appendLog("Создан .gitignore.", "#73DACA")
                }
                if (remote.isNotBlank()) {
                    git.remoteAdd().setName("origin").setUri(URIish(remote)).call()
                    appendLog("Выполняю fetch origin...", "#7AA2F7")
                    git.fetch().setRemote("origin").setCredentialsProvider(creds).call()
                }
            }
            appendLog("Инициализация завершена.", "#73DACA")
        }
    }

    private fun startPull() {
        val rawPath = pathInput.text.toString().trim()
        val branch = branchInput.text.toString().trim().ifBlank { "main" }
        val token = tokenInput.text.toString().trim()
        if (rawPath.isEmpty() || !File(rawPath, ".git").exists()) {
            appendLog("В папке нет Git-репозитория. Нажмите «Инициализировать».", "#F7768E")
            return
        }

        runGitTask {
            val vault = File(rawPath)
            val creds = makeCreds(token)
            Git.open(vault).use { git ->
                appendLog("$ git fetch origin $branch", "#7AA2F7")
                git.fetch().setRemote("origin").setCredentialsProvider(creds).call()

                val hasHead = git.repository.resolve("HEAD") != null
                if (!hasHead) {
                    appendLog("$ git checkout -b $branch origin/$branch", "#7AA2F7")
                    git.checkout()
                        .setCreateBranch(true)
                        .setName(branch)
                        .setStartPoint("origin/$branch")
                        .call()
                } else {
                    val isDirty = !git.status().call().isClean
                    val stashRef = if (isDirty) {
                        appendLog("Сохраняю локальные правки в stash...")
                        git.stashCreate().setIncludeUntracked(true).call()
                    } else null

                    appendLog("$ git pull --rebase origin $branch", "#7AA2F7")
                    val res = git.pull()
                        .setRemote("origin")
                        .setRemoteBranchName(branch)
                        .setRebase(true)
                        .setCredentialsProvider(creds)
                        .call()

                    if (!res.isSuccessful) {
                        appendLog("Pull не удался (возможно, конфликт слияния).", "#F7768E")
                        return@runGitTask
                    }

                    if (stashRef != null) {
                        appendLog("Возвращаю локальные правки из stash...")
                        git.stashApply().setStashRef(stashRef.name).call()
                        git.stashDrop().call()
                    }
                }
                appendLog("Конспекты успешно загружены и обновлены.", "#73DACA")
            }
        }
    }

    private fun startPush() {
        val rawPath = pathInput.text.toString().trim()
        val branch = branchInput.text.toString().trim().ifBlank { "main" }
        val token = tokenInput.text.toString().trim()
        val customMsg = commitInput.text.toString().trim()
        if (rawPath.isEmpty() || !File(rawPath, ".git").exists()) {
            appendLog("В папке нет Git-репозитория. Нажмите «Инициализировать».", "#F7768E")
            return
        }

        runOnUiThread { commitInput.setText("") }

        runGitTask {
            val vault = File(rawPath)
            val creds = makeCreds(token)
            Git.open(vault).use { git ->
                appendLog("$ git add -A", "#7AA2F7")
                git.add().addFilepattern(".").call()
                git.add().setUpdate(true).addFilepattern(".").call()

                val status = git.status().call()
                val hasChanges = status.added.isNotEmpty() ||
                        status.changed.isNotEmpty() ||
                        status.removed.isNotEmpty()

                if (hasChanges) {
                    val now = SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.getDefault()).format(Date())
                    val device = Build.MODEL ?: "Android"
                    val msg = customMsg.ifBlank { "Sync $now ($device)" }
                    val author = "android"
                    val email = "android@obsidian.local"

                    appendLog("$ git commit -m \"$msg\"", "#7AA2F7")
                    git.commit()
                        .setAuthor(author, email)
                        .setCommitter(author, email)
                        .setMessage(msg)
                        .call()
                } else {
                    appendLog("Локальных изменений для нового коммита нет.")
                }

                if (git.repository.resolve("HEAD") == null) {
                    appendLog("Нет коммитов для выгрузки.", "#F7768E")
                    return@runGitTask
                }

                if (git.repository.branch != branch) {
                    git.branchRename().setNewName(branch).call()
                }

                val remoteRefs = git.lsRemote()
                    .setRemote("origin")
                    .setHeads(true)
                    .setCredentialsProvider(creds)
                    .call()

                val remoteBranchExists = remoteRefs.any { it.name == "refs/heads/$branch" }
                if (remoteBranchExists) {
                    appendLog("$ git pull --rebase origin $branch", "#7AA2F7")
                    val pullRes = git.pull()
                        .setRemote("origin")
                        .setRemoteBranchName(branch)
                        .setRebase(true)
                        .setCredentialsProvider(creds)
                        .call()
                    if (!pullRes.isSuccessful) {
                        appendLog("Не удалось подтянуть удаленные изменения (конфликт). Push отменен.", "#F7768E")
                        return@runGitTask
                    }
                }

                appendLog("$ git push origin $branch", "#7AA2F7")
                val pushResults = git.push()
                    .setRemote("origin")
                    .setRefSpecs(RefSpec("$branch:$branch"))
                    .setForce(false)
                    .setCredentialsProvider(creds)
                    .call()

                for (res in pushResults) {
                    for (upd in res.remoteUpdates) {
                        if (upd.status != RemoteRefUpdate.Status.OK &&
                            upd.status != RemoteRefUpdate.Status.UP_TO_DATE
                        ) {
                            appendLog("Push отклонен: ${upd.status} ${upd.message.orEmpty()}", "#F7768E")
                            return@runGitTask
                        }
                    }
                }
                appendLog("Конспекты успешно выгружены.", "#73DACA")
            }
        }
    }

    // --- Менеджер .gitignore ---

    private fun readGitIgnoreLines(vault: File): MutableList<String> {
        val gi = File(vault, ".gitignore")
        return if (gi.exists()) gi.readLines().toMutableList()
        else defaultGitIgnore.lines().toMutableList()
    }

    private fun writeGitIgnoreLines(vault: File, lines: List<String>) {
        File(vault, ".gitignore").writeText(lines.joinToString("\n").trimEnd() + "\n")
    }

    private fun addGitIgnoreRule(vault: File, patternRaw: String, untrackFromGit: Boolean) {
        val pattern = patternRaw.trim().replace("\\", "/")
        if (pattern.isEmpty()) return

        val lines = readGitIgnoreLines(vault)
        val existing = lines.map { it.trim() }.filter { it.isNotEmpty() && !it.startsWith("#") }.toSet()
        if (pattern in existing) {
            appendLog(".gitignore уже содержит: $pattern")
            return
        }

        lines.add(pattern)
        writeGitIgnoreLines(vault, lines)
        appendLog("Добавлено в .gitignore: $pattern", "#73DACA")

        if (untrackFromGit && File(vault, ".git").exists()) {
            val target = pattern.trimEnd('/')
            if (target.isNotEmpty() && !target.contains('*') && !target.contains('?')) {
                scope.launch(Dispatchers.IO) {
                    try {
                        Git.open(vault).use { git ->
                            git.rm().setCached(true).addFilepattern(target).call()
                            appendLog("Убрано из отслеживания Git (файлы сохранены): $target")
                        }
                    } catch (_: Exception) {
                    }
                    withContext(Dispatchers.Main) { refreshStatus() }
                }
            }
        } else {
            refreshStatus()
        }
    }

    private fun showGitIgnoreDialog() {
        val rawPath = pathInput.text.toString().trim()
        val vault = File(rawPath)
        if (rawPath.isEmpty() || !vault.exists() || !vault.isDirectory) {
            appendLog("Сначала выберите существующую папку хранилища.", "#F7768E")
            return
        }

        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(18), dp(12), dp(18), dp(8))
        }

        val manualInput = makeInput("Маска вручную (например: *.pdf, temp/)")
        val untrackCb = CheckBox(this).apply {
            text = "Убрать уже залитые файлы из Git (на телефоне останутся)"
            setTextColor(Color.parseColor("#DCDDE0"))
            isChecked = true
        }

        val rulesContainer = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val rulesScroll = ScrollView(this).apply {
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                dp(210)
            ).apply { topMargin = dp(8) }
            addView(rulesContainer)
        }

        fun rebuildRules() {
            rulesContainer.removeAllViews()
            val active = readGitIgnoreLines(vault)
                .map { it.trim() }
                .filter { it.isNotEmpty() && !it.startsWith("#") }

            if (active.isEmpty()) {
                rulesContainer.addView(TextView(this).apply {
                    text = "Список пуст"
                    setTextColor(Color.parseColor("#888892"))
                    setPadding(dp(4), dp(8), dp(4), dp(8))
                })
                return
            }

            for (rule in active) {
                val row = LinearLayout(this).apply {
                    orientation = LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                    setPadding(0, dp(4), 0, dp(4))
                }
                val tv = TextView(this).apply {
                    text = rule
                    setTextColor(Color.parseColor("#ECECEC"))
                    textSize = 13f
                    layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f)
                }
                val delBtn = makeButton("✕", "#5C2630", "#7A3340").apply {
                    setPadding(dp(10), dp(4), dp(10), dp(4))
                    setOnClickListener {
                        val updated = readGitIgnoreLines(vault).filter { it.trim() != rule }
                        writeGitIgnoreLines(vault, updated)
                        appendLog("Удалено из .gitignore: $rule")
                        rebuildRules()
                        refreshStatus()
                    }
                }
                row.addView(tv)
                row.addView(delBtn)
                rulesContainer.addView(row)
            }
        }

        val btnRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT
            ).apply { topMargin = dp(8) }
        }
        val pickBtn = makeButton("+ Выбрать файл/папку", "#6C5CE7", "#7F6DF2").apply {
            layoutParams = LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f).apply {
                rightMargin = dp(6)
            }
            setOnClickListener {
                showVaultItemPicker(vault, vault) { relPattern ->
                    addGitIgnoreRule(vault, relPattern, untrackCb.isChecked)
                    rebuildRules()
                }
            }
        }
        val addManualBtn = makeButton("Добавить", "#323236", "#44444A").apply {
            setOnClickListener {
                val txt = manualInput.text.toString().trim()
                if (txt.isNotEmpty()) {
                    addGitIgnoreRule(vault, txt, untrackCb.isChecked)
                    manualInput.setText("")
                    rebuildRules()
                }
            }
        }
        btnRow.addView(pickBtn)
        btnRow.addView(addManualBtn)

        container.addView(manualInput)
        container.addView(btnRow)
        container.addView(untrackCb)
        container.addView(rulesScroll)
        rebuildRules()

        AlertDialog.Builder(this)
            .setTitle("Исключения (.gitignore)")
            .setView(container)
            .setPositiveButton("Готово", null)
            .show()
    }

    private fun showVaultItemPicker(vault: File, currentDir: File, onPick: (String) -> Unit) {
        val entries = currentDir.listFiles()
            ?.filter { it.name != ".git" }
            ?.sortedWith(compareBy<File> { !it.isDirectory }.thenBy { it.name.lowercase() })
            .orEmpty()

        val labels = mutableListOf<String>()
        val actions = mutableListOf<() -> Unit>()

        if (currentDir != vault && currentDir.parentFile != null) {
            labels.add("⬆ .. (на уровень выше)")
            actions.add { showVaultItemPicker(vault, currentDir.parentFile!!, onPick) }
        }

        if (currentDir != vault) {
            val relDir = currentDir.relativeTo(vault).path.replace("\\", "/").trimEnd('/') + "/"
            labels.add("✅ Игнорировать текущую папку ($relDir)")
            actions.add { onPick(relDir) }
        }

        for (item in entries) {
            val rel = item.relativeTo(vault).path.replace("\\", "/")
            if (item.isDirectory) {
                labels.add("📁 ${item.name}/")
                actions.add {
                    AlertDialog.Builder(this)
                        .setTitle(item.name)
                        .setItems(arrayOf("Открыть папку", "Добавить папку в .gitignore")) { _, which ->
                            if (which == 0) showVaultItemPicker(vault, item, onPick)
                            else onPick("${rel.trimEnd('/')}/")
                        }
                        .show()
                }
            } else {
                labels.add("📄 ${item.name}")
                actions.add { onPick(rel) }
            }
        }

        val relTitle = if (currentDir == vault) "/" else "/${currentDir.relativeTo(vault).path}"
        AlertDialog.Builder(this)
            .setTitle("Выберите файл или папку: $relTitle")
            .setItems(labels.toTypedArray()) { _, which -> actions[which]() }
            .setNegativeButton("Отмена", null)
            .show()
    }
}
