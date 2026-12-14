(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const els = {
    modeButtons: Array.from(document.querySelectorAll(".mode-btn")),
    langSelect: $("lang-select"),
    modeHelp: $("mode-help-text"),
    sizeHint: $("size-hint"),
    runtimeNote: $("runtime-note"),
    runtimeText: $("runtime-text"),
    runtimeHint: $("runtime-hint"),
    dropzone: $("dropzone"),
    fileInput: $("file-input"),
    dropzoneEmpty: $("dropzone-empty"),
    preview: $("preview"),
    previewImage: $("preview-image"),
    previewName: $("preview-name"),
    previewMeta: $("preview-meta"),
    changeFile: $("change-file"),
    sampleBtn: $("sample-btn"),
    recognizeBtn: $("recognize-btn"),
    recognizeLabel: $("recognize-label"),
    loadingText: $("loading-text"),
    engineChip: $("engine-chip"),
    latency: $("latency"),
    resultEmpty: $("result-empty"),
    resultLoading: $("result-loading"),
    resultContent: $("result-content"),
    statChars: $("stat-chars"),
    statLines: $("stat-lines"),
    statTime: $("stat-time"),
    tabs: Array.from(document.querySelectorAll(".tab")),
    textPanel: $("text-panel"),
    linesPanel: $("lines-panel"),
    charsPanel: $("chars-panel"),
    resultText: $("result-text"),
    linesList: $("lines-list"),
    charsList: $("chars-list"),
    warnings: $("warnings"),
    requestMeta: $("request-meta"),
    copyBtn: $("copy-btn"),
    downloadBtn: $("download-btn"),
    errorBox: $("error-box"),
    errorTitle: $("error-title"),
    errorMessage: $("error-message"),
    errorDismiss: $("error-dismiss"),
    appVersion: $("app-version"),
    toast: $("toast"),
  };

  const ALLOWED_TYPES = new Set(["image/jpeg", "image/png", "image/bmp", "image/webp"]);
  const ALLOWED_EXTENSION = /\.(jpe?g|png|bmp|webp)$/i;
  const FALLBACK_MAX_BYTES = 10 * 1024 * 1024;

  const state = {
    file: null,
    previewUrl: null,
    busy: false,
    mode: "auto",
    health: null,
    result: null,
    maxBytes: FALLBACK_MAX_BYTES,
    activeTab: "text",
  };

  let toastTimer = null;
  let dragDepth = 0;

  function setModeButtons() {
    els.modeButtons.forEach((button) => {
      const active = button.dataset.mode === state.mode;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    const tesseract = state.health && state.health.tesseract;
    els.langSelect.disabled = !(tesseract && tesseract.available) || state.mode === "glyphs";
    if (state.mode === "auto") {
      els.modeHelp.textContent = tesseract && tesseract.available
        ? "有 Tesseract 时识别段落，否则使用内置模板。"
        : "当前将使用内置字母/数字模板。";
    } else if (state.mode === "text") {
      els.modeHelp.textContent = "使用本地 Tesseract，支持中英文段落。";
    } else {
      els.modeHelp.textContent = "纯内置模板，适合清晰的印刷字母、数字与符号。";
    }
  }

  function updateHealthUI() {
    const data = state.health;
    if (!data) return;
    if (data.version && els.appVersion) {
      els.appVersion.textContent = `v${data.version}`;
    }
    if (Number(data.max_image_bytes) > 0) {
      state.maxBytes = Number(data.max_image_bytes);
      if (els.sizeHint) {
        els.sizeHint.textContent = `JPG · PNG · BMP · WEBP / ${formatBytes(state.maxBytes)}`;
      }
    }

    const tesseract = data.tesseract || {};
    const template = data.template || {};
    els.runtimeNote.hidden = false;
    if (tesseract.available) {
      els.runtimeNote.classList.remove("is-warn");
      const languages = (tesseract.languages || []).join(" / ") || "eng";
      els.runtimeText.textContent = `本地 Tesseract 已就绪（${languages}）— 图片不会离开本机。`;
      els.runtimeHint.textContent = "无需 API Key";
    } else {
      els.runtimeNote.classList.add("is-warn");
      els.runtimeText.textContent =
        "未检测到 Tesseract：自动模式将使用内置模板，仅支持清晰的拉丁字母与数字。";
      els.runtimeHint.textContent = "可改用 Docker";
    }

    const textButton = els.modeButtons.find((button) => button.dataset.mode === "text");
    const glyphButton = els.modeButtons.find((button) => button.dataset.mode === "glyphs");
    if (textButton) {
      textButton.disabled = !tesseract.available;
      textButton.title = tesseract.available
        ? "使用本地 Tesseract"
        : tesseract.reason || "未安装 Tesseract";
    }
    if (glyphButton) {
      glyphButton.disabled = !template.available;
      glyphButton.title = template.available
        ? `${template.fonts} 个字体 · ${template.charset_size} 个字符模板`
        : template.reason || "没有可用字体";
    }
    if (!tesseract.available && state.mode === "text") {
      state.mode = "auto";
    }
    setModeButtons();
  }

  async function loadHealth() {
    try {
      const response = await fetch("/api/health", {
        headers: { Accept: "application/json" },
        cache: "no-store",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      state.health = await response.json();
      updateHealthUI();
    } catch (error) {
      els.runtimeNote.hidden = false;
      els.runtimeNote.classList.add("is-warn");
      els.runtimeText.textContent = "无法连接本地服务，请确认 PocketOCR 已经启动。";
      els.runtimeHint.textContent = "查看 README";
      setModeButtons();
    }
  }

  function formatBytes(bytes) {
    const value = Number(bytes) || 0;
    if (value < 1024) return `${value} B`;
    if (value < 1024 * 1024) {
      const kb = value / 1024;
      return `${kb < 10 ? kb.toFixed(1) : Math.round(kb)} KB`;
    }
    return `${(value / (1024 * 1024)).toFixed(1)} MB`;
  }

  function formatConfidence(value) {
    const number = Number(value);
    if (!Number.isFinite(number) || number <= 0) return "—";
    return `${number.toFixed(1)}%`;
  }

  function showToast(message) {
    els.toast.textContent = message;
    els.toast.hidden = false;
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      els.toast.hidden = true;
    }, 2400);
  }

  function setPanelState(name) {
    els.resultEmpty.hidden = name !== "empty";
    els.resultLoading.hidden = name !== "loading";
    els.resultContent.hidden = name !== "content";
    els.errorBox.hidden = name !== "error";
  }

  function resetResult() {
    state.result = null;
    els.engineChip.hidden = true;
    els.latency.hidden = true;
    els.resultText.textContent = "";
    els.linesList.replaceChildren();
    els.charsList.replaceChildren();
    els.warnings.replaceChildren();
    els.warnings.hidden = true;
    els.requestMeta.textContent = "";
    els.copyBtn.disabled = true;
    els.downloadBtn.disabled = true;
    els.statChars.textContent = "0";
    els.statLines.textContent = "0";
    els.statTime.textContent = "0";
    switchTab("text");
    setPanelState("empty");
  }

  function showError(title, message) {
    els.errorTitle.textContent = title;
    els.errorMessage.textContent = message;
    setPanelState("error");
    if (window.innerWidth < 980) {
      document.querySelector(".output-panel").scrollIntoView({
        behavior: "smooth",
        block: "nearest",
      });
    }
  }

  function validateFile(file) {
    if (!file) return "请选择一张图片";
    if (file.size === 0) return "这张图片是空文件";
    if (file.size > state.maxBytes) {
      return `图片超过 ${formatBytes(state.maxBytes)} 限制`;
    }
    const type = (file.type || "").toLowerCase();
    if (type && !ALLOWED_TYPES.has(type)) {
      return "仅支持 JPG、PNG、BMP、WebP 格式";
    }
    if (!type && !ALLOWED_EXTENSION.test(file.name || "")) {
      return "仅支持 JPG、PNG、BMP、WebP 格式";
    }
    return "";
  }

  function setBusy(busy) {
    state.busy = busy;
    els.recognizeBtn.disabled = busy || !state.file;
    els.recognizeBtn.classList.toggle("is-loading", busy);
    els.recognizeBtn.setAttribute("aria-busy", String(busy));
    els.recognizeLabel.textContent = busy ? "正在识别" : "提取文字";
    els.sampleBtn.disabled = busy;
    els.modeButtons.forEach((button) => {
      if (busy) {
        button.dataset.wasDisabled = String(button.disabled);
        button.disabled = true;
      } else {
        button.disabled = button.dataset.wasDisabled === "true";
        delete button.dataset.wasDisabled;
      }
    });
  }

  function selectFile(file) {
    const error = validateFile(file);
    if (error) {
      showError("无法使用这张图片", error);
      return false;
    }
    state.file = file;
    if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
    state.previewUrl = URL.createObjectURL(file);
    els.previewImage.onload = () => {
      if (state.file !== file) return;
      els.previewMeta.textContent = `${els.previewImage.naturalWidth}×${els.previewImage.naturalHeight} · ${formatBytes(file.size)}`;
    };
    els.previewImage.src = state.previewUrl;
    els.previewName.textContent = file.name || "粘贴的图片";
    els.previewMeta.textContent = `${formatBytes(file.size)} · ${file.type || "image"}`;
    els.dropzoneEmpty.hidden = true;
    els.preview.hidden = false;
    els.dropzone.classList.add("has-file");
    els.fileInput.value = "";
    els.recognizeBtn.disabled = false;
    resetResult();
    return true;
  }

  function handleFiles(files) {
    if (!files || files.length === 0) return;
    if (files.length > 1) showToast("一次只处理一张图片，已选择第一张");
    selectFile(files[0]);
  }

  async function recognize() {
    if (!state.file || state.busy) return;
    if (state.mode === "text" && state.health && !state.health.tesseract.available) {
      showError("通用文字引擎不可用", "请安装 Tesseract 或切换到「字母 / 数字」模式。");
      return;
    }

    setBusy(true);
    setPanelState("loading");
    els.loadingText.textContent =
      state.mode === "glyphs" || (state.mode === "auto" && state.health && !state.health.tesseract.available)
        ? "正在匹配本地字形模板…"
        : "正在运行本地 Tesseract…";

    try {
      const query = new URLSearchParams({
        mode: state.mode,
        lang: els.langSelect.value || "auto",
        filename: state.file.name || "upload",
      });
      const response = await fetch(`/api/ocr?${query.toString()}`, {
        method: "POST",
        headers: {
          "Content-Type": state.file.type || "application/octet-stream",
        },
        body: state.file,
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        const message =
          data && data.error && data.error.message
            ? data.error.message
            : `请求失败（HTTP ${response.status}）`;
        throw new Error(message);
      }
      if (!data) throw new Error("服务返回了空的响应");
      state.result = data;
      renderResult(data);
    } catch (error) {
      const message =
        error instanceof TypeError
          ? "无法连接本地服务，请确认 PocketOCR 正在运行。"
          : error.message || "发生了未知错误";
      showError("识别失败", message);
    } finally {
      setBusy(false);
    }
  }

  function renderResult(data) {
    setPanelState("content");
    const engineIsTemplate = data.engine === "template";
    els.engineChip.hidden = false;
    els.engineChip.textContent = engineIsTemplate ? "内置模板" : "本地 Tesseract";
    els.engineChip.classList.toggle("is-template", engineIsTemplate);
    els.latency.hidden = false;
    els.latency.textContent = `${Number(data.elapsed_ms) || 0} ms`;

    const text = typeof data.text === "string" ? data.text : "";
    const lines = Array.isArray(data.lines) ? data.lines : [];
    els.statChars.textContent = String(text.length);
    els.statLines.textContent = String(lines.length);
    els.statTime.textContent = String(Number(data.elapsed_ms) || 0);

    els.resultText.textContent = text || "没有识别到文字。";
    els.copyBtn.disabled = !text;
    els.downloadBtn.disabled = !text;

    renderLines(lines);
    renderChars(lines);
    renderWarnings(data.warnings || []);
    els.requestMeta.textContent = `${data.engine} · ${data.mode} · ${data.lang || "auto"} · Request ${data.request_id || "—"}`;
    switchTab("text");
  }

  function renderLines(lines) {
    els.linesList.replaceChildren();
    if (!lines.length) {
      els.linesList.appendChild(emptyTab("没有逐行结果。"));
      return;
    }
    const fragment = document.createDocumentFragment();
    lines.forEach((line, index) => {
      const row = document.createElement("div");
      row.className = "line-row";
      const number = document.createElement("span");
      number.className = "line-index";
      number.textContent = String(index + 1).padStart(2, "0");
      const text = document.createElement("p");
      text.className = "line-text";
      text.textContent = line.text || "（空行）";
      const confidence = document.createElement("span");
      const value = Number(line.confidence) || 0;
      confidence.className = "line-confidence";
      if (value > 0 && value < 55) confidence.classList.add("is-low");
      confidence.textContent = formatConfidence(value);
      row.append(number, text, confidence);
      fragment.appendChild(row);
    });
    els.linesList.appendChild(fragment);
  }

  function renderChars(lines) {
    els.charsList.replaceChildren();
    const chars = [];
    lines.forEach((line) => {
      if (Array.isArray(line.chars)) chars.push(...line.chars);
    });
    if (!chars.length) {
      els.charsList.appendChild(
        emptyTab("当前引擎没有返回逐字坐标。可切换到 English 或字母/数字模式查看字符级结果。")
      );
      return;
    }
    const fragment = document.createDocumentFragment();
    chars.forEach((char) => {
      const tile = document.createElement("div");
      const value = Number(char.confidence) || 0;
      tile.className = "char-tile";
      if (value > 0 && value < 55) tile.classList.add("is-low");
      tile.title = `${char.char || "?"} · ${formatConfidence(value)}`;
      const glyph = document.createElement("span");
      glyph.className = "char-value";
      glyph.textContent = char.char || "?";
      const confidence = document.createElement("span");
      confidence.className = "char-confidence";
      confidence.textContent = formatConfidence(value);
      tile.append(glyph, confidence);
      fragment.appendChild(tile);
    });
    els.charsList.appendChild(fragment);
  }

  function renderWarnings(warnings) {
    els.warnings.replaceChildren();
    if (!warnings.length) {
      els.warnings.hidden = true;
      return;
    }
    warnings.forEach((warning) => {
      const item = document.createElement("p");
      item.textContent = warning;
      els.warnings.appendChild(item);
    });
    els.warnings.hidden = false;
  }

  function emptyTab(message) {
    const element = document.createElement("p");
    element.className = "tab-empty";
    element.textContent = message;
    return element;
  }

  function switchTab(name) {
    state.activeTab = name;
    els.tabs.forEach((tab) => {
      const active = tab.dataset.tab === name;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
    });
    els.textPanel.hidden = name !== "text";
    els.linesPanel.hidden = name !== "lines";
    els.charsPanel.hidden = name !== "chars";
  }

  function setMode(mode) {
    if (state.busy) return;
    if (mode === "text" && state.health && !state.health.tesseract.available) {
      showToast("未安装 Tesseract，请使用自动或字母模式");
      return;
    }
    if (mode === "glyphs" && state.health && !state.health.template.available) {
      showToast("没有找到可用字体，无法启用模板模式");
      return;
    }
    state.mode = mode;
    setModeButtons();
    resetResult();
  }

  async function copyText() {
    if (!state.result || !state.result.text) return;
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(state.result.text);
      } else {
        const textarea = document.createElement("textarea");
        textarea.value = state.result.text;
        textarea.setAttribute("readonly", "");
        textarea.style.position = "fixed";
        textarea.style.opacity = "0";
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        textarea.remove();
      }
      showToast("文字已复制");
    } catch (error) {
      showToast("复制失败，请手动选择文本");
    }
  }

  function downloadText() {
    if (!state.result || !state.result.text) return;
    const blob = new Blob([state.result.text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const base = (state.file && state.file.name ? state.file.name : "ocr-result").replace(
      /\.[^.]+$/,
      ""
    );
    link.href = url;
    link.download = `${base}-ocr.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  async function useSample() {
    if (state.busy) return;
    els.sampleBtn.disabled = true;
    try {
      const response = await fetch("/static/sample.png", { cache: "no-store" });
      if (!response.ok) throw new Error("示例图片加载失败");
      const blob = await response.blob();
      const file = new File([blob], "pocket-ocr-sample.png", { type: "image/png" });
      if (!selectFile(file)) return;
      await recognize();
    } catch (error) {
      showError("示例加载失败", error.message || "请稍后重试");
    } finally {
      els.sampleBtn.disabled = state.busy;
    }
  }

  function bindEvents() {
    els.fileInput.addEventListener("change", () => handleFiles(els.fileInput.files));

    els.dropzone.addEventListener("click", (event) => {
      if (state.busy) return;
      if (event.target.closest("#change-file")) return;
      els.fileInput.click();
    });

    els.dropzone.addEventListener("keydown", (event) => {
      if (state.busy) return;
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        els.fileInput.click();
      }
    });

    els.changeFile.addEventListener("click", (event) => {
      event.stopPropagation();
      if (state.busy) return;
      els.fileInput.click();
    });

    ["dragenter", "dragover", "dragleave", "drop"].forEach((name) => {
      els.dropzone.addEventListener(name, (event) => {
        event.preventDefault();
        event.stopPropagation();
      });
    });

    els.dropzone.addEventListener("dragenter", () => {
      dragDepth += 1;
      els.dropzone.classList.add("is-dragging");
    });

    els.dropzone.addEventListener("dragleave", () => {
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) els.dropzone.classList.remove("is-dragging");
    });

    els.dropzone.addEventListener("drop", (event) => {
      dragDepth = 0;
      els.dropzone.classList.remove("is-dragging");
      if (state.busy) return;
      handleFiles(event.dataTransfer ? event.dataTransfer.files : null);
    });

    els.recognizeBtn.addEventListener("click", recognize);
    els.sampleBtn.addEventListener("click", useSample);
    els.copyBtn.addEventListener("click", copyText);
    els.downloadBtn.addEventListener("click", downloadText);
    els.errorDismiss.addEventListener("click", () => {
      setPanelState("empty");
    });

    els.modeButtons.forEach((button) => {
      button.addEventListener("click", () => setMode(button.dataset.mode));
    });
    els.langSelect.addEventListener("change", () => {
      if (state.result) resetResult();
    });
    els.tabs.forEach((tab) => {
      tab.addEventListener("click", () => switchTab(tab.dataset.tab));
    });

    document.addEventListener("paste", (event) => {
      if (state.busy || !event.clipboardData) return;
      const items = Array.from(event.clipboardData.items || []);
      const imageItem = items.find((item) => item.type && item.type.startsWith("image/"));
      if (!imageItem) return;
      const file = imageItem.getAsFile();
      if (!file) return;
      event.preventDefault();
      selectFile(
        new File([file], file.name || "pasted-image.png", {
          type: file.type || "image/png",
        })
      );
    });
  }

  async function init() {
    bindEvents();
    await loadHealth();
    const params = new URLSearchParams(window.location.search);
    if (params.has("sample")) {
      window.setTimeout(useSample, 180);
    }
  }

  init();
})();
