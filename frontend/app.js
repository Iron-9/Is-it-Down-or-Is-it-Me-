(() => {
  "use strict";

  // ===== Configuration =====
  const API_BASE = window.location.origin; // proxy handles /register and /request
  const STORAGE_KEY_API = "isitme_api_key";
  const STORAGE_KEY_HISTORY = "isitme_history";
  const MAX_HISTORY = 50;

  // ===== DOM References =====
  const $ = (sel) => document.querySelector(sel);
  const apiKeyInput = $("#apiKeyInput");
  const registerBtn = $("#registerBtn");
  const keyNotice = $("#keyNotice");
  const checkForm = $("#checkForm");
  const targetInput = $("#targetInput");
  const checkBtn = $("#checkBtn");
  const btnText = checkBtn.querySelector(".btn-text");
  const spinner = checkBtn.querySelector(".spinner");
  const resultsSection = $("#resultsSection");
  const pingIcon = $("#pingIcon");
  const pingValue = $("#pingValue");
  const pingResult = $("#pingResult");
  const latencyValue = $("#latencyValue");
  const latencyResult = $("#latencyResult");
  const httpIcon = $("#httpIcon");
  const httpValue = $("#httpValue");
  const httpResult = $("#httpResult");
  const httpStatusValue = $("#httpStatusValue");
  const httpStatusResult = $("#httpStatusResult");
  const historyList = $("#historyList");
  const historyEmpty = $("#historyEmpty");
  const clearHistoryBtn = $("#clearHistoryBtn");

  // ===== State =====
  let history = [];

  // ===== Init =====
  function init() {
    loadApiKey();
    loadHistory();
    renderHistory();

    apiKeyInput.addEventListener("input", saveApiKey);
    registerBtn.addEventListener("click", handleRegister);
    checkForm.addEventListener("submit", handleCheck);
    clearHistoryBtn.addEventListener("click", clearHistory);
  }

  // ===== API Key Persistence =====
  function loadApiKey() {
    const saved = localStorage.getItem(STORAGE_KEY_API);
    if (saved) {
      apiKeyInput.value = saved;
    }
  }

  function saveApiKey() {
    const key = apiKeyInput.value.trim();
    if (key) {
      localStorage.setItem(STORAGE_KEY_API, key);
    } else {
      localStorage.removeItem(STORAGE_KEY_API);
    }
    hideNotice();
  }

  // ===== Register =====
  async function handleRegister() {
    registerBtn.disabled = true;
    registerBtn.textContent = "Registering...";
    hideNotice();

    try {
      const res = await fetch(`${API_BASE}/register`);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }
      const data = await res.json();
      apiKeyInput.value = data.key;
      localStorage.setItem(STORAGE_KEY_API, data.key);
      showNotice(
        "success",
        "Key registered",
        `Your API key: <strong>${escapeHtml(data.key)}</strong><br>${escapeHtml(data.warning)}`
      );
    } catch (err) {
      showNotice("error", "Registration failed", err.message);
    } finally {
      registerBtn.disabled = false;
      registerBtn.textContent = "Register New Key";
    }
  }

  // ===== Check =====
  async function handleCheck(e) {
    e.preventDefault();
    const target = targetInput.value.trim();
    const apiKey = apiKeyInput.value.trim();

    if (!apiKey) {
      showNotice("warning", "Missing key", "Enter or register an API key first.");
      apiKeyInput.focus();
      return;
    }
    if (!target) {
      targetInput.focus();
      return;
    }

    setLoading(true);
    hideNotice();

    try {
      const params = new URLSearchParams({ target, api_key: apiKey });
      const res = await fetch(`${API_BASE}/request?${params}`, { method: "POST" });

      if (res.status === 403) {
        showNotice("error", "Invalid key", "The API key is not valid. Register a new one.");
        setLoading(false);
        return;
      }
      if (res.status === 429) {
        const body = await res.json().catch(() => ({}));
        const msg = body.detail === "daily_limit_reached"
          ? "Daily request limit reached for this API key."
          : "Rate limit exceeded. Try again shortly.";
        showNotice("warning", "Rate limited", msg);
        setLoading(false);
        return;
      }
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`);
      }

      const data = await res.json();
      displayResults(data);
      addHistory(target, data);
    } catch (err) {
      showNotice("error", "Request failed", err.message);
    } finally {
      setLoading(false);
    }
  }

  // ===== Display Results =====
  function displayResults(data) {
    resultsSection.classList.remove("hidden");
    resultsSection.classList.add("fade-in");

    const pingOk = data.ping === 1;
    pingIcon.textContent = pingOk ? "\u2713" : "\u2717";
    pingIcon.style.color = pingOk ? "var(--success)" : "var(--danger)";
    pingValue.textContent = pingOk ? "Reachable" : "Unreachable";
    pingResult.className = `result-card ${pingOk ? "success" : "failure"}`;

    const lat = data.latency;
    latencyValue.textContent = lat >= 0 ? `${lat.toFixed(1)} ms` : "N/A";
    latencyResult.className = `result-card ${lat >= 0 ? "success" : "failure"}`;

    const httpOk = data.http === 1;
    httpIcon.textContent = httpOk ? "\u2713" : "\u2717";
    httpIcon.style.color = httpOk ? "var(--success)" : "var(--danger)";
    httpValue.textContent = httpOk ? "Responding" : "Failed";
    httpResult.className = `result-card ${httpOk ? "success" : "failure"}`;

    const status = data.http_status;
    httpStatusValue.textContent = status >= 0 ? status : "N/A";
    const statusClass = status >= 200 && status < 300 ? "success"
      : status >= 0 ? "failure" : "failure";
    httpStatusResult.className = `result-card ${statusClass}`;
  }

  // ===== History =====
  function loadHistory() {
    try {
      history = JSON.parse(localStorage.getItem(STORAGE_KEY_HISTORY) || "[]");
    } catch {
      history = [];
    }
  }

  function saveHistory() {
    localStorage.setItem(STORAGE_KEY_HISTORY, JSON.stringify(history));
  }

  function addHistory(target, data) {
    const entry = {
      target,
      ping: data.ping,
      latency: data.latency,
      http: data.http,
      http_status: data.http_status,
      time: new Date().toISOString(),
    };
    history.unshift(entry);
    if (history.length > MAX_HISTORY) {
      history = history.slice(0, MAX_HISTORY);
    }
    saveHistory();
    renderHistory();
  }

  function clearHistory() {
    history = [];
    saveHistory();
    renderHistory();
  }

  function renderHistory() {
    if (history.length === 0) {
      historyEmpty.classList.remove("hidden");
      historyList.classList.add("hidden");
      historyList.innerHTML = "";
      return;
    }

    historyEmpty.classList.add("hidden");
    historyList.classList.remove("hidden");

    historyList.innerHTML = history.map((entry) => {
      const isUp = entry.ping === 1 && entry.http === 1;
      const dotClass = isUp ? "up" : "down";
      const latStr = entry.latency >= 0 ? `${entry.latency.toFixed(1)}ms` : "N/A";
      const statusStr = entry.http_status >= 0 ? entry.http_status : "N/A";
      const time = formatTime(entry.time);

      return `
        <div class="history-item fade-in">
          <span class="history-status-dot ${dotClass}"></span>
          <span class="history-target">${escapeHtml(entry.target)}</span>
          <span class="history-meta">
            <span>${latStr}</span>
            <span>${statusStr}</span>
          </span>
          <span class="history-time">${time}</span>
        </div>`;
    }).join("");
  }

  // ===== UI Helpers =====
  function setLoading(loading) {
    checkBtn.disabled = loading;
    if (loading) {
      btnText.textContent = "Checking...";
      spinner.classList.remove("hidden");
    } else {
      btnText.textContent = "Check";
      spinner.classList.add("hidden");
    }
  }

  function showNotice(type, label, message) {
    keyNotice.className = `notice notice-${type} fade-in`;
    keyNotice.innerHTML = `<span class="notice-label">${escapeHtml(label)}</span>${message}`;
  }

  function hideNotice() {
    keyNotice.className = "notice hidden";
    keyNotice.innerHTML = "";
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  function formatTime(iso) {
    try {
      const d = new Date(iso);
      const now = new Date();
      const diffMs = now - d;
      const diffSec = Math.floor(diffMs / 1000);
      if (diffSec < 60) return "just now";
      const diffMin = Math.floor(diffSec / 60);
      if (diffMin < 60) return `${diffMin}m ago`;
      const diffHr = Math.floor(diffMin / 60);
      if (diffHr < 24) return `${diffHr}h ago`;
      return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
    } catch {
      return "";
    }
  }

  // ===== Boot =====
  document.addEventListener("DOMContentLoaded", init);
})();
