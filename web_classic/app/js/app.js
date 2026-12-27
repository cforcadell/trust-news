

// =========================================================
// CONFIGURACIÓN GLOBAL
// =========================================================
const BACKEND_BASE = "/backend";
const FRONTEND_BASE_PATH = "/gui/";

const API = BACKEND_BASE;
const TX_API = BACKEND_BASE;
const IPFS_API = BACKEND_BASE;
const GENERATE_API = BACKEND_BASE;

const MAX_EVENTS_ROWS = 15;
const ASSERTIONS_REQUEST_TIMEOUT_MS = 120000;
const ASSERTIONS_PROGRESS_SLOW_AFTER_MS = 20000;
const POLLING_DURATION = 5 * 60 * 1000;
const POLLING_INTERVAL = 3000;
const POLLING_REQUEST_TIMEOUT_MS = 15000;
const POLLING_MAX_CONSECUTIVE_ERRORS = 3;

const TABLE_PAGE_SIZE_ORDERS = 10;   // cantidad por página
let TABLE_PAGE_ORDERS = 1;           // página actual
let TABLE_FILTERS_ORDERS = {};        // filtros activos por columna
let TABLE_SHOW_ADVANCED = false;
const VALIDATOR_VALIDATIONS_PAGE_SIZE = 5;
let VALIDATOR_VALIDATIONS_PAGE = 1;
let VALIDATOR_VALIDATIONS_FILTERS = {};
let VALIDATOR_VALIDATIONS_EXPANDED = new Set();

const CATEGORY_IDS = window.I18N?.getCategoryIds() || [];

const VALIDATOR_TYPE_LABELS = {
    1: "LLM memoria",
    2: "LLM con búsqueda",
    3: "RAG con evidencias",
    4: "Determinista",
    5: "Humano",
    LLM_MEMORY_VALIDATION: "LLM memoria",
    LLM_SEARCH_VALIDATION: "LLM con búsqueda",
    RAG_EVIDENCE_VALIDATION: "RAG con evidencias",
    DETERMINISTIC_VALIDATION: "Determinista",
    HUMAN: "Humano"
};

const keycloak = new Keycloak({
    url: '/auth',
    realm: 'TrustNews',
    clientId: 'TrustNewsWeb'
});
function clearSessionView() {
    document.documentElement.classList.remove("app-ready");
    stopOrderPolling();
    clearNewsForm();
    resetPublishedOrderView();
    TABLE_FILTERS_ORDERS = {};
    document.querySelectorAll("main input, main textarea").forEach(field => { field.value = ""; });
    document.getElementById("characterCount").textContent = "";
    document.querySelectorAll(".table-shell, .dynamic-panel, .dynamic-content, .details-shell").forEach(panel => {
        panel.replaceChildren();
        delete panel._fullData;
    });
}
keycloak.onAuthLogout = clearSessionView;

window.addEventListener('pagehide', () => document.documentElement.classList.remove('app-ready'));
window.addEventListener('pageshow', event => {
    if (event.persisted) window.location.reload();
});

function t(key, params = {}) {
    return window.I18N?.t(key, params) || key;
}

function categoryLabel(id) {
    return t(`ui.categoriesMap.${id}`);
}


// =========================================================
// UTILIDAD: Toast Notifications (UI no bloqueante)
// =========================================================
function alertMessage(message, type = 'info', duration = 3000) {
    const bar = document.getElementById('statusBar');

    // Resetear clases y aplicar el mensaje
    bar.className = 'status-toast';
    bar.textContent = message;

    // Aplicar tipo (color)
    if(type === 'error') bar.style.backgroundColor = '#9f2738';
    else if(type === 'primary' || type === 'success') bar.style.backgroundColor = '#06685f';
    else bar.style.backgroundColor = '#1d4f91';
    bar.style.color = '#fff';

    // Forzar reflow para reiniciar la animación y mostrar
    void bar.offsetWidth;
    bar.classList.add('show');

    setTimeout(() => {
        bar.classList.remove('show');
    }, duration);
}






// Variable global para almacenar la última orden cargada
let currentOrderData = {};
let orderViewRevision = 0;
let currentOrderEvents = [];
let restoringHistoryState = false;
let assertionsGenerationInProgress = false;
let activeOrderPollingSession = null;
let orderProgress = createOrderProgress();
document.addEventListener("visibilitychange", () => {
    if (!document.hidden && activeOrderPollingSession) refreshProgressClock();
});

function buildHistoryUrl(state) {
    if (!state?.section) return window.location.pathname;
    const value = state.value ? `/${encodeURIComponent(state.value)}` : "";
    const tab = state.section === "order" && state.value && state.tab ? `/${state.tab}` : "";
    return `#${state.section}${value}${tab}`;
}

function updateAppHistory(state, replace = false) {
    if (restoringHistoryState) return;
    if (!state?.section) return;
    const current = history.state || {};
    const sameState =
        current.section === state.section &&
        current.inputId === state.inputId &&
        current.value === state.value &&
        current.tab === state.tab;
    if (sameState && !replace) return;

    const method = replace ? "replaceState" : "pushState";
    history[method](state, "", buildHistoryUrl(state));
}

function isEditableTarget(target) {
    if (!target) return false;
    const tag = target.tagName ? target.tagName.toLowerCase() : "";
    return (
        tag === "input" ||
        tag === "textarea" ||
        tag === "select" ||
        target.isContentEditable
    );
}

function setMobileMenu(open) {
    const mobile = window.matchMedia("(max-width: 820px)").matches;
    const expanded = mobile && Boolean(open);
    document.body.classList.toggle("mobile-nav-open", expanded);
    document.getElementById("mobileMenuToggle")?.setAttribute("aria-expanded", String(expanded));
    const sidebar = document.getElementById("sidebar");
    if (sidebar) sidebar.inert = mobile && !expanded;
    document.querySelectorAll(".header-actions, .content-wrapper").forEach(element => { element.inert = expanded; });
    if (expanded) document.getElementById("closeMenu").focus();
}

// =========================================================
// UTILIDADES
// =========================================================
// Nuevo Helper para llamadas al Backend
async function fetchWithAuth(url, options = {}) {
    try {
        // Actualizar token si expira en menos de 30s
        await keycloak.updateToken(30);
    } catch (error) {
        console.error("Fallo al refrescar el token", error);
        keycloak.login();
        return;
    }

    const headers = {
        ...options.headers,
        'Authorization': `Bearer ${keycloak.token}`,
        'Content-Type': 'application/json'
    };

    return fetch(url, { ...options, headers });
}

function escapeHTML(str) {
    return str.replace(/[&<>"']/g, function(match) {
        return ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;'
        })[match];
    });
}


function shortHex(value) {
  if (!value || typeof value !== "string") return "";
  if (value.startsWith("0x") && value.length > 16) {
    const short = value.slice(0, 10) + "…" + value.slice(-6);
    return `<span title="${safeText(value)}">${safeText(short)}</span>`;
  }
  return safeText(value);
}

function getSelectedValidationMode() {
    return document.getElementById("validationMode")?.checked ? "BLOCKCHAIN" : "LIGHT";
}

async function loadCapabilities() {
    try {
        const response = await fetch(`${BACKEND_BASE}/capabilities`, {
            headers: { Authorization: `Bearer ${keycloak.token}` }
        });
        if (!response.ok) return;
        const { blockchain_enabled: enabled } = await response.json();
        if (enabled) return;
        const modeCheckbox = document.getElementById("validationMode");
        if (modeCheckbox) {
            modeCheckbox.checked = false;
            modeCheckbox.closest(".validation-mode-panel").style.display = "none";
        }
        for (const section of ["tx", "blocks", "contract", "consistency"]) {
            document.querySelectorAll(`button[onclick="showSection('${section}')"]`)
                .forEach(button => { button.style.display = "none"; });
        }
    } catch (error) {
        console.warn("No se pudieron cargar las capacidades del servicio", error);
    }
}

function isLightOrder(order) {
    return String(order?.validation_mode || "BLOCKCHAIN").toUpperCase() === "LIGHT";
}

function getValidationLiteral(value) {
    const numericValue = parseInt(value, 10);
    if (isNaN(numericValue)) return "DESCONOCIDO";

    switch (numericValue) {
        case 1: return "True";
        case 2: return "False";
        case 0: return "Unknown";
        default: return "VALOR ERRONEO";
    }
}

function formatDate(ts) {
    const timestampValue = parseFloat(ts);
    if (isNaN(timestampValue) || timestampValue === 0) return "N/A";
    const milliseconds = timestampValue * 1000;
    const d = new Date(milliseconds);
    return isNaN(d.getTime()) ? t("ui.invalidDate") : d.toISOString().replace("T"," ").split(".")[0];
}


function mapVeredict(v) {
    switch (v) {
        case 0: return "<span class='partial-news'>Unknown</span>";
        case 1: return "<span class='true-news'>True</span>";
        case 2: return "<span class='false-news'>False</span>";
        default: return "<span class='unknown'>?</span>";
    }
}

// =========================================================
// SECCIÓN Y NAVEGACIÓN
// =========================================================
function showSection(sectionId, reset = true, updateHistory = true) {
    // Los borradores y filtros se conservan al navegar dentro de la sesión.
    if (sectionId === "news" || sectionId === "orders") reset = false;
    const sections = document.querySelectorAll("section");
    sections.forEach(sec => sec.classList.remove("active"));

    const activeSection = document.getElementById(sectionId);
    if (!activeSection) {
        console.warn(`No se encontró la sección con id '${sectionId}'`);
        return;
    }
    activeSection.classList.add("active");
    document.querySelectorAll('.nav-btn').forEach(btn => {
        const active = btn.dataset.section === (sectionId === "order" ? "orders" : sectionId);
        btn.classList.toggle("active", active);
        if (active) btn.setAttribute("aria-current", "page");
        else btn.removeAttribute("aria-current");
    });
    if (["consistency", "ipfs", "tx", "blocks", "contract"].includes(sectionId)) {
        document.getElementById("audit-nav").open = true;
    }
    setMobileMenu(false);

    if(reset) {
        // ===== RESET de inputs de usuario =====
        const inputs = activeSection.querySelectorAll("input:not([type=button]):not([type=submit]), textarea");
        inputs.forEach(input => {
            if (input.type === "checkbox" || input.type === "radio") input.checked = false;
            else input.value = "";
        });

        // ===== RESET de tablas generadas dinámicamente =====
        const tables = activeSection.querySelectorAll("table");
        tables.forEach(table => table.innerHTML = "");

        // ===== RESET de divs dinámicos si los hay =====
        const divsDinamicos = activeSection.querySelectorAll(".dynamic-content");
        divsDinamicos.forEach(div => div.innerHTML = "");
    }

        if (updateHistory) {
            updateAppHistory({ section: sectionId });
        }

        if (sectionId === "orders") {
            listOrders();
        }

        if (sectionId === "llm-config" && IS_ADMIN) {
            refreshLLMAdminView();
        }

        if (sectionId === "validators" && reset) {
            listValidatorsCache();
        }
}





// =========================================================
// POLLING DE ÓRDENES
// =========================================================
function isTerminalOrderStatus(status) {
    const normalized = String(status || "").toUpperCase();
    return normalized.startsWith("VALIDATED") || [
        "ASSERTIONS_NOT_AVAILABLE",
        "QUOTA_EXCEDED",
        "NO_VALIDATORS_AVAILABLE",
        "FAILED",
        "ERROR"
    ].includes(normalized);
}

function orderPollingDurationMs(order, startedAt = Date.now()) {
    const deadlineMinutes = Number(order?.validation_deadline_minutes);
    const configuredDuration = Number.isFinite(deadlineMinutes) && deadlineMinutes > 0
        ? Math.max(POLLING_DURATION, (deadlineMinutes + 5) * 60 * 1000)
        : POLLING_DURATION;
    const deadline = order?.validation_deadline_at ? parseApiTimestamp(order.validation_deadline_at) : null;
    return Math.max(configuredDuration, deadline ? deadline.getTime() - startedAt + 60 * 1000 : 0);
}

function currentPollingDurationMs(session) {
    return orderPollingDurationMs({validation_deadline_minutes: session.deadlineMinutes, ...currentOrderData}, session.startedAt);
}

function stopOrderPolling(session = activeOrderPollingSession) {
    if (!session) return;
    session.stopped = true;
    if (session.clock) window.clearInterval(session.clock);
    if (session.timerId) window.clearTimeout(session.timerId);
    if (session.controller) session.controller.abort();
    if (activeOrderPollingSession === session) activeOrderPollingSession = null;
}

function getLatestOrderEvent(events = []) {
    if (!Array.isArray(events) || events.length === 0) return null;

    let latestEvent = events.at(-1);
    let latestTimestamp = Number.NEGATIVE_INFINITY;
    events.forEach(event => {
        const timestamp = parseApiTimestamp(event?.timestamp)?.getTime();
        if (Number.isFinite(timestamp) && timestamp >= latestTimestamp) {
            latestEvent = event;
            latestTimestamp = timestamp;
        }
    });
    return latestEvent;
}

function summarizeOrderEvent(event) {
    if (!event) return t("messages.verificationNoEvents");

    const action = String(event.action || "").trim().toLowerCase();
    const translationKey = `eventActions.${action}`;
    const translatedAction = t(translationKey);
    const actionSummary = translatedAction === translationKey
        ? action.replaceAll("_", " ") || t("messages.verificationUnknownEvent")
        : translatedAction;
    const assertionId = event.payload?.idAssertion ?? event.payload?.assertion_id;

    return assertionId === undefined || assertionId === null || assertionId === ""
        ? actionSummary
        : t("messages.verificationEventAssertion", { event: actionSummary, id: assertionId });
}

function formatPollingEventDate(value) {
    const date = parseApiTimestamp(value);
    if (!date) return "—";
    const language = window.I18N?.getLanguage?.() === "en" ? "en-GB" : "es-ES";
    return date.toLocaleString(language, {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit"
    });
}

function resetPublishedOrderView() {
    orderViewRevision++;
    articleSize.disconnect();
    timelineSize.disconnect();
    orderProgress = createOrderProgress();
    delete document.getElementById("fixedDetailsContainer")._heading;
    workbenchState.orderId = null;
    currentOrderData = {};
    currentOrderEvents = [];
    ["orderTabs", "fixedDetailsContainer", "orderOriginalText", "tabContent", "orderEventAnnouncement"].forEach(id => {
        const element = document.getElementById(id);
        if (element) {
            element.innerHTML = "";
            if (id === "orderOriginalText") delete element.dataset.orderId;
        }
    });
}

function renderOrderHeading(order, notice = "") {
    const container = document.getElementById("fixedDetailsContainer");
    const markup = notice + renderGlobalOrderStatus(order);
    if (container._heading === markup && container.childElementCount) return;
    const copying = container.contains(document.activeElement) && document.activeElement.matches("[data-copy-value]");
    container._heading = markup;
    container.innerHTML = markup;
    bindCopyButtons(container);
    if (copying) container.querySelector("[data-copy-value]")?.focus({ preventScroll: true });
}

function renderOrderPollingState(type, session, status = "") {
    const state = orderProgress;
    state.mode = type;
    state.stoppedAt = session.stopped ? state.stoppedAt || Date.now() : null;
    state.session = session;
    const error = type === "connection-error" || type === "terminal-error";
    const retry = type === "timeout" || type === "connection-error";
    const checking = type === "checking";
    const incident = status === "BLOCKCHAIN_ERROR";
    const titles = {
        checking: incident ? t("status.BLOCKCHAIN_ERROR") : t("messages.verificationChecking"),
        retrying: t("messages.verificationConnectionRetry", { current: session.consecutiveErrors, total: POLLING_MAX_CONSECUTIVE_ERRORS }),
        timeout: t("messages.verificationTimeoutTitle"),
        "connection-error": t("messages.verificationConnectionErrorTitle"),
        "terminal-error": t("messages.verificationTerminalErrorTitle")
    };
    const details = {
        retrying: "verificationOrderPreserved", timeout: "verificationTimeoutError",
        "connection-error": "verificationConnectionError", "terminal-error": "verificationTerminalError"
    };
    const detail = checking ? "" : t("messages." + details[type], {
        orderId: session.orderId, minutes: Math.round(currentPollingDurationMs(session) / 60000), status: t("status." + status)
    });
    const latest = state.receipt?.event || state.recent[0];
    const stamp = state.receipt?.at || latest?.timestamp;
    const phase = state.active;
    const phaseKey = phase?.key === "assertions" && phase.start ? "generation" : phase?.key;
    const tone = error || incident ? "error" : checking ? "active" : "warning";
    renderOrderHeading(currentOrderData, `
        <div class="order-polling-notice ${tone}">
            <div class="tracking-body">
                <div class="tracking-head">
                    <strong role="${error ? "alert" : "status"}">${safeText(titles[type])}</strong>
                    ${checking ? '<span class="tracking-link" data-clock="connection"></span>' : ""}
                </div>
                ${detail ? `<p>${safeText(detail)}</p>` : ""}
                ${!checking && state.lastCheck ? `<p>${safeText(t("progress.check"))} ${safeText(formatPollingEventDate(state.lastCheck))}</p>` : ""}
                ${phase ? `<div class="tracking-phase">${safeText(t("progress." + phaseKey))} · <span data-clock="phase"></span></div>` : ""}
                <p class="tracking-event" title="${safeText(formatPollingEventDate(latest?.timestamp))}">
                    ${latest ? `<span>${safeText(t(state.receipt ? "progress.received" : "progress.recorded"))} ${progressTime(stamp)}</span>` : ""}
                    <b>${safeText(summarizeOrderEvent(latest))}</b>
                    ${state.receipt?.count > 1 ? `<span>${safeText(t("progress.more", { count: state.receipt.count - 1 }))}</span>` : ""}
                </p>
                ${state.receipt && checking ? '<span class="tracking-age" data-clock="age"></span>' : ""}
                ${state.failedEvents ? `<p class="tracking-warning">${safeText(t("progress.unavailable"))}</p>` : ""}
                <p class="tracking-hint" data-clock="hint"></p>
                ${retry ? `<button type="button" class="btn-secondary btn-retry-verification">${safeText(t("messages.retryVerification"))}</button>` : ""}
                ${checking && !incident ? '<div class="validation-progress-bar" aria-hidden="true"><div class="validation-progress-fill indeterminate"></div></div>' : ""}
            </div>
        </div>`);
    const button = document.querySelector(".btn-retry-verification");
    if (button) button.onclick = () => pollOrder(session.orderId);
    refreshProgressClock();
}


async function runOrderPollingCycle(session) {
    if (session.stopped || activeOrderPollingSession !== session) return;

    if (Date.now() - session.startedAt >= currentPollingDurationMs(session)) {
        stopOrderPolling(session);
        if (typeof document === "undefined" || document.querySelector("#orderTabs .activeTab")?.dataset.tabKey === "process") activateOrderTab("process");
        renderOrderPollingState("timeout", session, currentOrderData?.status);
        alertMessage(t("messages.verificationTimeoutTitle"), "info", 7000);
        return;
    }

    if (!session.processShown && !session.consecutiveErrors) renderOrderPollingState("checking", session, currentOrderData?.status);
    const controller = new AbortController();
    session.controller = controller;
    const requestTimeoutId = window.setTimeout(() => controller.abort(), POLLING_REQUEST_TIMEOUT_MS);
    const result = await loadOrderById(session.orderId, false, {
        signal: controller.signal,
        background: true,
        preferredTabKey: session.followProcess && !session.processShown ? "process" : null,
        isCurrent: () => activeOrderPollingSession === session && !session.stopped
    });
    window.clearTimeout(requestTimeoutId);
    session.controller = null;

    if (session.stopped || activeOrderPollingSession !== session) return;

    if (result?.ok) {
        session.processShown = true;
        session.consecutiveErrors = 0;
        const status = String(result.data?.status || "UNKNOWN").toUpperCase();
        if (isTerminalOrderStatus(status)) {
            stopOrderPolling(session);
            console.log(`Polling finalizado para ${session.orderId}. Estado: ${status}`);
            if (status.startsWith("VALIDATED")) {
                const viewingProcess = () => typeof document === "undefined" || (
                    document.getElementById("order")?.classList.contains("active")
                    && document.querySelector("#orderTabs .activeTab")?.dataset.tabKey === "process"
                    && String(currentOrderData?.order_id) === String(session.orderId));
                const finalLoad = await loadOrderById(session.orderId, false, {
                    background: true, preferredTabKey: null,
                    isCurrent: () => String(currentOrderData.order_id) === String(session.orderId)
                });
                if (finalLoad?.stale) return;
                if (viewingProcess()) activateOrderTab("summary");
                else alertMessage(t("ui.verificationCompleted"), "success", 7000);
            } else {
                renderOrderPollingState("terminal-error", session, status);
                alertMessage(t("messages.verificationTerminalErrorTitle"), "error", 7000);
            }
            return;
        }
    } else {
        session.consecutiveErrors += 1;
        if (session.consecutiveErrors >= POLLING_MAX_CONSECUTIVE_ERRORS) {
            stopOrderPolling(session);
            renderOrderPollingState("connection-error", session, currentOrderData?.status);
            alertMessage(t("messages.verificationConnectionErrorTitle"), "error", 7000);
            return;
        }
        renderOrderPollingState("retrying", session, currentOrderData?.status);
    }

    session.timerId = window.setTimeout(() => runOrderPollingCycle(session), POLLING_INTERVAL);
}

function pollOrder(orderId, options = {}) {
    stopOrderPolling();
    if (options.resetView) resetPublishedOrderView();
    const session = {
        orderId,
        startedAt: Date.now(),
        deadlineMinutes: options.deadlineMinutes,
        consecutiveErrors: 0,
        timerId: null,
        controller: null,
        followProcess: Boolean(options.followProcess),
        stopped: false
    };
    activeOrderPollingSession = session;
    session.published = Boolean(options.resetView);
    session.processShown = Boolean(options.resume);
    session.clock = window.setInterval(() => {
        if (!document.hidden) refreshProgressClock();
    }, 1000);
    if (options.resume) {
        renderOrderPollingState("checking", session, currentOrderData.status);
        session.timerId = window.setTimeout(() => runOrderPollingCycle(session), POLLING_INTERVAL);
    } else runOrderPollingCycle(session);
}

// ========================================================
// OPERACIONES DE ASSERTIONS
// ========================================================

function startAssertionsProgress(container) {
    const startedAt = Date.now();
    const elapsedMs = () => Math.max(0, Date.now() - startedAt);
    if (!container) return { stop() {}, elapsedMs };

    const stages = [
        { after: 0, label: t("messages.assertionStageAnalyzing") },
        { after: 6000, label: t("messages.assertionStageExtracting") },
        { after: 15000, label: t("messages.assertionStagePreparing") }
    ];

    container.innerHTML = `
        <div class="assertion-generation-progress" role="status" aria-live="polite" aria-busy="true">
            <div class="assertion-generation-heading">
                <span class="loading-spinner" aria-hidden="true"></span>
                <div>
                    <strong data-generation-stage>${safeText(stages[0].label)}</strong>
                    <span data-generation-elapsed aria-hidden="true"></span>
                </div>
            </div>
            <div class="validation-progress-bar" aria-hidden="true">
                <div class="validation-progress-fill indeterminate"></div>
            </div>
            <ol class="assertion-generation-stages" aria-hidden="true">
                ${stages.map((stage, index) => `<li data-generation-step="${index}" class="${index === 0 ? "active" : ""}">${safeText(stage.label)}</li>`).join("")}
            </ol>
            <p data-generation-slow-note hidden>${safeText(t("messages.assertionsTakingLonger"))}</p>
        </div>
    `;

    const update = () => {
        const elapsed = Date.now() - startedAt;
        const activeIndex = stages.reduce((selected, stage, index) => elapsed >= stage.after ? index : selected, 0);
        const stageElement = container.querySelector("[data-generation-stage]");
        const elapsedElement = container.querySelector("[data-generation-elapsed]");
        const slowNote = container.querySelector("[data-generation-slow-note]");

        if (stageElement) stageElement.textContent = stages[activeIndex].label;
        if (elapsedElement) elapsedElement.textContent = t("messages.assertionElapsed", { count: Math.floor(elapsed / 1000) });
        container.querySelectorAll("[data-generation-step]").forEach((step, index) => {
            step.classList.toggle("completed", index < activeIndex);
            step.classList.toggle("active", index === activeIndex);
        });
        if (slowNote) slowNote.hidden = elapsed < ASSERTIONS_PROGRESS_SLOW_AFTER_MS;
    };

    update();
    const intervalId = window.setInterval(update, 1000);
    return { stop: () => window.clearInterval(intervalId), elapsedMs };
}

function createFrontendRequestError(code, status = null) {
    const error = new Error(code);
    error.code = code;
    error.status = status;
    return error;
}

function assertionsErrorMessage(error) {
    switch (error?.code) {
        case "quota": return t("ui.quotaReached");
        case "timeout": return t("messages.assertionTimeoutError", { seconds: Math.round(ASSERTIONS_REQUEST_TIMEOUT_MS / 1000) });
        case "authentication": return t("messages.assertionAuthenticationError");
        case "server": return t("messages.assertionServerError");
        case "invalid_response": return t("messages.assertionInvalidResponseError");
        case "request": return t("messages.assertionRequestError", { status: error.status || "-" });
        default: return t("messages.assertionNetworkError");
    }
}

function setAssertionsButtonLoading(loading) {
    const button = document.getElementById("btn-generateAssertions");
    if (!button) return;
    button.disabled = loading;
    button.classList.toggle("is-loading", loading);
    button.setAttribute("aria-busy", String(loading));
    button.dataset.label = t("sections.generateAssertions");
    button.innerHTML = loading
        ? `<span><span class="button-spinner" aria-hidden="true"></span>${safeText(t("messages.generatingAssertions"))}</span>`
        : safeText(t("sections.generateAssertions"));
}

function assertionGenerationDuration(elapsedMs) {
    return t("messages.assertionGenerationDuration", { duration: formatDurationMinutesSeconds(elapsedMs) });
}

function renderAssertionsGenerationResult(container, count, elapsedMs, metrics = {}) {
    if (!container) return;
    const empty = count === 0;
    container.insertAdjacentHTML("afterbegin", `
        <div class="assertion-generation-result ${empty ? "empty" : "success"}" role="status">
            <span aria-hidden="true">${empty ? "ⓘ" : "✓"}</span>
            <div>
                <strong>${safeText(empty ? t("messages.noAssertionsFound") : t("messages.assertionsGeneratedCount", { count }))}</strong>
                <p>${safeText(empty ? t("messages.noAssertionsFoundHelp") : t("messages.assertionsReviewHelp"))}</p>
                ${generationDiscardNotice(metrics)}
                <p>${safeText(assertionGenerationDuration(elapsedMs))}</p>
            </div>
        </div>
    `);
}

function renderAssertionsGenerationError(container, error, elapsedMs) {
    if (!container) return;
    const message = assertionsErrorMessage(error);
    container.innerHTML = `
        <div class="assertion-generation-error" role="alert">
            <span class="assertion-generation-error-icon" aria-hidden="true">!</span>
            <div>
                <strong>${safeText(t("messages.assertionGenerationErrorTitle"))}</strong>
                <p>${safeText(message)}</p>
                <p>${safeText(assertionGenerationDuration(elapsedMs))}</p>
                <button type="button" class="btn-secondary btn-retry-assertions">${safeText(t("messages.retry"))}</button>
            </div>
        </div>
    `;
    container.querySelector(".btn-retry-assertions")?.addEventListener("click", handleGenerateAssertions);
}

function normalizeGeneratedAssertion(assertion, fallbackIndex = 0) {
    const normalized = { ...(assertion || {}) };
    const assertionId = normalized.idAssertion ?? normalized.assertion_id ?? normalized.id ?? String(fallbackIndex + 1);
    normalized.idAssertion = String(assertionId);
    if (normalized.assertion_id == null && /^\d+$/.test(String(assertionId))) {
        normalized.assertion_id = Number(assertionId);
    }
    if (normalized.assertion_index == null) {
        normalized.assertion_index = Math.max(0, Number(normalized.assertion_id ?? fallbackIndex + 1) - 1);
    }
    return normalized;
}

function generatedAssertionsFromResponse(data) {
    const assertions = data?.payload?.assertions_document?.assertions;
    return Array.isArray(assertions)
        ? assertions.map((assertion, index) => normalizeGeneratedAssertion(assertion, index))
        : [];
}

function encodeAssertionDraft(assertion) {
    try {
        return encodeURIComponent(JSON.stringify(assertion || {}));
    } catch (err) {
        console.warn("No se pudo serializar la aserción generada", err);
        return "%7B%7D";
    }
}

function decodeAssertionDraft(value) {
    if (!value) return {};
    try {
        return JSON.parse(decodeURIComponent(value));
    } catch (err) {
        console.warn("No se pudo recuperar la aserción original", err);
        return {};
    }
}

async function generateAssertionsFromText(text, signal) {
    const response = await fetchWithAuth(`${GENERATE_API}/assertions/generate`, {
        method: "POST",
        headers: {
            "Accept": "application/json"
        },
        body: JSON.stringify({ text }),
        signal
    });

    if (!response) throw createFrontendRequestError("authentication");
    if (response.status === 429) throw createFrontendRequestError("quota", response.status);
    if (response.status === 401 || response.status === 403) throw createFrontendRequestError("authentication", response.status);
    if (response.status === 408 || response.status === 504) throw createFrontendRequestError("timeout", response.status);
    if (response.status >= 500) throw createFrontendRequestError("server", response.status);
    if (!response.ok) throw createFrontendRequestError("request", response.status);

    let data;
    try {
        data = await response.json();
    } catch (error) {
        throw createFrontendRequestError("invalid_response", response.status);
    }

    const assertions = generatedAssertionsFromResponse(data);
    console.info(`Aserciones generadas recibidas: ${assertions.length}`);
    return { assertions, metrics: data?.payload?.execution_metrics || {} };
}

async function handleGenerateAssertions() {
    if (assertionsGenerationInProgress) return;

    const text = document.getElementById("newsText")?.value.trim() || "";
    const container = document.getElementById("news-assertions-container");
    if (!text) {
        alertMessage(t("messages.writeNews"), "error");
        return;
    }

    assertionsGenerationInProgress = true;
    setAssertionsButtonLoading(true);
    const progress = startAssertionsProgress(container);
    const controller = new AbortController();
    let timedOut = false;
    const timeoutId = window.setTimeout(() => {
        timedOut = true;
        controller.abort();
    }, ASSERTIONS_REQUEST_TIMEOUT_MS);

    alertMessage(t("messages.generatingAssertions"), "info");

    try {
        const { assertions, metrics } = await generateAssertionsFromText(text, controller.signal);
        const elapsedMs = progress.elapsedMs();
        progress.stop();
        renderAssertionsTable(container, assertions);
        renderAssertionsGenerationResult(container, assertions.length, elapsedMs, metrics);
        alertMessage(
            assertions.length
                ? t("messages.assertionsGeneratedCount", { count: assertions.length })
                : t("messages.noAssertionsFound"),
            assertions.length ? "success" : "info",
            4500
        );
    } catch (error) {
        const elapsedMs = progress.elapsedMs();
        progress.stop();
        let normalizedError = error;
        if (timedOut || error?.name === "AbortError") normalizedError = createFrontendRequestError("timeout");
        else if (!error?.code) normalizedError = createFrontendRequestError("network");

        console.error("Error al generar aserciones:", error);
        renderAssertionsGenerationError(container, normalizedError, elapsedMs);
        alertMessage(assertionsErrorMessage(normalizedError), "error", 7000);
    } finally {
        window.clearTimeout(timeoutId);
        progress.stop();
        assertionsGenerationInProgress = false;
        setAssertionsButtonLoading(false);
    }
}

function attachAssertionTableEvents(container) {
    container.querySelector("tbody").addEventListener("input", ({ target }) => {
        if (target.matches(".assertion-text")) {
            target.nextElementSibling.textContent = target.value;
        }
    });
    container.querySelector("tbody")?.addEventListener("click", event => {
        event.target.closest(".btn-delete-row")?.closest("tr")?.remove();
    });
    container.querySelector("#btn-add-assertion")?.addEventListener("click", () => {
        const rows = [...container.querySelectorAll("tbody tr")];
        const nextId = Math.max(0, ...rows.map(row => Number(row.dataset.id) || 0)) + 1;
        const assertion = {
            idAssertion: String(nextId), assertion_id: nextId, assertion_index: nextId - 1,
            text: "", categoryId: 1, topic_code: "UNKNOWN", evidence_kind: "UNKNOWN",
            taxonomy_version: "routing-taxonomy-v2", context: { jurisdiction: { scope: "UNKNOWN" } }
        };
        container.querySelector("tbody").insertAdjacentHTML("beforeend", assertionDraftRow(assertion, rows.length));
        container.querySelector("tbody tr:last-child .assertion-text")?.focus();
    });
}

function assertionDraftRow(assertion, index) {
    const id = getAssertionId(assertion, index + 1);
    const category = Number(getAssertionCategory(assertion) || 1);
    const text = safeText(extractAssertionText(assertion));
    return `<tr data-id="${safeText(id)}" data-assertion="${safeText(encodeAssertionDraft(assertion))}">
        <td>${safeText(id)}</td>
        <td><div class="assertion-editor"><textarea class="assertion-text" aria-label="${safeText(t("ui.assertionNumber", { number: id }))}" rows="1" required>${text}</textarea><span class="assertion-measure" aria-hidden="true">${text}</span></div></td>
        <td><select class="assertion-category" aria-label="${safeText(`${t("ui.category")}: ${t("ui.assertionNumber", { number: id })}`)}">${CATEGORY_IDS.map(value => `<option value="${safeText(value)}" ${Number(value) === category ? "selected" : ""}>${safeText(categoryLabel(value))}</option>`).join("")}</select></td>
        <td><button type="button" class="btn-delete-row" aria-label="${safeText(t("ui.deleteAssertion", { number: id }))}">✖</button></td>
    </tr>`;
}


function renderAssertionsTable(container, assertions) {
    container.innerHTML = `
        <table class="compact-table assertion-review-table">
            <colgroup><col class="review-id"><col><col class="review-category"><col class="review-action"></colgroup>
            <thead>
                <tr>
                    <th scope="col">ID</th>
                    <th scope="col">${safeText(t("ui.assertion"))}</th>
                    <th scope="col">${safeText(t("ui.category"))}</th>
                    <th scope="col"><span class="visually-hidden">${safeText(t("ui.actions"))}</span></th>
                </tr>
            </thead>
            <tbody>
                ${assertions.map(assertionDraftRow).join("")}
            </tbody>
        </table>

        <button id="btn-add-assertion" type="button" class="btn-secondary">${safeText(t("ui.addAssertion"))}</button>
        <button id="btn-publish-with-assertions" type="button" class="btn btn-tertiary">${safeText(t("ui.publishWithAssertions"))}</button>
    `;

    // Keep review actions on the same table used to build the publication payload.
    attachAssertionTableEvents(container);

    // -----------------------------
    // Listener para publicar con aserciones
    // -----------------------------
    const publishBtn = container.querySelector("#btn-publish-with-assertions");
    if (publishBtn) {
        publishBtn.addEventListener("click", async () => {
            try {
                await publishWithAssertions();
            } catch (err) {
                console.error("Error al publicar con aserciones:", err);
            }
        });
    }
}


// =========================================================
// OPERACIONES DE NEWS
// =========================================================
function newsSourceMetadata() {
    const sourceUrl = document.getElementById("newsUrl")?.value.trim();
    return sourceUrl ? { source_url: sourceUrl } : {};
}

let publicationInProgress = false;

async function submitPublication(endpoint, payload) {
    if (publicationInProgress) return null;
    publicationInProgress = true;
    const buttons = [document.getElementById("btn-publishNew"), document.getElementById("btn-publish-with-assertions")].filter(Boolean);
    buttons.forEach(button => { button.disabled = true; });
    try {
        const response = await fetchWithAuth(`${API}${endpoint}`, {
            method: "POST",
            body: JSON.stringify(payload)
        });
        if (!response?.ok) throw createFrontendRequestError("publication", response?.status);
        const data = await response.json();
        if (!data?.order_id) throw createFrontendRequestError("invalid-response");
        showSection("order");
        document.getElementById("orderId").value = data.order_id;
        updateAppHistory({ section: "order", inputId: "orderId", value: data.order_id }, true);
        alertMessage(t("ui.newsPublished", { orderId: data.order_id }), "primary");
        pollOrder(data.order_id, { resetView: true, followProcess: true, deadlineMinutes: data.validation_deadline_minutes });
        return data;
    } catch (error) {
        // Una respuesta ambigua puede haber creado la orden: nunca repetir automáticamente.
        console.error("Publication could not be confirmed", error);
        const key = error?.status === 429 ? "ui.quotaReached"
            : error?.status >= 400 && error.status < 500 && error.status !== 408
                ? "ui.publicationRejected" : "ui.publicationUnconfirmed";
        alertMessage(t(key), "error", 6500);
        return null;
    } finally {
        publicationInProgress = false;
        buttons.forEach(button => { button.disabled = false; });
    }
}

async function publishNew() {
    const text = document.getElementById("newsText").value.trim();
    if (!text) return alertMessage(t("ui.publishTextRequired"), 'error');
    return submitPublication("/orders/publishNew", {text, validation_mode: getSelectedValidationMode(), ...newsSourceMetadata()});
}

async function publishWithAssertions() {
    const text = document.getElementById("newsText").value.trim();
    if (!text) return alertMessage(t("ui.publishTextRequired"), 'error');

    const container = document.getElementById("news-assertions-container");
    if (!container) return alertMessage(t("ui.assertionsContainerMissing"), 'error');

    // Construir lista de aserciones desde la tabla
    const assertions = [];
    const rows = [...container.querySelectorAll("tbody tr")];
    const emptyText = rows.map(row => row.querySelector(".assertion-text"))
        .find(field => !field?.value.trim());
    if (emptyText) {
        emptyText.focus();
        return alertMessage(t("ui.assertionTextRequired"), "error");
    }
    rows.forEach(row => {
        const originalAssertion = decodeAssertionDraft(row.dataset.assertion);
        const idAssertion = row.dataset.id || originalAssertion.idAssertion || originalAssertion.assertion_id || crypto.randomUUID();
        const textCell = row.querySelector(".assertion-text");

        if (textCell) {
            const categoryId = Number(row.querySelector(".assertion-category")?.value || originalAssertion.categoryId);
            const assertion = {
                ...originalAssertion,
                idAssertion: String(idAssertion),
                text: textCell.value.trim(),
                categoryId,
                topic_code: categoryId === Number(originalAssertion.categoryId)
                    ? originalAssertion.topic_code : "UNKNOWN"
            };
            if (assertion.assertion_id == null && /^\d+$/.test(String(idAssertion))) {
                assertion.assertion_id = Number(idAssertion);
            }
            if (assertion.assertion_index == null && assertion.assertion_id != null) {
                assertion.assertion_index = Math.max(0, Number(assertion.assertion_id) - 1);
            }
            assertions.push(assertion);
        }
    });

    if (assertions.length === 0) {
        return alertMessage(t("ui.assertionRequired"), 'error');
    }

    const payload = { text, assertions, validation_mode: getSelectedValidationMode(), ...newsSourceMetadata() };

    return submitPublication("/orders/publishWithAssertions", payload);
}





async function findPrevious() {
    const text = document.getElementById("newsText").value.trim();
    if (!text) return alertMessage(t("ui.searchTextRequired"), 'error');

    alertMessage(t("ui.searchingPrevious"), 'info');

    try {
        const res = await fetchWithAuth(`${API}/find-order-by-text`, {
            method: "POST",
            body: JSON.stringify({text, validation_mode: getSelectedValidationMode()})
        });

        if (!res.ok) throw new Error("API responded with error.");

        const data = await res.json();
        renderTableData(document.getElementById("findResults"), data);
        alertMessage(t("ui.resultsFound", { count: data.length }), 'primary');
    } catch (e) {
        alertMessage(t("ui.searchError"), 'error');
        document.getElementById("findResults").innerHTML = `<tr><td colspan="3">${safeText(t("ui.resultsLoadError"))}</td></tr>`;
    }
}

// =========================================================
// OPERACIONES DE ORDERS
// =========================================================
// =========================================================
// OPERACIONES DE ORDERS
// =========================================================
async function listOrders() {
    alertMessage(t("messages.listingOrders"), 'info');

    // 1. Leemos si el check de admin está marcado (si no existe o no está marcado, valdrá false)
    const chkViewAll = document.getElementById('chk-viewAll');
    const viewAll = CAN_VIEW_ALL_ORDERS && Boolean(chkViewAll?.checked);

    // 2. Construimos la URL con el parámetro view_all
    const url = `${API}/orders/list?view_all=${viewAll}`;

    try {
        // 3. Usamos tu helper fetchWithAuth en lugar de fetch directamente
        const res = await fetchWithAuth(url);
        if (!res.ok) throw new Error("Error al obtener la lista de órdenes.");

        const data = await res.json();
        if (viewAll !== (CAN_VIEW_ALL_ORDERS && Boolean(chkViewAll?.checked))) return;
        const tabs = document.getElementById("listOrderTabs");
        const detailsContainer = document.getElementById("listFixedDetailsContainer");
        const tabContent = document.getElementById("listTabContent");
        tabs.innerHTML = detailsContainer.innerHTML = tabContent.innerHTML = "";

        renderTableData(tabContent, data);
        document.getElementById("statusBar").classList.remove("show");

    } catch (e) {
        alertMessage(t("messages.listOrdersError"), 'error');
        console.error("List Orders Error:", e);
    }
}

async function findOrder() {
    const orderId = document.getElementById("orderId").value.trim();
    if (!orderId) return alertMessage(t("messages.enterOrderId"), 'error');
    const result = await loadOrderById(orderId, true);
    if (result?.stale) return;
    updateAppHistory({ section: "order", inputId: "orderId", value: orderId });
}

// =========================================================
// CARGA CENTRAL DE ÓRDENES
// =========================================================
async function loadOrderById(orderId, cleanup = true, options = {}) {
    const tabs = document.getElementById("orderTabs");
    const detailsContainer = document.getElementById("fixedDetailsContainer");
    const tabContent = document.getElementById("tabContent");
    const orderSection = document.getElementById("order");
    const background = Boolean(options.background);
    const ownedController = options.signal ? null : new AbortController();
    const requestSignal = options.signal || ownedController.signal;
    const requestOptions = { signal: requestSignal };
    const requestTimeoutId = ownedController
        ? window.setTimeout(() => ownedController.abort(), POLLING_REQUEST_TIMEOUT_MS)
        : null;

    if (cleanup && !background) {
        stopOrderPolling();
        if (String(currentOrderData.order_id) !== String(orderId)) resetPublishedOrderView();
        else {
            orderViewRevision++;
            orderProgress.session = null;
        }
        delete detailsContainer._heading;
    }

    if (cleanup) {
        tabs.innerHTML = '';
        if (orderSection) {
            delete orderSection.dataset.renderedOrderId;
            delete orderSection.dataset.renderedOrderStatus;
        }
        detailsContainer.innerHTML = `<div class="p-4 text-center text-gray-400">${safeText(t("messages.loadingOrder", { orderId }))}</div>`;
    }

    const revision = orderViewRevision;
    const stale = () => revision !== orderViewRevision || (background && options.isCurrent && !options.isCurrent());
    try {
        const res = await fetchWithAuth(`${API}/orders/${orderId}`, requestOptions);
        if (stale()) return { ok: false, stale: true };

        if (!res) throw createFrontendRequestError("authentication");

        if (!res.ok && res.status !== 304) {
            const contentType = res.headers?.get("content-type") || "";
            const errorKey = res.status === 401 ? "messages.orderAuthenticationRequired"
                : res.status === 403 && contentType.includes("text/html") ? "messages.perimeterBlocked"
                : res.status === 403 ? "messages.orderForbidden"
                : res.status === 404 ? "messages.orderNotFound"
                : "messages.orderLoadFailed";
            if (!background) {
                currentOrderData = {};
                currentOrderEvents = [];
                detailsContainer.innerHTML = `<div class="request-error" role="alert">
                    ${safeText(t(errorKey, { orderId }))}
                </div>`;
                tabs.innerHTML = tabContent.innerHTML = '';
                const originalText = document.getElementById("orderOriginalText");
                originalText?.replaceChildren();
                if (originalText) delete originalText.dataset.orderId;
                alertMessage(t(errorKey, { orderId }), 'error');
            }
            return { ok: false, status: res.status };
        }

        let data;
        if (res.status !== 304) {
            data = await res.json();
            if (stale()) return { ok: false, stale: true };
        } else {
            data = currentOrderData;
            if (!data.order_id) return { ok: false, status: res.status };
        }

        const checkedAt = Date.now();
        const previousUpdate = orderProgress.updated;
        let eventsData = currentOrderEvents;
        let additions = 0;
        if (cleanup || res.status !== 304 || orderProgress.failedEvents) {
            let incoming = null;
            try {
                const resEv = await fetchWithAuth(`${API}/orders/${orderId}/events`, requestOptions);
                if (resEv?.ok) {
                    const events = await resEv.json();
                    if (Array.isArray(events)) incoming = events;
                } else if (resEv?.status === 404 && !eventsData.length) incoming = [];
            } catch { /* The order can still be current when its event history is unavailable. */ }
            if (stale()) return { ok: false, stale: true };
            orderProgress.failedEvents = !incoming || (!incoming.length && eventsData.length > 0);
            if (!orderProgress.failedEvents) {
                eventsData = incoming;
                additions = observeOrderEvents(orderProgress, incoming, Date.now(), activeOrderPollingSession?.published);
            }
            currentOrderData = data;
            currentOrderEvents = eventsData;
            updateOrderProgress(data, eventsData, checkedAt);

            const orderAssertions = collectOrderAssertions(data.assertions, data);
            const sections = [
                {key: "summary", name: t("tabs.summary"), data},
                {key: "workbench", name: t("ui.workbench"), data: orderAssertions},
                {key: "process", name: t("ui.process"), data: eventsData},
                {key: "audit", name: t("ui.audit"), data}
            ];

            if (cleanup || tabs.children.length === 0) {
                tabs.innerHTML = '';
                const defaultTabKey = options.preferredTabKey
                    || (String(data.status || "").startsWith("VALIDATED") ? "summary" : "process");
                sections.forEach((s) => {
                    const btn = document.createElement("button");
                    btn.innerText = s.name;
                    btn.dataset.tabKey = s.key;
                    btn.className = 'tab-button';
                    if (s.disabled) {
                        btn.disabled = true;
                        btn.classList.add("disabled-tab");
                        btn.title = t("ui.lightUnavailable");
                    }
                    btn.onclick = () => {
                        if (s.disabled) return;
                        document.querySelectorAll("#orderTabs button").forEach(b => b.classList.remove("activeTab"));
                        btn.classList.add("activeTab");
                        btn.classList.remove("has-updates");
                        renderCurrentOrderTab(s.key);
                        updateAppHistory({ section: "order", inputId: "orderId", value: orderId, tab: s.key });
                    };
                    if(s.key === defaultTabKey) btn.classList.add("activeTab");
                    tabs.appendChild(btn);
                    if(s.key === defaultTabKey) renderTabContent(s.key, s.data, orderAssertions, data, eventsData);
                });
            } else {
                const preferredTab = options.preferredTabKey
                    ? tabs.querySelector(`[data-tab-key="${options.preferredTabKey}"]`)
                    : null;
                if (preferredTab && !preferredTab.disabled) {
                    tabs.querySelectorAll(".activeTab").forEach(button => button.classList.remove("activeTab"));
                    preferredTab.classList.add("activeTab");
                }
                const activeTab = preferredTab || tabs.querySelector('.activeTab');
                if (activeTab) {
                    const sec = sections.find(s => s.key === activeTab.dataset.tabKey);
                    if (sec && !sec.disabled && !(background && ["workbench", "audit"].includes(sec.key))) {
                        renderTabContent(sec.key, sec.data, orderAssertions, data, eventsData);
                    }
                }
            }
        }

        if (cleanup && !background) {
            document.getElementById("orderSearch").open = false;
            if (orderSection?.classList.contains("active")) {
                orderSection.scrollIntoView({ block: "start" });
                tabs.querySelector(".activeTab")?.focus({ preventScroll: true });
            }
        }
        orderProgress.lastCheck = checkedAt;
        if (!background && orderValidationPending(data)) {
            pollOrder(orderId, { resume: true, deadlineMinutes: data.validation_deadline_minutes });
        } else if (activeOrderPollingSession && orderValidationPending(data)) {
            renderOrderPollingState("checking", activeOrderPollingSession, data.status);
        } else {
            orderProgress.session = null;
            renderOrderHeading(data);
        }
        const processTab = tabs.querySelector('[data-tab-key="process"]');
        if (!orderValidationPending(data)) processTab?.classList.remove("has-updates");
        else if (additions && !processTab?.classList.contains("activeTab")) processTab?.classList.add("has-updates");
        if (additions) {
            const announcement = document.getElementById("orderEventAnnouncement");
            announcement.textContent = detailsContainer.querySelector(".tracking-event")?.innerText || "";
            highlightProgress(".tracking-event b");
        }
        if (previousUpdate && previousUpdate !== orderProgress.updated) highlightProgress(".order-updated");
        renderSharedOrderOriginalText(data);
        if (orderSection) {
            orderSection.dataset.renderedOrderId = String(data.order_id || orderId);
            orderSection.dataset.renderedOrderStatus = String(data.status || "UNKNOWN").toUpperCase();
        }
        return { ok: true, data };
    } catch (error) {
        if (stale()) return { ok: false, stale: true };
        if (!background) {
            currentOrderData = {};
            currentOrderEvents = [];
            const errorMessage = error?.name === "AbortError"
                ? t("messages.orderLoadTimeoutError", { seconds: Math.round(POLLING_REQUEST_TIMEOUT_MS / 1000) })
                : t("ui.connectionJsonError", { message: error.message || t("ui.unknownError") });
            detailsContainer.innerHTML = `<div class="request-error" role="alert">
                ${safeText(errorMessage)}
            </div>`;
            tabs.innerHTML = tabContent.innerHTML = '';
            const originalText = document.getElementById("orderOriginalText");
            originalText?.replaceChildren();
            if (originalText) delete originalText.dataset.orderId;
            alertMessage(t("messages.criticalOrderError"), 'error');
        }
        console.error(error);
        return { ok: false, error };
    } finally {
        if (requestTimeoutId) window.clearTimeout(requestTimeoutId);
    }
}

// =========================================================
// RENDER TAB CONTENT
// =========================================================
function orderValidationPending(order) {
    return Boolean(order?.status) && !isTerminalOrderStatus(String(order.status).toUpperCase());
}

function renderGlobalOrderStatus(order) {
    if (!order?.order_id) return "";
    const summary = buildVerificationSummary(order, currentOrderEvents);
    return `<div class="order-global-status" role="status">
        <strong>${safeText(t(orderValidationPending(order) ? "ui.provisionalResult" : "ui.result"))}: ${safeText(summary.statusLabel)}</strong>
        ${renderStatusBadge(order.status)}
        <span><b>${safeText(t("ui.mode"))}</b> ${safeText(order.validation_mode || "BLOCKCHAIN")}</span>
        <span><b>${safeText(t("ui.date"))}</b> ${formatAnyDate(order.created_at || order.created)}</span>
        <span class="order-reference"><b>${safeText(t("ui.orderId"))}</b> <code>${safeText(order.order_id)}</code>
            <button type="button" class="copy-id-button" data-copy-value="${safeText(order.order_id)}" aria-label="${safeText(t("ui.copy"))}"><svg class="icon" aria-hidden="true"><use href="#icon-copy"/></svg></button></span>
        <span class="status-value" data-status="${safeText(order.status)}"></span></div>`;
}

const articleSize = new ResizeObserver(entries => {
    for (const { target } of entries) {
        const toggle = target.nextElementSibling;
        if (target.clientHeight && toggle?.getAttribute("aria-expanded") === "false") {
            toggle.hidden = target.scrollHeight <= target.clientHeight;
        }
    }
});

function renderSharedOrderOriginalText(order) {
    const container = document.getElementById("orderOriginalText");
    if (!container || !order?.order_id) return;
    const raw = order.text;
    const value = typeof raw === "object" && raw !== null ? raw.text || JSON.stringify(raw) : raw;
    const text = value || t("ui.noNewsText");
    if (container.dataset.orderId !== String(order.order_id) || !container.querySelector("details")) {
        container.innerHTML = `<details class="order-original-section" open><summary></summary>
            <p id="articleBody" class="order-original-text"></p>
            <button type="button" class="article-toggle" aria-controls="articleBody" aria-expanded="false"></button></details>`;
        container.dataset.orderId = String(order.order_id);
        const toggle = container.querySelector("button");
        toggle.addEventListener("click", () => {
            const expanded = toggle.getAttribute("aria-expanded") !== "true";
            toggle.setAttribute("aria-expanded", String(expanded));
            toggle.textContent = t(expanded ? "ui.readLess" : "ui.readMore");
            if (!expanded) container.scrollIntoView({ block: "start" });
        });
    }
    const body = container.querySelector(".order-original-text");
    const toggle = container.querySelector("button");
    container.querySelector("summary").textContent = t("ui.originalText");
    if (body.textContent !== text) {
        body.textContent = text;
        articleSize.disconnect();
        articleSize.observe(body);
    }
    toggle.textContent = t(toggle.getAttribute("aria-expanded") === "true" ? "ui.readLess" : "ui.readMore");
}

function renderCurrentOrderTab(key) {
    const order = currentOrderData;
    const assertions = collectOrderAssertions(order.assertions, order);
    const values = { summary: order, workbench: assertions, process: currentOrderEvents, audit: order };
    renderTabContent(key, values[key], assertions, order, currentOrderEvents);
}

function renderTabContent(tabName, data, assertions=[], orderData=null, events=[]) {
    const container = document.getElementById("tabContent");
    if (tabName !== "process") {
        timelineSize.disconnect();
        container.innerHTML = "";
    }

    switch(tabName) {
        case "summary":
            renderOrderSummary(container, orderData || data, events);
            break;
        case "workbench":
            renderOrderWorkbench(container, assertions, orderData);
            break;
        case "audit":
            renderOrderAudit(container, orderData || data, events);
            break;
        case "ipfs":
            if (isLightOrder(orderData)) {
                container.innerHTML = `<p class="empty-state">${safeText(t("ui.lightUnavailable"))}</p>`;
                break;
            }
            container.innerHTML = `
                <div class="json-box-header">${safeText(t("ui.ipfsDocument"))}</div>
                <div class="json-tree">${renderJsonTree(data)}</div>
            `;
            break;
        case "evidence":
            if (orderValidationPending(orderData) && !Object.keys(data || {}).length) {
                container.innerHTML = `<p class="empty-state">${safeText(t("ui.waitingEvidence"))}</p>`;
                break;
            }
            renderValidationsTree(container, data, assertions, orderData);
            break;
        case "process":
            renderOrderProcess(container, orderData, data);
            break;
        case "technical":
            renderTechnicalDetails(container, orderData || data);
            break;
        case "events":
            renderEventsTable(container, data);
            break;
        case "assertions":
            renderOrderAssertions(container, data, orderData);
            break;
        default:
            container.innerHTML = `<pre class="event-payload-pre">${safeText(JSON.stringify(data,null,2))}</pre>`;
            break;
    }
}


// =========================================================
// RENDER DETALLES Y RESUMEN
// =========================================================

function getExpectedValidationCount(data) {
    if (Array.isArray(data.validators)) {
        return data.validators.reduce((sum, validator) => {
            const list = validator?.validatorAddresses;
            return sum + (Array.isArray(list) ? list.length : 0);
        }, 0);
    }
    return 0;
}

function pluralizeEs(count, singular, plural) {
    return `${count} ${count === 1 ? singular : plural}`;
}

function formatMaxTwoDecimals(value) {
    const n = Number(value || 0);
    if (!Number.isFinite(n)) return "0";
    return (Math.round(n * 100) / 100).toFixed(2).replace(/\.?0+$/, "");
}

function parseApiTimestamp(value) {
    if (value === null || value === undefined || value === "") return null;

    if (typeof value === "number") {
        const milliseconds = value > 9999999999 ? value : value * 1000;
        const date = new Date(milliseconds);
        return Number.isNaN(date.getTime()) ? null : date;
    }

    const raw = String(value).trim();
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/.test(raw)) return null;
    const date = new Date(raw);
    return Number.isNaN(date.getTime()) ? null : date;
}

function formatDurationMinutesSeconds(milliseconds) {
    if (!Number.isFinite(milliseconds) || milliseconds < 0) return "";
    return formatDurationSeconds(milliseconds / 1000);
}

function formatDurationSeconds(secondsValue) {
    const totalSeconds = Math.round(Number(secondsValue));
    if (!Number.isFinite(totalSeconds) || totalSeconds < 0) return "-";
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = String(totalSeconds % 60).padStart(2, "0");
    return `${minutes}:${seconds}`;
}

function getEndToEndValidationDuration(order, events = []) {
    if (order.status === "VALIDATED_AUTOMATICALLY") {
        const started = parseApiTimestamp(order.validation_started_at);
        const closed = parseApiTimestamp(order.closed_at);
        return started && closed ? formatDurationMinutesSeconds(closed.getTime() - started.getTime()) : "";
    }
    if (!Array.isArray(events) || events.length === 0) return "";

    const startActions = new Set(["request_validation", "validation_requested", "light_validation_request"]);
    const completionActions = new Set(["validation_completed", "light_validation_completed"]);
    const validationStarts = events
        .filter(event => startActions.has(event?.action))
        .map(event => parseApiTimestamp(event.timestamp))
        .filter(Boolean);
    const validationCompletions = events
        .filter(event => completionActions.has(event?.action))
        .map(event => parseApiTimestamp(event.timestamp))
        .filter(Boolean);

    if (validationCompletions.length === 0) return "";

    const startDate = validationStarts.length
        ? new Date(Math.min(...validationStarts.map(date => date.getTime())))
        : parseApiTimestamp(order.created_at);
    const endDate = new Date(Math.max(...validationCompletions.map(date => date.getTime())));

    if (!startDate || Number.isNaN(startDate.getTime()) || Number.isNaN(endDate.getTime())) return "";
    return formatDurationMinutesSeconds(endDate.getTime() - startDate.getTime());
}

function getAssertionId(assertion, fallbackIndex) {
    if (!assertion || typeof assertion !== "object") return String(fallbackIndex);
    return String(assertion.idAssertion ?? assertion.id ?? assertion.assertion_id ?? fallbackIndex);
}

function assertionDeduplicationKey(assertion, fallbackIndex) {
    const explicitId = assertion?.idAssertion ?? assertion?.id ?? assertion?.assertion_id;
    if (explicitId !== null && explicitId !== undefined && String(explicitId).trim()) {
        return `id:${String(explicitId).trim()}`;
    }

    const normalizedText = extractAssertionText(assertion).replace(/\s+/g, " ").trim().toLocaleLowerCase();
    return normalizedText ? `text:${normalizedText}` : `position:${fallbackIndex}`;
}

function collectOrderAssertions(assertions = [], orderData = null) {
    const sources = [
        assertions,
        orderData?.assertions,
        orderData?.assertions_document?.assertions,
        orderData?.document?.assertions,
        orderData?.document?.assertions_document?.assertions
    ];
    const collected = [];
    const seen = new Set();

    sources.forEach(source => {
        if (!Array.isArray(source)) return;
        source.forEach((assertion, index) => {
            if (!assertion || typeof assertion !== "object") return;
            // `order.assertions` is a UI projection while `document.assertions`
            // is the canonical protocol document. They may differ only in
            // assertion_index, so that field must not create a second card.
            const key = assertionDeduplicationKey(assertion, index);
            if (seen.has(key)) return;
            seen.add(key);
            collected.push(assertion);
        });
    });

    return collected;
}

function extractAssertionText(assertion) {
    if (!assertion) return "";
    if (typeof assertion === "string") return assertion;

    const candidates = [
        assertion.text,
        assertion.assertion_text,
        assertion.statement,
        assertion.claim,
        assertion.content,
        assertion.assertion?.text,
        assertion.payload?.assertion?.text,
        assertion.payload?.assertion_text
    ];

    for (const candidate of candidates) {
        if (candidate === null || candidate === undefined) continue;
        if (typeof candidate === "object" && candidate.text) return String(candidate.text).trim();
        const text = String(candidate).trim();
        if (text) return text;
    }

    return "";
}

function assertionMatchesId(assertion, assertionId, fallbackIndex) {
    if (!assertion || typeof assertion !== "object") return false;
    const expected = String(assertionId);
    const candidates = [
        assertion.idAssertion,
        assertion.id,
        assertion.assertion_id,
        assertion.assertion_index,
        Number.isFinite(Number(assertion.assertion_index)) ? Number(assertion.assertion_index) + 1 : null,
        fallbackIndex,
        Number.isFinite(Number(fallbackIndex)) ? Number(fallbackIndex) + 1 : null
    ];
    return candidates.some(candidate => candidate !== null && candidate !== undefined && String(candidate) === expected);
}

function findAssertionById(assertions = [], assertionId) {
    return (assertions || []).find((assertion, index) => assertionMatchesId(assertion, assertionId, index));
}

function resolveAssertionText(assertionId, assertions = [], orderData = null, validatorsObj = null) {
    const allAssertions = collectOrderAssertions(assertions, orderData);
    const assertion = findAssertionById(allAssertions, assertionId);
    const assertionText = extractAssertionText(assertion);
    if (assertionText) return assertionText;

    const validationText = Object.values(validatorsObj || {})
        .map(info => extractAssertionText(info?.payload?.assertion) || info?.assertion_text || info?.payload?.assertion_text)
        .find(Boolean);
    return validationText || `(${t("ui.assertionWithoutText")})`;
}

function getAssertionCategory(assertion) {
    return assertion?.categoryId;
}

function buildVerificationSummary(order, events = []) {
    const automaticallyClosed = order.status === "VALIDATED_AUTOMATICALLY";
    const weightedResults = order.assertion_results || {};
    const validations = order.validations || {};
    const validationRequestCount = Object.values(order.validation_requests || {}).reduce((sum, items) => {
        return sum + (Array.isArray(items) ? items.length : 0);
    }, 0);

    const expectedValidations = getExpectedValidationCount(order);
    const receivedValidationCount = Object.values(validations).reduce((sum, validators) => {
        return sum + (validators && typeof validators === "object" ? Object.keys(validators).length : 0);
    }, 0);
    const unansweredValidations = automaticallyClosed ? Number(order.unanswered_validations_count || 0) : 0;
    const outstanding = automaticallyClosed ? unansweredValidations : Number(order.validators_pending || 0);
    const knownTotal = Boolean(validationRequestCount || expectedValidations || order.validators_pending != null || automaticallyClosed);
    const totalValidations = validationRequestCount || expectedValidations || Math.max(receivedValidationCount + outstanding, 0);
    const pendingValidations = automaticallyClosed ? 0 : Math.max(Number(order.validators_pending || 0), totalValidations - receivedValidationCount, 0);
    const errorValidations = Object.values(validations).reduce((sum, validators) => {
        return sum + Object.values(validators || {}).filter(isValidationError).length;
    }, 0);

    const assertionIds = new Set([...Object.keys(validations), ...Object.keys(weightedResults)]);
    collectOrderAssertions(order.assertions, order).forEach((assertion, index) => assertionIds.add(getAssertionId(assertion, index + 1)));

    const validatorVotes = { true: 0, false: 0, unknown: 0 };
    const categoryCounts = Object.fromEntries(assessmentCategories().map(key => [key, 0]));
    let noConsensusAssertions = 0;
    let insufficientEvidenceAssertions = 0;
    let noValidResponsesAssertions = 0;

    assertionIds.forEach(assertionId => {
        const weighted = weightedResults[String(assertionId)];
        if (!weighted?.assessment && weighted?.decision_status === "NO_VALID_RESPONSES" && orderValidationPending(order)) return;
        if (weighted) {
            const category = assessmentCategory(weighted);
            categoryCounts[category]++;
            const scores = weighted.distribution?.raw_weight || weighted.scores || {};
            validatorVotes.true += scores.TRUE || 0;
            validatorVotes.false += scores.FALSE || 0;
            validatorVotes.unknown += scores.UNKNOWN || 0;
            if (category === "inconclusive") {
                if (weighted.decision_status === "NO_CONSENSUS") noConsensusAssertions++;
                else if (weighted.decision_status === "NO_VALID_RESPONSES") noValidResponsesAssertions++;
                else insufficientEvidenceAssertions++;
            }
        }
    });

    const confirmedAssertions = categoryCounts.supported + categoryCounts.favourable;
    const contradictedAssertions = categoryCounts.refuted + categoryCounts.unfavourable;
    const inconclusiveAssertions = categoryCounts.inconclusive;
    const totalAssertions = assertionIds.size;
    const scoredAssertions = confirmedAssertions + contradictedAssertions + inconclusiveAssertions;
    const unscoredAssertions = Math.max(0, totalAssertions - scoredAssertions);
    let statusKey = "inconclusive";
    let documentStatus = "INCONCLUSIVE";

    if (!automaticallyClosed && totalValidations > 0 && receivedValidationCount < totalValidations) {
        statusKey = "pending";
    } else if (scoredAssertions === 0 && errorValidations > 0) {
        statusKey = "error";
    } else if (totalAssertions === 0) {
        statusKey = receivedValidationCount > 0 || automaticallyClosed ? "inconclusive" : "pending";
    } else if (confirmedAssertions > 0 && contradictedAssertions > 0) {
        statusKey = "mixed";
        documentStatus = "MIXED";
    } else if (inconclusiveAssertions > 0 && (confirmedAssertions > 0 || contradictedAssertions > 0)) {
        statusKey = "partial";
        documentStatus = "PARTIALLY_VERIFIED";
    } else if (contradictedAssertions > 0) {
        statusKey = "contradicted";
        documentStatus = "CONTRADICTED";
    } else if (confirmedAssertions > 0) {
        statusKey = "verified";
        documentStatus = "SUPPORTED";
    }
    const failed = order.status && isTerminalOrderStatus(order.status) && !String(order.status).startsWith("VALIDATED");
    if (failed) {
        statusKey = "error";
    }
    if (automaticallyClosed) {
        statusKey = scoredAssertions > 0 ? "partial" : "inconclusive";
        documentStatus = scoredAssertions > 0 ? "PARTIALLY_VERIFIED" : "INCONCLUSIVE";
    }

    const statusMap = {
        verified: { statusLabel: t("summary.verified"), statusIcon: "🟢" },
        partial: { statusLabel: t("summary.partial"), statusIcon: "🟡" },
        mixed: { statusLabel: t("summary.mixed"), statusIcon: "🟡" },
        contradicted: { statusLabel: t("summary.contradicted"), statusIcon: "🔴" },
        inconclusive: { statusLabel: t("summary.inconclusive"), statusIcon: "🟠" },
        pending: { statusLabel: t("summary.pending"), statusIcon: "⚪" },
        error: { statusLabel: t("summary.validationErrorLabel"), statusIcon: "🔴" }
    };

    const assertionBreakdown = [
        ...Object.entries(categoryCounts).filter(([, count]) => count).map(([key, count]) => `${count} · ${t("assessment." + key)}`),
        pluralizeEs(noConsensusAssertions, t("summary.noConsensusOne"), t("summary.noConsensusMany")),
        pluralizeEs(insufficientEvidenceAssertions, t("summary.insufficientOne"), t("summary.insufficientMany")),
        pluralizeEs(noValidResponsesAssertions, t("summary.noResponsesOne"), t("summary.noResponsesMany"))
    ].join(", ");
    const knownAssertions = confirmedAssertions + contradictedAssertions;
    const confidenceLabel = knownAssertions > 0
        ? t("summary.confirmedAmongVerified", { confirmed: confirmedAssertions, known: knownAssertions })
        : t("summary.noVerifiedAssertions");

    let conclusionText;
    if (failed) {
        conclusionText = t("status." + order.status);
    } else if (automaticallyClosed) {
        conclusionText = t("summary.automaticClosureConclusion", { count: unansweredValidations });
    } else if (statusKey === "pending") {
        conclusionText = t("summary.pendingConclusion", { completed: receivedValidationCount, total: totalValidations || receivedValidationCount });
    } else if (statusKey === "error") {
        conclusionText = t("summary.noValidResultErrors", { count: errorValidations });
    } else if (statusKey === "verified") {
        conclusionText = t("summary.verifiedConclusion", { breakdown: assertionBreakdown });
    } else if (statusKey === "contradicted") {
        conclusionText = t("summary.disprovedConclusion", { breakdown: assertionBreakdown });
    } else if (statusKey === "partial" || statusKey === "mixed") {
        conclusionText = t("summary.partialConclusion", { breakdown: assertionBreakdown });
    } else {
        conclusionText = t("summary.inconclusiveConclusion", { breakdown: assertionBreakdown });
    }

    return {
        statusKey,
        categoryCounts,
        documentStatus,
        statusLabel: failed ? t("ui.noDecisionAvailable") : statusMap[statusKey].statusLabel,
        statusIcon: statusMap[statusKey].statusIcon,
        confidenceLabel,
        conclusionText,
        totalAssertions,
        confirmedAssertions,
        contradictedAssertions,
        inconclusiveAssertions,
        noConsensusAssertions,
        insufficientEvidenceAssertions,
        noValidResponsesAssertions,
        unscoredAssertions,
        errorValidations,
        validValidations: receivedValidationCount - errorValidations,
        totalValidations,
        knownTotal,
        completedValidations: receivedValidationCount,
        pendingValidations,
        unansweredValidations,
        validationDuration: pendingValidations === 0 && (receivedValidationCount > 0 || automaticallyClosed)
            ? getEndToEndValidationDuration(order, events)
            : "",
        validatorVotes
    };
}


function assertionOutcome(orderData, assertionId) {
    const result = getAssertionResult(orderData, assertionId);
    const waiting = orderValidationPending(orderData);
    if (waiting && !result?.assessment && result?.decision_status === "NO_VALID_RESPONSES") return "pending";
    if (result) return assessmentCategory(result);
    return waiting ? "pending" : "unavailable";
}

function outcomeMeta(outcome) {
    const icons = { supported: "✓", favourable: "+", inconclusive: "?", unfavourable: "−", refuted: "×" };
    if (outcome === "pending") return { label: t("summary.pending"), icon: "…", className: "pending" };
    if (!Object.hasOwn(icons, outcome)) return { label: t("ui.noDecision"), icon: "—", className: "pending" };
    return { label: t("assessment." + outcome), icon: icons[outcome], className: outcome };
}

function assessmentCategories() {
    return ["supported", "favourable", "inconclusive", "unfavourable", "refuted"];
}


function generationDiscardNotice(metrics = {}) {
    const count = Number(metrics?.discarded_assertion_count || 0);
    if (count <= 0) return "";
    const reasons = Array.isArray(metrics.discarded_assertions) ? metrics.discarded_assertions : [];
    const codes = { TOPIC_CATEGORY_MISMATCH: "topicCategoryMismatch", JURISDICTION_CONTRACT_MISMATCH: "jurisdictionMismatch",
        SCHEMA_VALIDATION_ERROR: "invalidAssertion", ASSERTION_LIMIT_EXCEEDED: "assertionLimit" };
    return `<p class="tracking-warning" role="status">${safeText(t("messages.assertionsDiscarded", { count }))}</p>
        ${reasons.length ? `<ul>${reasons.map(issue => `<li>${safeText(t("messages.discardedAssertionReason", {
            index: Number(issue.assertion_index) + 1, reason: t("messages." + (codes[issue.code] || "invalidAssertion")) }))}</li>`).join("")}</ul>` : ""}`;
}

function renderOrderSummary(container, data, events = []) {
    const summary = buildVerificationSummary(data, events);
    const assertions = collectOrderAssertions(data.assertions, data);
    const groups = Object.entries(summary.categoryCounts);
    const reasons = [
        [summary.noConsensusAssertions, "decision.noConsensusShort"],
        [summary.insufficientEvidenceAssertions, "decision.insufficientShort"],
        [summary.noValidResponsesAssertions, "decision.noResponsesShort"]
    ].filter(([count]) => count).map(([count, key]) => `${count} ${t(key)}`).join(" · ");
    const assertionRows = assertions.map((assertion, index) => {
        const assertionId = getAssertionId(assertion, index + 1);
        const outcome = assertionOutcome(data, assertionId);
        const meta = outcomeMeta(outcome);
        const individual = getAssertionResult(data, assertionId)?.assessment?.individual;
        return `<li><button type="button" class="summary-assertion-link" data-assertion-id="${safeText(assertionId)}">
            <span>${safeText(assertionId)}. ${safeText(extractAssertionText(assertion) || t("ui.assertionWithoutText"))}${individual ? ` · ${safeText(t("assessment.individual"))}` : ""}</span>
            <b class="outcome-badge ${meta.className}">${safeText(meta.label)}</b>
        </button></li>`;
    }).join("");

    const totalAssertions = summary.totalAssertions;
    const unscored = summary.unscoredAssertions;
    const scoredAssertions = totalAssertions - unscored;
    container.innerHTML = `
        <div class="order-summary">
            <article class="assertion-overview">
                <h3>${safeText(t(orderValidationPending(data) ? "ui.provisionalResult" : "ui.finalResult"))} · ${t("ui.assertionSummary")} <span>${t("ui.coverage", { scored: scoredAssertions, total: totalAssertions })}</span></h3>
                ${generationDiscardNotice(data.generation_execution_metrics)}
                <div class="assertion-distribution" aria-hidden="true">
                    ${groups.map(([kind, count]) => `<span class="${kind}" style="flex:${count}"></span>`).join("")}
                    <span style="flex:${unscored}"></span>
                </div>
                <div class="assertion-counts">
                    ${groups.map(([kind, count]) => `<div><i class="${kind}" aria-hidden="true">${outcomeMeta(kind).icon}</i>
                        <strong>${count} · ${outcomeMeta(kind).label}</strong>
                        ${kind === "inconclusive" && reasons ? `<small>${safeText(reasons)}</small>` : ""}</div>`).join("")}
                </div>
                ${unscored ? `<p>${t("ui.unscored", { count: unscored })}</p>` : ""}
                <div class="validation-coverage">
                    <strong>${t("ui.validationSummary")}</strong>
                    <span>${t("ui.validationsCount", { valid: summary.validValidations, errors: summary.errorValidations, total: summary.totalValidations })}</span>
                    <span>${t("ui.pending")}: ${summary.pendingValidations}</span>
                    ${summary.unansweredValidations ? `<span>${t("ui.unansweredCount", { count: summary.unansweredValidations })}</span>` : ""}
                </div>
            </article>
            <article class="assertion-index">
                <h3>${t("ui.assertions")}</h3>
                <ol>${assertionRows || `<li class="empty-state">${safeText(t("ui.noAssertions"))}</li>`}</ol>
                ${assertionRows ? `<button type="button" class="btn-secondary" id="viewAllAssertions">${t("ui.viewAllAssertions")}</button>` : ""}
            </article>
        </div>`;
    container.querySelector("#viewAllAssertions")?.addEventListener("click", () => {
        workbenchState.orderId = null;
        activateOrderTab("workbench");
        container.querySelector("#workbenchFilter")?.focus();
    });
    container.querySelectorAll(".summary-assertion-link").forEach(button => button.addEventListener("click", () => {
        Object.assign(workbenchState, {
            orderId: String(data.order_id), assertionId: button.dataset.assertionId,
            filter: "all", category: "all", subtab: "validators", detailOpen: true,
            reveal: true, rowTop: null
        });
        activateOrderTab("workbench");
    }));
}

function activateOrderTab(tabKey) {
    tabKey = { assertions: "workbench", evidence: "workbench", technical: "audit", ipfs: "audit", events: "audit" }[tabKey] || tabKey;
    const button = document.querySelector(`#orderTabs [data-tab-key="${tabKey}"]`);
    button?.click();
}

const workbenchState = { orderId: null, assertionId: null, filter: "all", category: "all", subtab: "validators", detailOpen: false };

function assertionFilterMatches(item, filter) {
    if (filter === "all") return true;
    if (filter === "pending") return item.pending;
    if (filter === "errors") return item.errors > 0 || Boolean(item.result?.assessment?.validators.some(row => row.result === "UNANSWERED"));
    if (filter === "insufficient") return item.result?.decision_status === "INSUFFICIENT_EVIDENCE";
    if (filter === "no-consensus") return item.result?.decision_status === "NO_CONSENSUS";
    if (filter === "unchecked-citations") return Object.values(item.validators).some(info => {
        const status = evidenceValidationResult(info)?.status;
        return status === "INVALID" || status === "UNSUPPORTED" || status === "PARTIALLY_VERIFIED";
    });
    return item.outcome === filter;
}

function renderOrderWorkbench(container, assertions, orderData) {
    const orderId = String(orderData?.order_id || "");
    if (workbenchState.orderId !== orderId) {
        Object.assign(workbenchState, { orderId, assertionId: null, filter: "all", category: "all", subtab: "validators", detailOpen: false });
    }
    if (!assertions?.length) {
        container.innerHTML = `<p class="empty-state">${safeText(t("ui.noAssertions"))}</p>`;
        return;
    }
    const items = assertions.map((assertion, index) => {
        const id = String(getAssertionId(assertion, index + 1));
        const validators = orderData?.validations?.[id] || {};
        const result = getAssertionResult(orderData, id);
        const errors = Object.values(validators).filter(isValidationError).length;
        const outcome = assertionOutcome(orderData, id);
        const pending = outcome === "pending" || Boolean(result?.assessment?.validators.some(row => row.result === "PENDING"));
        const category = String(getAssertionCategory(assertion) ?? "");
        const evidenceCount = Object.values(validators).reduce((count, info) => count + validationEvidenceItems(info).length, 0);
        return { assertion, id, validators, result, errors, outcome, pending, category, evidenceCount };
    });
    const visible = items.filter(item => assertionFilterMatches(item, workbenchState.filter)
        && (workbenchState.category === "all" || item.category === workbenchState.category));
    if (!visible.some(item => item.id === workbenchState.assertionId)) {
        workbenchState.assertionId = null;
        workbenchState.detailOpen = false;
    }
    const selected = visible.find(item => item.id === workbenchState.assertionId);
    const filterOptions = [
        ["all", t("ui.allAssertions")], ...assessmentCategories().map(key => [key, outcomeMeta(key).label]),
        ["pending", t("ui.pendingAssertions")], ["errors", t("ui.errorAssertions")],
        ["insufficient", t("decision.insufficientEvidence")], ["no-consensus", t("decision.noConsensus")],
        ["unchecked-citations", t("ui.uncheckedCitations")]
    ];
    const categories = [...new Set(items.map(item => item.category).filter(Boolean))].sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));
    container.innerHTML = `<div class="workbench-layout${workbenchState.detailOpen && selected ? " detail-open" : ""}">
        <div class="workbench-master">
            <header><label for="workbenchFilter">${safeText(t("ui.filterAssertions"))}</label>
                <select id="workbenchFilter">${filterOptions.map(([value, label]) => `<option value="${value}" ${workbenchState.filter === value ? "selected" : ""}>${safeText(label)}</option>`).join("")}</select>
                <label for="workbenchCategory">${safeText(t("ui.category"))}</label>
                <select id="workbenchCategory"><option value="all">${safeText(t("ui.allCategories"))}</option>${categories.map(category => `<option value="${safeText(category)}" ${workbenchState.category === category ? "selected" : ""}>${safeText(categoryLabel(category) || category)}</option>`).join("")}</select>
                <button type="button" class="btn-secondary" id="workbenchRefresh">${safeText(t("sections.refreshList"))}</button>
            </header>
            <div class="workbench-list" role="listbox" aria-label="${safeText(t("ui.assertions"))}">${visible.map(item => {
                const meta = outcomeMeta(item.outcome);
                return `<button type="button" class="workbench-item" role="option" data-assertion-id="${safeText(item.id)}" aria-selected="${item.id === selected?.id}">
                    <span class="workbench-item-content"><strong>${safeText(item.id)}. ${safeText(extractAssertionText(item.assertion) || t("ui.assertionWithoutText"))}</strong>
                    <small>${safeText(item.category ? categoryLabel(item.category) : "—")} · ${safeText(t("ui.validators"))}: ${item.result?.assessment?.assigned ?? Object.keys(item.validators).length} · ${safeText(t("ui.evidenceSubtab"))}: ${item.evidenceCount}${item.result?.indicators?.disagreement ? ` · ${safeText(t("decision.disagreement"))}` : ""}${item.result?.assessment?.individual ? ` · ${safeText(t("assessment.individual"))}` : ""}${item.result ? ` · ${safeText(t(orderValidationPending(orderData) ? "decision.provisional" : "ui.definitive"))}` : ""}</small>${item.result ? renderAssignedDistribution(item.result, true) : ""}</span>
                    <b class="outcome-badge ${meta.className}">${safeText(meta.label)}</b>
                </button>`;
            }).join("") || `<p class="empty-state">${safeText(t("ui.noData"))}</p>`}</div>
        </div>
        <div class="workbench-detail">
            ${selected ? `<div class="workbench-detail-actions"><strong>${safeText(t("ui.assertionNumber", { number: selected.id }))}</strong><button type="button" class="workbench-close btn-tertiary" id="workbenchBack" aria-label="${safeText(t("ui.backToAssertions"))}" title="${safeText(t("ui.backToAssertions"))}"><svg class="icon" aria-hidden="true"><use href="#icon-back"/></svg><span>${safeText(t("ui.backToAssertions"))}</span></button></div>` : `<p class="empty-state">${safeText(t("ui.noData"))}</p>`}
            <div class="workbench-detail-body">
                <div class="workbench-subtabs" role="tablist" aria-label="${safeText(t("ui.workbench"))}">
                    ${[["validators", "ui.validatorsSubtab"], ["evidence", "ui.evidenceSubtab"], ["consensus", "ui.consensusSubtab"]].map(([key, label]) => `<button type="button" role="tab" data-workbench-tab="${key}" aria-selected="${workbenchState.subtab === key}">${safeText(t(label))}</button>`).join("")}
                </div>
                <div id="workbenchSubcontent" role="tabpanel"></div>
            </div>
        </div>
    </div>`;
    for (const [id, key] of [["workbenchFilter", "filter"], ["workbenchCategory", "category"]]) {
        container.querySelector("#" + id)?.addEventListener("change", event => {
            workbenchState[key] = event.target.value;
            workbenchState.rowTop = null;
            renderOrderWorkbench(container, assertions, orderData);
            container.querySelector("#" + id)?.focus({ preventScroll: true });
        });
    }
    container.querySelector("#workbenchRefresh")?.addEventListener("click", () => {
        renderOrderWorkbench(container, collectOrderAssertions(currentOrderData.assertions, currentOrderData), currentOrderData);
        container.querySelector("#workbenchRefresh")?.focus({ preventScroll: true });
    });
    container.querySelectorAll("[data-assertion-id]").forEach(button => button.addEventListener("click", () => {
        if (workbenchState.assertionId !== button.dataset.assertionId) workbenchState.subtab = "validators";
        workbenchState.assertionId = button.dataset.assertionId;
        workbenchState.rowTop = button.getBoundingClientRect().top;
        workbenchState.detailOpen = true;
        workbenchState.reveal = true;
        renderOrderWorkbench(container, assertions, orderData);
    }));
    container.querySelector("#workbenchBack")?.addEventListener("click", () => {
        workbenchState.detailOpen = false;
        renderOrderWorkbench(container, assertions, orderData);
        container.querySelectorAll("[data-assertion-id]").forEach(button => {
            if (button.dataset.assertionId !== workbenchState.assertionId) return;
            button.focus({ preventScroll: true });
            if (Number.isFinite(workbenchState.rowTop) && workbenchState.rowTop >= 60 && workbenchState.rowTop < window.innerHeight - 40) {
                window.scrollBy(0, button.getBoundingClientRect().top - workbenchState.rowTop);
            } else {
                button.scrollIntoView({ block: "center" });
            }
        });
    });
    if (selected && workbenchState.detailOpen) renderWorkbenchSubcontent(container, selected, assertions, orderData);
    const panel = container.querySelector(".workbench-detail");
    const subtabs = container.querySelectorAll("[data-workbench-tab]");
    subtabs.forEach((tab, index) => {
        tab.tabIndex = tab.getAttribute("aria-selected") === "true" ? 0 : -1;
        tab.addEventListener("keydown", event => {
            const next = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: subtabs.length - 1 }[event.key];
            if (next === undefined) return;
            event.preventDefault();
            const target = subtabs[(next + subtabs.length) % subtabs.length];
            target.focus();
            target.click();
        });
    });
    panel?.addEventListener("keydown", event => {
        if (event.key === "Escape") container.querySelector("#workbenchBack")?.click();
    });
    if (selected && workbenchState.detailOpen && workbenchState.reveal) {
        workbenchState.reveal = false;
        container.querySelector('[data-workbench-tab][aria-selected="true"]')?.focus({ preventScroll: true });
        panel?.scrollIntoView({ block: "start" });
    }
    subtabs.forEach(button => button.addEventListener("click", () => {
        workbenchState.subtab = button.dataset.workbenchTab;
        renderWorkbenchSubcontent(container, selected, assertions, orderData);
        subtabs.forEach(tab => {
            tab.tabIndex = tab === button ? 0 : -1;
            tab.setAttribute("aria-selected", String(tab === button));
        });
    }));

}

function renderWorkbenchSubcontent(container, item, assertions, orderData) {
    const target = container.querySelector("#workbenchSubcontent");
    if (!target || !item) return;
    const validators = item.validators;
    const pending = item.outcome === "pending";
    if (!Object.keys(validators).length && workbenchState.subtab !== "consensus") {
        const key = pending ? "ui.awaitingValidation" : workbenchState.subtab === "evidence" ? "ui.noEvidence" : "messages.noValidationsRegistered";
        target.innerHTML = `<p class="empty-state">${safeText(t(key))}</p>`;
        return;
    }
    if (workbenchState.subtab === "consensus") {
        target.innerHTML = item.result && (!pending || item.result.assessment || item.result.indicators?.provisional)
            ? renderConsensusDetail(item.result)
            : `<p class="empty-state">${safeText(t(pending ? "ui.awaitingValidation" : "ui.noDecision"))}</p>`;
    } else if (workbenchState.subtab === "validators") {
        renderValidationsTree(target, { [item.id]: validators }, assertions, orderData, { omitAssertionHeader: true });
    } else {
        const evidence = Object.entries(validators).map(([validator, info], index) => {
            const opinion = unverifiedModelOpinion(info);
            const content = renderEvidenceLinks(info) + (opinion ? renderModelOpinionAudit(info, opinion) : "");
            return `<article class="workbench-evidence"><h3>${safeText(t("ui.validatorNumber", { number: index + 1 }))} <small>(${safeText(validator)})</small></h3>${content || `<p class="empty-state">${safeText(t("ui.noDocumentaryEvidence"))}</p>`}</article>`;
        }).join("");
        target.innerHTML = evidence || `<p class="empty-state">${safeText(t("ui.waitingEvidence"))}</p>`;
    }
}

function renderOrderAudit(container, orderData, events) {
    const light = isLightOrder(orderData);
    const identifiers = Object.fromEntries(["order_id", "client_id", "created_by_username", "created_at", "validation_mode"]
        .filter(key => orderData?.[key] !== undefined).map(key => [key, orderData[key]]));
    const chainLinks = [["cid", orderData?.cid, navigateToIpfs], ["post_id", orderData?.post_id ?? orderData?.postId, navigateToPost],
        ["tx_hash", orderData?.tx_hash, navigateToTx], ["block_hash", orderData?.block_hash, navigateToBlock]];
    container.innerHTML = `<div class="audit-sections">
        <details open><summary>${safeText(t("ui.identification"))}</summary><div id="auditIdentification"></div></details>
        <details><summary>${safeText(t("tabs.events"))}</summary><div id="auditEvents"></div></details>
        <details><summary>${safeText(t("ui.technicalDetails"))}</summary><div id="auditTechnical"></div></details>
        ${light ? "" : `<details><summary>${safeText(t("nav.consistency"))}</summary><p>${safeText(t("ui.integrityNotTruth"))}</p><button type="button" id="auditIntegrity" class="btn-secondary">${safeText(t("sections.checkConsistency"))}</button></details>
        <details><summary>${safeText(t("ui.ipfsDocument"))}</summary><div class="json-tree">${renderJsonTree(orderData?.document || null)}</div></details>
        <details><summary>${safeText(t("ui.blockchain"))}</summary><div class="audit-chain-links">${chainLinks.filter(([, value]) => value !== null && value !== undefined && value !== "").map(([key, value]) => `<button type="button" data-chain-key="${key}" class="btn-secondary">${safeText(key)} · ${shortValue(value, 30)}</button>`).join("") || safeText(t("ui.noData"))}</div></details>`}
    </div>`;
    renderTechnicalDetails(container.querySelector("#auditIdentification"), identifiers);
    renderTechnicalDetails(container.querySelector("#auditTechnical"), orderData);
    renderEventsTable(container.querySelector("#auditEvents"), events);
    container.querySelector("#auditIntegrity")?.addEventListener("click", () => navigateToConsistency(orderData.order_id));
    container.querySelectorAll("[data-chain-key]").forEach(button => button.addEventListener("click", () => {
        const entry = chainLinks.find(([key]) => key === button.dataset.chainKey);
        entry?.[2](entry[1]);
    }));
}



function createOrderProgress() {
    return { seen: new Map(), initialized: false, lastCheck: null, failedEvents: false,
        receipt: null, phases: [], recent: [], mode: "checking", observedAt: null };
}

// Compare occurrences, not array positions. The API can return equal timestamps and repeated actions.
function observeOrderEvents(state, events, now, published) {
    const occurrences = new Map();
    const additions = [];
    for (const event of events) {
        const payload = event.payload || {};
        const key = JSON.stringify([event.timestamp, event.action, event.topic,
            payload.idAssertion ?? payload.assertion_id, payload.idValidator ?? payload.validator_id, payload.correlation_id]);
        const count = (occurrences.get(key) || 0) + 1;
        occurrences.set(key, count);
        if (count > (state.seen.get(key) || 0)) {
            state.seen.set(key, count);
            if (state.initialized || published) additions.push(event);
        }
    }
    state.initialized = true;
    if (additions.length) {
        state.receipt = { at: now, event: getLatestOrderEvent(additions), count: additions.length };
    }
    return additions.length;
}

function buildOrderProcessRows(order, events) {
    const status = String(order.status || "").toUpperCase();
    const terminal = isTerminalOrderStatus(status);
    const closed = status.startsWith("VALIDATED");
    const end = terminal ? order.closed_at || order.updated_at : null;
    const first = (...actions) => events.find(event => actions.includes(event.action))?.timestamp;
    const phases = [
        { key: "order", icon: '<use href="#icon-file"/>', end: order.created_at, done: true },
        { key: "assertions", icon: '<use href="#icon-list"/>', start: first("generate_assertions"), end: first("assertions_generated"),
            running: ["ASSERTIONS_REQUESTED"], errors: ["ASSERTIONS_NOT_AVAILABLE", "QUOTA_EXCEEDED"] },
        ...isLightOrder(order) ? [] : [
            { key: "ipfs", icon: '<use href="#icon-transfer"/>', start: first("upload_ipfs"), end: first("ipfs_uploaded"),
                running: ["IPFS_PENDING"], done: status === "IPFS_UPLOADED" || Boolean(order.cid) },
            { key: "blockchain", icon: '<use href="#icon-block"/>', start: first("register_blockchain"), end: first("blockchain_registered"),
                running: ["BLOCKCHAIN_REQUESTED", "BLOCKCHAIN_PENDING"], errors: ["BLOCKCHAIN_ERROR"], done: order.post_id != null }
        ],
        { key: "validation", icon: '<use href="#icon-validators"/>', start: order.validation_started_at || first("request_validation", "validation_requested", "light_validation_request"),
            end: closed ? end : null, running: ["VALIDATION_PENDING"], errors: ["NO_VALIDATORS_AVAILABLE"] },
        { key: "result", icon: '<use href="#icon-audit"/>', end, done: closed, errors: ["FAILED", "ERROR"] }
    ];
    const current = phases.findIndex(phase => phase.running?.includes(status) || phase.errors?.includes(status));
    const completed = phases.findLastIndex(phase => phase.done || (phase.end && phase.key !== "result")
        || (phase.key === "assertions" && status === "DOCUMENT_CREATED"));
    // The order and its history are read separately. Never advance past an explicit current phase.
    const reached = current < 0 || ["FAILED", "ERROR"].includes(status) ? completed : current;
    phases.forEach((phase, index) => {
        if (phase.errors?.includes(status)) {
            phase.state = "error";
            phase.end = end || (status === "BLOCKCHAIN_ERROR" ? order.updated_at : null);
        } else if (index === current) {
            phase.state = "active";
            phase.end = null;
        } else if (index <= reached) phase.state = "done";
        else {
            phase.state = terminal ? "unknown" : "pending";
            phase.start = phase.end = null;
        }
        if (closed && ["validation", "result"].includes(phase.key) && status !== "VALIDATED") {
            phase.state = status === "VALIDATED_AUTOMATICALLY" ? "automatic" : "issues";
        }
    });
    return phases;
}

function updateOrderProgress(order, events, checkedAt) {
    const state = orderProgress;
    state.lastCheck = checkedAt;
    state.recent = [...events].sort((a, b) => (parseApiTimestamp(b.timestamp)?.getTime() || 0)
        - (parseApiTimestamp(a.timestamp)?.getTime() || 0));
    state.phases = buildOrderProcessRows(order, [...state.recent].reverse());
    const active = state.phases.find(phase => phase.state === "active");
    if (active?.key !== state.active?.key) state.observedAt = checkedAt;
    state.active = active;
    state.mode = "checking";
    state.stoppedAt = null;
    state.updated = order.closed_at || order.updated_at || state.recent[0]?.timestamp || order.created_at;
}

function progressTime(value) {
    const date = parseApiTimestamp(value);
    return date ? date.toLocaleTimeString("en-GB", { hour12: false }) : "—";
}

function progressDuration(start, end) {
    const from = parseApiTimestamp(start);
    const to = parseApiTimestamp(end);
    return from && to && to >= from ? formatDurationSeconds(Math.floor((to - from) / 1000)) : "—";
}

function assertionWaitMessage(elapsed) {
    if (elapsed >= 120000) return t("progress.longWait");
    if (elapsed >= 60000) return t("progress.minute");
    if (elapsed >= 30000) return t("progress.wait");
    return "";
}

function refreshProgressClock() {
    const state = orderProgress;
    const order = currentOrderData;
    const now = state.stoppedAt || Date.now();
    const terminal = isTerminalOrderStatus(order.status);
    const until = terminal ? order.closed_at || order.updated_at : now;
    const since = state.active?.start || state.observedAt;
    const elapsed = now - (parseApiTimestamp(since)?.getTime() ?? now);
    const stale = state.lastCheck && now - state.lastCheck > POLLING_REQUEST_TIMEOUT_MS + POLLING_INTERVAL;
    const paused = state.mode !== "checking" || stale || order.status === "BLOCKCHAIN_ERROR";
    const hint = !paused && state.active?.key === "assertions" && state.active.start
        ? assertionWaitMessage(elapsed) : "";
    const duration = progressDuration(since, now);
    const values = {
        total: progressDuration(order.created_at, until),
        duration,
        phase: state.active ? t(state.active.start ? "progress.elapsed" : "progress.observed", { time: duration }) : "",
        age: state.receipt ? t("progress.ago", { time: progressDuration(state.receipt.at, now) }) : "",
        check: progressTime(state.lastCheck),
        connection: t(!state.lastCheck ? "progress.connecting" : stale ? "progress.stale" : "progress.connected"),
        hint
    };
    document.getElementById("order")?.classList.toggle("tracking-paused", Boolean(paused));
    document.querySelectorAll("#order [data-clock]").forEach(node => {
        const value = values[node.dataset.clock];
        if (node.textContent !== value) node.textContent = value;
    });
}

function highlightProgress(selector) {
    if (document.hidden || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    document.querySelector(selector)?.animate([
        { backgroundColor: "var(--selection)", color: "var(--accent-color)", offset: 0 },
        { backgroundColor: "var(--selection)", color: "var(--accent-color)", offset: .6 },
        { backgroundColor: "transparent" }
    ], 1050);
}


function buildProcessResultPresentation(orderData, summary) {
    const terminal = isTerminalOrderStatus(orderData?.status);
    const trend = summary.inconclusiveAssertions === 0 && summary.confirmedAssertions > 0 && summary.contradictedAssertions === 0
        ? { label: t("ui.clearTrend"), className: "confirmed" }
        : summary.inconclusiveAssertions === 0 && summary.contradictedAssertions > 0 && summary.confirmedAssertions === 0
            ? { label: t("ui.disprovedTrend"), className: "contradicted" }
            : { label: t("ui.noClearTrend"), className: "inconclusive" };

    if (!terminal) {
        return {
            terminal: false,
            ...trend,
            title: t("ui.provisionalResult"),
            badge: t("ui.provisional"),
            notice: t("ui.provisionalNotice"),
            activity: summary.pendingValidations
                ? t("ui.waitingValidations", { count: summary.pendingValidations })
                : t("ui.waitingUpdate"),
            decision: t("ui.consensusOpen"),
            resultState: t("ui.provisionalMayChange")
        };
    }

    const noValidDecision = summary.validValidations <= 0
        && summary.confirmedAssertions === 0
        && summary.contradictedAssertions === 0;
    const inconclusive = summary.noConsensusAssertions > 0
        || summary.insufficientEvidenceAssertions > 0
        || summary.noValidResponsesAssertions > 0
        || (summary.inconclusiveAssertions > 0 && summary.confirmedAssertions === 0 && summary.contradictedAssertions === 0);
    const normalizedStatus = String(orderData?.status || "").toUpperCase();
    const completedWithErrors = summary.errorValidations > 0
        || normalizedStatus === "VALIDATED_WITH_ERRORS"
        || normalizedStatus === "VALIDATED_AUTOMATICALLY"
        || !normalizedStatus.startsWith("VALIDATED");

    return {
        terminal: true,
        label: noValidDecision ? t("ui.noDecisionAvailable") : trend.label,
        className: noValidDecision || inconclusive ? "inconclusive" : trend.className,
        title: t("ui.finalResult"),
        badge: completedWithErrors ? t("ui.completedWithIssues") : t("ui.definitive"),
        notice: normalizedStatus === "VALIDATED_AUTOMATICALLY"
            ? t("ui.automaticClosureNotice", { count: summary.unansweredValidations })
            : noValidDecision
            ? t("ui.finalNoValidResponsesNotice")
            : summary.noConsensusAssertions > 0
                ? t("ui.finalNoConsensusNotice")
                : inconclusive
                    ? t("ui.finalInsufficientEvidenceNotice")
                    : completedWithErrors
                        ? t("ui.finalWithErrorsNotice")
                        : t("ui.finalResultNotice"),
        activity: normalizedStatus === "VALIDATED_AUTOMATICALLY"
            ? t("ui.automaticClosureNotice", { count: summary.unansweredValidations })
            : completedWithErrors ? t("ui.validationsCompletedWithIssues") : t("ui.validationCollectionFinished"),
        decision: t("ui.decisionClosed"),
        resultState: normalizedStatus === "VALIDATED_AUTOMATICALLY"
            ? t("ui.partialResultClosed")
            : noValidDecision ? t("ui.noDecisionAvailable") : t("ui.definitiveResult")
    };
}

function centerCurrentPhase(list) {
    const active = list.querySelector('[aria-current="step"], .phase-error, .phase-automatic, .phase-issues');
    if (active) list.scrollLeft = active.offsetLeft - (list.clientWidth - active.offsetWidth) / 2;
}

const timelineSize = new ResizeObserver(entries => {
    for (const { target } of entries) {
        if (target.clientWidth !== target._width) {
            target._width = target.clientWidth;
            centerCurrentPhase(target);
        }
    }
});

function renderProcessPhase(phase) {
    const date = phase.end || phase.start;
    const duration = phase.start && phase.end ? progressDuration(phase.start, phase.end) : "";
    const clock = phase.start ? "duration" : "phase";
    const marker = { done: "✓", error: "×", issues: "!", automatic: "◷" }[phase.state];
    return `<li class="phase-${phase.state}" ${phase.state === "active" ? 'aria-current="step"' : ""}>
        <span class="phase-icon" aria-hidden="true"><svg class="icon">${phase.icon}</svg>${marker ? `<b>${marker}</b>` : ""}</span>
        <strong>${safeText(t("progress." + phase.key))}</strong>
        <span>${safeText(t("progress." + phase.state))}</span>
        <small title="${safeText(formatPollingEventDate(date))}">${progressTime(date)}</small>
        ${phase.state === "active" ? `<small data-clock="${clock}"></small>` : duration ? `<small>${duration}</small>` : ""}
    </li>`;
}

function renderOrderProcess(container, orderData, events = []) {
    const state = orderProgress;
    const summary = buildVerificationSummary(orderData, events);
    const result = buildProcessResultPresentation(orderData, summary);
    const received = summary.completedValidations;
    const total = summary.knownTotal && summary.totalValidations >= received ? summary.totalValidations : 0;
    const validating = state.active?.key === "validation";
    const automatic = orderData.status === "VALIDATED_AUTOMATICALLY";
    const showCounts = total > 0 || received > 0;
    const fact = (key, value) => `<div><small>${safeText(t(key))}</small><strong>${safeText(value)}</strong></div>`;
    const timings = state.phases.filter(phase => phase.start || phase.end).map(phase => {
        const dates = [phase.start, phase.end].filter(Boolean).map(formatPollingEventDate);
        return `<p><b>${safeText(t("progress." + phase.key))}</b> · ${safeText(dates.join(" → "))}</p>`;
    });
    const markup = `<div class="process-v2">
        <section class="process-v2-timeline">
            <header><h2>${safeText(t("ui.processTimeline"))}</h2>
                <span>${safeText(t("ui.elapsedTime"))} <strong data-clock="total"></strong></span></header>
            <ol>${state.phases.map(renderProcessPhase).join("")}</ol>
            ${timings.length ? `<details class="phase-times"><summary>${safeText(t("progress.times"))}</summary>${timings.join("")}</details>` : ""}
        </section>
        <section class="process-metrics">
            <div class="process-v2-facts" aria-label="${safeText(t("ui.validationSummary"))}">
                ${showCounts ? fact("ui.receivedValidations", total ? `${received} / ${total}` : received)
                    + fact(automatic ? "progress.unanswered" : "ui.pending", automatic ? summary.unansweredValidations : total ? summary.pendingValidations : "—")
                    + fact("progress.errors", summary.errorValidations) : ""}
                <div><small>${safeText(t("ui.lastUpdate"))}</small><strong class="order-updated">${safeText(formatPollingEventDate(state.updated))}</strong></div>
                ${!showCounts && !result.terminal ? `<div><small>${safeText(t("progress.check"))}</small><strong data-clock="check"></strong></div>` : ""}
            </div>
            ${validating && total > 0 ? `<progress max="${total}" value="${received}" aria-label="${safeText(t("ui.receivedValidations"))}"></progress>` : ""}
        </section>
        <div class="process-context">
            ${generationDiscardNotice(orderData.generation_execution_metrics)}
            ${result.terminal ? `<strong>${safeText(t("status." + orderData.status))}</strong><p>${safeText(result.notice)}</p>`
                : validating ? `<p>${safeText(result.activity)} · ${safeText(result.notice)}</p>
                    ${summary.validValidations ? `<p>${safeText(result.label)}</p>` : ""}
                    ${orderData.validation_deadline_at ? `<p>${safeText(t("progress.deadline"))} ${safeText(formatPollingEventDate(orderData.validation_deadline_at))}</p>` : ""}` : ""}
            ${showCounts && !result.terminal ? `<p>${safeText(t("progress.check"))} <span data-clock="check"></span></p>` : ""}
            ${summary.errorValidations ? `<p class="process-v2-error">${safeText(t("ui.validationErrors", { count: summary.errorValidations }))}</p>` : ""}
            ${state.failedEvents && result.terminal ? `<p class="tracking-warning">${safeText(t("progress.unavailable"))}</p>` : ""}
        </div>
        <details class="process-recent"><summary>${safeText(t("progress.recent"))}</summary>
            ${state.recent.slice(0, 5).map(event => `<p>${safeText(formatPollingEventDate(event.timestamp))} · ${safeText(summarizeOrderEvent(event))}</p>`).join("") || `<p>${safeText(t("ui.noEvents"))}</p>`}
            <button type="button" class="btn-secondary">${safeText(t("progress.audit"))}</button>
        </details>
    </div>`;
    const previous = container.querySelector(".process-v2");
    if (previous?._markup !== markup) {
        const open = Array.from(previous?.querySelectorAll("details[open]") || [], node => node.className);
        const focus = previous?.contains(document.activeElement) && document.activeElement;
        const focusedPanel = focus && focus.closest("details")?.className;
        const offset = previous?.querySelector("ol").scrollLeft;
        const moved = previous?.dataset.phase !== state.active?.key;
        container.innerHTML = markup;
        const panel = container.querySelector(".process-v2");
        panel._markup = markup;
        if (state.active) panel.dataset.phase = state.active.key;
        for (const name of open) panel.querySelector("." + name)?.setAttribute("open", "");
        panel.querySelector("button").onclick = () => activateOrderTab("audit");
        if (focusedPanel) panel.querySelector("." + focusedPanel + " " + focus.tagName)?.focus({ preventScroll: true });
        const list = panel.querySelector("ol");
        timelineSize.disconnect();
        if (moved || !previous) centerCurrentPhase(list);
        else list.scrollLeft = offset || 0;
        list._width = list.clientWidth;
        timelineSize.observe(list);
    }
    refreshProgressClock();
}


function renderTechnicalDetails(container, data) {
    const excluded = new Set(["_id", "document", "assertions", "text", "validators", "validations", "validation_requests", "assertion_results"]);
    const rows = Object.entries(data || {}).filter(([key]) => !excluded.has(key)).map(([key, value]) => {
        let rendered;
        if (key === "cid" && value) {
            rendered = `<a href="#" data-audit-target="ipfs" data-audit-value="${safeText(value)}">${shortValue(value, 30)}</a>`;
        } else if ((key === "post_id" || key === "postId") && value !== null && value !== undefined && value !== "") {
            rendered = `<a href="#" data-audit-target="post" data-audit-value="${safeText(value)}">${shortValue(value, 30)}</a>`;
        } else if (key === "tx_hash" && value) {
            rendered = `<a href="#" data-audit-target="tx" data-audit-value="${safeText(value)}">${shortValue(value, 30)}</a>`;
        } else {
            rendered = typeof value === "object" && value !== null ? `<pre class="event-payload-pre">${safeText(JSON.stringify(value, null, 2))}</pre>` : safeText(value ?? "N/A");
        }
        if (["order_id", "cid", "post_id", "postId", "tx_hash", "hash_text"].includes(key) && value) {
            rendered += ` <button type="button" class="copy-id-button" data-copy-value="${safeText(value)}"><svg class="icon" aria-hidden="true"><use href="#icon-copy"/></svg>${safeText(t("ui.copy"))}</button>`;
        }
        return `<tr><th>${safeText(key)}</th><td>${rendered}</td></tr>`;
    }).join("");
    container.innerHTML = `<div class="technical-panel"><table class="compact-table"><tbody>${rows}</tbody></table></div>`;
    const navigators = { ipfs: navigateToIpfs, post: navigateToPost, tx: navigateToTx };
    container.querySelectorAll("[data-audit-target]").forEach(link => link.addEventListener("click", event => {
        event.preventDefault();
        navigators[link.dataset.auditTarget]?.(link.dataset.auditValue);
    }));
    bindCopyButtons(container);
}

function bindCopyButtons(container) {
    container.querySelectorAll("[data-copy-value]").forEach(button => button.addEventListener("click", async () => {
        try {
            await navigator.clipboard.writeText(button.dataset.copyValue);
            alertMessage(t("ui.copied"), "success");
        } catch { alertMessage(t("ui.copyFailed"), "error"); }
    }));
}




// =========================================================
// RENDER VALIDATIONS TREE OPTIMIZADO
// =========================================================




// =========================================================
// RENDER TABLAS Y EVENTOS
// =========================================================




function changeTablePage(delta) {
    goToTablePage(TABLE_PAGE_ORDERS + delta);
}

function goToTablePage(page) {
    TABLE_PAGE_ORDERS = Math.max(1, Number(page) || 1);
    const container = document.getElementById("listTabContent");
    renderTableData(container, container._fullData);
    container.querySelector(".order-id-link")?.focus();
}

function setOrdersColumnFilter(column, value) {
    const text = String(value || "");
    if (text) TABLE_FILTERS_ORDERS[column] = text;
    else delete TABLE_FILTERS_ORDERS[column];
    TABLE_PAGE_ORDERS = 1;
    const container = document.getElementById("listTabContent");
    const caret = document.activeElement?.selectionStart;
    renderTableData(container, container._fullData);
    const field = Array.from(container.querySelectorAll(".table-column-filter")).find(input => input.dataset.column === column);
    field?.focus({ preventScroll: true });
    if (caret != null) field?.setSelectionRange(caret, caret);
}


function renderEventsTable(container, events) {
    if (!events?.length) {
        container.innerHTML = `<p class="text-gray-400 p-4">${safeText(t("ui.noEvents"))}</p>`;
        return;
    }

    let currentPage = 1;
    const perPage = MAX_EVENTS_ROWS;
    const totalPages = Math.ceil(events.length / perPage);

    // Map de iconos por acción
    const actionIcons = {
        "assertions_generated": "📝",
        "upload_ipfs": "📤",
        "ipfs_uploaded": "✅",
        "register_blockchain": "⛓️",
        "blockchain_registered": "🔗",
        "request_validation": "🔍",
        "validation_requested": "🔍",
        "light_validation_request": "🔍",
        "validation_completed": "✔️",
        "light_validation_completed": "✔️"
    };

    function renderPage(page) {
        const start = (page - 1) * perPage;
        const end = start + perPage;
        const pageData = events.slice(start, end);

        const rows = pageData.map(e => {
            const payloadStr = JSON.stringify(e.payload ?? null, null, 2);
            const safePayloadStr = safeText(payloadStr);
            const visibleSummary = payloadStr.substring(0, 80).trim() + (payloadStr.length > 80 ? '...' : '');
            const safeVisibleSummary = safeText(visibleSummary);
            const icon = actionIcons[e.action] || "❓";

            return `
                <tr>
                    <td class="col-icon text-center">${icon}</td>
                    <td class="col-action">${safeText(e.action)}</td>
                    <td class="col-topic">${safeText(e.topic)}</td>
                    <td class="col-date">${safeText(e.timestamp)}</td>
                    <td class="col-payload">
                        <details class="event-payload-details">
                            <summary><span class="summary-text">${safeVisibleSummary}</span></summary>
                            <pre class="event-payload-pre">${safePayloadStr}</pre>
                        </details>
                    </td>
                </tr>
            `;
        }).join("");

        container.innerHTML = `
            <h3 class="text-lg font-bold mb-3">
                ${t("ui.eventsCount", { count: events.length })} — ${t("ui.pageOf", { page, total: totalPages })}
            </h3>
            <table class="compact-table visual-orders-table">
                <thead>
                    <tr>
                        <th class="col-icon">${t("ui.eventIcon")}</th>
                        <th class="col-action">${t("ui.eventAction")}</th>
                        <th class="col-topic">Topic</th>
                        <th class="col-date">${t("ui.date")}</th>
                        <th class="col-payload">Payload</th>
                    </tr>
                </thead>
                <tbody>${rows}</tbody>
            </table>
            <div class="pagination">
                <button id="prevPage" class="px-3 py-1 bg-gray-700 rounded disabled:opacity-50">⟵ ${t("ui.previous").replace("‹ ", "")}</button>
                <span>${t("ui.pageOf", { page, total: totalPages })}</span>
                <button id="nextPage" class="px-3 py-1 bg-gray-700 rounded disabled:opacity-50">${t("ui.next").replace(" ›", "")} ⟶</button>
            </div>
        `;

        labelTableCells(container);
        const prevBtn = container.querySelector("#prevPage");
        const nextBtn = container.querySelector("#nextPage");
        prevBtn.disabled = page === 1;
        nextBtn.disabled = page === totalPages;

        prevBtn.onclick = () => renderPage(page - 1);
        nextBtn.onclick = () => renderPage(page + 1);
    }

    renderPage(currentPage);
}





// =========================
// Renderizado de aserciones
// =========================




//=========================================================
// IPFS
//=========================================================
async function findIpfs() {
    const cid = document.getElementById("ipfsHash").value.trim();
    const table = document.getElementById("ipfsTable");

    // Limpiar tabla y contenedor previo
    table.innerHTML = "";
    const oldBox = document.getElementById("ipfsContentBox");
    if (oldBox) oldBox.remove();

    if (!cid) return alertMessage(t("ui.enterIpfsHash"), "error");

    alertMessage(t("ui.searchingIpfs"), "info");

    try {
        const res = await fetchWithAuth(`${IPFS_API}/ipfs/${cid}`);
        if (!res.ok) throw new Error("Error al obtener datos de IPFS");

        const data = await res.json();
        if (!data.content) throw new Error("Campo 'content' no encontrado en la respuesta");

        alertMessage(t("ui.contentRetrieved"), "primary");

        const rawContent = typeof data.content === "string" ? data.content.trim() : data.content;
        const normalizedContent = typeof rawContent === "string" && /^b['"]/.test(rawContent)
            ? rawContent.slice(2, -1)
            : rawContent;

        const parsedContent = (() => {
            try {
                return JSON.parse(normalizedContent);
            } catch {
                return normalizedContent;
            }
        })();

        const box = document.createElement("div");
        box.id = "ipfsContentBox";
        box.className = "post-box dynamic-content";

        if (typeof parsedContent === "string") {
            box.innerHTML = `
                <div class="json-box-header">${t("ui.ipfsContent")}</div>
                <pre class="event-payload-pre json-highlight">${escapeHTML(parsedContent)}</pre>
            `;
        } else {
            box.innerHTML = `
                <div class="json-box-header">${t("ui.ipfsContent")}</div>
                <div class="json-tree">${renderJsonTree(parsedContent)}</div>
            `;
        }

        const activeSection = table.closest("section"); // ✅ sección contenedora
        activeSection.appendChild(box); // ✅ dentro de la sección
        updateAppHistory({ section: "ipfs", inputId: "ipfsHash", value: cid });


    } catch (err) {
        console.error(err);

        const box = document.createElement("div");
        box.id = "ipfsContentBox";
        box.className = "post-box";
        box.innerHTML = `<div class="error">${safeText(t("ui.ipfsContentError"))}</div>`;

        table.insertAdjacentElement("afterend", box);
        alertMessage(t("ui.ipfsSearchError"), "error");
    }
}


//=========================================================
// TX
//=========================================================
async function findTx() {
    const hash = document.getElementById("txHash").value.trim();
    const table = document.getElementById("txTable");
    table.innerHTML = "";

    if (!hash) return alertMessage(t("ui.enterTxHash"), 'error');
    alertMessage(t("ui.searchingTransaction"), 'info');

    try {
        const res = await fetchWithAuth(`${TX_API}/blockchain/tx/${hash}`);
        if (!res.ok) throw new Error("Error al obtener la transacción");

        const responseData = await res.json();
        // 🎯 CORRECCIÓN APLICADA: Usar el campo 'payload'
        if (!responseData.payload) throw new Error("Payload missing in transaction response.");
        alertMessage(responseData.payload);
        renderTxTable(responseData.payload);
        updateAppHistory({ section: "tx", inputId: "txHash", value: hash });
        alertMessage(t("ui.transactionFound"), 'primary');
    } catch (err) {
        console.error(err);
        table.innerHTML = `<tbody><tr><td><div class="p-3 text-red-400">${safeText(t("ui.invalidTransaction"))}</div></td></tr></tbody>`;
        alertMessage(t("ui.transactionSearchError"), 'error');
    }
}

function renderTxTable(apiData) {
    const data = apiData?.payload || apiData || {};
    const txTable = document.getElementById("txTable"); // EXISTENTE en el HTML
    txTable.innerHTML = "";

    const rows = [
        ["from", data.from],
        ["to", data.to],
        [
            "blockNumber",
            data.blockNumber
                ? `<a href="#" onclick="event.preventDefault(); navigateToBlock(${Number(data.blockNumber) || 0})">${safeText(data.blockNumber)}</a>`
                : ""
        ],
        ["gas", data.gas],
        ["gasPrice", data.gasPrice],
        ["nonce", data.nonce],
        ["value", data.value],
        ["status", data.status],
        ["blockHash", shortHex(data.blockHash)],
        ["transactionIndex", data.transactionIndex],
        ["gasUsed", data.gasUsed],
        ["cumulativeGasUsed", data.cumulativeGasUsed]
    ];

    txTable.innerHTML = `
        <tr><th>${t("ui.field")}</th><th>${t("ui.value")}</th></tr>
        ${rows.map(([k, v]) => `<tr><td>${safeText(k)}</td><td>${k === "blockNumber" || k === "blockHash" ? (v ?? "") : safeText(v ?? "")}</td></tr>`).join("")}
    `;
}

// =========================================================
//Funciones de navegacion
// =========================================================


function navigateTo(section, inputId, value, loadFunction) {
    if (!value) return;

    // Cambiar de sección visualmente
    showSection(section, true, false);

    // Poner valor en el input
    const input = document.getElementById(inputId);
    input.value = value;

    // Cargar datos
    loadFunction(value);

    // Guardar estado en historial
    updateAppHistory({ section, inputId, value });
}


function navigateToOrderDetails(orderId) {
    navigateTo("order", "orderId", orderId, (v) => loadOrderById(v, true));
}

function navigateToTx(hash) {
    navigateTo("tx", "txHash", hash, findTx);
}

function navigateToPost(postId) {
    navigateTo("contract", "postId", postId, findPostById);
}

function navigateToBlock(hash) {
    navigateTo("blocks", "blockId", hash, findBlock);
}

function navigateToConsistency(orderId) {
    navigateTo("consistency", "orderIdCons", orderId, checkOrderConsistency);
}

function navigateToIpfs(ipfsHash) {
    navigateTo("ipfs", "ipfsHash", ipfsHash, findIpfs);
}

window.onpopstate = async function(event) {
    if (!event.state) return;

    const { section, inputId, value, tab } = event.state;

    restoringHistoryState = true;
    try {
        // No limpiar, solo mostrar
        showSection(section, false, false);
        if (inputId) {
            const input = document.getElementById(inputId);
            if (input) input.value = value || "";
        }

        switch (section) {
            case "order":
                if (value && String(currentOrderData?.order_id) === value && tab) activateOrderTab(tab);
                else if (value) await loadOrderById(value, true, { preferredTabKey: tab });
                break;
            case "tx": await findTx(); break;
            case "contract": await findPostById(); break;
            case "blocks": await findBlock(); break;
            case "consistency": await checkOrderConsistency(); break;
            case "ipfs": await findIpfs(); break;
        }
    } finally {
        restoringHistoryState = false;
    }
};


// ===============================
// 🔹 BLOQUES
// ===============================
async function findBlock() {
    const blockId = document.getElementById("blockId").value.trim();
    const tableContainer = document.getElementById("blockTable");
    tableContainer.innerHTML = "";

    if (!blockId) return alertMessage(t("ui.enterBlock"), 'error');
    alertMessage(t("ui.searchingBlock"), 'info');

    try {
        const res = await fetchWithAuth(`${TX_API}/blockchain/block/${blockId}`);
        if (!res.ok) throw new Error("Error al obtener el bloque");

        const responseData = await res.json();
        if (!responseData.payload) throw new Error("Payload missing in block response.");

        // 🔹 Renderiza e inserta la tabla
        const blockTable = renderBlockTable(responseData.payload);
        tableContainer.appendChild(blockTable);
        updateAppHistory({ section: "blocks", inputId: "blockId", value: blockId });

        alertMessage(t("ui.blockFound"), 'primary');
    } catch (err) {
        console.error(err);
        tableContainer.innerHTML = `<tbody><tr><td><div class="p-3 text-red-400">${safeText(t("ui.invalidBlock"))}</div></td></tr></tbody>`;
        alertMessage(t("ui.blockSearchError"), 'error');
    }
}

function renderBlockTable(data) {
  const container = document.createElement("div");

  // ======= 🧱 Tabla principal del bloque =======
  const blockTable = document.createElement("table");
  blockTable.className = "compact-table";

  const timestamp = Number(data.timestamp);
  const formattedTime = !isNaN(timestamp)
    ? new Date(timestamp * 1000).toLocaleString(window.I18N?.getLanguage?.() === "en" ? "en-US" : "es-ES", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit"
      })
    : "";

  const blockRows = [
    ["blockNumber", data.blockNumber],
    ["blockHash", shortHex(data.blockHash)],
    ["timestamp", formattedTime],
    ["miner", data.miner],
    ["transactionCount", data.transactionCount]
  ];

  blockTable.innerHTML = `
    <tr><th>${t("ui.field")}</th><th>${t("ui.value")}</th></tr>
    ${blockRows.map(([k, v]) => `
      <tr>
        <th>${safeText(k)}</th>
        <td>${safeText(v ?? "")}</td>
      </tr>
    `).join("")}
  `;
  container.appendChild(blockTable);

  // ======= 📦 Tabla de transacciones =======
  if (Array.isArray(data.transactions) && data.transactions.length > 0) {
    const txTitle = document.createElement("h3");
    txTitle.textContent = t("ui.blockTransactions");
    txTitle.style.marginTop = "20px";
    txTitle.style.color = "#0D9488";
    container.appendChild(txTitle);

    const txTable = document.createElement("table");
    txTable.className = "compact-table";

    txTable.innerHTML = `
      <tr>
        <th>tx_hash</th>
        <th>from</th>
        <th>to</th>
        <th>value</th>
        <th>gas</th>
      </tr>
      ${data.transactions.map(tx => `
        <tr>
          <td>
            <a href="#" onclick="event.preventDefault(); navigateToTx('${String(tx.tx_hash || "").replace(/'/g, "\\'")}')">
              ${shortHex(tx.tx_hash)}
            </a>
          </td>
          <td>${safeText(tx.from)}</td>
          <td>${safeText(tx.to)}</td>
          <td>${safeText(tx.value)}</td>
          <td>${safeText(tx.gas)}</td>
        </tr>
      `).join("")}
    `;
    container.appendChild(txTable);
  }

  // Reemplaza contenido actual del contenedor
  const blockTableContainer = document.getElementById("blockTable");
  if (blockTableContainer) {
    blockTableContainer.innerHTML = "";
    blockTableContainer.appendChild(container);
  }

  return container;
}


// =======================================================
// BUSCAR POST POR ID
// =======================================================
async function findPostById() {
    const postId = document.getElementById("postId").value.trim();
    const tableContainer = document.getElementById("postTable");
    tableContainer.innerHTML = "";

    if (!postId) {
        return alertMessage(t("ui.enterContract"), "error");
    }

    alertMessage(t("ui.searchingContract"), "info");

    try {
        const res = await fetchWithAuth(`${TX_API}/blockchain/post/${postId}`);

        if (!res.ok) throw new Error("Error al obtener Post");

        const responseData = await res.json();

        if (!responseData.post)
            throw new Error("Payload missing in contract response");

        // Renderiza tabla igual que bloque
        const contractPost = renderPost(responseData.post);
        tableContainer.appendChild(contractPost);
        updateAppHistory({ section: "contract", inputId: "postId", value: postId });

        alertMessage(t("ui.contractFound"), "primary");

    } catch (err) {
        console.error(err);
        tableContainer.innerHTML =
            `<tbody><tr><td><div class="p-3 text-red-400">${safeText(t("ui.invalidContract"))}</div></td></tr></tbody>`;
        alertMessage(t("ui.contractSearchError"), "error");
    }
}


function renderPost(post) {
    const container = document.createElement("div");

    // ===== Tabla principal del Post =====
    const postTable = document.createElement("table");
    postTable.className = "compact-table";

    const rows = [
        ["postId", post.postId],
        ["publisher", post.publisher],
        ["document", post.document || post.cid],
        ["hash_new", post.hash_new]
    ].filter(([, value]) => value !== undefined && value !== null);

    postTable.innerHTML = `
        <tr><th>${t("ui.field")}</th><th>${t("ui.value")}</th></tr>
        ${rows.map(([k, v]) => {
            if (k === "document" && v) {
                v = `<a href="#" onclick="event.preventDefault(); navigateToIpfs('${String(v).replace(/'/g, "\\'")}'); return false;">${safeText(v)}</a>`;
            }

            return `
                <tr>
                    <th>${safeText(k)}</th>
                    <td>${k === "document" ? (v ?? "") : safeText(v ?? "")}</td>
                </tr>
            `;
        }).join("")}
    `;

    container.appendChild(postTable);

    // ===== Árbol de Aserciones =====
    if (Array.isArray(post.asertions) && post.asertions.length > 0) {
        const assertionsTitle = document.createElement("h3");
        assertionsTitle.textContent = `${t("ui.assertions")} (${post.asertions.length})`;
        container.appendChild(assertionsTitle);

        post.asertions.forEach((a, i) => {
            const assertionBox = document.createElement("div");
            assertionBox.className = "assertion-box";

            // ===== Header colapsable con flecha a la izquierda =====
            const header = document.createElement("div");
            header.className = "assertion-header";

            const arrow = document.createElement("span");
            arrow.className = "arrow"; // flecha
            header.appendChild(arrow);

            const headerText = document.createElement("span");
            headerText.textContent = `${t("ui.assertion")} ${i + 1} Digest: ${a.hash_asertion?.digest ?? ""}`;
            header.appendChild(headerText);

            // Contenido colapsable
            const content = document.createElement("div");
            content.className = "assertion-content";

            // Tabla categoría
            const assertionTable = document.createElement("table");
            assertionTable.className = "compact-table";
            assertionTable.innerHTML = `
                <tr><th>${t("ui.category")}</th><td>${safeText(a.categoryId)}</td></tr>
            `;
            content.appendChild(assertionTable);

            // Validaciones
            if (Array.isArray(a.validations) && a.validations.length > 0) {
                const validationsTitle = document.createElement("h4");
                validationsTitle.textContent = `${t("ui.validations")} (${a.validations.length})`;
                content.appendChild(validationsTitle);

                a.validations.forEach((v) => {
                    const validationTable = document.createElement("table");
                    validationTable.className = "compact-table";
                    validationTable.innerHTML = `
                        <tr><th>Validator</th><td>${safeText(v.validatorAddress)}</td></tr>
                        <tr><th>${t("ui.domain")}</th><td>${safeText(v.domain)}</td></tr>
                        <tr><th>${t("ui.reputation")}</th><td>${safeText(v.reputation)}</td></tr>
                        <tr><th>${t("ui.verdict")}</th><td>${mapVeredict(v.veredict)}</td></tr>
                        <tr><th>cid</th>
                            <td>
                                ${v.cid
                                    ? `<a href="#" onclick="event.preventDefault(); navigateToIpfs('${String(v.cid || "").replace(/'/g, "\\'")}'); return false;">
                                            ${safeText(v.cid)}
                                    </a>`
                                    : ""
                                }
                            </td>
                        </tr>
                    `;

                    content.appendChild(validationTable);
                });
            }

            // Toggle colapsado al hacer click
            header.addEventListener("click", () => {
                const isOpen = content.style.display === "block";
                content.style.display = isOpen ? "none" : "block";
                header.classList.toggle("open", !isOpen);
            });

            assertionBox.appendChild(header);
            assertionBox.appendChild(content);
            container.appendChild(assertionBox);
        });
    }

    return container;
}


// =========================================================
// CONSISTENCY CHECK
// =========================================================

/**
     * Llama al endpoint local para verificar la consistencia de la orden
     * con IPFS y Ethereum.
     */
async function checkOrderConsistency() {
    const orderIdInput = document.getElementById('orderIdCons');
    const orderId = orderIdInput.value.trim();
    const table = document.getElementById('postConsistency');

    const apiUrl = `${API}/orders/checkOrderConsistency/${orderId}`;

    if (!orderId) {
        table.innerHTML = '<tr><td colspan="5" class="error">Por favor, introduce un Order ID válido.</td></tr>';
        return;
    }

    // Mostrar indicador de carga con estilo
    table.innerHTML = `
        <tr>
            <td colspan="5" class="loading">
                Comprobando consistencia para Order ID: ${safeText(orderId)}...
            </td>
        </tr>
    `;

    try {
        const response = await fetchWithAuth(apiUrl);

        if (!response.ok) {
            throw new Error(`Error HTTP: ${response.status} ${response.statusText}`);
        }

        const data = await response.json();

        // Renderiza la tabla con los datos obtenidos
        renderConsistencyTable(data);
        updateAppHistory({ section: "consistency", inputId: "orderIdCons", value: orderId });

    } catch (error) {
        console.error('Error al verificar la consistencia:', error);

        table.innerHTML = `
            <tr>
                <td colspan="5" class="error">
                    ${safeText(t("ui.localServiceError"))}<br>
                    Detalle: ${safeText(error.message)}
                </td>
            </tr>`;
    }
}

window.onload = () => {
    showSection('news');

    document
        .getElementById('btn-checkConsistency')
        .addEventListener('click', checkOrderConsistency);
};


// =======================
//   RENDER TABLA
// =======================
function renderConsistencyTable(results) {
    const table = document.getElementById('postConsistency');
    table.innerHTML = '';

    if (!results || results.length === 0) {
        table.innerHTML = '<tr><td class="error">No se encontraron resultados.</td></tr>';
        return;
    }

    let html = `
        <thead>
            <tr>
                <th>Prueba</th>
                <th>Argumento Base</th>
                <th>Argumento a Comparar</th>
                <th>Resultado</th>
            </tr>
        </thead>
        <tbody>
    `;

    results.forEach(item => {
        const resultClass =
            item.result === 'OK'
                ? 'result-ok'
                : 'result-ko';

        html += `
            <tr>
                <td>${safeText(item.test || '')}</td>
                <td><pre>${safeText(String(item.toCompare || ''))}</pre></td>
                <td><pre>${safeText(String(item.compared || ''))}</pre></td>
                <td>
                    <span class="${resultClass}">
                        ${safeText(item.result || '')}
                    </span>
                </td>
            </tr>
        `;
    });

    html += '</tbody>';
    table.innerHTML = html;
}

// =========================================================
// IMPORTAR NOTICIA
// =========================================================

function clearNewsForm() {
    const newsUrl = document.getElementById('newsUrl');
    const newsText = document.getElementById('newsText');
    const assertionsContainer = document.getElementById('news-assertions-container');
    const findResults = document.getElementById('findResults');

    if (newsUrl) newsUrl.value = "";
    if (newsText) {
        newsText.value = "";
        newsText.dispatchEvent(new Event("input"));
        newsText.focus();
    }
    if (assertionsContainer) assertionsContainer.innerHTML = "";
    if (findResults) findResults.innerHTML = "";
}

async function importarNoticia() {
    const url = document.getElementById('newsUrl').value.trim();
    const newsText = document.getElementById('newsText');
    const importBtn = document.getElementById('btn-importarNew');

    if (!url) {
        alertMessage(t("messages.importUrl"), "error");
        return;
    }

    try {
        if (importBtn) importBtn.disabled = true;

        const response = await fetchWithAuth(`${API}/extract_text_from_url`, {
            method: 'POST',
            headers: {
                'Accept': 'application/json'
            },
            body: JSON.stringify({ url })
        });

        let data = null;
        try {
            data = await response.json();
        } catch (_) {
            data = null;
        }

        if (!response.ok) {
            const detail = data?.detail || `HTTP ${response.status}`;
            throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
        }

        const text = String(data?.text || "").trim();
        if (!text) throw new Error("La importación no devolvió texto utilizable.");

        newsText.value = text;
        newsText.dispatchEvent(new Event("input"));
        const fetchedUrl = String(data?.url || "").trim();
        if (fetchedUrl) document.getElementById('newsUrl').value = fetchedUrl;
        alertMessage("Noticia importada correctamente", "success");

    } catch (err) {
        console.error("Error importando noticia:", err);
        alertMessage(`Error al importar: ${err.message || t("messages.importError")}`, "error", 6000);
    } finally {
        if (importBtn) importBtn.disabled = false;
    }
}

let IS_ADMIN = false;
let CAN_VIEW_ALL_ORDERS = false;

async function checkAdminStatus() {
    try {
        const response = await fetch(`${API}/auth/is-admin`, {
            headers: { 'Authorization': `Bearer ${keycloak.token}` }
        });
        if (response.ok) {
            const data = await response.json();
            IS_ADMIN = data.is_admin;
            CAN_VIEW_ALL_ORDERS = data.can_view_all_orders === true;

            const adminViewContainer = document.getElementById('admin-view-container');
            if (adminViewContainer) {
                adminViewContainer.style.display = CAN_VIEW_ALL_ORDERS ? 'flex' : 'none';
            }
            if (IS_ADMIN) {
                document.getElementById('llm-admin-nav').style.display = 'block';
            }
            const viewAllCheckbox = document.getElementById('chk-viewAll');
            if (viewAllCheckbox) {
                viewAllCheckbox.disabled = !CAN_VIEW_ALL_ORDERS;
                if (!CAN_VIEW_ALL_ORDERS) viewAllCheckbox.checked = false;
            }
        }
    } catch (error) {
        console.error("Error comprobando el rol de administrador:", error);
    }
}

function llmConfigValue(config, key) {
    return config && config[key] !== undefined && config[key] !== null ? config[key] : "";
}

let ACTIVE_LLM_ADMIN_TAB = "configuration";
let SELECTED_LLM_VALIDATOR_ID = "";

function llmTypeSummary(validator) {
    const type = validator?.validator_type || {};
    const typeLabel = type.id !== undefined && type.id !== null
        ? t(`ui.validatorTypes.${type.id}`)
        : type.name || t("llm.status.UNKNOWN");
    const strategy = validator?.evidence_search_strategy ? ` — ${llmStrategyLabel(validator.evidence_search_strategy)}` : "";
    return `${typeLabel}${strategy}`;
}

function llmStatusBadge(status) {
    const value = String(status || "UNKNOWN").toUpperCase();
    const statusClass = value === "APPLIED" || value === "ACTIVE"
        ? "success"
        : value === "PENDING" ? "warning" : value === "ERROR" || value === "INACTIVE" ? "error" : "neutral";
    const label = t(`llm.status.${value}`);
    return `<span class="llm-status ${statusClass}"><i></i>${safeText(label === `llm.status.${value}` ? value : label)}</span>`;
}

function llmProviderOptions(selected) {
    const current = String(selected || "").toLowerCase();
    const providers = ["openrouter", "gemini", "mistral", "grok"];
    if (current && !providers.includes(current)) providers.unshift(current);
    return providers.map(provider => `<option value="${safeText(provider)}" ${provider === current ? "selected" : ""}>${safeText(provider.charAt(0).toUpperCase() + provider.slice(1))}</option>`).join("");
}

function llmCategoryLabel(category) {
    if (category === null || category === undefined) return "";
    if (typeof category !== "object") return String(category);
    const id = category.id ?? category.categoryId ?? category.category_id ?? category.value;
    const name = category.name ?? category.label ?? category.description;
    const label = id !== undefined ? categoryLabel(id) : name;
    if (id !== undefined && name) return `${id} · ${label === `ui.categoriesMap.${id}` ? name : label}`;
    if (id !== undefined) return label === `ui.categoriesMap.${id}` ? String(id) : label;
    if (name) return String(name);
    return JSON.stringify(category);
}

function renderLLMCategories(categories) {
    const values = (Array.isArray(categories) ? categories : []).map(llmCategoryLabel).filter(Boolean);
    if (!values.length) return `<span class="llm-empty-value">${safeText(t("llm.noCategories"))}</span>`;
    return `<div class="llm-category-list">${values.map(value => `<span>${safeText(value)}</span>`).join("")}</div>`;
}

function llmComponentTitle(component) {
    return component === "generate-asertions" ? t("llm.generateAssertions") : component === "source-router" ? t("llm.sourceRouter") : component;
}

function llmStrategyLabel(strategy) {
    if (!strategy) return t("llm.notApplicable");
    const label = t(`ui.sourcePolicies.${strategy}.label`);
    return label === `ui.sourcePolicies.${strategy}.label` ? String(strategy) : label;
}

function renderLLMComponent(component) {
    const actual = component.actual || {};
    const id = safeText(component.component || "");
    const title = llmComponentTitle(component.component || "");
    const initials = title.split(/\s+/).map(part => part[0]).join("").slice(0, 2).toUpperCase();
    const description = component.component === "source-router"
        ? t("llm.sourceRouterDescription")
        : t("llm.generateAssertionsDescription");
    return `<article class="llm-config-card">
        <header class="llm-card-head">
            <div class="llm-service-mark">${safeText(initials)}</div>
            <div><h3>${safeText(title)}</h3><p>${safeText(description)}</p></div>
            ${llmStatusBadge(component.status)}
        </header>
        <div class="llm-form-grid">
            <label><span>${safeText(t("llm.provider"))}</span><select id="llm-provider-${id}">${llmProviderOptions(llmConfigValue(actual, "provider"))}</select></label>
            <label class="llm-field-wide"><span>${safeText(t("llm.model"))}</span><input list="llm-model-catalog" id="llm-model-${id}" type="text" value="${safeText(llmConfigValue(actual, "model"))}" autocomplete="off"></label>
            <label><span>${safeText(t("llm.temperature"))}</span><input id="llm-temperature-${id}" type="number" min="0" step="0.01" value="${safeText(llmConfigValue(actual, "temperature"))}"></label>
        </div>
        <footer class="llm-card-actions"><span>${safeText(t("llm.effectiveVersion"))} <strong>${safeText(component.config_version ?? 0)}</strong></span><button class="btn-primary" onclick="applyLLMComponent('${id}', this)">${safeText(t("llm.applyChanges"))}</button></footer>
    </article>`;
}

function renderLLMValidatorDetail(detail) {
    const actual = detail.actual || {};
    const validatorId = String(detail.validator_id || "");
    const escapedId = validatorId.replace(/'/g, "\\'");
    const validatorType = detail.validator_type?.id !== undefined
        ? t(`ui.validatorTypes.${detail.validator_type.id}`)
        : detail.validator_type?.name || t("llm.status.UNKNOWN");
    const strategy = llmStrategyLabel(detail.evidence_search_strategy);
    return `<article class="llm-validator-detail">
        <header class="llm-card-head">
            <div class="llm-service-mark validator">V</div>
            <div><h3>${safeText(t("llm.selectedValidator"))}</h3><p class="llm-address">${safeText(validatorId)}</p></div>
            ${llmStatusBadge(detail.status)}
        </header>
        <div class="llm-validator-layout">
            <div class="llm-readonly-panel">
                <dl class="llm-meta-grid">
                    <div><dt>${safeText(t("llm.type"))}</dt><dd>${safeText(validatorType)}</dd></div>
                    <div><dt>${safeText(t("llm.strategy"))}</dt><dd>${safeText(strategy)}</dd></div>
                    <div><dt>${safeText(t("llm.version"))}</dt><dd>${safeText(detail.config_version ?? 0)}</dd></div>
                    <div class="llm-meta-wide"><dt>${safeText(t("llm.categories"))}</dt><dd>${renderLLMCategories(detail.categories)}</dd></div>
                </dl>
            </div>
            <div class="llm-edit-panel">
                <h4>${safeText(t("llm.effectiveConfiguration"))}</h4>
                <div class="llm-form-grid">
                    <label><span>${safeText(t("llm.provider"))}</span><select id="llm-validator-provider">${llmProviderOptions(llmConfigValue(actual, "provider"))}</select></label>
                    <label class="llm-field-wide"><span>${safeText(t("llm.model"))}</span><input list="llm-model-catalog" id="llm-validator-model" type="text" value="${safeText(llmConfigValue(actual, "model"))}" autocomplete="off"></label>
                    <label><span>${safeText(t("llm.temperature"))}</span><input id="llm-validator-temperature" type="number" min="0" step="0.01" value="${safeText(llmConfigValue(actual, "temperature"))}"></label>
                </div>
                <div class="llm-card-actions"><span>${safeText(t("llm.readOnlyTypeStrategy"))}</span><button class="btn-primary" onclick="applyLLMValidator('${escapedId}', this)">${safeText(t("llm.applyChanges"))}</button></div>
            </div>
        </div>
    </article>`;
}

async function loadLLMValidatorDetail(validatorId) {
    const detail = document.getElementById("llmValidatorDetail");
    if (!validatorId || !detail) return;
    SELECTED_LLM_VALIDATOR_ID = validatorId;
    detail.innerHTML = `<p class="empty-state">${safeText(t("llm.loadingEffectiveConfiguration"))}</p>`;
    try {
        const response = await fetchWithAuth(`${API}/admin/llm/validators/${encodeURIComponent(validatorId)}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        detail.innerHTML = renderLLMValidatorDetail(await response.json());
    } catch (error) {
        detail.innerHTML = `<p class="empty-state">${safeText(t("llm.validatorLoadError"))}</p>`;
    }
}

function renderConsensusConfiguration(config) {
    const keys = Object.keys(config.weights || {});
    const labels = {
        LLM_MEMORY_VALIDATION: validatorTypeLabel(1),
        LLM_SEARCH_VALIDATION: validatorTypeLabel(2),
        RAG_EVIDENCE_VALIDATION: t("decision.externalRag"),
        RAG_EVIDENCE_VALIDATION_LOCAL: t("decision.preselectedDomains"),
        DETERMINISTIC_VALIDATION: validatorTypeLabel(4),
        HUMAN: validatorTypeLabel(5)
    };
    return `<div class="llm-config-section"><div class="llm-section-heading"><h3>${safeText(t("decision.consensusWeights"))}</h3>
        <p>${safeText(t("decision.weightsFutureOrders"))}</p></div>
        <form id="consensusWeightsForm"><div class="llm-form-grid">${keys.map(key =>
            `<label><span>${safeText(labels[key] || key)}</span><input name="${safeText(key)}" type="number" step="any" required value="${safeText(config.weights[key])}"></label>`
        ).join("")}</div><div class="llm-card-actions"><button type="submit" class="btn-primary">${safeText(t("llm.applyChanges"))}</button></div></form></div>`;
}

async function applyConsensusWeights(event) {
    event.preventDefault();
    const form = event.target;
    const weights = Object.fromEntries([...new FormData(form)].map(([key, value]) => [key, Number(value)]));
    if (Object.values(weights).some(value => !Number.isFinite(value) || value <= 0)) {
        alertMessage(t("decision.positiveWeights"), "error");
        return;
    }
    const button = form.querySelector("button");
    button.disabled = true;
    try {
        const response = await fetchWithAuth(`${API}/admin/llm/components/consensus`, {
            method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify({weights})
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        alertMessage(t("llm.configurationApplied"), "success");
        await loadLLMConfiguration();
    } catch (error) {
        alertMessage(t("llm.configurationApplyError"), "error");
    } finally {
        if (button.isConnected) button.disabled = false;
    }
}

async function loadLLMConfiguration() {
    if (!IS_ADMIN) return;
    const container = document.getElementById("llmConfigContainer");
    if (!container) return;
    container.innerHTML = `<p class="empty-state">${safeText(t("llm.loadingConfiguration"))}</p>`;
    try {
        const [componentsResponse, validatorsResponse, modelsResponse, consensusResponse] = await Promise.all([
            fetchWithAuth(`${API}/admin/llm/components`),
            fetchWithAuth(`${API}/admin/llm/validators`),
            fetchWithAuth(`${API}/admin/llm/models/openrouter?limit=20`).catch(() => null),
            fetchWithAuth(`${API}/admin/llm/components/consensus`).catch(() => null),
        ]);
        if (!componentsResponse.ok || !validatorsResponse.ok) throw new Error("configuration unavailable");
        const components = (await componentsResponse.json()).components || [];
        const consensusConfig = consensusResponse?.ok ? await consensusResponse.json() : null;
        const validators = (await validatorsResponse.json()).validators || [];
        const recommendations = modelsResponse?.ok ? (await modelsResponse.json()).recommendations || [] : [];
        const options = validators.map(v => `<option value="${safeText(v.validator_id)}">${safeText(v.validator_id)} — ${safeText(llmTypeSummary(v))}</option>`).join("");
        const models = recommendations.map(item => `<option value="${safeText(item.model || "")}"></option>`).join("");
        container.innerHTML = `<datalist id="llm-model-catalog">${models}</datalist>
            <div class="llm-config-section">
                <div class="llm-section-heading"><div><span>${safeText(t("llm.components"))}</span><h3>${safeText(t("llm.platformServices"))}</h3></div><p>${safeText(t("llm.configurableServices", {count: components.length}))}</p></div>
                <div class="llm-component-grid">${components.map(renderLLMComponent).join("")}</div>
            </div>
            ${consensusConfig ? renderConsensusConfiguration(consensusConfig) : `<p class="empty-state">${safeText(t("decision.weightsUnavailable"))}</p>`}
            <div class="llm-config-section llm-validator-section">
                <div class="llm-section-heading"><div><span>${safeText(t("llm.validators"))}</span><h3>${safeText(t("llm.configurationByIdentity"))}</h3></div><p>${safeText(t("llm.availableValidators", {count: validators.length}))}</p></div>
                <div class="llm-selector-control">
                    <label for="llm-validator-selector">${safeText(t("llm.selectRegisteredValidator"))}</label>
                    <select id="llm-validator-selector"><option value="">${safeText(t("llm.selectValidatorPlaceholder"))}</option>${options}</select>
                    <small>${safeText(t("llm.validatorResolutionHelp"))}</small>
                </div>
                <div id="llmValidatorDetail" class="llm-validator-detail-host"><div class="llm-selection-placeholder"><span>◇</span><strong>${safeText(t("llm.selectValidator"))}</strong><p>${safeText(t("llm.selectValidatorHelp"))}</p></div></div>
            </div>`;
        document.getElementById("consensusWeightsForm")?.addEventListener("submit", applyConsensusWeights);
        const selector = document.getElementById("llm-validator-selector");
        selector?.addEventListener("change", event => loadLLMValidatorDetail(event.target.value));
        if (SELECTED_LLM_VALIDATOR_ID && validators.some(item => item.validator_id === SELECTED_LLM_VALIDATOR_ID)) {
            selector.value = SELECTED_LLM_VALIDATOR_ID;
            await loadLLMValidatorDetail(SELECTED_LLM_VALIDATOR_ID);
        }
    } catch (error) {
        container.innerHTML = `<p class="empty-state">${safeText(t("llm.configurationLoadError"))}</p>`;
    }
}

function formatLLMNumber(value, decimals = 2) {
    if (value === null || value === undefined || value === "") return "—";
    const number = Number(value);
    const locale = window.I18N?.getLanguage?.() === "en" ? "en-US" : "es-ES";
    return Number.isFinite(number) ? number.toLocaleString(locale, {maximumFractionDigits: decimals}) : "—";
}

function formatLLMCurrency(value, decimals = 4) {
    if (value === null || value === undefined || value === "") return "—";
    const number = Number(value);
    const locale = window.I18N?.getLanguage?.() === "en" ? "en-US" : "es-ES";
    return Number.isFinite(number) ? number.toLocaleString(locale, {style: "currency", currency: "USD", maximumFractionDigits: decimals}) : "—";
}

function llmGenericRecommendationReason(item) {
    const prompt = Number(item.price?.prompt_per_million_usd);
    const completion = Number(item.price?.completion_per_million_usd);
    if (prompt === 0 && completion === 0) return t("llm.genericReasonFree");
    if (Number(item.quality_score) >= 90) return t("llm.genericReasonHighQuality");
    if (prompt <= 0.5 && completion <= 2) return t("llm.genericReasonLowCost");
    return t("llm.genericReasonBalanced");
}

function renderLLMRecommendationOption(option) {
    if (!option) return `<span class="llm-empty-value">${safeText(t("llm.noTierOption"))}</span>`;
    const delta = Number(option.estimated_cost_delta_usd);
    const hasDelta = option.estimated_cost_delta_usd !== null && option.estimated_cost_delta_usd !== undefined && Number.isFinite(delta);
    const deltaClass = hasDelta ? (delta > 0 ? "increase" : delta < 0 ? "decrease" : "neutral") : "unknown";
    const deltaPrefix = hasDelta && delta > 0 ? "+" : "";
    const percent = hasDelta && option.estimated_cost_delta_percent !== null
        ? `${Number(option.estimated_cost_delta_percent) > 0 ? "+" : ""}${formatLLMNumber(option.estimated_cost_delta_percent, 1)} %`
        : t("llm.currentPriceUnavailable");
    return `<div class="llm-recommendation-option">
        <strong class="llm-model-name">${safeText(option.name || option.model)}</strong><code>${safeText(option.model)}</code>
        <span>${formatLLMCurrency(option.estimated_cost_usd, 6)}</span><small>${safeText(t("llm.estimatedPerExecution"))}</small>
        <span class="llm-cost-delta ${deltaClass}">${hasDelta ? `${deltaPrefix}${formatLLMCurrency(delta, 6)}` : "—"}</span><small>${safeText(percent)}</small>
    </div>`;
}

const LLM_NEWS_ASSERTION_COUNT = 5;
let LLM_RECOMMENDATIONS_REQUEST_ID = 0;

function parseLLMNewsBudget(value) {
    let normalized = String(value ?? "").trim().replace(/\s/g, "");
    if (!normalized) return null;
    if (normalized.includes(",") && normalized.includes(".")) {
        if (normalized.lastIndexOf(",") > normalized.lastIndexOf(".")) {
            normalized = normalized.replace(/\./g, "").replace(",", ".");
        } else {
            normalized = normalized.replace(/,/g, "");
        }
    } else if (normalized.includes(",")) {
        normalized = normalized.replace(",", ".");
    }
    const budget = Number(normalized);
    return Number.isFinite(budget) && budget > 0 ? budget : null;
}

function llmNewsExecutionCount(item, deployed) {
    if (item.target_id === "generate-asertions") return 1;
    if (item.target_id === "source-router") {
        const localRagValidators = deployed.filter(candidate =>
            candidate.target_kind === "validator" && candidate.workload_key === "ragLocal"
        ).length;
        return LLM_NEWS_ASSERTION_COUNT * localRagValidators;
    }
    if (item.target_kind === "validator") return LLM_NEWS_ASSERTION_COUNT;
    return 0;
}

function estimateLLMNewsCost(deployed, tier = "current") {
    let total = 0;
    for (const item of deployed) {
        const executions = llmNewsExecutionCount(item, deployed);
        if (!executions) continue;
        const option = tier === "current" ? null : (item.options || []).find(candidate => candidate.tier === tier);
        const rawCost = option?.estimated_cost_usd ?? item.estimated_current_cost_usd;
        const cost = Number(rawCost);
        if (rawCost === null || rawCost === undefined || !Number.isFinite(cost)) return null;
        total += cost * executions;
    }
    return total;
}

function enforceLLMRecommendationBudget(payload) {
    const maxCost = Number(payload?.max_news_cost_usd);
    if (payload?.max_news_cost_usd === null || payload?.max_news_cost_usd === undefined
        || !Number.isFinite(maxCost) || maxCost <= 0) return payload;

    let deployed = (payload.deployment_recommendations || []).map(item => ({
        ...item,
        options: [...(item.options || [])],
    }));
    const costs = {
        ...(payload.estimated_news_costs_usd || {}),
        current: estimateLLMNewsCost(deployed),
    };
    for (const tier of ["premium", "similar", "budget"]) {
        let total = estimateLLMNewsCost(deployed, tier);
        if (total === null || !Number.isFinite(total) || total > maxCost + Number.EPSILON) {
            deployed = deployed.map(item => ({
                ...item,
                options: item.options.filter(option => option.tier !== tier),
            }));
            total = estimateLLMNewsCost(deployed, tier);
        }
        costs[tier] = total !== null && Number.isFinite(total) && total <= maxCost + Number.EPSILON
            ? total
            : null;
    }
    return {...payload, deployment_recommendations: deployed, estimated_news_costs_usd: costs};
}

function renderLLMNewsCost(value, contextKey) {
    return `<strong class="llm-news-cost-value">${formatLLMCurrency(value, 6)}</strong><small>${safeText(t(contextKey))}</small>`;
}

function renderLLMRecommendations(payload) {
    payload = enforceLLMRecommendationBudget(payload);
    const deployed = payload.deployment_recommendations || [];
    if (deployed.length) {
        const rows = deployed.map(item => {
            const workload = item.workload_key ? t(`llm.workloads.${item.workload_key}`) : item.workload;
            const reason = item.reason_key ? t(`llm.reasons.${item.reason_key}`) : item.reason;
            const options = Object.fromEntries((item.options || []).map(option => [option.tier, option]));
            return `<tr>
                <td><strong>${safeText(llmComponentTitle(item.target_id))}</strong><small>${safeText(item.target_kind === "validator" ? t("llm.validator") : t("llm.component"))}</small></td>
                <td><strong>${safeText(workload)}</strong><small>${safeText(t("llm.inputOutputSample", {input: formatLLMNumber(item.input_tokens, 0), output: formatLLMNumber(item.output_tokens, 0)}))}</small></td>
                <td><code>${safeText(item.current_model || "—")}</code><small>${safeText(item.current_provider || "—")}</small><strong>${formatLLMCurrency(item.estimated_current_cost_usd, 6)}</strong><small>${safeText(t("llm.estimatedPerExecution"))}</small></td>
                <td>${renderLLMRecommendationOption(options.premium)}</td>
                <td>${renderLLMRecommendationOption(options.similar)}</td>
                <td>${renderLLMRecommendationOption(options.budget)}</td>
                <td class="llm-reason">${safeText(reason || "—")}</td>
            </tr>`;
        }).join("");
        const newsCosts = payload.estimated_news_costs_usd || {
            current: estimateLLMNewsCost(deployed),
            premium: estimateLLMNewsCost(deployed, "premium"),
            similar: estimateLLMNewsCost(deployed, "similar"),
            budget: estimateLLMNewsCost(deployed, "budget"),
        };
        const budgetContext = payload.max_news_cost_usd == null
            ? t("llm.newsCostNoLimit")
            : t("llm.newsCostLimit", {cost: formatLLMCurrency(payload.max_news_cost_usd, 6)});
        const newsCostRow = `<tr class="llm-news-cost-row">
            <td><strong>${safeText(t("llm.newsCostTitle"))}</strong><small>${safeText(t("llm.newsCostSample"))}</small></td>
            <td>${safeText(t("llm.newsCostWorkload"))}</td>
            <td>${renderLLMNewsCost(newsCosts.current, "llm.newsCostCurrent")}</td>
            <td>${renderLLMNewsCost(newsCosts.premium, "llm.newsCostPremium")}</td>
            <td>${renderLLMNewsCost(newsCosts.similar, "llm.newsCostSimilar")}</td>
            <td>${renderLLMNewsCost(newsCosts.budget, "llm.newsCostBudget")}</td>
            <td class="llm-reason"><strong>${safeText(t("llm.newsCostContextLabel"))}</strong><small>${safeText(budgetContext)}</small><small>${safeText(t("llm.newsCostContext"))}</small></td>
        </tr>`;
        return `<div class="llm-recommendations-head"><div><span>${safeText(t("llm.deployedCatalog"))}</span><h3>${safeText(t("llm.deployedRecommendationsTitle"))}</h3><p>${safeText(t("llm.deployedRecommendationsHelp"))}</p></div><div class="llm-generated-at">${safeText(t("ui.updated"))}<br><strong>${safeText(formatPollingEventDate(payload.generated_at))}</strong></div></div>
            <div class="table-shell llm-recommendations-table"><table><thead><tr><th>${safeText(t("llm.deployedLlm"))}</th><th>${safeText(t("llm.workloadAndSample"))}</th><th>${safeText(t("llm.currentModel"))}<small>${safeText(t("llm.currentCost"))}</small></th><th>${safeText(t("llm.premiumTier"))}<small>${safeText(t("llm.premiumTierHelp"))}</small></th><th>${safeText(t("llm.similarTier"))}<small>${safeText(t("llm.similarTierHelp"))}</small></th><th>${safeText(t("llm.budgetTier"))}<small>${safeText(t("llm.budgetTierHelp"))}</small></th><th>${safeText(t("llm.reason"))}</th></tr></thead><tbody>${rows}</tbody><tfoot>${newsCostRow}</tfoot></table></div>
            <div class="llm-catalog-notes"><p>${safeText(t("llm.pricingNote"))}</p><p>${safeText(t("llm.estimationNote"))}</p><p>${safeText(t("llm.benchmarkNotice"))}</p></div>`;
    }

    const rows = (payload.recommendations || []).map(item => `<tr>
        <td><span class="llm-rank">${safeText(item.rank)}</span></td>
        <td><strong class="llm-model-name">${safeText(item.name || item.model)}</strong><code>${safeText(item.model)}</code></td>
        <td><strong>${formatLLMNumber(item.quality_score, 1)}</strong><small>${safeText(t("llm.quality"))}</small></td>
        <td><strong>${formatLLMNumber(item.value_score, 1)}</strong><small>${safeText(t("llm.value"))}</small></td>
        <td>${formatLLMNumber(item.context_length, 0)}</td>
        <td><span>${formatLLMCurrency(item.price?.prompt_per_million_usd)}</span><small>${safeText(t("llm.inputPerMillion"))}</small><span>${formatLLMCurrency(item.price?.completion_per_million_usd)}</span><small>${safeText(t("llm.outputPerMillion"))}</small></td>
        <td><strong>${formatLLMCurrency(item.estimated_validation_cost_usd, 6)}</strong><small>${safeText(t("llm.estimatedPerValidation"))}</small></td>
        <td class="llm-reason">${safeText(llmGenericRecommendationReason(item))}</td>
    </tr>`).join("");
    return `<div class="llm-recommendations-head"><div><span>${safeText(t("llm.catalog"))}</span><h3>${safeText(t("llm.recommendedModelsTitle"))}</h3><p>${safeText(t("llm.recommendedModelsHelp"))}</p></div><div class="llm-generated-at">${safeText(t("ui.updated"))}<br><strong>${safeText(formatPollingEventDate(payload.generated_at))}</strong></div></div>
        <div class="table-shell llm-recommendations-table"><table><thead><tr><th>${safeText(t("llm.rank"))}</th><th>${safeText(t("llm.model"))}</th><th>${safeText(t("llm.quality"))}</th><th>${safeText(t("llm.value"))}</th><th>${safeText(t("llm.context"))}</th><th>${safeText(t("llm.price"))}</th><th>${safeText(t("llm.estimatedCost"))}</th><th>${safeText(t("llm.reason"))}</th></tr></thead><tbody>${rows || `<tr><td colspan="8" class="empty-state">${safeText(t("llm.noRecommendations"))}</td></tr>`}</tbody></table></div>
        <div class="llm-catalog-notes"><p>${safeText(t("llm.pricingNote"))}</p><p>${safeText(t("llm.estimationNote"))}</p></div>`;
}

async function loadLLMRecommendations() {
    if (!IS_ADMIN) return;
    const requestId = ++LLM_RECOMMENDATIONS_REQUEST_ID;
    const container = document.getElementById("llmRecommendationsContainer");
    if (!container) return;
    container.innerHTML = `<p class="empty-state">${safeText(t("llm.loadingRecommendations"))}</p>`;
    try {
        const params = new URLSearchParams({limit: "20"});
        const budgetInput = document.getElementById("llm-max-news-cost");
        const rawBudget = budgetInput?.value.trim() || "";
        let requestedBudget = null;
        if (rawBudget) {
            requestedBudget = parseLLMNewsBudget(rawBudget);
            if (requestedBudget === null) {
                budgetInput.setCustomValidity(t("llm.invalidNewsCost"));
                budgetInput.reportValidity();
                container.innerHTML = "";
                return;
            }
            budgetInput.setCustomValidity("");
            params.set("max_news_cost_usd", String(requestedBudget));
        }
        const response = await fetchWithAuth(`${API}/admin/llm/models/openrouter?${params}`);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (requestId !== LLM_RECOMMENDATIONS_REQUEST_ID) return;
        if (requestedBudget !== null) {
            const echoedBudget = Number(payload.max_news_cost_usd);
            if (!Number.isFinite(echoedBudget)
                || Math.abs(echoedBudget - requestedBudget) > Number.EPSILON) {
                throw new Error("El endpoint no aplicó el presupuesto solicitado");
            }
        }
        container.innerHTML = renderLLMRecommendations(payload);
    } catch (error) {
        if (requestId !== LLM_RECOMMENDATIONS_REQUEST_ID) return;
        container.innerHTML = `<div class="llm-error-state"><strong>${safeText(t("llm.recommendationsLoadErrorTitle"))}</strong><p>${safeText(t("llm.recommendationsLoadErrorHelp"))}</p></div>`;
    }
}

function showLLMAdminTab(tab) {
    ACTIVE_LLM_ADMIN_TAB = tab === "recommendations" ? "recommendations" : "configuration";
    document.querySelectorAll("[data-llm-tab]").forEach(button => {
        const active = button.dataset.llmTab === ACTIVE_LLM_ADMIN_TAB;
        button.classList.toggle("active", active);
        button.setAttribute("aria-selected", String(active));
    });
    const configPanel = document.getElementById("llmConfigurationPanel");
    const recommendationsPanel = document.getElementById("llmRecommendationsPanel");
    if (configPanel) configPanel.hidden = ACTIVE_LLM_ADMIN_TAB !== "configuration";
    if (recommendationsPanel) recommendationsPanel.hidden = ACTIVE_LLM_ADMIN_TAB !== "recommendations";
    refreshLLMAdminView();
}

function refreshLLMAdminView() {
    return ACTIVE_LLM_ADMIN_TAB === "recommendations" ? loadLLMRecommendations() : loadLLMConfiguration();
}

async function applyLLMComponent(component, button) {
    if (button) button.disabled = true;
    try {
        const payload = {
            provider: document.getElementById(`llm-provider-${component}`).value.trim(),
            model: document.getElementById(`llm-model-${component}`).value.trim(),
            temperature: Number(document.getElementById(`llm-temperature-${component}`).value),
        };
        const response = await fetchWithAuth(`${API}/admin/llm/components/${encodeURIComponent(component)}`, {
            method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        alertMessage(t("llm.configurationApplied"), "success");
        await loadLLMConfiguration();
    } catch (error) {
        alertMessage(t("llm.configurationApplyError"), "error");
    } finally {
        if (button?.isConnected) button.disabled = false;
    }
}

async function applyLLMValidator(validatorId, button) {
    if (button) button.disabled = true;
    try {
        const payload = {
            provider: document.getElementById("llm-validator-provider").value.trim(),
            model: document.getElementById("llm-validator-model").value.trim(),
            temperature: Number(document.getElementById("llm-validator-temperature").value),
        };
        const response = await fetchWithAuth(`${API}/admin/llm/validators/${encodeURIComponent(validatorId)}`, {
            method: "PUT", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        alertMessage(t("llm.validatorConfigurationApplied"), "success");
        await loadLLMConfiguration();
    } catch (error) {
        alertMessage(t("llm.validatorConfigurationApplyError"), "error");
    } finally {
        if (button?.isConnected) button.disabled = false;
    }
}

// =========================================================
// INICIALIZACIÓN CON PROTECCIÓN
// =========================================================
document.addEventListener('DOMContentLoaded', () => {

    keycloak.init({
        onLoad: 'login-required', // Obliga a loguearse al cargar la web
        checkLoginIframe: false   // Recomendado para evitar problemas de cookies en localhost
    }).then(async authenticated => {
        if (!authenticated) return keycloak.login();
        console.log("Autenticado con éxito.");
        await checkAdminStatus();
        // Una vez autenticado, cargamos los listeners y la vista
        document.body.classList.add('authenticated');
        initializeApp();
        document.documentElement.classList.add('app-ready');
    }).catch(err => {
        console.error("Error al inicializar Keycloak:", err);
        document.getElementById('auth-gate').textContent = t("messages.identityError");
    });

});

// Extraemos la lógica original a una función aparte
function initializeApp() {
    loadCapabilities();
    // 1. Mostrar quién está logueado (Opcional pero recomendado)
    console.log("User:", keycloak.tokenParsed.preferred_username);

    // 2. Navigation Listeners (Tu código original)
    document.querySelectorAll('.menu-title').forEach(title => {
        title.addEventListener('click', () => {
            const submenu = title.nextElementSibling;
            if (submenu) {
                submenu.style.display = submenu.style.display === 'block' ? 'none' : 'block';
            }
        });
    });

    // 3. News Listeners
    document.getElementById('btn-importarNew').addEventListener('click', importarNoticia);
    document.getElementById('btn-publishNew').addEventListener('click', publishNew);
    document.getElementById('btn-clearNews')?.addEventListener('click', clearNewsForm);
    document.getElementById("btn-generateAssertions").addEventListener("click", handleGenerateAssertions);
    document.getElementById("btn-refresh-llm-config")?.addEventListener("click", refreshLLMAdminView);
    document.getElementById("btn-apply-llm-budget")?.addEventListener("click", loadLLMRecommendations);
    document.getElementById("llm-max-news-cost")?.addEventListener("input", event => event.target.setCustomValidity(""));
    document.getElementById("llm-max-news-cost")?.addEventListener("keydown", event => {
        if (event.key === "Enter") loadLLMRecommendations();
    });
    document.querySelectorAll("[data-llm-tab]").forEach(button => {
        button.addEventListener("click", () => showLLMAdminTab(button.dataset.llmTab));
    });

    // 4. El resto de tus Listeners (Orders, TX, IPFS...)
    document.getElementById('btn-findOrder').addEventListener('click', findOrder);
    document.getElementById('btn-ordersQuickFind')?.addEventListener('click', () => {
        const value = document.getElementById('ordersQuickId')?.value.trim();
        if (!value) return alertMessage(t('messages.enterOrderId'), 'error');
        document.getElementById('orderId').value = value;
        showSection('order', false, false);
        findOrder();
    });
    document.getElementById('ordersQuickId')?.addEventListener('keydown', event => {
        if (event.key === 'Enter') document.getElementById('btn-ordersQuickFind').click();
    });
    document.getElementById('btn-listOrders').addEventListener('click', listOrders);
    document.getElementById('btn-advancedColumns')?.addEventListener('click', event => {
        TABLE_SHOW_ADVANCED = !TABLE_SHOW_ADVANCED;
        event.currentTarget.setAttribute('aria-pressed', String(TABLE_SHOW_ADVANCED));
        const container = document.getElementById('listTabContent');
        if (container?._fullData) renderTableData(container, container._fullData);
    });
    document.getElementById("btn-findTx").addEventListener("click", findTx);
    document.getElementById("btn-findBlock").addEventListener("click", findBlock);
    document.getElementById("btn-findPost").addEventListener("click", findPostById);
    document.getElementById("btn-checkConsistency").addEventListener("click", checkOrderConsistency);
    document.getElementById("btn-findIpfs").addEventListener("click", findIpfs);

    if (!document.body.dataset.backspaceBound) {
        document.body.dataset.backspaceBound = "true";
        document.addEventListener("keydown", event => {
            if (event.key === "Backspace" && !isEditableTarget(event.target)) {
                event.preventDefault();
                if (history.length > 1) history.back();
            }
        });
    }

    const themeSelector = document.getElementById("themeSelector");
    const applyTheme = value => {
        if (value === "light" || value === "dark") document.documentElement.dataset.theme = value;
        else delete document.documentElement.dataset.theme;
    };
    const savedTheme = localStorage.getItem("assermetry.theme");
    const initialTheme = ["light", "dark"].includes(savedTheme) ? savedTheme : "system";
    applyTheme(initialTheme);
    if (themeSelector) {
        themeSelector.value = initialTheme;
        themeSelector.addEventListener("change", event => {
            const value = event.target.value;
            localStorage.setItem("assermetry.theme", value);
            applyTheme(value);
        });
    }
    const editor = document.getElementById("newsText");
    const updateCount = () => {
        const length = Array.from(editor.value).length;
        document.getElementById("characterCount").textContent = t(length === 1 ? "ui.oneCharacter" : "ui.characterCount", {
            count: length.toLocaleString(window.I18N.getLanguage())
        });
    };
    editor.addEventListener("input", updateCount);
    window.addEventListener("trustnews:languagechange", updateCount);
    updateCount();

    const sidebarToggle = document.getElementById("sidebarToggle");
    const updateSidebarLabel = () => {
        sidebarToggle.querySelector("span").textContent = t(document.body.classList.contains("sidebar-collapsed") ? "nav.expand" : "nav.collapse");
    };
    window.addEventListener("trustnews:languagechange", updateSidebarLabel);
    if (localStorage.getItem("assermetry.sidebarCollapsed") === "true") document.body.classList.add("sidebar-collapsed");
    updateSidebarLabel();
    sidebarToggle?.addEventListener("click", () => {
        const collapsed = document.body.classList.toggle("sidebar-collapsed");
        localStorage.setItem("assermetry.sidebarCollapsed", String(collapsed));
        updateSidebarLabel();
    });
    document.getElementById("mobileMenuToggle")?.addEventListener("click", () => {
        setMobileMenu(!document.body.classList.contains("mobile-nav-open"));
    });
    document.getElementById("closeMenu").addEventListener("click", () => {
        setMobileMenu(false);
        document.getElementById("mobileMenuToggle").focus();
    });
    const account = document.getElementById("accountMenu");
    account.addEventListener("focusout", event => {
        if (event.relatedTarget && !account.contains(event.relatedTarget)) account.open = false;
    });
    document.addEventListener("click", event => {
        if (!account.contains(event.target)) account.open = false;
    });
    account.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            account.open = false;
            account.querySelector("summary").focus();
        }
    });
    window.matchMedia("(max-width: 820px)").addEventListener("change", () => setMobileMenu(false));
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && document.body.classList.contains("mobile-nav-open")) {
            setMobileMenu(false);
            document.getElementById("mobileMenuToggle")?.focus();
        }
    });
    setMobileMenu(false);

    window.I18N?.applyTranslations(document);

    const languageSelector = document.getElementById("languageSelector");
    if (languageSelector && !languageSelector.dataset.bound) {
        languageSelector.dataset.bound = "true";
        languageSelector.value = window.I18N?.getLanguage?.() || "es";
        languageSelector.addEventListener("change", event => window.I18N?.setLanguage(event.target.value));
    }

    const logoutBtn = document.getElementById("btn-logout");
    if (logoutBtn && !logoutBtn.dataset.bound) {
        logoutBtn.dataset.bound = "true";
        logoutBtn.addEventListener("click", () => {
            clearSessionView();
            keycloak.logout({
                redirectUri: new URL(FRONTEND_BASE_PATH, window.location.origin).href
            });
        });
    }

    const badge = document.getElementById("sessionBadge");
    if (badge && keycloak?.tokenParsed?.preferred_username) {
        badge.textContent = `${t("header.protectedSession")} · ${keycloak.tokenParsed.preferred_username}`;
    }

    const validatorsBtn = document.getElementById("btn-listValidators");
    if (validatorsBtn && !validatorsBtn.dataset.bound) {
        validatorsBtn.dataset.bound = "true";
        validatorsBtn.addEventListener("click", () => listValidatorsCache());
    }

    const chk = document.getElementById("chk-viewAll");
    if (chk && !chk.dataset.bound) {
        chk.dataset.bound = "true";
        chk.addEventListener("change", () => {
            TABLE_PAGE_ORDERS = 1;
            listOrders();
        });
    }

    // 5. Initial view: restore fragment routes without a server-side SPA rewrite.
    const match = /^#(news|orders|order|validators|consistency|ipfs|tx|blocks|contract|llm-config)(?:\/([^/]+))?(?:\/(summary|workbench|process|audit))?$/.exec(window.location.hash);
    const section = match?.[1] || "news";
    let value = null;
    if (match?.[2]) {
        try { value = decodeURIComponent(match[2]); } catch { value = null; }
    }
    const tab = match?.[3] || null;
    if (section === "llm-config" && !IS_ADMIN) {
        showSection("news", false, false);
        updateAppHistory({ section: "news" }, true);
    } else {
        showSection(section, false, false);
        updateAppHistory({ section, inputId: section === "order" ? "orderId" : null, value, tab }, true);
        if (section === "order" && value) {
            document.getElementById("orderId").value = value;
            loadOrderById(value, true, { preferredTabKey: tab || undefined });
        }
    }
}

// =========================================================
// UX V1 INTEGRATED OVERRIDES
// Mantiene la funcionalidad original y mejora presentación visual.
// =========================================================
function safeText(value) {
    if (value === null || value === undefined) return "";
    if (typeof value === "object") return escapeHTML(JSON.stringify(value));
    return escapeHTML(String(value));
}

function validatorTypeId(value) {
    const enumToId = {
        LLM_MEMORY_VALIDATION: 1,
        LLM_SEARCH_VALIDATION: 2,
        RAG_EVIDENCE_VALIDATION: 3,
        DETERMINISTIC_VALIDATION: 4,
        HUMAN: 5
    };
    return enumToId[value] || Number(value);
}

function validatorTypeLabel(value) {
    if (value === null || value === undefined || value === "") return "-";
    const typeId = validatorTypeId(value);
    return Number.isFinite(typeId) && typeId >= 1 && typeId <= 5 ? t(`ui.validatorTypes.${typeId}`) : String(value);
}

function validatorIdentityIcons(type, strategy) {
    const typeId = validatorTypeId(type);
    const typeIcons = { 1: "icon-code", 2: "icon-audit", 3: "icon-validators", 4: "icon-settings", 5: "icon-user" };
    const subtypeIcons = {
        EXT_ONLY_OFFICIAL: "icon-official-only",
        EXT_OFFICIAL_FIRST: "icon-official-first",
        LOCAL: "icon-preselected-domains"
    };
    const icons = [];
    if (typeIcons[typeId]) icons.push([typeIcons[typeId], validatorTypeLabel(type)]);
    const subtype = typeId === 3 ? normalizeEvidenceStrategy(strategy) : null;
    if (subtype) icons.push([subtypeIcons[subtype], t(`ui.sourcePolicies.${subtype}.label`)]);
    return icons.map(([icon, label]) => `<span class="validator-identity-icon" role="img" aria-label="${safeText(label)}" title="${safeText(label)}"><svg class="icon" aria-hidden="true"><use href="#${icon}"/></svg></span>`).join("");
}

function syntaxHighlightJson(json) {
    let str = typeof json === "string" ? json : JSON.stringify(json, null, 2);
    try {
        if (typeof json !== "string") {
            str = JSON.stringify(json, null, 2);
        } else {
            const parsed = JSON.parse(json);
            str = JSON.stringify(parsed, null, 2);
        }
    } catch {
        str = String(json);
    }

    str = escapeHTML(str);
    return str.replace(/("(\\u[\da-fA-F]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?)/g, match => {
        let cls = "json-number";
        if (/^\".*\"\s*:$/.test(match)) {
            cls = "json-key";
        } else if (/^\"/.test(match)) {
            cls = "json-string";
        } else if (/true|false/.test(match)) {
            cls = "json-boolean";
        } else if (/null/.test(match)) {
            cls = "json-null";
        }
        return `<span class="${cls}">${match}</span>`;
    });
}

function renderJsonTree(value, key = null) {
    if (value === null || value === undefined) {
        const label = key ? `<span class="json-node-key">${escapeHTML(key)}:</span> ` : "";
        return `<div class="json-node"><span class="json-node-key">${label}</span><span class="json-null">null</span></div>`;
    }

    if (Array.isArray(value)) {
        const items = value.map(item => renderJsonTree(item)).join("");
        return `
            <details class="json-details" open>
                <summary><span class="json-node-key">${key ? escapeHTML(key) : "Array"}</span> <span class="json-value">[Array, ${value.length}]</span></summary>
                <div class="json-children">${items}</div>
            </details>
        `;
    }

    if (typeof value === "object") {
        const entries = Object.entries(value).map(([k, v]) => renderJsonTree(v, k)).join("");
        return `
            <details class="json-details" open>
                <summary><span class="json-node-key">${key ? escapeHTML(key) : "Object"}</span> <span class="json-value">{Object}</span></summary>
                <div class="json-children">${entries}</div>
            </details>
        `;
    }

    let content = escapeHTML(String(value));
    let cls = "json-string";
    if (typeof value === "number") cls = "json-number";
    else if (typeof value === "boolean") cls = "json-boolean";
    else if (value === null) cls = "json-null";
    const label = key ? `<span class="json-node-key">${escapeHTML(key)}:</span> ` : "";
    return `<div class="json-node">${label}<span class="${cls}">${content}</span></div>`;
}

function statusClass(status) {
    const normalized = String(status || "unknown").toLowerCase().replace(/[^a-z0-9]+/g, "_");
    if (normalized === "validated_automatically" || normalized === "validated_with_errors") return "status-automatic";
    if (normalized.includes("validated")) return "status-validated";
    if (normalized.includes("error") || normalized.includes("fail")) return "status-error";
    if (normalized.includes("pending")) return `status-${normalized}`;
    if (normalized.includes("requested") || normalized.includes("uploaded") || normalized.includes("created") || normalized.includes("registered")) return `status-${normalized}`;
    return "status-unknown";
}

function renderStatusBadge(status) {
    const rawStatus = String(status || "UNKNOWN");
    const label = safeText(t(`status.${rawStatus}`) === `status.${rawStatus}` ? rawStatus : t(`status.${rawStatus}`));
    return `<span class="status-badge ${statusClass(rawStatus)}">${label}</span>`;
}

function formatAnyDate(value) {
    if (!value) return "N/A";
    const date = parseApiTimestamp(value);
    if (!date) return "—";
    const language = window.I18N?.getLanguage?.() === "en" ? "en-GB" : "es-ES";
    return date.toLocaleString(language, {
        day: "2-digit", month: "2-digit", year: "numeric",
        hour: "2-digit", minute: "2-digit"
    });
}

function shortValue(value, size = 18) {
    if (!value) return "N/A";
    const text = String(value);
    if (text.length <= size) return safeText(text);
    return `<span title="${safeText(text)}">${safeText(text.slice(0, Math.ceil(size/2)))}…${safeText(text.slice(-Math.floor(size/2)))}</span>`;
}

function renderVotePill(count, label, className) {
    const zeroClass = Number(count) === 0 ? " vote-pill-zero" : "";
    return `<span class="vote-pill ${className}${zeroClass}">${safeText(count)} ${safeText(label)}</span>`;
}

function renderSummaryVoteChip(value, label, className) {
    const zeroClass = Number(value || 0) === 0 ? " summary-chip-zero" : "";
    return `<span class="summary-chip ${className}${zeroClass}">${safeText(label)} · ${safeText(t("decision.weight"))} ${formatMaxTwoDecimals(value)}</span>`;
}

function compactText(value, size = 90) {
    if (!value) return "";
    const text = String(value).replace(/\s+/g, " ").trim();
    return text.length > size ? `${text.slice(0, size)}…` : text;
}

// Tabla de órdenes/listados con columnas más visuales, badges de estado y hashes compactos.
function renderTableData(container, data) {
    const isOrdersContainer = container.id === "listTabContent";
    if (!data?.length) {
        container.innerHTML = `<p class="empty-state">${safeText(t("ui.noData"))}</p>`;
        container._fullData = data || [];
        return;
    }

    let keys;
    if (isOrdersContainer) {
        const preferred = ["order_id", "text_preview", "created_by_username", "client_id", "validation_mode", "status", "hash_text", "tx_hash", "created_at", "updated_at", "validators_pending"];
        const existing = new Set();
        data.forEach(row => Object.keys(row).forEach(k => existing.add(k)));
        keys = (TABLE_SHOW_ADVANCED ? preferred : ["order_id", "text_preview", "created_at", "status", "validation_mode"]).filter(k => existing.has(k));
        if (TABLE_SHOW_ADVANCED) [...existing].forEach(k => { if (!keys.includes(k) && !["_id", "document", "assertions", "validations", "validators", "assertion_results", "text"].includes(k)) keys.push(k); });
    } else {
        const keysSet = new Set();
        data.forEach(row => Object.keys(row).forEach(k => keysSet.add(k)));
        keys = Array.from(keysSet);
    }

    const filteredData = isOrdersContainer ? data.filter(row => Object.entries(TABLE_FILTERS_ORDERS).every(([key, filter]) => {
        const value = row[key];
        const display = [value, (key === "status" ? t(`status.${value}`) : ""), (key === "created_at" || key === "updated_at" ? formatAnyDate(value) : "")]
            .filter(item => item !== null && item !== undefined)
            .map(item => typeof item === "object" ? JSON.stringify(item) : String(item))
            .join(" ");
        return display.toLocaleLowerCase().includes(filter.toLocaleLowerCase());
    })) : data;
    const totalItems = filteredData.length;
    const totalPages = Math.max(1, Math.ceil(totalItems / TABLE_PAGE_SIZE_ORDERS));
    if (TABLE_PAGE_ORDERS < 1) TABLE_PAGE_ORDERS = 1;
    if (TABLE_PAGE_ORDERS > totalPages) TABLE_PAGE_ORDERS = totalPages;

    const start = (TABLE_PAGE_ORDERS - 1) * TABLE_PAGE_SIZE_ORDERS;
    const pageData = filteredData.slice(start, start + TABLE_PAGE_SIZE_ORDERS);

    const headerLabels = {
        order_id: t("ui.orderId"),
        created_by_username: t("ui.createdBy"),
        client_id: "Client ID",
        validation_mode: t("ui.mode"),
        status: t("ui.status"),
        text_preview: t("ui.newsPreview"),
        hash_text: t("ui.textHash"),
        tx_hash: "Tx hash",
        created_at: t("ui.created"),
        updated_at: t("ui.updated"),
        validators_pending: t("ui.pending")
    };

    const rows = pageData.map(row => {
        return `<tr>${keys.map(k => {
            let val = row[k] !== undefined ? row[k] : "N/A";

            if (k === "order_id" && val !== "N/A") {
                return `<td><a class="order-id-link" href="#" data-order-id="${safeText(val)}" onclick="event.preventDefault(); navigateToOrderDetails(this.dataset.orderId)">${shortValue(val, 20)}</a></td>`;
            }

            if (k === "status") {
                return `<td>${renderStatusBadge(val)}</td>`;
            }

            if (k === "created_by_username") {
                return `<td>${safeText(val || t("ui.creatorUnavailable"))}</td>`;
            }

            if (k === "text_preview") {
                return `<td class="order-news-preview">${safeText(val || "-")}</td>`;
            }

            if (k === "hash_text" || k === "tx_hash" || String(k).toLowerCase().includes("hash")) {
                const safe = String(val || "").replace(/'/g, "\\'");
                if (k === "tx_hash" && val && val !== "N/A") {
                    return `<td><a class="hash-chip" href="#" onclick="event.preventDefault(); navigateToTx('${safe}')">${shortValue(val, 20)}</a></td>`;
                }
                return `<td><span class="hash-chip">${shortValue(val, 22)}</span></td>`;
            }

            if (k === "created_at" || k === "updated_at" || k === "timestamp" || k === "createdAt") {
                return `<td>${formatAnyDate(val)}</td>`;
            }

            if (k === "validators_pending") {
                return `<td><span class="vote-pill vote-unknown">${safeText(val)}</span></td>`;
            }

            switch(k) {
                case "assertions":
                case "validators":
                    val = Array.isArray(row[k]) ? row[k].length : 0;
                    return `<td><span class="vote-pill vote-unknown">${val}</span></td>`;
                case "validations":
                    val = row[k] ? Object.keys(row[k]).length : 0;
                    return `<td><span class="vote-pill vote-true">${val}</span></td>`;
                case "text":
                    if (typeof val === "object" && val?.text) val = val.text;
                    if (typeof val === "string") val = val.substring(0, 80) + (val.length > 80 ? "…" : "");
                    return `<td>${safeText(val)}</td>`;
                default:
                    return `<td>${safeText(val)}</td>`;
            }
        }).join("")}</tr>`;
    }).join("") || `<tr><td class="table-no-results" colspan="${keys.length}">${safeText(t("ui.noFilterResults"))}</td></tr>`;

    container.innerHTML = `
        <table class="compact-table visual-orders-table">
            <thead><tr>${keys.map(k => `<th><span>${headerLabels[k] || safeText(k)}</span>${isOrdersContainer ? `<input class="table-column-filter" type="search" value="${safeText(TABLE_FILTERS_ORDERS[k] || "")}" data-column="${safeText(k)}" oninput="setOrdersColumnFilter(this.dataset.column, this.value)" placeholder="${safeText(t("ui.filter"))}" aria-label="${safeText(t("ui.filterColumn", { column: headerLabels[k] || k }))}">` : ""}</th>`).join("")}</tr></thead>
            <tbody>${rows}</tbody>
        </table>
        <div class="pagination">
            <button onclick="goToTablePage(1)" ${TABLE_PAGE_ORDERS === 1 ? "disabled" : ""}>${t("ui.firstPage")}</button>
            <button onclick="changeTablePage(-1)" ${TABLE_PAGE_ORDERS === 1 ? "disabled" : ""}>${t("ui.previous")}</button>
            <span>${t("ui.pageOf", { page: TABLE_PAGE_ORDERS, total: totalPages })}</span>
            <button onclick="changeTablePage(1)" ${TABLE_PAGE_ORDERS === totalPages ? "disabled" : ""}>${t("ui.next")}</button>
            <button onclick="goToTablePage(${totalPages})" ${TABLE_PAGE_ORDERS === totalPages ? "disabled" : ""}>${t("ui.lastPage")}</button>
        </div>
        <p class="table-result-count">${t("ui.showingOrders", { shown: pageData.length, total: totalItems })}</p>
    `;
    container._fullData = data;
    if (isOrdersContainer) labelTableCells(container);
}

function labelTableCells(container) {
    const table = container.querySelector("table");
    if (!table) return;
    const labels = Array.from(table.tHead.rows[0].cells, cell => cell.textContent.trim());
    for (const row of table.tBodies[0].rows) {
        for (const cell of row.cells) {
            if (cell.colSpan === 1) cell.dataset.label = labels[cell.cellIndex];
        }
    }
}

// Árbol de validaciones más visual, con cards por validador y votos coloreados.

function getAssertionResult(orderData, assertionId) {
    return orderData?.assertion_results?.[String(assertionId)] || null;
}

function assertionStatusClass(assertionResult, approvedCount, rejectedCount, unknownCount, errorCount) {
    if (assertionResult) {
        const verdict = assertionResult.verdict || assertionResult.winner || "UNKNOWN";
        if (verdict === "TRUE") return "true";
        if (verdict === "FALSE") return "false";
        if (assertionResult.decision_status === "NO_VALID_RESPONSES") return "error";
        return "unknown";
    }
    if (approvedCount > rejectedCount) return "true";
    if (rejectedCount > approvedCount) return "false";
    if (unknownCount > 0) return "unknown";
    if (errorCount > 0) return "error";
    return "unknown";
}

function isValidationError(validation = {}) {
    return validation.execution_status === "ERROR";
}

function completedValidations(validators = {}) {
    return Object.values(validators).filter(validation => validation?.execution_status === "COMPLETED");
}

function formatWeightPercent(value) {
    const formatted = formatMaxTwoDecimals(Number(value || 0) * 100);
    return `${window.I18N?.getLanguage?.() === "es" ? formatted.replace(".", ",") : formatted} %`;
}

function renderScorePill(value, label, className) {
    const numericWeight = Number(value || 0);
    const zeroClass = numericWeight === 0 ? " vote-pill-zero" : "";
    return `<span class="vote-pill ${className}${zeroClass}">${safeText(label)} · ${safeText(t("decision.weight"))} ${formatMaxTwoDecimals(numericWeight)}</span>`;
}

function assessmentCategory(result) {
    const category = result.assessment?.category;
    if (assessmentCategories().includes(category)) return category;
    const verdict = result.verdict || result.winner;
    return { TRUE: "favourable", FALSE: "unfavourable" }[verdict] || "inconclusive";
}

function renderAssignedDistribution(result, compact = false) {
    const assessment = result.assessment;
    if (!assessment?.percentages) {
        return compact ? "" : `<p>${safeText(t(assessment?.assigned === 0 ? "assessment.none" : "assessment.unavailable"))}</p>`;
    }
    const parts = Object.entries(assessment.percentages);
    const label = ([key, value]) => `${t("assessment." + key)} ${formatWeightPercent(value / 100)}`;
    const description = parts.filter(([, value]) => value > 0).map(label).join(" · ");
    const bar = `<span class="assigned-distribution" role="img" aria-label="${safeText(description)}" title="${safeText(description)}">${parts.map(([key, value]) =>
        `<i class="consensus-weight-fill ${safeText(key.toLowerCase())}" style="width:${Number(value)}%"></i>`).join("")}</span>`;
    return compact ? bar : bar + `<ul class="weight-legend">${parts.map(item => `<li>${safeText(label(item))}</li>`).join("")}</ul>`;
}

function decisionPresentation(result = {}) {
    const verdict = result.verdict || result.winner || "UNKNOWN";
    const status = result.decision_status || (verdict === "UNKNOWN" ? "INSUFFICIENT_EVIDENCE" : "WEIGHTED_MAJORITY");
    const reason = result.reason_code || "";
    const distribution = result.distribution || {};
    const share = distribution.decisive_share?.[verdict] || 0;
    const coverage = distribution.decisive_coverage || 0;
    const counts = result.counts || {
        decisive: result.validations_count || 0,
        abstentions: 0,
        errors: result.errors_count || 0
    };
    let explanation = "";
    if (status === "WEIGHTED_MAJORITY") {
        explanation = t("decision.winnerShare", { percent: formatWeightPercent(share) });
    } else if (reason === "TRUE_FALSE_WEIGHT_TIE") {
        explanation = t("decision.tieReason");
    } else if (reason === "DECISIVE_COVERAGE_TOO_LOW") {
        explanation = t("decision.lowCoverageReason", { percent: formatWeightPercent(coverage) });
    } else if (reason === "NO_DECISIVE_VALIDATIONS") {
        explanation = t("decision.noDecisiveReason");
    } else if (reason === "ALL_VALIDATIONS_FAILED") {
        explanation = t("decision.allFailedReason");
    } else if (reason === "NO_COMPLETED_VALIDATIONS") {
        explanation = t("decision.noCompletedReason");
    }
    const indicators = result.indicators || {};
    const assessment = result.assessment;
    const provisional = assessment?.provisional ?? indicators.provisional;
    const pending = assessment?.validators.filter(row => row.result === "PENDING").length ?? indicators.pending_count ?? 0;
    const phase = provisional ? t("decision.provisionalWithPending", { count: pending }) : t("ui.definitive");
    const notes = [
        assessment?.individual ? t("assessment.individual") : "",
        assessment?.limited_coverage ? t("assessment.limited") : "",
        assessment?.incomplete ? t("assessment.incomplete") : "",
        assessment?.unanimous ? t("decision.unanimous") : "",
        indicators.disagreement ? t("decision.disagreement") : "",
        indicators.preselected_disagreement ? t("decision.preselectedDisagreement") : "",
        indicators.preselected_unconfirmed ? t("decision.preselectedUnconfirmed") : "",
        assessment || provisional ? phase : ""
    ].filter(Boolean);
    explanation = [explanation, ...notes].filter(Boolean).join(" · ");
    return {
        verdict,
        status,
        title: t("assessment." + assessmentCategory(result)),
        explanation,
        countsText: t("decision.counts", {
            decisive: Number(counts.decisive || 0),
            abstentions: Number(counts.abstentions || 0),
            errors: Number(counts.errors || 0)
        })
    };
}

function renderScorePills(result) {
    const scores = result?.distribution?.raw_weight || result?.scores || {TRUE: 0, FALSE: 0, UNKNOWN: 0};
    const errors = Number(result?.counts?.errors ?? result?.errors_count ?? 0);
    const decision = decisionPresentation(result);
    return `
        <div class="consensus-result">
            <div class="consensus-decision"><strong>${safeText(decision.title)}</strong>${decision.explanation ? `<span>${safeText(decision.explanation)}</span>` : ""}<small>${safeText(decision.countsText)}</small></div>
            ${result.assessment ? renderAssignedDistribution(result) : `<div class="vote-pills score-pills">
                ${renderScorePill(scores.TRUE, "TRUE", "vote-true")}
                ${renderScorePill(scores.FALSE, "FALSE", "vote-false")}
                ${renderScorePill(scores.UNKNOWN, "UNKNOWN", "vote-unknown")}
                ${errors ? `<span class="vote-pill vote-error">ERROR ${errors}</span>` : ""}
            </div>`}
        </div>
    `;
}

function renderConsensusDetail(result) {
    const decision = decisionPresentation(result);
    const assessment = result.assessment;
    const details = assessment?.assigned != null ? assessment.validators : (result.details || []);
    const votes = details.map((detail, index) => {
        const vote = String(detail.result || "UNKNOWN").toUpperCase();
        const voteLabel = t("assessment." + vote);
        const weight = detail.legacy_dynamic_weight ? null : detail.effective_weight;
        const type = detail.preselected_domains ? t("decision.preselectedDomains") : (detail.validator_type ? validatorTypeLabel(detail.validator_type) : "");
        return `<li><span>${safeText(type || t("ui.validatorNumber", { number: index + 1 }))} <small>(${safeText(detail.validator || "-")})</small></span>
            <span class="consensus-vote ${["TRUE", "FALSE", "UNKNOWN"].includes(vote) ? vote.toLowerCase() : "unknown"}">${safeText(voteLabel)}</span>
            <span>${safeText(t("decision.weight"))} ${safeText(Number.isFinite(weight) ? formatMaxTwoDecimals(weight) : "—")}</span></li>`;
    }).join("");
    return `<div class="workbench-consensus">
        <div class="consensus-decision"><strong>${safeText(decision.title)}</strong>${decision.explanation ? `<span>${safeText(decision.explanation)}</span>` : ""}<small>${safeText(decision.countsText)}</small></div>
        <div class="consensus-weight-panel"><h3>${safeText(t("ui.weightDistribution"))}</h3>${renderAssignedDistribution(result)}
            ${assessment?.decisive_coverage != null ? `<p>${t("assessment.coverage", { percent: formatWeightPercent(assessment.decisive_coverage) })}</p>` : ""}<p>${safeText(t("ui.weightNotProbability"))}</p></div>
        <div class="consensus-votes-panel"><h3>${safeText(t(assessment?.assigned != null ? "assessment.validators" : "ui.countedValidatorVotes"))}</h3>
            ${assessment?.assigned != null ? `<p>${t("assessment.completion", assessment)}</p>` : ""}
            ${votes ? `<ol>${votes}</ol>` : `<p>${safeText(t("ui.noIndividualVotes"))}</p>`}
        </div>
    </div>`;
}

function evidenceStrategyStatus(value) {
    const strategy = normalizeEvidenceStrategy(value);
    if (!strategy) return null;
    return {
        enabled: true,
        label: t(`ui.sourcePolicies.${strategy}.label`),
        title: t(`ui.sourcePolicies.${strategy}.hint`),
        className: "preferred-domains-on",
        strategy,
    };
}

function normalizeEvidenceStrategy(value) {
    if (typeof value !== "string") return null;
    const strategy = value.trim().toUpperCase();
    return ["LOCAL", "EXT_OFFICIAL_FIRST", "EXT_ONLY_OFFICIAL"].includes(strategy) ? strategy : null;
}

function evidenceStrategyInfoForValidation(info = {}) {
    const response = info.evidence_search_response || info.payload?.evidence_search_response || {};
    const resolution = response.domain_resolution || {};
    const policy = info.search_policy || info.payload?.search_policy || {};
    const config = info.validator_config?.config || info.config || info.validator_config || {};
    const skipped = response.search_skipped === "no_eligible_local_sources";
    const recorded = Array.isArray(resolution.selected_domains);
    const sources = [resolution.preferred_sources, response.search_policy?.preferred_sources, response.route?.sources, policy.preferred_sources]
        .filter(Array.isArray);
    const routed = skipped || resolution.reason === "source_router" || (recorded && resolution.selected_domains.length > 0)
        || sources.some(list => list.length > 0);
    // Prefer the policy recorded for this execution over the current validator configuration.
    const strategy = normalizeEvidenceStrategy(resolution.strategy)
        || normalizeEvidenceStrategy(response.search_policy?.strategy)
        || normalizeEvidenceStrategy(policy.strategy)
        || (routed ? "LOCAL" : normalizeEvidenceStrategy(config.evidence_search_strategy));
    const status = evidenceStrategyStatus(strategy);
    if (!status) return { label: t("ui.noRecord"), title: t("ui.sourcePolicyUnknown"), className: "preferred-domains-unknown" };
    if (strategy !== "LOCAL") return status;

    const profiles = new Map();
    for (const source of sources.flat()) {
        const domain = selectedDomainName(source?.domain);
        if (domain && !profiles.has(domain)) profiles.set(domain, source);
    }
    // A recorded selection is authoritative, even when empty. Router candidates can exceed max_domains.
    const names = recorded ? resolution.selected_domains : [...profiles.keys()];
    const limit = response.search_policy?.max_domains ?? policy.max_domains;
    const domains = [...new Set(names.map(selectedDomainName).filter(Boolean))];
    if (!recorded && Number.isInteger(limit) && limit > 0) domains.splice(limit);
    const empty = skipped || (recorded && !names.length);
    return { ...status, empty, domains: empty ? [] : domains.map(domain => ({ domain, profile: profiles.get(domain) })) };
}

function selectedDomainName(value) {
    if (typeof value !== "string") return "";
    const name = value.trim().toLowerCase().replace(/^www\./, "").replace(/\.$/, "");
    return name.length <= 253 && /^(?:[\p{L}\p{N}](?:[\p{L}\p{N}-]{0,61}[\p{L}\p{N}])?\.)+[\p{L}][\p{L}\p{N}-]*$/u.test(name) ? name : "";
}

function renderSelectedDomains(policy) {
    const { domains, label, empty } = policy;
    if (!domains) return "";
    if (!domains.length) {
        return `<p class="domain-note">${safeText(label)} · ${safeText(t(empty ? "ui.noEligibleDomains" : "ui.domainsNotRecorded"))}</p>`;
    }
    const preview = domains.slice(0, 2).map(item => item.domain).join(", ");
    const rows = domains.map(({ domain, profile }) => {
        const classification = ["source_type", "authority_level"].map(field => {
            const code = profile?.[field];
            if (typeof code !== "string" || !/^[A-Z_]+$/.test(code)) return "";
            const key = "ui.sourceClassification." + code;
            const translated = t(key);
            return translated === key ? code.replaceAll("_", " ") : translated;
        }).filter(Boolean).join(" · ");
        const reason = typeof profile?.reason === "string" ? profile.reason.trim() : "";
        return `<li><strong>${safeText(domain)}</strong>
            ${classification ? `<span>${safeText(classification)}</span>` : ""}
            ${reason ? `<p>${safeText(reason)}</p>` : ""}</li>`;
    }).join("");
    return `<details class="validator-evidence-summary selected-domains">
        <summary>${safeText(label)} (${domains.length}) <span>${safeText(preview)}${domains.length > 2 ? "…" : ""}</span></summary>
        <p>${safeText(t("ui.domainSelectionHint"))}</p>
        <ul>${rows}</ul>
    </details>`;
}

function renderPreferredDomainsBadge(info) {
    if (!info) return "";
    const title = info.title ? ` title="${safeText(info.title)}"` : "";
    return `<span class="preferred-domains-badge ${info.className}" tabindex="0"${title} aria-label="${safeText(info.title || info.label)}">${safeText(info.label)}</span>`;
}

function validationEvidenceItems(info = {}) {
    return validationEvidenceSelection(info).items;
}

function validationEvidenceGroups(info = {}) {
    const candidates = [
        { kind: "used", items: info.evidence_used },
        { kind: "used", items: info.payload?.evidence_used },
        { kind: "provider-declared", items: info.sources_declared },
        { kind: "provider-declared", items: info.payload?.sources_declared },
        { kind: "legacy-declared", items: info.sources },
        { kind: "legacy-declared", items: info.payload?.sources },
        { kind: "retrieved", items: info.evidence_search_response?.evidences },
        { kind: "retrieved", items: info.payload?.evidence_search_response?.evidences }
    ];
    const kinds = new Set();
    return candidates.filter(candidate => {
        if (!Array.isArray(candidate.items) || !candidate.items.length || kinds.has(candidate.kind)) return false;
        kinds.add(candidate.kind);
        return true;
    });
}

function validationEvidenceSelection(info = {}) {
    return validationEvidenceGroups(info)[0]
        || { kind: "none", items: [] };
}

function isGenericEvidenceLabel(value) {
    const text = String(value || "").trim();
    return /^source[-_ ]?\d+$/i.test(text) || /^fuente\s*\d+$/i.test(text);
}

function evidenceUrlHost(url) {
    try {
        return new URL(url).hostname.replace(/^www\./, "");
    } catch {
        return "";
    }
}

function safeEvidenceUrl(value) {
    try {
        if (typeof value !== "string") return "";
        const text = value.trim();
        if (!/^https?:\/\/[^/?#]/i.test(text) || /[\s\u0000-\u001f\u007f\\]/u.test(text)) return "";
        const url = new URL(text);
        return ["http:", "https:"].includes(url.protocol) && url.hostname ? url.href : "";
    } catch {
        return "";
    }
}

function firstEvidenceContextText(src = {}) {
    const contexts = Array.isArray(src.contexts) ? src.contexts : [];
    const chunks = Array.isArray(src.chunks) ? src.chunks : [];
    const context = contexts.find(item => item?.text) || chunks.find(item => item?.text);
    return context?.text || "";
}

function evidenceDisplayTitle(src = {}, index = 0, url = "") {
    const title = !isGenericEvidenceLabel(src.title) ? src.title : "";
    return title
        || src.domain
        || src.source_domain
        || evidenceUrlHost(url)
        || url
        || t("ui.sourceNumber", { number: index + 1 });
}

function evidenceDecisionText(src = {}) {
    return src.evidence_text
        || src.quote
        || src.text
        || firstEvidenceContextText(src)
        || src.snippet
        || src.excerpt
        || src.content
        || "";
}

function evidenceSupportsLabel(value) {
    if (value === true) return t("ui.supportsClaim");
    if (value === false) return t("ui.noSupport");
    return "";
}

function evidenceAcquisitionLabel(src = {}) {
    const provenance = src.document_provenance;
    if (!provenance || typeof provenance !== "object") return "";
    const method = provenance.method === "direct_fetch" ? t("ui.evidenceDirectFetch")
        : provenance.method === "provider_search_text" ? t("ui.evidenceProviderText")
        : provenance.method === "provider_extract" ? t("ui.evidenceProviderExtract")
        : provenance.method === "document_cache" ? t("ui.evidenceDocumentCache") : "";
    if (!method) return "";
    const freshness = provenance.freshness_status === "UNKNOWN"
        ? t("ui.evidenceFreshnessUnknown")
        : provenance.freshness_status === "OBSERVED_NOW"
            ? t("ui.evidenceObservedAtRetrieval")
            : provenance.freshness_status === "CACHED_KNOWN_AGE"
                ? t("ui.evidenceCachedKnownAge") : "";
    return [method, freshness].filter(Boolean).join(" · ");
}

function allValidationEvidenceItems(info = {}) {
    return [
        info.evidence_used,
        info.payload?.evidence_used,
        info.sources_declared,
        info.payload?.sources_declared,
        info.sources,
        info.payload?.sources,
        info.evidence_search_response?.evidences,
        info.payload?.evidence_search_response?.evidences
    ].filter(items => Array.isArray(items) && items.length).flat();
}

function evidenceValidationResult(info = {}) {
    return info.evidence_validation || info.payload?.evidence_validation || null;
}

function unverifiedModelOpinion(info = {}) {
    const result = evidenceValidationResult(info);
    return result?.basis === "RETRIEVED_EVIDENCE"
        && result.effective_verdict === "UNKNOWN"
        && ["TRUE", "FALSE"].includes(result.original_verdict) ? result : null;
}

function renderModelOpinionAudit(info, opinion) {
    const response = info.evidence_search_response || info.payload?.evidence_search_response;
    const provided = opinion.provided_evidence_text;
    const sources = response?.evidences || [];
    const issues = (opinion.issues || []).map(issue => {
        const key = `ui.citationIssues.${issue.code}`;
        const label = t(key);
        return `<li>${safeText(label === key ? issue.code : label)}${issue.source_id ? ` (${safeText(issue.source_id)})` : ""}</li>`;
    }).join("");
    const claims = opinion.claimed_evidence;
    return `<details class="validator-evidence-summary model-opinion-audit">
        <summary>${safeText(t("ui.opinionAudit"))}</summary>
        <p>${safeText(t("ui.opinionExcluded"))}</p>
        <h4>${safeText(t("ui.originalModelReason"))}</h4>
        <p>${safeText(opinion.original_description || t("ui.auditNotRecorded"))}</p>
        <h4>${safeText(t("ui.citationCheck"))}</h4><ul>${issues}</ul>
        <h4>${safeText(t("ui.modelCitations"))}</h4>
        <pre>${safeText(claims == null ? t("ui.auditNotRecorded") : JSON.stringify(claims, null, 2))}</pre>
        <h4>${safeText(t("ui.providedEvidence"))}</h4>
        ${provided ? `<pre>${safeText(provided)}</pre>` : `<p>${safeText(t("ui.auditNotRecorded"))}</p><pre>${safeText(JSON.stringify(sources, null, 2))}</pre>`}
    </details>`;
}

function renderEvidenceValidationBadge(info = {}) {
    const validation = evidenceValidationResult(info);
    if (!validation) return "";
    const basisLabels = {
        RETRIEVED_EVIDENCE: t("ui.retrievedEvidenceBasis"),
        PROVIDER_SEARCH_UNVERIFIED: t("ui.providerSearchUnverified"),
        MODEL_KNOWLEDGE: t("ui.modelKnowledgeBasis")
    };
    const statusLabels = {
        VERIFIED: t("ui.evidenceVerified"),
        PARTIALLY_VERIFIED: t("ui.evidencePartiallyVerified"),
        UNSUPPORTED: t("ui.evidenceUnsupported"),
        INVALID: t("ui.evidenceInvalid")
    };
    const basisLabel = basisLabels[validation.basis] || validation.basis || "";
    const statusLabel = statusLabels[validation.status] || "";
    const label = [basisLabel, statusLabel].filter(Boolean).join(" · ") || validation.status;
    const details = [
        validation.status,
        validation.original_verdict && validation.effective_verdict
            ? `${validation.original_verdict} → ${validation.effective_verdict}`
            : ""
    ].filter(Boolean).join(" · ");
    return `<span class="evidence-validation-badge" title="${safeText(details)}">${safeText(label)}</span>`;
}

function evidenceReferenceLabel(info = {}, sourceNumber = 0) {
    const wantedSourceId = `source-${sourceNumber}`;
    const items = allValidationEvidenceItems(info);
    const source = items.find(item => String(item?.source_id || "").toLowerCase() === wantedSourceId)
        || items[sourceNumber - 1];
    if (!source) return "";
    const url = source.url || source.source_url || "";
    return evidenceDisplayTitle(source, sourceNumber - 1, url);
}

function replaceGenericEvidenceReferences(text, info = {}) {
    if (!text) return "";
    return String(text).replace(/\b(la\s+)?fuente\s+(\d+)\b/gi, (_match, article, sourceNumber) => {
        const label = evidenceReferenceLabel(info, Number(sourceNumber));
        if (!label) return _match;
        return `${article ? "la " : ""}evidencia "${label}"`;
    });
}

function renderEvidenceLinks(info = {}, policy = evidenceStrategyInfoForValidation(info)) {
    const groups = validationEvidenceGroups(info);
    const selectionDetails = renderSelectedDomains(policy);
    if (!groups.length && !selectionDetails) return "";
    const noEvidence = !groups.length ? `<p class="domain-note">${safeText(t("ui.noDocumentaryEvidence"))}</p>` : "";
    return `<div class="evidence-group-list">${selectionDetails}${noEvidence}${groups.map(selection => {
    const items = selection.items;
    const summaryLabel = selection.kind === "used"
        ? t("ui.usedEvidence", { count: items.length })
        : selection.kind === "retrieved"
            ? t("ui.retrievedEvidenceNotUsed", { count: items.length })
            : selection.kind === "provider-declared"
                ? t("ui.providerDeclaredSources", { count: items.length })
                : t("ui.declaredEvidence", { count: items.length });

    const rows = items.map((src, index) => {
        const linkUrl = src.url || src.source_url || "";
        const url = linkUrl || src.url_text || src.source_url_text || "";
        const safeUrl = safeEvidenceUrl(linkUrl);
        const title = evidenceDisplayTitle(src, index, url);
        const excerpt = evidenceDecisionText(src);
        const reason = src.reason || src.why_selected || src.description || "";
        const supports = evidenceSupportsLabel(src.supports);
        const publication = typeof src.published_at === "string" && /^\d{4}-\d{2}-\d{2}(T|$)/.test(src.published_at)
            && Number.isFinite(Date.parse(src.published_at)) ? src.published_at.slice(0, 10) : "";
        const host = safeUrl && evidenceUrlHost(safeUrl);
        const byline = [host !== title && host, publication, supports].filter(Boolean).join(" · ");
        const contextId = src.context_id || src.selected_chunk_id || "";
        const chunkId = src.chunk_id || (Array.isArray(src.included_chunk_ids) ? src.included_chunk_ids.join(", ") : "");
        const meta = [
            evidenceAcquisitionLabel(src),
            src.source_type,
            src.reliability,
            contextId ? `context ${contextId}` : "",
            chunkId ? `chunk ${chunkId}` : "",
            src.trust_score !== undefined && src.trust_score !== "" ? `trust ${src.trust_score}` : "",
            Array.isArray(src.matched_profiles) && src.matched_profiles.length ? src.matched_profiles.join(", ") : ""
        ].filter(Boolean).join(" · ");
        return `
            <li>
                <div class="evidence-title">${safeUrl ? `<a href="${safeText(safeUrl)}" target="_blank" rel="noopener noreferrer">${safeText(title)}<svg class="icon" aria-hidden="true"><use href="#icon-external"/></svg></a>` : safeText(title)}</div>
                ${byline ? `<div class="evidence-byline">${safeText(byline)}</div>` : ""}
                ${excerpt ? `<div class="evidence-reason"><strong>${t("ui.excerpt")}:</strong> ${safeText(excerpt)}</div>` : ""}
                ${reason ? `<div class="evidence-reason"><strong>${t("ui.rationale")}:</strong> ${safeText(reason)}</div>` : ""}
                ${url ? `<details class="evidence-url"><summary>URL</summary>${safeText(url)}</details>` : ""}
                ${meta ? `<div class="evidence-meta">${safeText(meta)}</div>` : ""}
            </li>
        `;
    }).join("");

    return `
        <details class="validator-evidence-summary">
            <summary>${safeText(summaryLabel)}</summary>
            <ul>${rows}</ul>
        </details>
    `;
    }).join("")}</div>`;
}

function renderValidatorProviderModelTitle(info = {}) {
    const config = info.validator_config?.config || info.config || info.validator_config || {};
    const provider = config.provider || info.provider;
    const model = config.model || info.model;
    if (!provider && !model) return "";
    return `title="${safeText(provider || "-")} | ${safeText(model || "-")}"`;
}

function renderValidationsTree(container, validations, assertions, orderData = null, options = {}) {
    if (!validations || Object.keys(validations).length === 0) {
        container.innerHTML = `<p class="empty-state">${safeText(t("messages.noValidationsRegistered"))}</p>`;
        return;
    }

    let html = `<div class="validation-tree">`;

    for (const [assertionId, validatorsObj] of Object.entries(validations)) {
        const assertionText = resolveAssertionText(assertionId, assertions, orderData, validatorsObj);

        const recordedResult = getAssertionResult(orderData, assertionId);
        const awaitingResponses = orderValidationPending(orderData)
            && (!recordedResult || recordedResult.decision_status === "NO_VALID_RESPONSES")
            && !completedValidations(validatorsObj).length;
        const assertionResult = awaitingResponses ? null : recordedResult;
        const completed = completedValidations(validatorsObj);
        const literals = completed.map(v => getValidationLiteral(v.approval));
        const approvedCount = literals.filter(v => v === "True").length;
        const rejectedCount = literals.filter(v => v === "False").length;
        const unknownCount = literals.filter(v => v === "Unknown").length;
        const errorCount = Object.values(validatorsObj).filter(isValidationError).length;

        const status = assertionStatusClass(
            assertionResult,
            approvedCount,
            rejectedCount,
            unknownCount,
            errorCount
        );

        const validatorsHtml = Object.entries(validatorsObj).map(([validator, info]) => {
            const validationError = isValidationError(info);
            const opinion = validationError ? null : unverifiedModelOpinion(info);
            const lit = validationError ? "ERROR" : getValidationLiteral(info.approval);
            const litClass = validationError ? "validation-error-text" : lit === "True" ? "true-news" : lit === "False" ? "false-news" : "partial-news";
            let desc = validationError ? (info.error_details?.message || info.error || info.text || "Validation failed") : (info.text || t("ui.noDescription"));
            if (typeof desc === "object") desc = JSON.stringify(desc, null, 2);
            desc = replaceGenericEvidenceReferences(desc, info);
            const tx = info.tx_hash ? `<div class="validator-tx" title="${safeText(t("ui.transactionHash"))}"><a href="#" onclick="event.preventDefault(); navigateToTx('${String(info.tx_hash).replace(/'/g, "\\'")}')">${shortValue(info.tx_hash, 18)}</a></div>` : "";
            const responseTime = formatDurationSeconds(info.response_time_seconds);
            const validatorTooltip = renderValidatorProviderModelTitle(info);
            const weightedDetail = assertionResult?.details?.find(d => String(d.validator).toLowerCase() === String(validator).toLowerCase());
            const type = weightedDetail?.validator_type ?? info.validator_config?.config?.type ?? info.config?.type ?? info.validator_config?.type ?? info.validator_type;
            const typeId = validatorTypeId(type);
            const typeLabel = typeId >= 1 && typeId <= 5 ? validatorTypeLabel(type) : t("ui.validatorUnknown");
            const typeHint = t(typeId >= 1 && typeId <= 5 ? `ui.validatorTypeHints.${typeId}` : "ui.validatorUnknownHint");
            const typeBadge = `<span class="validator-type-badge" tabindex="0" title="${safeText(typeHint)}" aria-label="${safeText(`${typeLabel}. ${typeHint}`)}">${safeText(typeLabel)}<span aria-hidden="true" class="validator-type-info">ⓘ</span></span>`;
            const policy = evidenceStrategyInfoForValidation(info);
            const identityIcons = validatorIdentityIcons(type, policy.strategy || weightedDetail?.evidence_search_strategy);
            const preferredDomainsBadge = typeId === 3 && !policy.domains ? renderPreferredDomainsBadge(policy) : "";
            const evidenceHtml = renderEvidenceLinks(info, policy) + (opinion ? renderModelOpinionAudit(info, opinion) : "");
            return `
                <div class="validator-card${validationError ? " validation-error-card" : ""}${tx ? " has-transaction" : ""}">
                    <div class="validator-name"><a href="#" ${validatorTooltip} onclick="event.preventDefault(); showValidatorDetail('${validatorHashForJs(validator)}')">${safeText(info.validator_alias || validator)}</a>${identityIcons}</div>
                    <div class="validator-result ${opinion ? "partial-news" : litClass}">${opinion ? safeText(t("ui.modelOpinion", { verdict: opinion.original_verdict })) : safeText(["True", "False", "Unknown"].includes(lit) ? t("ui.vote" + lit) : lit)}</div>
                    <div class="validator-desc">${opinion ? `<p class="model-opinion-notice">${safeText(t("ui.unverifiedCitation"))} · ${safeText(t("ui.opinionExcluded"))}</p>` : ""}${safeText(desc)}</div>
                    <div class="validator-meta">
                        ${typeBadge}
                        ${weightedDetail && !weightedDetail.legacy_dynamic_weight ? `<small>${safeText(t("decision.weight"))} ×${safeText(formatMaxTwoDecimals(weightedDetail.effective_weight))}</small>` : ""}
                        ${preferredDomainsBadge}
                        ${validationError ? `<span class="validation-error-badge">${safeText(info.error_details?.stage || "VALIDATION")} · ${safeText(info.error_details?.code || "ERROR")}</span>` : ""}
                        <div class="validator-response-time" title="${safeText(t("ui.requestResponseTime"))}"><span class="clock-icon" aria-hidden="true"></span><span class="validator-duration-label">${safeText(t("ui.validationDuration"))}</span> ${safeText(responseTime)}</div>
                    </div>
                    ${tx}
                    ${evidenceHtml ? `<div class="validator-evidence">${evidenceHtml}</div>` : ""}
                </div>
            `;
        }).join("");

        html += options.omitAssertionHeader
            ? `<div class="validation-node workbench-validation-flat"><div class="validator-grid">${validatorsHtml}</div></div>`
            : `
            <details class="validation-node">
                <summary class="validation-summary">
                    <div class="assertion-title ${status}">▸ ${safeText(assertionId)}. ${safeText(assertionText)}${assertionResult ? ` → ${safeText(decisionPresentation(assertionResult).title)}` : errorCount ? " → ERROR" : ""}</div>
                    ${awaitingResponses ? `<span class="vote-pill vote-unknown">${safeText(t("ui.awaitingValidation"))}</span>` : assertionResult ? renderScorePills(assertionResult) : `<div class="vote-pills">
                        ${renderVotePill(approvedCount, "True", "vote-true")}
                        ${renderVotePill(rejectedCount, "False", "vote-false")}
                        ${renderVotePill(unknownCount, "Unknown", "vote-unknown")}
                        ${errorCount ? renderVotePill(errorCount, "Error", "vote-error") : ""}
                    </div>`}
                </summary>
                <div class="validator-grid">
                    ${validatorsHtml}
                </div>
            </details>
        `;
    }

    html += `</div>`;
    container.innerHTML = html;
}

function renderValidatorValidationsByOrder(container, groupedOrders) {
    if (!groupedOrders || !Object.keys(groupedOrders).length) {
        container.innerHTML = `<p class="empty-state">${safeText(t("ui.noValidatorValidations"))}</p>`;
        return;
    }

    const orders = Object.entries(groupedOrders).map(([orderId, orderData]) => {
        const validations = Object.values(orderData.validations || {}).flatMap(validators => Object.values(validators || {}));
        const literals = validations.map(validation => getValidationLiteral(validation.approval));
        return {
            orderId,
            orderData,
            title: compactText(orderData.text || t("ui.noNewsTextShort"), 110),
            assertionsCount: Object.keys(orderData.validations || {}).length,
            trueCount: literals.filter(value => value === "True").length,
            falseCount: literals.filter(value => value === "False").length,
            unknownCount: literals.filter(value => value === "Unknown").length
        };
    });
    const filteredOrders = orders.filter(order => Object.entries(VALIDATOR_VALIDATIONS_FILTERS).every(([column, filter]) => {
        const values = {
            order: order.orderId,
            text: order.title,
            assertions: order.assertionsCount,
            result: `${order.trueCount} True ${order.falseCount} False ${order.unknownCount} Unknown`
        };
        return String(values[column] ?? "").toLocaleLowerCase().includes(filter.toLocaleLowerCase());
    }));
    const totalPages = Math.max(1, Math.ceil(filteredOrders.length / VALIDATOR_VALIDATIONS_PAGE_SIZE));
    VALIDATOR_VALIDATIONS_PAGE = Math.min(Math.max(1, VALIDATOR_VALIDATIONS_PAGE), totalPages);
    const visibleOrders = filteredOrders.slice((VALIDATOR_VALIDATIONS_PAGE - 1) * VALIDATOR_VALIDATIONS_PAGE_SIZE, VALIDATOR_VALIDATIONS_PAGE * VALIDATOR_VALIDATIONS_PAGE_SIZE);
    const columns = [
        ["order", t("ui.order")], ["text", t("ui.newsSummary")], ["assertions", t("ui.assertions")], ["result", t("ui.validationResult")], ["actions", t("ui.actions")]
    ];
    const filterInput = (column, label) => column === "actions" ? "" : `<input class="table-column-filter" type="search" value="${safeText(VALIDATOR_VALIDATIONS_FILTERS[column] || "")}" oninput="setValidatorValidationsFilter('${column}', this.value)" placeholder="${safeText(t("ui.filter"))}" aria-label="${safeText(t("ui.filterColumn", { column: label }))}">`;
    const rows = visibleOrders.map(order => {
        const safeOrder = String(order.orderId).replace(/'/g, "\\'");
        const isExpanded = VALIDATOR_VALIDATIONS_EXPANDED.has(order.orderId);
        return `<tr>
            <td><a class="order-id-link" href="#" onclick="event.preventDefault(); navigateToOrderDetails('${safeOrder}')">${t("ui.order")} ${shortValue(order.orderId, 20)}</a></td>
            <td>${safeText(order.title)}</td>
            <td><span class="vote-pill vote-unknown">${order.assertionsCount}</span></td>
            <td><div class="vote-pills validation-result-pills">${renderVotePill(order.trueCount, "True", "vote-true")}${renderVotePill(order.falseCount, "False", "vote-false")}${renderVotePill(order.unknownCount, "Unknown", "vote-unknown")}</div></td>
            <td><button class="btn-secondary btn-small" onclick="toggleValidatorValidationDetails('${safeOrder}')">${isExpanded ? t("ui.hideDetails") : t("ui.viewDetails")}</button></td>
        </tr>`;
    }).join("") || `<tr><td class="table-no-results" colspan="${columns.length}">${safeText(t("ui.noFilterResults"))}</td></tr>`;

    container.innerHTML = `
        <div class="table-shell validator-validations-table-shell">
            <table class="compact-table visual-orders-table">
                <thead><tr>${columns.map(([column, label]) => `<th><span>${safeText(label)}</span>${filterInput(column, label)}</th>`).join("")}</tr></thead>
                <tbody>${rows}</tbody>
            </table>
        </div>
        <div class="pagination">
            <button onclick="goToValidatorValidationsPage(1)" ${VALIDATOR_VALIDATIONS_PAGE === 1 ? "disabled" : ""}>${t("ui.firstPage")}</button>
            <button onclick="goToValidatorValidationsPage(${VALIDATOR_VALIDATIONS_PAGE - 1})" ${VALIDATOR_VALIDATIONS_PAGE === 1 ? "disabled" : ""}>${t("ui.previous")}</button>
            <span>${t("ui.pageOf", { page: VALIDATOR_VALIDATIONS_PAGE, total: totalPages })}</span>
            <button onclick="goToValidatorValidationsPage(${VALIDATOR_VALIDATIONS_PAGE + 1})" ${VALIDATOR_VALIDATIONS_PAGE === totalPages ? "disabled" : ""}>${t("ui.next")}</button>
            <button onclick="goToValidatorValidationsPage(${totalPages})" ${VALIDATOR_VALIDATIONS_PAGE === totalPages ? "disabled" : ""}>${t("ui.lastPage")}</button>
        </div>
        <p class="table-result-count">${safeText(t("ui.showingOrders", { shown: visibleOrders.length, total: filteredOrders.length }))}</p>
        <div class="validator-validation-details"></div>`;
    container._groupedOrders = groupedOrders;
    renderExpandedValidatorValidationDetails(container, visibleOrders);
}

function renderExpandedValidatorValidationDetails(container, visibleOrders) {
    const details = container.querySelector(".validator-validation-details");
    if (!details) return;
    const expandedOrders = visibleOrders.filter(order => VALIDATOR_VALIDATIONS_EXPANDED.has(order.orderId));
    details.innerHTML = expandedOrders.map(order => `<div class="order-validation-content"><h4>${t("ui.order")} ${shortValue(order.orderId, 26)}</h4><div id="validator-order-${safeText(order.orderId).replace(/[^a-zA-Z0-9_-]/g, "-")}"></div></div>`).join("");
    expandedOrders.forEach(order => {
        const target = document.getElementById(`validator-order-${String(order.orderId).replace(/[^a-zA-Z0-9_-]/g, "-")}`);
        if (target) renderValidationsTree(target, order.orderData.validations, order.orderData.assertions, order.orderData);
    });
}

function setValidatorValidationsFilter(column, value) {
    const text = String(value || "").trim();
    if (text) VALIDATOR_VALIDATIONS_FILTERS[column] = text;
    else delete VALIDATOR_VALIDATIONS_FILTERS[column];
    VALIDATOR_VALIDATIONS_PAGE = 1;
    const container = document.getElementById("validatorValidationsTree");
    if (container?._groupedOrders) renderValidatorValidationsByOrder(container, container._groupedOrders);
}

function goToValidatorValidationsPage(page) {
    VALIDATOR_VALIDATIONS_PAGE = Math.max(1, Number(page) || 1);
    const container = document.getElementById("validatorValidationsTree");
    if (container?._groupedOrders) renderValidatorValidationsByOrder(container, container._groupedOrders);
}

function toggleValidatorValidationDetails(orderId) {
    if (VALIDATOR_VALIDATIONS_EXPANDED.has(orderId)) VALIDATOR_VALIDATIONS_EXPANDED.delete(orderId);
    else VALIDATOR_VALIDATIONS_EXPANDED.add(orderId);
    const container = document.getElementById("validatorValidationsTree");
    if (container?._groupedOrders) renderValidatorValidationsByOrder(container, container._groupedOrders);
}



// =========================================================
// VALIDATORS CACHE
// =========================================================
function renderValidatorCategories(categories = []) {
    if (!Array.isArray(categories) || !categories.length) return "-";
    const labels = categories.map(cat => {
        const id = cat.id ?? cat.categoryId ?? cat;
        const name = cat.name || categoryLabel(id) || `${t("ui.category")} ${id}`;
        return `${name} (${id})`;
    });
    const preview = labels.slice(0, 2).join(", ");
    const extra = labels.length > 2 ? ` +${labels.length - 2}` : "";
    return `<span class="category-summary" title="${safeText(labels.join("\n"))}">${safeText(preview)}${safeText(extra)}</span>`;
}

function renderValidatorStats(stats = {}) {
    return {
        requests: safeText(stats.requests_sent ?? 0),
        responses: safeText(stats.successful_responses ?? 0),
        avgResponseTime: formatDurationSeconds(stats.avg_response_time_seconds)
    };
}

function validatorHashForJs(value) {
    return String(value || "").replace(/'/g, "\\'");
}

function renderValidatorsTable(validators) {
    return `
        <table class="compact-table visual-orders-table">
            <thead>
                <tr>
                    <th>${t("ui.validatorHash")}</th>
                    <th>${t("ui.name")}</th>
                    <th>${t("ui.type")}</th>
                    <th>${t("ui.provider")}</th>
                    <th>${t("ui.model")}</th>
                    <th>${t("ui.categories")}</th>
                    <th>${t("ui.status")}</th>
                    <th>${t("ui.ipfsConfig")}</th>
                    <th>${t("ui.actions")}</th>
                </tr>
            </thead>
            <tbody>
                ${validators.map(v => {
                    const cfg = v.config || {};
                    const validator = v.validator || "";
                    return `
                        <tr>
                            <td><a class="order-id-link" href="#" onclick="event.preventDefault(); showValidatorDetail('${validatorHashForJs(validator)}')">${shortValue(validator, 18)}</a></td>
                            <td><span class="validator-identity">${safeText(cfg.name || "-")}${validatorIdentityIcons(cfg.type ?? v.validator_type, cfg.evidence_search_strategy)}</span></td>
                            <td>${safeText(validatorTypeLabel(cfg.type))}</td>
                            <td>${safeText(cfg.provider || "-")}</td>
                            <td>${safeText(cfg.model || "-")}</td>
                            <td>${renderValidatorCategories(v.categories)}</td>
                            <td>${safeText(cfg.status || "-")}</td>
                            <td>${v.ipfs_hash ? shortValue(v.ipfs_hash, 18) : "-"}</td>
                            <td><button class="btn-secondary btn-small" onclick="showValidatorValidations('${validatorHashForJs(validator)}')">${t("ui.viewValidations")}</button></td>
                        </tr>
                    `;
                }).join("")}
            </tbody>
        </table>
    `;
}

async function listValidatorsCache() {
    const container = document.getElementById("validatorsTableContainer");
    const detail = document.getElementById("validatorDetailContainer");
    if (!container) return;

    container.innerHTML = `<p class="empty-state">${safeText(t("ui.loadingValidators"))}</p>`;
    if (detail) detail.innerHTML = "";

    try {
        const response = await fetchWithAuth(`${API}/validators/cache?recover_ipfs=true`);
        if (!response.ok) throw new Error(`Error API: ${response.status}`);
        const data = await response.json();
        const validators = data.validators || [];

        if (!validators.length) {
            container.innerHTML = `<p class="empty-state">${safeText(t("ui.noValidators"))}</p>`;
            return;
        }

        container.innerHTML = renderValidatorsTable(validators);
        labelTableCells(container);
    } catch (error) {
        console.error("Error cargando validadores:", error);
        container.innerHTML = `<p class="empty-state">${safeText(t("ui.validatorsLoadError"))}</p>`;
        alertMessage(t("ui.validatorsLoadError"), "error");
    }
}

async function showValidatorDetail(validatorHash) {
    const container = document.getElementById("validatorsTableContainer");
    const detail = document.getElementById("validatorDetailContainer");
    if (!detail) return;
    detail.innerHTML = `<p class="empty-state">${safeText(t("ui.loadingConfig"))}</p>`;
    showSection('validators', false);

    try {
        const response = await fetchWithAuth(`${API}/validators/cache/${encodeURIComponent(validatorHash)}`);
        if (!response.ok) throw new Error(`Error API: ${response.status}`);
        const data = await response.json();
        const cfg = data.config || {};
        const stats = renderValidatorStats(data.stats);
        if (container) container.innerHTML = renderValidatorsTable([data]);
        detail.innerHTML = `
            <div class="validator-detail-card">
                <h3>${t("ui.validatorConfig")}</h3>
                <table class="compact-table">
                    <tbody>
                        <tr><th>${t("ui.validatorHash")}</th><td>${safeText(data.validator || validatorHash)}</td></tr>
                        <tr><th>${t("ui.ipfsConfig")}</th><td>${safeText(data.ipfs_hash || "-")}</td></tr>
                        <tr><th>${t("ui.name")}</th><td><span class="validator-identity">${safeText(cfg.name || "-")}${validatorIdentityIcons(cfg.type ?? data.validator_type, cfg.evidence_search_strategy)}</span></td></tr>
                        <tr><th>${t("ui.type")}</th><td>${safeText(validatorTypeLabel(cfg.type))}</td></tr>
                        <tr><th>${t("ui.provider")}</th><td>${safeText(cfg.provider || "-")}</td></tr>
                        <tr><th>${t("ui.model")}</th><td>${safeText(cfg.model || "-")}</td></tr>
                        <tr><th>${t("ui.categories")}</th><td>${renderValidatorCategories(data.categories)}</td></tr>
                        <tr><th>${t("ui.requestsSent")}</th><td>${stats.requests}</td></tr>
                        <tr><th>${t("ui.successfulResponses")}</th><td>${stats.responses}</td></tr>
                        <tr><th>${t("ui.averageResponseTime")}</th><td>${stats.avgResponseTime}</td></tr>
                        <tr><th>${t("ui.activeDate")}</th><td>${safeText(cfg.active_date || "-")}</td></tr>
                        <tr><th>${t("ui.updatedDate")}</th><td>${safeText(cfg.updated_date || "-")}</td></tr>
                        <tr><th>${t("ui.endDate")}</th><td>${safeText(cfg.end_date || "-")}</td></tr>
                        <tr><th>${t("ui.status")}</th><td>${safeText(cfg.status || "-")}</td></tr>
                    </tbody>
                </table>
                <button class="btn-secondary" onclick="showValidatorValidations('${String(validatorHash).replace(/'/g, "\\'")}')">${t("ui.viewCompletedValidations")}</button>
            </div>
        `;
    } catch (error) {
        console.error("Error cargando detalle de validador:", error);
        detail.innerHTML = `<p class="empty-state">${safeText(t("ui.validatorConfigError"))}</p>`;
    }
}

async function showValidatorValidations(validatorHash) {
    const container = document.getElementById("validatorsTableContainer");
    const detail = document.getElementById("validatorDetailContainer");
    if (!detail) return;
    detail.innerHTML = `<p class="empty-state">${safeText(t("ui.loadingValidations"))}</p>`;
    showSection('validators', false);

    try {
        const response = await fetchWithAuth(`${API}/validators/cache/${encodeURIComponent(validatorHash)}/validations?include_validations=true&include_order_link=true`);
        if (!response.ok) throw new Error(`Error API: ${response.status}`);
        const data = await response.json();
        const validations = data.validations || [];
        if (container) {
            container.innerHTML = renderValidatorsTable([{
                validator: data.validator || validatorHash,
                ipfs_hash: data.ipfs_hash,
                config: data.config,
                categories: data.categories,
                stats: data.stats
            }]);
        }

        const groupedOrders = {};
        validations.forEach(v => {
            const orderId = String(v.order_id || "sin-order");
            const assertionId = String(v.idAssertion || "-");
            const assertionText = v.assertion_text || v.payload?.assertion_text || "";

            if (!groupedOrders[orderId]) {
                groupedOrders[orderId] = {
                    text: v.order_text || "",
                    validations: {},
                    assertions: []
                };
            }
            if (!groupedOrders[orderId].validations[assertionId]) {
                groupedOrders[orderId].validations[assertionId] = {};
                groupedOrders[orderId].assertions.push({
                    idAssertion: assertionId,
                    text: assertionText || `${t("ui.assertion")} ${assertionId}`
                });
            }

            groupedOrders[orderId].validations[assertionId][validatorHash] = {
                approval: v.approval,
                execution_status: v.execution_status,
                error: v.error,
                error_details: v.error_details,
                text: v.payload?.descripcion || v.payload?.text || v.text || "",
                tx_hash: v.tx_hash,
                validator_alias: data.config?.name || validatorHash,
                validator_config: { config: data.config || {} },
                order_id: v.order_id,
                response_time_seconds: v.response_time_seconds,
                sources: v.sources || v.payload?.sources || [],
                sources_declared: v.sources_declared || v.payload?.sources_declared || [],
                evidence_used: v.evidence_used || v.payload?.evidence_used || [],
                evidence_validation: v.evidence_validation || v.payload?.evidence_validation || null,
                evidence_search_response: v.evidence_search_response || v.payload?.evidence_search_response || null,
                search_policy: v.search_policy || v.payload?.search_policy || null,
                payload: v.payload || {}
            };
        });

        detail.innerHTML = `
            <div class="validator-detail-card">
                <h3>${t("ui.completedValidationsTitle")}</h3>
                <p class="text-muted">Validator: ${safeText(validatorHash)}</p>
                ${validations.length ? `<div id="validatorValidationsTree"></div>` : `<p class="empty-state">${safeText(t("ui.noValidatorValidations"))}</p>`}
            </div>
        `;

        if (validations.length) {
            VALIDATOR_VALIDATIONS_PAGE = 1;
            VALIDATOR_VALIDATIONS_FILTERS = {};
            VALIDATOR_VALIDATIONS_EXPANDED = new Set();
            const tree = document.getElementById("validatorValidationsTree");
            renderValidatorValidationsByOrder(tree, groupedOrders);
        }
    } catch (error) {
        console.error("Error cargando validaciones del validador:", error);
        detail.innerHTML = `<p class="empty-state">${safeText(t("ui.validatorValidationsError"))}</p>`;
    }
}

window.addEventListener("trustnews:languagechange", () => {
    if (currentOrderData?.order_id) {
        const tabs = document.getElementById("orderTabs");
        const detailsContainer = document.getElementById("fixedDetailsContainer");
        const tabContent = document.getElementById("tabContent");
        const activeTabKey = tabs?.querySelector(".activeTab")?.dataset.tabKey;
        const translatedTabNames = {
            summary: t("tabs.summary"),
            workbench: t("ui.workbench"),
            process: t("ui.process"),
            audit: t("ui.audit")
        };

        tabs?.querySelectorAll("[data-tab-key]").forEach(button => {
            const translatedName = translatedTabNames[button.dataset.tabKey];
            if (translatedName) button.textContent = translatedName;
        });

        if (detailsContainer && orderProgress.session) {
            renderOrderPollingState(
                orderProgress.mode,
                orderProgress.session,
                currentOrderData.status
            );
        } else if (detailsContainer) {
            renderOrderHeading(currentOrderData);
        }
        renderSharedOrderOriginalText(currentOrderData);

        if (tabContent && activeTabKey) {
            const assertions = collectOrderAssertions(currentOrderData.assertions, currentOrderData);
            const activeTabData = {
                summary: currentOrderData,
                workbench: assertions,
                process: currentOrderEvents,
                audit: currentOrderData
            }[activeTabKey];
            renderTabContent(activeTabKey, activeTabData, assertions, currentOrderData, currentOrderEvents);
        }
    }
    const activeSectionId = document.querySelector("main section.active")?.id || document.querySelector("section.active")?.id;
    if (activeSectionId === "orders") {
        const listContainer = document.getElementById("listTabContent");
        if (listContainer?._fullData) renderTableData(listContainer, listContainer._fullData);
    } else if (activeSectionId === "validators") {
        listValidatorsCache();
    } else if (activeSectionId === "llm-config" && IS_ADMIN) {
        refreshLLMAdminView();
    }

    const badge = document.getElementById("sessionBadge");
    if (badge && keycloak?.tokenParsed?.preferred_username) {
        badge.textContent = `${t("header.protectedSession")} · ${keycloak.tokenParsed.preferred_username}`;
    }
});
