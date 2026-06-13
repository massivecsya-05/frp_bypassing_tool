const $ = (sel) => document.querySelector(sel);
const logEl = $("#logOutput");
const overlay = $("#overlay");
const brandSelect = $("#brandSelect");
const methodsPanel = $("#methodsPanel");
const methodsContent = $("#methodsContent");
const brandInfoPanel = $("#brandInfoPanel");
const brandInfoContent = $("#brandInfoContent");
const brandPicker = $("#brandPicker");
const screenGrid = $("#screenGrid");
const uploadZone = $("#uploadZone");
const screenshotInput = $("#screenshotInput");
const uploadPreview = $("#uploadPreview");
const uploadPreviewImg = $("#uploadPreviewImg");
const referencePreviewImg = $("#referencePreviewImg");
const referencePlaceholder = $("#referencePlaceholder");
const helpResult = $("#helpResult");
const connectionGuide = $("#connectionGuide");
const unauthorizedGuide = $("#unauthorizedGuide");
const deviceDetails = $("#deviceDetails");
const googleAccountAlert = $("#googleAccountAlert");
const googleAccountList = $("#googleAccountList");
const deviceBadges = $("#deviceBadges");
const recommendedAction = $("#recommendedAction");
const autoModeHint = $("#autoModeHint");
const overlayMessage = $("#overlayMessage");

const POLL_INTERVAL_MS = 2000;
let pollTimer = null;
let lastConnectionKey = null;
let lastSerial = null;
let allBrands = [];
let allScreens = [];
let currentUpload = null;
let selectedScreenId = null;

const DEVICE_SECTIONS = [
  {
    title: "Detection",
    fields: [
      ["chipset_vendor", "Chipset"],
      ["chipset_soc", "SoC Platform"],
      ["frp_type", "FRP Type", formatFrpType],
      ["google_accounts", "Google Accounts", formatGoogleAccounts],
    ],
  },
  {
    title: "Connection",
    fields: [
      ["connection_mode", "Mode", formatConnectionMode],
      ["adb_status", "ADB Status"],
      ["serial", "Serial Number"],
      ["device_count", "Devices Found"],
      ["usb_state", "USB State"],
      ["last_updated", "Last Scan"],
    ],
  },
  {
    title: "Identity",
    fields: [
      ["manufacturer", "Manufacturer"],
      ["product_brand", "Brand"],
      ["device_model", "Model"],
      ["device_codename", "Codename"],
      ["product_name", "Product Name"],
      ["build_id", "Build ID"],
    ],
  },
  {
    title: "Software",
    fields: [
      ["android_version", "Android Version"],
      ["android_sdk", "SDK Level"],
      ["security_patch", "Security Patch"],
      ["boot_completed", "Boot Completed", formatBool],
      ["battery_level", "Battery", (v) => (v != null ? `${v}%` : "—")],
    ],
  },
  {
    title: "Security",
    fields: [
      ["bootloader_locked", "Bootloader", formatBootloader],
      ["frp_locked", "FRP Locked", formatBool],
      ["verified_boot_state", "Verified Boot"],
      ["fastboot_unlocked", "Fastboot Unlocked"],
      ["fastboot_secure", "Fastboot Secure"],
    ],
  },
  {
    title: "Hardware",
    fields: [
      ["hardware", "Hardware"],
      ["platform", "Platform / Chipset"],
      ["baseband", "Baseband"],
      ["bootloader_version", "Bootloader Version"],
      ["slot", "Active Slot"],
      ["build_fingerprint", "Fingerprint"],
    ],
  },
];

function log(message, type = "info") {
  const line = document.createElement("div");
  line.className = `log__line log__line--${type}`;
  line.textContent = `[${new Date().toLocaleTimeString()}] ${message}`;
  logEl.appendChild(line);
  logEl.scrollTop = logEl.scrollHeight;
}

function setLoading(active, message = "Running bypass commands…") {
  overlay.classList.toggle("hidden", !active);
  if (overlayMessage) overlayMessage.textContent = message;
  document.querySelectorAll(".actions .btn, .btn--hero").forEach((btn) => {
    btn.disabled = active;
  });
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || data.message || `Request failed (${res.status})`);
  }
  return data;
}

function formatBool(value) {
  if (value === true) return { text: "Yes", cls: "yes" };
  if (value === false) return { text: "No", cls: "no" };
  return { text: "—", cls: "" };
}

function formatBootloader(value) {
  if (value === true) return { text: "Locked", cls: "no" };
  if (value === false) return { text: "Unlocked", cls: "yes" };
  return { text: "—", cls: "" };
}

function formatFrpType(value) {
  const map = {
    google: { text: "Google Account", cls: "no" },
    brand: { text: "Brand Account", cls: "no" },
    unknown: { text: "Unknown lock", cls: "" },
    none: { text: "None detected", cls: "yes" },
  };
  return map[value] || { text: value || "—", cls: "" };
}

function formatGoogleAccounts(value) {
  if (Array.isArray(value) && value.length) {
    return { text: value.join(", "), cls: "no" };
  }
  return { text: "None detected", cls: "yes" };
}

function formatChipsetVendor(value, state) {
  const soc = state?.chipset_soc;
  if (!value || value === "Unknown") return { text: soc || "—", cls: "" };
  return { text: soc && soc !== value ? `${value} · ${soc}` : value, cls: "yes" };
}

function renderDeviceBadges(state) {
  if (!state.connected) {
    deviceBadges.classList.add("hidden");
    deviceBadges.innerHTML = "";
    return;
  }

  const badges = [];
  if (state.chipset_vendor && state.chipset_vendor !== "Unknown") {
    badges.push(`<span class="device-badge device-badge--chip">${state.chipset_vendor}</span>`);
  }
  if (state.chipset_is_mtk) badges.push(`<span class="device-badge device-badge--mtk">MTK</span>`);
  if (state.chipset_is_qualcomm) badges.push(`<span class="device-badge device-badge--qc">Qualcomm</span>`);
  if (state.google_account_present) badges.push(`<span class="device-badge device-badge--google">Google Account</span>`);
  if (state.frp_locked === true) badges.push(`<span class="device-badge device-badge--frp">FRP Locked</span>`);
  if (state.frp_locked === false) badges.push(`<span class="device-badge device-badge--ok">FRP Clear</span>`);

  deviceBadges.innerHTML = badges.join("");
  deviceBadges.classList.toggle("hidden", !badges.length);
}

function updateAutoModeUI(state) {
  if (!state.connected) {
    autoModeHint.textContent = "Connect a device — the tool will auto-detect brand, chipset, and pick the best bypass path.";
    recommendedAction.classList.add("hidden");
    googleAccountAlert.classList.add("hidden");
    return;
  }

  const rec = state.recommended_method;
  if (rec?.label) {
    recommendedAction.textContent = `Recommended: ${rec.label} — ${rec.reason || ""}`;
    recommendedAction.classList.remove("hidden");
  } else {
    recommendedAction.classList.add("hidden");
  }

  if (state.google_account_present && state.google_accounts?.length) {
    googleAccountList.textContent = ` (${state.google_accounts.join(", ")})`;
    googleAccountAlert.classList.remove("hidden");
  } else {
    googleAccountAlert.classList.add("hidden");
  }
}

function formatConnectionMode(value) {
  const map = {
    none: { text: "Not connected", cls: "" },
    adb: { text: "ADB (authorized)", cls: "yes" },
    adb_unauthorized: { text: "ADB (unauthorized)", cls: "no" },
    adb_offline: { text: "ADB (offline)", cls: "no" },
    fastboot: { text: "Fastboot", cls: "yes" },
  };
  return map[value] || { text: value || "—", cls: "" };
}

function displayValue(value, formatter, state) {
  if (formatter) {
    const result = formatter(value);
    if (result && typeof result === "object" && "text" in result) return result;
    return { text: result ?? "—", cls: "" };
  }
  if (value === true) return { text: "Yes", cls: "yes" };
  if (value === false) return { text: "No", cls: "no" };
  if (value === null || value === undefined || value === "") return { text: "—", cls: "" };
  return { text: String(value), cls: "" };
}

function connectionKey(state) {
  return `${state.connected}|${state.connection_mode}|${state.serial}|${state.adb_status}`;
}

function renderDeviceDetails(state) {
  if (!state.connected) {
    devicePanelTitle.textContent = "Device Status";
    deviceDetails.innerHTML = `<p class="muted">No device connected. Plug in a phone via USB to auto-detect.</p>`;
    return;
  }

  const name = [state.manufacturer, state.device_model].filter(Boolean).join(" ");
  devicePanelTitle.textContent = name ? `Device: ${name}` : "Device Connected";

  let html = "";
  for (const section of DEVICE_SECTIONS) {
    const rows = section.fields
      .map(([key, label, formatter]) => {
        const { text, cls } = displayValue(state[key], formatter);
        if (text === "—" && !["connection_mode", "serial", "adb_status"].includes(key)) return "";
        return `
          <div class="stat">
            <span class="stat__label">${label}</span>
            <span class="stat__value stat__value--${cls}">${text}</span>
          </div>`;
      })
      .filter(Boolean)
      .join("");

    if (!rows) continue;
    html += `<div class="device-section"><h3>${section.title}</h3><div class="stats">${rows}</div></div>`;
  }

  if (state.devices?.length > 1) {
    html += `<div class="device-section"><h3>All Connected Devices</h3><ul class="device-list">`;
    state.devices.forEach((d) => {
      html += `<li><code>${d.serial}</code> — ${d.mode} (${d.state})</li>`;
    });
    html += `</ul></div>`;
  }

  deviceDetails.innerHTML = html || `<p class="muted">Device detected — gathering details…</p>`;
}

function handleConnectionChange(state, detectedBrand) {
  const key = connectionKey(state);
  if (key === lastConnectionKey) return;
  lastConnectionKey = key;

  if (!state.connected) {
    log("Device disconnected.", "warn");
    lastSerial = null;
    return;
  }

  if (state.connection_mode === "adb_unauthorized") {
    log(`Device detected (${state.serial}) — waiting for USB debugging authorization.`, "warn");
    lastSerial = state.serial;
    return;
  }

  if (state.serial && state.serial !== lastSerial) {
    const label = [state.manufacturer, state.device_model].filter(Boolean).join(" ") || state.serial;
    log(`Device connected: ${label}`, "ok");
    lastSerial = state.serial;
  }

  if (detectedBrand) {
    log(`Brand auto-detected: ${detectedBrand}`, "ok");
    selectBrand(detectedBrand, true);
  }
}

function renderDevice(state, detectedBrand) {
  connectionGuide.classList.toggle("hidden", state.connected);
  unauthorizedGuide.classList.toggle("hidden", state.connection_mode !== "adb_unauthorized");

  renderDeviceDetails(state);
  renderDeviceBadges(state);
  updateAutoModeUI(state);
  handleConnectionChange(state, detectedBrand);

  const detectedEl = $("#detectedBrand");
  if (detectedBrand && state.adb_authorized) {
    const brandName = allBrands.find((b) => b.id === detectedBrand)?.name || detectedBrand;
    detectedEl.innerHTML = `Detected brand: <strong>${brandName}</strong> — bypass profile auto-selected.`;
    if (brandSelect.value !== detectedBrand) {
      selectBrand(detectedBrand, true);
    }
  } else if (state.connected && state.connection_mode === "fastboot") {
    detectedEl.textContent = "Device in fastboot mode — use Fastboot Bypass.";
  } else if (state.connected && !state.adb_authorized) {
    detectedEl.textContent = "Authorize USB debugging on the device to read full details.";
  } else if (!state.connected) {
    detectedEl.textContent = "";
  }

  $("#lastUpdated").textContent = state.last_updated ? `Last updated: ${state.last_updated}` : "";
}

async function loadStatus() {
  const data = await api("/api/status");
  const statusEl = $("#toolStatus");
  const dot = statusEl.querySelector(".status-dot");
  const label = statusEl.querySelector("span:last-child");

  if (data.ready) {
    dot.className = "status-dot status-dot--ok";
    label.textContent = "adb & fastboot ready";
  } else {
    dot.className = "status-dot status-dot--bad";
    label.textContent = `Missing: ${data.missing_tools.join(", ")}`;
    log(`Missing tools: ${data.missing_tools.join(", ")}`, "err");
  }
}

async function loadBrands() {
  const data = await api("/api/brands");
  allBrands = data.brands;
  brandSelect.innerHTML = allBrands
    .map((b) => `<option value="${b.id}">${b.name}</option>`)
    .join("");

  brandPicker.innerHTML = allBrands
    .map(
      (b) => `
      <button type="button" class="brand-card" data-brand="${b.id}" title="${b.name}">
        <img src="${b.logo}" alt="${b.name}" width="48" height="48">
        <span>${b.name.split(" ")[0]}</span>
      </button>`
    )
    .join("");

  brandPicker.querySelectorAll(".brand-card").forEach((btn) => {
    btn.addEventListener("click", () => selectBrand(btn.dataset.brand));
  });

  if (allBrands.length) selectBrand(allBrands[0].id, true);
}

function selectBrand(brandId, silent = false) {
  brandSelect.value = brandId;
  brandPicker.querySelectorAll(".brand-card").forEach((btn) => {
    btn.classList.toggle("brand-card--active", btn.dataset.brand === brandId);
  });
  loadBrandInfo(brandId, silent);
}

async function loadScreenGrid() {
  const data = await api("/api/screens");
  allScreens = data.screens;
  screenGrid.innerHTML = allScreens
    .map(
      (s) => `
      <button type="button" class="screen-card" data-screen="${s.id}">
        <img src="${s.image}" alt="${s.title}">
        <span class="screen-card__title">${s.title}</span>
        <span class="screen-card__desc">${s.description}</span>
      </button>`
    )
    .join("");

  screenGrid.querySelectorAll(".screen-card").forEach((btn) => {
    btn.addEventListener("click", () => requestScreenHelp(btn.dataset.screen));
  });
}

async function loadBrandInfo(brandId, silent = false) {
  if (!brandId) return;
  try {
    const data = await api(`/api/brands/${brandId}`);

    let html = `
      <div class="brand-header">
        <img class="brand-header__logo" src="${data.logo}" alt="${data.name}">
        <div>
          <p class="brand-name">${data.name}</p>
          <p class="info-meta">Bootloader unlock required: <strong>${data.bootloader_unlock ? "Yes" : "No"}</strong></p>
        </div>
      </div>`;

    if (data.dialer_codes?.length) {
      html += `<div class="info-block"><h4>Dialer Codes</h4><div class="code-chips">`;
      data.dialer_codes.forEach((code) => {
        html += `<span class="code-chip">${code}</span>`;
      });
      html += `</div></div>`;
    }

    if (data.screen_references?.length) {
      html += `<div class="info-block"><h4>Common FRP Screens</h4><div class="ref-screen-grid">`;
      data.screen_references.forEach((s) => {
        html += `
          <button type="button" class="ref-screen-card" data-screen="${s.id}">
            <img src="${s.image}" alt="${s.title}">
            <span>${s.title}</span>
          </button>`;
      });
      html += `</div></div>`;
    }

    if (data.notes?.length) {
      html += `<ul class="notes-list">${data.notes.map((n) => `<li>${n}</li>`).join("")}</ul>`;
    }

    brandInfoContent.innerHTML = html;

    brandInfoContent.querySelectorAll(".ref-screen-card").forEach((btn) => {
      btn.addEventListener("click", () => requestScreenHelp(btn.dataset.screen));
    });

    if (!silent) log(`Loaded info for ${data.name}.`, "info");
  } catch (err) {
    if (!silent) log(err.message, "err");
  }
}

async function handleScreenshotFile(file) {
  if (!file || !file.type.startsWith("image/")) {
    log("Please upload an image file (PNG, JPG, WEBP).", "warn");
    return;
  }

  const form = new FormData();
  form.append("screenshot", file);

  try {
    const res = await fetch("/api/upload-screen", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Upload failed");

    currentUpload = data;
    uploadPreviewImg.src = data.url;
    uploadPreview.classList.remove("hidden");
    log(`Screenshot uploaded: ${data.filename}`, "ok");

    if (selectedScreenId) await requestScreenHelp(selectedScreenId);
  } catch (err) {
    log(err.message, "err");
  }
}

async function requestScreenHelp(screenId) {
  selectedScreenId = screenId;
  const brand = brandSelect.value || "generic";
  const screen = allScreens.find((s) => s.id === screenId);

  screenGrid.querySelectorAll(".screen-card").forEach((btn) => {
    btn.classList.toggle("screen-card--active", btn.dataset.screen === screenId);
  });

  if (screen) {
    referencePreviewImg.src = screen.image;
    referencePreviewImg.classList.remove("hidden");
    referencePlaceholder.classList.add("hidden");
  }

  try {
    const guidance = await api("/api/screen-help", {
      method: "POST",
      body: JSON.stringify({
        brand,
        screen_id: screenId,
        upload_filename: currentUpload?.filename,
      }),
    });

    helpResult.classList.remove("hidden");
    helpResult.innerHTML = `
      <h4>Recommended Help</h4>
      <p class="help-summary">${guidance.summary}</p>
      ${guidance.recommended_method ? `<p class="help-method">Method: <strong>${guidance.recommended_method}</strong></p>` : ""}
      <ol class="steps-list">${(guidance.steps || []).map((s) => `<li>${s}</li>`).join("")}</ol>
      <div class="help-actions">
        ${guidance.recommended_action === "adb" ? '<button type="button" class="btn btn--primary" id="helpAdbBtn">Run ADB Bypass</button>' : ""}
        ${guidance.recommended_action === "fastboot" ? '<button type="button" class="btn btn--accent" id="helpFastbootBtn">Run Fastboot Bypass</button>' : ""}
        ${guidance.recommended_action === "manual" ? '<button type="button" class="btn btn--ghost" id="helpManualBtn">Show Manual Methods</button>' : ""}
      </div>`;

    const adbBtn = $("#helpAdbBtn");
    const fbBtn = $("#helpFastbootBtn");
    const manualBtn = $("#helpManualBtn");
    if (adbBtn) adbBtn.addEventListener("click", () => runBypass("adb"));
    if (fbBtn) fbBtn.addEventListener("click", () => runBypass("fastboot"));
    if (manualBtn) manualBtn.addEventListener("click", showMethods);

    log(`Screen help loaded: ${screen?.title || screenId}`, "ok");
  } catch (err) {
    log(err.message, "err");
  }
}

async function pollDevice() {
  try {
    const data = await api("/api/device");
    renderDevice(data.state, data.detected_brand);
  } catch (err) {
    console.error(err);
  }
}

async function runAutoBypass() {
  const brand = brandSelect.value || null;
  setLoading(true, "Running auto bypass — detecting best method…");
  log("Starting one-click auto bypass…", "info");

  try {
    const data = await api("/api/auto-bypass", {
      method: "POST",
      body: JSON.stringify({ brand }),
    });

    if (data.error) {
      log(data.error, "err");
      return;
    }

    if (data.message) log(data.message, data.success ? "ok" : "warn");
    (data.steps_taken || []).forEach((step) => log(`Step completed: ${step}`, "ok"));
    (data.results || []).forEach((r) => {
      const label = r.description || r.command;
      log(`${r.success ? "OK" : "SKIP"} — ${label}`, r.success ? "ok" : "warn");
    });

    if (data.report_path) {
      log(`Report saved: ${data.report_path}`, "ok");
      await loadReports();
    }

    await pollDevice();
  } catch (err) {
    log(err.message, "err");
  } finally {
    setLoading(false);
  }
}

async function runGoogleRemoval() {
  setLoading(true, "Removing Google account and clearing GSF…");
  log("Starting Google account removal…", "info");

  try {
    const data = await api("/api/google-account-remove", { method: "POST", body: "{}" });

    if (data.error) {
      log(data.error, "err");
      return;
    }

    (data.results || []).forEach((r) => {
      const label = r.description || r.command;
      log(`${r.success ? "OK" : "SKIP"} — ${label}`, r.success ? "ok" : "warn");
    });

    if (data.report_path) {
      log(`Report saved: ${data.report_path}`, "ok");
      await loadReports();
    }

    log("Google account removal finished.", data.success ? "ok" : "warn");
    await pollDevice();
  } catch (err) {
    log(err.message, "err");
  } finally {
    setLoading(false);
  }
}

async function runPartitionWipe() {
  const brand = brandSelect.value;
  if (!brand) {
    log("Select or detect a brand first.", "warn");
    return;
  }

  if (!confirm("Partition wipe erases FRP data at the fastboot level. Bootloader must be unlocked. Continue?")) {
    return;
  }

  setLoading(true, "Running partition-level FRP wipe…");
  log(`Starting partition FRP wipe for ${brand}…`, "info");

  try {
    const data = await api("/api/partition-wipe", {
      method: "POST",
      body: JSON.stringify({ brand }),
    });

    if (data.error) {
      log(data.error, "err");
      return;
    }

    (data.results || []).forEach((r) => {
      const label = r.description || r.command;
      log(`${r.success ? "OK" : "SKIP"} — ${label}`, r.success ? "ok" : "warn");
    });

    if (data.report_path) {
      log(`Report saved: ${data.report_path}`, "ok");
      await loadReports();
    }

    log("Partition wipe finished.", data.success ? "ok" : "warn");
    await pollDevice();
  } catch (err) {
    log(err.message, "err");
  } finally {
    setLoading(false);
  }
}

async function runBypass(action) {
  const brand = brandSelect.value;
  if (!brand) {
    log("Waiting for brand detection — connect a device or select a brand.", "warn");
    return;
  }

  setLoading(true, `Running ${action.toUpperCase()} bypass…`);
  log(`Starting ${action.toUpperCase()} bypass for ${brand}…`);

  try {
    const data = await api("/api/bypass", {
      method: "POST",
      body: JSON.stringify({ brand, action }),
    });

    if (data.error) {
      log(data.error, "err");
      return;
    }

    data.results.forEach((r) => {
      const label = r.description || r.command;
      log(`${r.success ? "OK" : "SKIP"} — ${label}`, r.success ? "ok" : "warn");
    });

    if (data.notes?.length) {
      data.notes.forEach((n) => log(`  • ${n}`, "warn"));
    }

    if (data.report_path) {
      log(`Report saved: ${data.report_path}`, "ok");
      await loadReports();
    }

    log(`${action.toUpperCase()} bypass finished.`, data.success ? "ok" : "warn");
    await pollDevice();
  } catch (err) {
    log(err.message, "err");
  } finally {
    setLoading(false);
  }
}

async function showMethods() {
  const brand = brandSelect.value;
  if (!brand) {
    log("Select or detect a brand first.", "warn");
    return;
  }

  setLoading(true);
  try {
    const data = await api(`/api/brands/${brand}`);
    methodsPanel.classList.remove("hidden");

    let html = "";
    data.methods.forEach((m) => {
      html += `
        <div class="method-card">
          <h3>${m.name}</h3>
          <div class="tags">
            <span class="tag">${m.difficulty}</span>
            <span class="tag">${m.success_rate || "N/A"}</span>
            <span class="tag">USB: ${m.requires_usb_debugging ? "Yes" : "No"}</span>
            <span class="tag">Bootloader: ${m.requires_bootloader_unlock ? "Yes" : "No"}</span>
          </div>
          <p>${m.description}</p>
          ${m.manual_steps?.length ? `<ol class="steps-list">${m.manual_steps.map((s) => `<li>${s}</li>`).join("")}</ol>` : ""}
        </div>`;
    });

    methodsContent.innerHTML = html;
    log(`Loaded manual methods for ${data.name}.`, "ok");
  } catch (err) {
    log(err.message, "err");
  } finally {
    setLoading(false);
  }
}

async function loadReports() {
  const data = await api("/api/reports");
  const listEl = $("#reportsList");
  const viewer = $("#reportViewer");

  if (!data.reports.length) {
    listEl.innerHTML = `<p class="muted">No reports yet.</p>`;
    viewer.classList.add("hidden");
    return;
  }

  listEl.innerHTML = data.reports
    .map(
      (r) => `
      <button type="button" class="report-item" data-name="${r.name}">
        <span class="report-item__name">${r.name}</span>
        <span class="report-item__meta">${r.modified} · ${r.size} bytes</span>
      </button>`
    )
    .join("");

  listEl.querySelectorAll(".report-item").forEach((btn) => {
    btn.addEventListener("click", () => viewReport(btn.dataset.name));
  });
}

async function viewReport(name) {
  try {
    const data = await api(`/api/reports/${encodeURIComponent(name)}`);
    const viewer = $("#reportViewer");
    viewer.textContent = data.content;
    viewer.classList.remove("hidden");
  } catch (err) {
    log(err.message, "err");
  }
}

function startPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(pollDevice, POLL_INTERVAL_MS);
}

$("#adbBtn").addEventListener("click", () => runBypass("adb"));
$("#fastbootBtn").addEventListener("click", () => runBypass("fastboot"));
$("#autoBypassBtn").addEventListener("click", runAutoBypass);
$("#partitionWipeBtn").addEventListener("click", runPartitionWipe);
$("#googleRemoveBtn").addEventListener("click", runGoogleRemoval);
$("#methodsBtn").addEventListener("click", showMethods);
$("#refreshReportsBtn").addEventListener("click", loadReports);
$("#clearLogBtn").addEventListener("click", () => {
  logEl.innerHTML = "";
  log("Log cleared.", "info");
});
uploadZone.addEventListener("click", () => screenshotInput.click());
uploadZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  uploadZone.classList.add("upload-zone--drag");
});
uploadZone.addEventListener("dragleave", () => uploadZone.classList.remove("upload-zone--drag"));
uploadZone.addEventListener("drop", (e) => {
  e.preventDefault();
  uploadZone.classList.remove("upload-zone--drag");
  if (e.dataTransfer.files[0]) handleScreenshotFile(e.dataTransfer.files[0]);
});
screenshotInput.addEventListener("change", () => {
  if (screenshotInput.files[0]) handleScreenshotFile(screenshotInput.files[0]);
});

brandSelect.addEventListener("change", () => selectBrand(brandSelect.value));

async function init() {
  try {
    await loadStatus();
    await loadBrands();
    await loadScreenGrid();
    await pollDevice();
    await loadReports();
    startPolling();
    log("Auto-detection active — monitoring USB every 2 seconds.", "info");
  } catch (err) {
    log(err.message, "err");
  }
}

init();
