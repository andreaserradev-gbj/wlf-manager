(function () {
  "use strict";

  const OS_PATHS = {
    windows: {
      path: "%APPDATA%\\World League Football\\cloud\\career.wlf",
      note: "Paste into the File Explorer address bar or file dialog. Live in-game snapshots also live under %APPDATA%\\World League Football\\IndexedDB\\wlf_game_0.indexeddb.blob\\1\\.",
    },
    macos: {
      path: "~/Library/Application Support/World League Football/cloud/career.wlf",
      note: "In Finder or the file picker, press Cmd+Shift+G and paste this path. Live IndexedDB snapshots are inside IndexedDB/wlf_game_0.indexeddb.blob/1/.",
    },
    "linux-proton": {
      path: "~/.local/share/Steam/steamapps/compatdata/5484940/pfx/drive_c/users/steamuser/AppData/Roaming/World League Football/cloud/career.wlf",
      note: "Also check ~/.steam/steam/ or Flatpak Steam (~/.var/app/com.valvesoftware.Steam/.local/share/Steam/) if you use a custom Steam root.",
    },
    "linux-native": {
      path: "~/.config/World League Football/cloud/career.wlf",
      note: "For native Linux builds. Live IndexedDB snapshots are under IndexedDB/wlf_game_0.indexeddb.blob/1/.",
    },
  };

  const utilityBar = document.getElementById("utility-bar");
  const utilityClub = document.getElementById("utility-club");
  const utilityFile = document.getElementById("utility-file");
  const redactToggle = document.getElementById("redact-toggle");
  const btnDownloadDigest = document.getElementById("btn-download-digest");
  const btnLoadAnother = document.getElementById("btn-load-another");

  const loadingBanner = document.getElementById("loading-banner");
  const loadingText = document.getElementById("loading-text");
  const errorBanner = document.getElementById("error-banner");
  const errorText = document.getElementById("error-text");
  const btnDismissError = document.getElementById("btn-dismiss-error");

  const landingView = document.getElementById("landing-view");
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("file-input");
  const btnChooseFile = document.getElementById("btn-choose-file");
  const btnTryDemo = document.getElementById("btn-try-demo");
  const btnHeaderDemo = document.getElementById("btn-header-demo");
  const dashboardRoot = document.getElementById("dashboard-root");
  const dropOverlay = document.getElementById("drop-overlay");

  const osTabs = document.getElementById("os-tabs");
  const osPill = document.getElementById("os-pill");
  const osPathText = document.getElementById("os-path-text");
  const osPathNote = document.getElementById("os-path-note");
  const btnCopyPath = document.getElementById("btn-copy-path");
  const copyPathLabel = document.getElementById("copy-path-label");

  let activeOs = detectOs();
  let currentLoaded = null; // { isDigest, root, digest, sourceKind, fileName }
  let currentDigest = null;
  let dragDepth = 0;

  function detectOs() {
    const plat = String(
      (navigator.userAgentData && navigator.userAgentData.platform) ||
      navigator.platform ||
      navigator.userAgent ||
      ""
    ).toLowerCase();
    if (plat.includes("win")) return "windows";
    if (plat.includes("mac")) return "macos";
    if (plat.includes("linux")) return "linux-proton";
    return "windows";
  }

  function showLoading(message) {
    errorBanner.hidden = true;
    loadingText.textContent = message || "Reading save locally in your browser...";
    loadingBanner.hidden = false;
  }

  function hideLoading() {
    loadingBanner.hidden = true;
  }

  function showError(message) {
    hideLoading();
    errorText.textContent = message || "Unknown error while reading save file.";
    errorBanner.hidden = false;
  }

  function clearError() {
    errorBanner.hidden = true;
    errorText.textContent = "";
  }

  function syncNavTopOffset() {
    if (!document.body.classList.contains("has-dashboard")) return;
    const h = utilityBar.getBoundingClientRect().height;
    if (h > 0) {
      document.body.style.setProperty("--nav-top", `${Math.ceil(h) + 8}px`);
    }
  }

  function positionOsPill() {
    if (!osPill || !osTabs) return;
    const activeBtn = osTabs.querySelector(".os-tab.active");
    if (!activeBtn) return;
    const trackRect = osTabs.getBoundingClientRect();
    const btnRect = activeBtn.getBoundingClientRect();
    if (btnRect.width <= 0) return;
    osPill.style.width = `${btnRect.width}px`;
    osPill.style.transform = `translateX(${btnRect.left - trackRect.left}px)`;
  }

  function selectOsTab(osKey, animate) {
    activeOs = OS_PATHS[osKey] ? osKey : "windows";
    const info = OS_PATHS[activeOs];
    if (animate) {
      osPathText.classList.add("is-fading");
      setTimeout(() => {
        osPathText.textContent = info.path;
        osPathText.title = info.path;
        osPathText.classList.remove("is-fading");
      }, 120);
    } else {
      osPathText.textContent = info.path;
      osPathText.title = info.path;
    }
    osPathNote.textContent = info.note;
    osTabs.querySelectorAll("[data-os]").forEach((btn) => {
      const isActive = btn.dataset.os === activeOs;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", isActive ? "true" : "false");
    });
    requestAnimationFrame(positionOsPill);
  }

  async function copyActivePath() {
    const text = (OS_PATHS[activeOs] && OS_PATHS[activeOs].path) || "";
    if (!text) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const area = document.createElement("textarea");
        area.value = text;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        document.body.removeChild(area);
      }
      const labelEl = copyPathLabel || btnCopyPath;
      const prev = labelEl.textContent;
      labelEl.textContent = "Copied!";
      btnCopyPath.classList.add("active");
      setTimeout(() => {
        labelEl.textContent = prev;
        btnCopyPath.classList.remove("active");
      }, 1500);
    } catch (_) {
      showError("Clipboard copy was blocked by your browser — please select and copy the path manually.");
    }
  }

  function renderCurrentSave() {
    if (!currentLoaded) return;
    const redact = Boolean(redactToggle.checked);
    let digest;

    if (currentLoaded.isDigest) {
      digest = window.WlfExtractor.applyDigestRedaction(currentLoaded.digest, redact);
    } else {
      digest = window.WlfExtractor.extractDigestFromRoot(currentLoaded.root, {
        includeSpoilers: false,
        redact,
        savePath: currentLoaded.fileName || "career.wlf",
        sourceKind: currentLoaded.sourceKind || "browser-file",
      });
    }

    currentDigest = digest;
    const clubName = (digest.club && digest.club.name) || "World League Football Club";
    const seasonYear = digest.club && digest.club.seasonYear;
    document.title = `${clubName}${seasonYear ? ` — Season ${seasonYear}` : ""} · WLF Manager`;

    utilityClub.textContent = clubName;
    utilityFile.textContent = currentLoaded.fileName ? `(${currentLoaded.fileName})` : "";

    landingView.hidden = true;
    utilityBar.hidden = false;
    dashboardRoot.hidden = false;
    document.body.classList.add("has-dashboard");

    window.renderWlfDashboard(digest, dashboardRoot, {
      footerNote: "100% local in your browser · Unofficial fan tool",
    });

    syncNavTopOffset();
  }

  async function loadFromBuffer(arrayBuffer, fileName, lastModified) {
    showLoading(`Reading ${fileName || "save"} locally in your browser...`);
    try {
      const decoded = await window.WlfExtractor.decodeSaveBuffer(arrayBuffer, {
        fileName,
        lastModified,
      });
      currentLoaded = {
        isDigest: Boolean(decoded.isDigest),
        root: decoded.root || null,
        digest: decoded.digest || null,
        sourceKind: decoded.sourceKind || "browser-file",
        fileName: fileName || "career.wlf",
      };
      clearError();
      renderCurrentSave();
      hideLoading();
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      showError(err && err.message ? err.message : String(err));
    }
  }

  async function handleFile(file) {
    if (!file) return;
    try {
      const buf = await file.arrayBuffer();
      await loadFromBuffer(buf, file.name, file.lastModified);
    } catch (err) {
      showError(err && err.message ? err.message : "Failed to read the selected file.");
    }
  }

  async function loadDemoSave() {
    showLoading("Loading anonymized demo save...");
    try {
      const resp = await fetch("./demo-save.json", { cache: "no-cache" });
      if (!resp.ok) {
        throw new Error(`Demo save could not be fetched (HTTP ${resp.status}).`);
      }
      const buf = await resp.arrayBuffer();
      await loadFromBuffer(buf, "demo-save.json", Date.now());
    } catch (err) {
      showError(err && err.message ? err.message : "Could not load demo save.");
    }
  }

  function downloadDigestJson() {
    if (!currentDigest) return;
    const clubSlug = window.WlfExtractor.slugify(
      (currentDigest.club && currentDigest.club.name) || "club"
    );
    const season = (currentDigest.club && currentDigest.club.seasonYear) || "season";
    const filename = `${clubSlug}-${season}-digest.json`;
    const jsonText = JSON.stringify(currentDigest, null, 2);
    const blob = new Blob([jsonText], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function returnToLanding() {
    currentLoaded = null;
    currentDigest = null;
    dashboardRoot.innerHTML = "";
    dashboardRoot.hidden = true;
    utilityBar.hidden = true;
    landingView.hidden = false;
    document.body.classList.remove("has-dashboard");
    document.body.style.removeProperty("--nav-top");
    document.title = "WLF Manager — Season Command Center";
    fileInput.value = "";
    clearError();
    requestAnimationFrame(positionOsPill);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // Event bindings
  osTabs.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-os]");
    if (btn) selectOsTab(btn.dataset.os, true);
  });
  btnCopyPath.addEventListener("click", copyActivePath);

  btnChooseFile.addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
  });
  btnTryDemo.addEventListener("click", (e) => {
    e.stopPropagation();
    loadDemoSave();
  });
  if (btnHeaderDemo) {
    btnHeaderDemo.addEventListener("click", () => loadDemoSave());
  }
  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });
  fileInput.addEventListener("change", () => {
    const file = fileInput.files && fileInput.files[0];
    if (file) handleFile(file);
    fileInput.value = "";
  });

  redactToggle.addEventListener("change", () => {
    if (currentLoaded) renderCurrentSave();
  });
  btnDownloadDigest.addEventListener("click", downloadDigestJson);
  btnLoadAnother.addEventListener("click", returnToLanding);
  btnDismissError.addEventListener("click", clearError);

  // Drag & drop on dropzone + entire window (supports re-dropping a 2nd save cleanly)
  window.addEventListener("dragenter", (e) => {
    if (!e.dataTransfer || !Array.from(e.dataTransfer.types || []).includes("Files")) return;
    e.preventDefault();
    dragDepth += 1;
    if (document.body.classList.contains("has-dashboard")) {
      dropOverlay.hidden = false;
    } else {
      dropzone.classList.add("drag-over");
    }
  });

  window.addEventListener("dragover", (e) => {
    if (!e.dataTransfer || !Array.from(e.dataTransfer.types || []).includes("Files")) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
  });

  window.addEventListener("dragleave", (e) => {
    if (dragDepth <= 0) return;
    e.preventDefault();
    dragDepth -= 1;
    if (dragDepth === 0) {
      dropOverlay.hidden = true;
      dropzone.classList.remove("drag-over");
    }
  });

  window.addEventListener("drop", (e) => {
    if (!e.dataTransfer || !e.dataTransfer.files || !e.dataTransfer.files.length) return;
    e.preventDefault();
    dragDepth = 0;
    dropOverlay.hidden = true;
    dropzone.classList.remove("drag-over");
    handleFile(e.dataTransfer.files[0]);
  });

  window.addEventListener("resize", () => {
    syncNavTopOffset();
    positionOsPill();
  });

  // Initialize UI
  selectOsTab(activeOs, false);
  if (typeof DecompressionStream === "undefined") {
    showError(
      "Your browser does not support DecompressionStream (.wlf / IndexedDB decompression). Please upgrade to Chrome/Edge 103+, Firefox 113+, or Safari 16.4+, or drop a plain .json save."
    );
  }
})();
