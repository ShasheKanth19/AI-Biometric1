"use strict";

const state = {
    user: null,
    bootstrapRequired: false,
    currentView: "dashboard",
    system: null,
    users: [],
    activity: [],
    enroll: { count: 3, items: [] },
    verify: { item: null },
    camera: { stream: null, target: null, facingMode: "user", busy: false },
};

const viewMeta = {
    dashboard: ["Operations console", "Overview"],
    enroll: ["Template creation", "Enroll identity"],
    verify: ["Authentication decision", "Verify identity"],
    users: ["Authorized records", "Identity registry"],
    activity: ["Audit trail", "Activity"],
};

const reasonLabels = {
    NO_ENROLLED_USERS: "No compatible active templates are enrolled.",
    NO_MATCH_BELOW_SIMILARITY_THRESHOLD: "The closest candidate did not meet the configured similarity threshold.",
    UNKNOWN_LOW_MARGIN: "The leading candidates are too close to make a reliable decision.",
    UNKNOWN_INSUFFICIENT_ACTIVE_TEMPLATES: "A second compatible template is unavailable, so ranking ambiguity cannot be measured.",
    UNKNOWN_LOW_CONFIDENCE: "The combined evidence score is below the acceptance boundary.",
    MATCH_HIGH_CONFIDENCE: "The configured similarity, margin, and evidence-score rules accepted this identity.",
    MATCH_ACCEPTED: "The configured decision rules accepted this identity.",
    INSUFFICIENT_VALID_IMAGES: "Fewer than three submitted images passed the required quality and alignment checks.",
    USER_ALREADY_EXISTS: "This identity already has an active compatible template.",
};

const $ = (selector, scope = document) => scope.querySelector(selector);
const $$ = (selector, scope = document) => Array.from(scope.querySelectorAll(selector));

function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function formatNumber(value, digits = 2) {
    const numeric = Number(value);
    return Number.isFinite(numeric) ? numeric.toFixed(digits) : "Unavailable";
}

function formatTime(value) {
    if (!value) return "Unknown time";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString([], {
        month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
    });
}

function humanReason(reason) {
    return reasonLabels[reason] || String(reason || "No reason supplied").replaceAll("_", " ").toLowerCase();
}

async function api(path, options = {}) {
    let response;
    try {
        response = await fetch(path, { credentials: "same-origin", ...options });
    } catch (error) {
        const networkError = new Error("The local server is unavailable. Confirm that run_project.bat is running.");
        networkError.cause = error;
        throw networkError;
    }

    const contentType = response.headers.get("content-type") || "";
    let data = {};
    if (contentType.includes("application/json")) {
        data = await response.json();
    } else {
        const text = await response.text();
        data = text ? { detail: text } : {};
    }

    if (!response.ok) {
        const error = new Error(data.detail || data.reason || `Request failed (${response.status})`);
        error.status = response.status;
        error.data = data;
        if (response.status === 401 && !path.startsWith("/login")) {
            showLogin(false, "Your administrator session expired. Sign in again.");
        }
        throw error;
    }
    return data;
}

function setButtonLoading(button, loading, text) {
    button.disabled = loading;
    const label = $(".button-label", button);
    const spinner = $(".spinner", button);
    if (label && text) label.textContent = text;
    if (spinner) spinner.classList.toggle("hidden", !loading);
}

function setMessage(element, message = "", type = "info") {
    element.textContent = message;
    element.className = `form-message ${type}${message ? "" : " hidden"}`;
}

function toast(message, type = "info") {
    const item = document.createElement("div");
    item.className = `toast ${type}`;
    item.textContent = message;
    $("#toast-region").appendChild(item);
    window.setTimeout(() => item.remove(), 4200);
}

function releaseItem(item) {
    if (item?.url) URL.revokeObjectURL(item.url);
}

function clearPrivateState() {
    state.enroll.items.forEach(releaseItem);
    releaseItem(state.verify.item);
    state.enroll.items = [];
    state.verify.item = null;
    state.system = null;
    state.users = [];
    state.activity = [];
    renderEnrollSlots();
    renderVerifyPreview();
}

function showLogin(bootstrapRequired = false, message = "") {
    closeCamera();
    clearPrivateState();
    state.user = null;
    state.bootstrapRequired = bootstrapRequired;
    $("#app-shell").classList.add("hidden");
    $("#login-view").classList.remove("hidden");
    $("#bootstrap-notice").classList.toggle("hidden", !bootstrapRequired);
    $("#password-policy").classList.toggle("hidden", !bootstrapRequired);
    $("#login-title").textContent = bootstrapRequired ? "Create administrator" : "Welcome back";
    $("#login-subtitle").textContent = bootstrapRequired
        ? "Bootstrap the first administrator for this local installation."
        : "Sign in to the biometric operations console.";
    $("#login-eyebrow").textContent = bootstrapRequired ? "First-run setup" : "Administrator access";
    $("#login-submit .button-label").textContent = bootstrapRequired ? "Create secure administrator" : "Sign in securely";
    $("#login-password").autocomplete = bootstrapRequired ? "new-password" : "current-password";
    setMessage($("#login-error"), message, message ? "error" : "info");
    window.setTimeout(() => $("#login-username").focus(), 30);
}

async function showApp(username) {
    state.user = username;
    $("#login-view").classList.add("hidden");
    $("#app-shell").classList.remove("hidden");
    $("#admin-name").textContent = username;
    $("#admin-avatar").textContent = String(username || "A").charAt(0).toUpperCase();
    navigate("dashboard");
    await refreshDashboard();
}

async function checkSession() {
    try {
        const status = await api("/auth/status");
        if (status.authenticated) {
            await showApp(status.user);
        } else {
            showLogin(status.bootstrap_required);
        }
    } catch (error) {
        showLogin(false, error.message);
    }
}

async function handleLogin(event) {
    event.preventDefault();
    const button = $("#login-submit");
    const username = $("#login-username").value.trim();
    const password = $("#login-password").value;
    setMessage($("#login-error"));
    if (!username || !password) {
        setMessage($("#login-error"), "Enter both username and password.", "error");
        return;
    }

    setButtonLoading(button, true, state.bootstrapRequired ? "Creating administrator" : "Signing in");
    try {
        const data = await api(state.bootstrapRequired ? "/register_admin" : "/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password }),
        });
        $("#login-form").reset();
        await showApp(data.user || username);
    } catch (error) {
        setMessage($("#login-error"), error.message, "error");
    } finally {
        setButtonLoading(button, false, state.bootstrapRequired ? "Create secure administrator" : "Sign in securely");
    }
}

async function logout() {
    closeCamera();
    try {
        await api("/logout", { method: "POST" });
    } catch (error) {
        if (error.status !== 401) toast(error.message, "error");
    }
    showLogin(false);
}

function navigate(view) {
    if (!viewMeta[view]) return;
    closeCamera();
    state.currentView = view;
    $$(".view").forEach((item) => item.classList.toggle("active", item.id === `view-${view}`));
    $$(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === view));
    $("#page-eyebrow").textContent = viewMeta[view][0];
    $("#page-title").textContent = viewMeta[view][1];
    closeSidebar();
    if (view === "users") refreshUsers();
    if (view === "activity") refreshActivity();
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function openSidebar() {
    $("#sidebar").classList.add("open");
    $("#sidebar-scrim").classList.remove("hidden");
    $("#menu-button").setAttribute("aria-expanded", "true");
}

function closeSidebar() {
    $("#sidebar").classList.remove("open");
    $("#sidebar-scrim").classList.add("hidden");
    $("#menu-button").setAttribute("aria-expanded", "false");
}

async function refreshDashboard() {
    const [systemResult, usersResult, activityResult] = await Promise.allSettled([
        api("/system-info"), api("/users"), api("/activity?limit=6"),
    ]);
    if (systemResult.status === "fulfilled") {
        state.system = systemResult.value;
        renderSystemInfo();
    }
    if (usersResult.status === "fulfilled") {
        state.users = usersResult.value.templates || [];
        renderUsers();
    }
    if (activityResult.status === "fulfilled") {
        state.activity = activityResult.value.events || [];
        renderDashboardActivity();
    }
    const rejected = [systemResult, usersResult, activityResult].find((item) => item.status === "rejected");
    if (rejected && rejected.reason?.status !== 401) toast(rejected.reason.message, "error");
}

function renderSystemInfo() {
    const info = state.system;
    if (!info) return;
    $("#stat-identities").textContent = info.identity_count;
    $("#stat-compatible").textContent = info.compatible_template_count;
    $("#stat-legacy").textContent = info.legacy_or_incompatible_template_count;
    $("#stat-dimension").textContent = `${info.embedding_dimension}-D · YuNet aligned`;
    $("#pipeline-detail").textContent = `${info.embedding_dimension}-D normalized vector · ${info.embedding_pipeline_version}`;
}

function eventPresentation(event) {
    const decision = event.authentication_decision;
    if (decision === "MATCH" || event.template_generated === true || ["LOGIN", "LOGOUT", "BOOTSTRAP_ADMIN_CREATED"].includes(event.action)) {
        return { tone: "success", result: decision || event.action || "SUCCESS" };
    }
    if (decision === "UNKNOWN") return { tone: "warning", result: decision };
    if (decision === "NO_MATCH" || event.template_generated === false) return { tone: "error", result: decision || "FAILED" };
    return { tone: "neutral", result: event.action || "RECORDED" };
}

function eventOperation(event) {
    if (event.action) return event.action.replaceAll("_", " ").toLowerCase();
    if (event.endpoint === "/verify") return "Identity verification";
    if (event.endpoint === "/enroll") return "Identity enrollment";
    return event.endpoint || "System event";
}

function renderDashboardActivity() {
    const container = $("#dashboard-activity");
    if (!state.activity.length) {
        container.innerHTML = '<div class="empty-compact">No authorized activity available.</div>';
        return;
    }
    container.innerHTML = state.activity.slice(0, 5).map((event) => {
        const presentation = eventPresentation(event);
        const reason = event.authentication_reason || event.reason || presentation.result;
        return `<div class="activity-item ${presentation.tone}"><span></span><p><strong>${escapeHtml(eventOperation(event))}</strong><small>${escapeHtml(humanReason(reason))}</small></p><time>${escapeHtml(formatTime(event.timestamp))}</time></div>`;
    }).join("");
}

async function refreshUsers() {
    try {
        const data = await api("/users");
        state.users = data.templates || [];
        renderUsers();
    } catch (error) {
        if (error.status !== 401) toast(error.message, "error");
    }
}

function templateIsCompatible(template) {
    if (!state.system) return template.template_status === "ACTIVE";
    return template.template_status === "ACTIVE"
        && template.embedding_dimension === state.system.embedding_dimension
        && template.model_name === state.system.embedding_model
        && template.pipeline_version === state.system.embedding_pipeline_version;
}

function renderUsers() {
    const body = $("#users-table-body");
    const empty = $("#users-empty");
    $("#user-summary").textContent = `${state.users.length} registered ${state.users.length === 1 ? "identity" : "identities"}`;
    empty.classList.toggle("hidden", state.users.length > 0);
    $(".table-scroll", $("#view-users")).classList.toggle("hidden", state.users.length === 0);
    body.innerHTML = state.users.map((template) => {
        const compatible = templateIsCompatible(template);
        const id = escapeHtml(template.user_id);
        const model = compatible ? template.model_name : (template.model_name || "Unversioned");
        return `<tr>
            <td><span class="identity-cell"><span class="identity-initial">${escapeHtml(String(template.user_id || "?").charAt(0).toUpperCase())}</span>${id}</span></td>
            <td><span class="badge ${compatible ? "badge-success" : "badge-warning"}">${compatible ? "Compatible" : "Re-enrollment required"}</span></td>
            <td>${escapeHtml(model)}</td>
            <td>${escapeHtml(template.embedding_dimension ?? "Unknown")}</td>
            <td><button class="table-action" type="button" data-delete-user="${id}" aria-label="Delete ${id}">Delete</button></td>
        </tr>`;
    }).join("");
}

async function deleteIdentity(userId) {
    const confirmed = window.confirm(`Permanently delete identity “${userId}”? This removes its stored biometric template and cannot be undone.`);
    if (!confirmed) return;
    try {
        await api(`/users/${encodeURIComponent(userId)}`, { method: "DELETE" });
        toast("Identity deleted.", "success");
        await refreshDashboard();
        if (state.currentView === "users") renderUsers();
    } catch (error) {
        if (error.status !== 401) toast(error.message, "error");
    }
}

async function refreshActivity() {
    try {
        const data = await api("/activity?limit=50");
        state.activity = data.events || [];
        renderActivity();
        renderDashboardActivity();
    } catch (error) {
        if (error.status !== 401) toast(error.message, "error");
    }
}

function renderActivity() {
    const body = $("#activity-table-body");
    const empty = $("#activity-empty");
    empty.classList.toggle("hidden", state.activity.length > 0);
    $(".table-scroll", $("#view-activity")).classList.toggle("hidden", state.activity.length === 0);
    body.innerHTML = state.activity.map((event) => {
        const presentation = eventPresentation(event);
        const reason = event.authentication_reason || event.reason || "—";
        const latency = Number.isFinite(Number(event.latency_ms)) ? `${formatNumber(event.latency_ms, 1)} ms` : "—";
        const badgeTone = presentation.tone === "error" ? "danger" : presentation.tone;
        return `<tr><td>${escapeHtml(formatTime(event.timestamp))}</td><td>${escapeHtml(eventOperation(event))}</td><td><span class="badge badge-${badgeTone}">${escapeHtml(presentation.result)}</span></td><td>${escapeHtml(humanReason(reason))}</td><td>${escapeHtml(latency)}</td></tr>`;
    }).join("");
}

async function fingerprint(file) {
    if (!window.crypto?.subtle) return `${file.size}:${file.lastModified}:${file.name}`;
    const digest = await window.crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    return Array.from(new Uint8Array(digest)).map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

function validImage(file) {
    return file && ["image/jpeg", "image/png"].includes(file.type);
}

async function makeImageItem(file) {
    return {
        file,
        url: URL.createObjectURL(file),
        fingerprint: await fingerprint(file),
        qualityState: "checking",
        quality: null,
    };
}

async function checkQuality(item) {
    const form = new FormData();
    form.append("image", item.file, item.file.name);
    try {
        item.quality = await api("/check-image", { method: "POST", body: form });
        item.qualityState = item.quality.status === "PASS" ? "pass" : "fail";
    } catch (error) {
        item.quality = error.data || { status: "FAIL", reason: error.message };
        item.qualityState = "fail";
    }
}

function qualitySuggestion(quality) {
    const reason = String(quality?.reason || "").toLowerCase();
    if (reason.includes("no faces")) return "Center one unobstructed face in the frame.";
    if (reason.includes("multiple")) return "Keep only the enrolled person in view.";
    if (reason.includes("blurry")) return "Hold still, clean the lens, and use brighter light.";
    if (reason.includes("dark")) return "Move toward soft, even front lighting.";
    if (reason.includes("bright")) return "Reduce backlight and direct glare.";
    if (reason.includes("small")) return "Move closer until the face fills more of the frame.";
    if (reason.includes("landmark")) return "Face the camera directly with eyes and nose visible.";
    if (reason.includes("alignment")) return "Use a straight-on pose with the full face visible.";
    return quality?.status === "PASS" ? "Ready for final backend validation." : "Retake with one centered, well-lit face.";
}

async function addEnrollmentFiles(files) {
    const remaining = state.enroll.count - state.enroll.items.length;
    const candidates = Array.from(files).slice(0, Math.max(0, remaining));
    if (!candidates.length) {
        toast(`The selected ${state.enroll.count}-image set is already full.`, "error");
        return;
    }
    for (const file of candidates) {
        if (!validImage(file)) {
            toast(`${file.name || "Selected file"} is not a supported JPG or PNG image.`, "error");
            continue;
        }
        const item = await makeImageItem(file);
        if (state.enroll.items.some((existing) => existing.fingerprint === item.fingerprint)) {
            releaseItem(item);
            toast("An exact duplicate image was not added. Capture a distinct frame.", "error");
            continue;
        }
        state.enroll.items.push(item);
        renderEnrollSlots();
        await checkQuality(item);
        renderEnrollSlots();
    }
}

function renderEnrollSlots() {
    const container = $("#enroll-slots");
    if (!container) return;
    const slots = [];
    for (let index = 0; index < state.enroll.count; index += 1) {
        const item = state.enroll.items[index];
        if (!item) {
            slots.push(`<button type="button" class="capture-slot empty" data-empty-slot="${index}" aria-label="Add photograph ${index + 1}"><span>+${index + 1}</span></button>`);
            continue;
        }
        const quality = item.quality;
        const label = item.qualityState === "checking" ? "Checking" : (quality?.status || "Unavailable");
        const detail = quality ? `${quality.reason}. ${qualitySuggestion(quality)}` : "Running quality assessment";
        slots.push(`<div class="capture-slot"><img src="${escapeHtml(item.url)}" alt="Enrollment photograph ${index + 1}"><span class="slot-detail" title="${escapeHtml(detail)}">${escapeHtml(detail)}</span><div class="slot-overlay"><span class="quality-mini ${escapeHtml(item.qualityState)}">${escapeHtml(label)}</span><button type="button" class="slot-remove" data-remove-enroll="${index}" aria-label="Remove photograph ${index + 1}">×</button></div></div>`);
    }
    container.innerHTML = slots.join("");
    $("#enroll-count-label").textContent = `Selected ${state.enroll.items.length} / ${state.enroll.count}`;
    const ready = state.enroll.items.length === state.enroll.count
        && state.enroll.count >= 3
        && state.enroll.items.every((item) => item.qualityState !== "checking");
    $("#enroll-submit").disabled = !ready;
}

function setEnrollmentCount(count) {
    if (state.enroll.items.length > count) {
        const confirmed = window.confirm(`Changing to ${count} photographs will remove ${state.enroll.items.length - count} selected image(s). Continue?`);
        if (!confirmed) return;
        state.enroll.items.splice(count).forEach(releaseItem);
    }
    state.enroll.count = count;
    $$("#enroll-count-selector button").forEach((button) => button.classList.toggle("active", Number(button.dataset.count) === count));
    renderEnrollSlots();
}

function clearEnrollment() {
    state.enroll.items.forEach(releaseItem);
    state.enroll.items = [];
    $("#enroll-file-input").value = "";
    setMessage($("#enroll-message"));
    renderEnrollSlots();
}

async function submitEnrollment(event) {
    event.preventDefault();
    const message = $("#enroll-message");
    const userId = $("#enroll-user-id").value.trim();
    if (!userId) {
        setMessage(message, "Enter an identity ID.", "error");
        return;
    }
    if (state.enroll.items.length !== state.enroll.count) {
        setMessage(message, `Select exactly ${state.enroll.count} distinct images.`, "error");
        return;
    }
    const button = $("#enroll-submit");
    button.disabled = true;
    button.textContent = "Creating template…";
    setMessage(message, "Final quality, alignment, and embedding checks are running.", "info");
    const form = new FormData();
    form.append("user_id", userId);
    state.enroll.items.forEach((item) => form.append("images", item.file, item.file.name));
    try {
        const result = await api("/enroll", { method: "POST", body: form });
        renderEnrollmentResult(result, true);
        clearEnrollment();
        $("#enroll-user-id").value = "";
        setMessage(message, "Enrollment completed and a compatible template was generated.", "success");
        await refreshDashboard();
    } catch (error) {
        renderEnrollmentResult(error.data || { reason: error.message }, false);
        setMessage(message, humanReason(error.data?.reason || error.message), "error");
    } finally {
        button.textContent = "Create biometric template";
        renderEnrollSlots();
    }
}

function renderEnrollmentResult(result, success) {
    const container = $("#enroll-result");
    container.className = `result-panel ${success ? "success" : "error"}`;
    const reason = success ? "Template created under the active model contract." : humanReason(result.reason || result.detail);
    const perImage = Array.isArray(result.per_image_quality) ? result.per_image_quality : [];
    container.innerHTML = `<div class="result-header"><span>${success ? "✓" : "!"}</span><div><h3>${success ? "Enrollment complete" : "Enrollment not completed"}</h3><p>${escapeHtml(reason)}</p></div></div>
        <div class="metric-row">
            <div class="metric-box"><small>Images received</small><strong>${escapeHtml(result.images_received ?? "—")}</strong></div>
            <div class="metric-box"><small>Images used</small><strong>${escapeHtml(result.images_used ?? "—")}</strong></div>
            <div class="metric-box"><small>Average quality</small><strong>${escapeHtml(result.average_quality ?? "—")}</strong></div>
            <div class="metric-box"><small>Template</small><strong>${result.template_generated ? "Generated" : "Not generated"}</strong></div>
        </div>
        ${success ? `<p class="calibration-note">Model: ${escapeHtml(result.embedding_model)} · ${escapeHtml(result.embedding_dimension)}-D · ${escapeHtml(result.embedding_pipeline_version)}</p>` : ""}
        ${perImage.length ? `<p class="calibration-note">${perImage.map((item, index) => `Image ${index + 1}: ${escapeHtml(item.status)} — ${escapeHtml(item.reason)}`).join("<br>")}</p>` : ""}`;
    container.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function setVerificationFile(file) {
    if (!validImage(file)) {
        toast("Select a JPG or PNG image.", "error");
        return;
    }
    releaseItem(state.verify.item);
    state.verify.item = await makeImageItem(file);
    renderVerifyPreview();
    await checkQuality(state.verify.item);
    renderVerifyPreview();
}

function renderVerifyPreview() {
    const container = $("#verify-preview");
    if (!container) return;
    const item = state.verify.item;
    if (!item) {
        container.className = "verify-preview empty";
        container.innerHTML = "<div><p>No image selected</p><small>Your image preview and quality status will appear here.</small></div>";
        $("#verify-submit").disabled = true;
        return;
    }
    const q = item.quality;
    container.className = "verify-preview";
    container.innerHTML = `<img src="${escapeHtml(item.url)}" alt="Selected verification image">
        <div class="preview-quality">
            <span><small>Status</small>${escapeHtml(item.qualityState === "checking" ? "Checking…" : q?.status || "Unavailable")}</span>
            <span><small>Sharpness</small>${escapeHtml(formatNumber(q?.blur_score, 1))}</span>
            <span><small>Brightness</small>${escapeHtml(formatNumber(q?.brightness_score, 1))}</span>
            <span><small>Faces</small>${escapeHtml(q?.face_count ?? "—")}</span>
        </div>`;
    $("#verify-submit").disabled = item.qualityState === "checking";
    if (item.qualityState === "fail") {
        setMessage($("#verify-message"), `${q?.reason || "Quality check failed"}. ${qualitySuggestion(q)}`, "warning");
    } else if (item.qualityState === "pass") {
        setMessage($("#verify-message"), `Quality precheck passed (${q.quality_score}/100). Final verification remains authoritative.`, "success");
    } else {
        setMessage($("#verify-message"), "Running the backend quality precheck…", "info");
    }
}

async function submitVerification() {
    const item = state.verify.item;
    if (!item) return;
    const button = $("#verify-submit");
    button.disabled = true;
    button.textContent = "Evaluating identity…";
    const form = new FormData();
    form.append("image", item.file, item.file.name);
    try {
        const result = await api("/verify", { method: "POST", body: form });
        renderVerificationResult(result);
        await refreshActivity();
    } catch (error) {
        renderVerificationError(error.data || { detail: error.message });
    } finally {
        button.textContent = "Run secure verification";
        button.disabled = false;
    }
}

function renderVerificationResult(result) {
    const container = $("#verify-result");
    const decision = result.authentication_decision || "NO_MATCH";
    const tone = decision === "MATCH" ? "match" : decision === "UNKNOWN" ? "unknown" : "no-match";
    const title = decision === "MATCH" ? "Access granted" : decision === "UNKNOWN" ? "Decision withheld" : "Access denied";
    const similarity = result.top1_similarity;
    const scoreValue = Number.isFinite(Number(similarity)) ? Math.max(0, Math.min(1, Number(similarity))) : 0;
    const matchedIdentity = decision === "MATCH" && result.best_match?.user_id
        ? `<div class="identity-result"><small>Authenticated identity</small><strong>${escapeHtml(result.best_match.user_id)}</strong></div>`
        : "";
    container.className = `surface panel decision-result ${tone}`;
    container.innerHTML = `<div class="decision-mark">${decision === "MATCH" ? "✓" : decision === "UNKNOWN" ? "?" : "×"}</div>
        <p class="eyebrow">${escapeHtml(decision)}</p><h3>${title}</h3>
        <p class="decision-reason">${escapeHtml(humanReason(result.authentication_reason))}</p>
        ${matchedIdentity}
        <div><div class="score-labels"><span>Similarity ${escapeHtml(formatNumber(similarity, 4))}</span><span>Threshold ${escapeHtml(formatNumber(result.threshold, 2))}</span></div><progress class="score-bar" max="1" value="${scoreValue}" aria-label="Similarity score">${scoreValue}</progress></div>
        <div class="result-metrics">
            <div><small>Margin</small><strong>${result.margin_available ? escapeHtml(formatNumber(result.margin_score, 4)) : "Unavailable"} · ${escapeHtml(result.margin_status)}</strong></div>
            <div><small>Evidence confidence</small><strong>${escapeHtml(formatNumber(result.confidence_score, 4))} · ${escapeHtml(result.confidence_level)}</strong></div>
            <div><small>Quality</small><strong>${escapeHtml(result.quality_score ?? "Unavailable")} · ${escapeHtml(result.quality_status)}</strong></div>
            <div><small>Processing</small><strong>${escapeHtml(formatNumber(result.latency_ms, 1))} ms</strong></div>
        </div>
        ${!result.margin_available && result.margin_reason ? `<p class="calibration-note">${escapeHtml(result.margin_reason)}</p>` : ""}
        <p class="calibration-note">The confidence value is a deterministic evidence score, not a calibrated probability.</p>`;
}

function renderVerificationError(result) {
    const container = $("#verify-result");
    const reason = result.quality_reason || result.detail || result.reason || "Verification failed";
    container.className = "surface panel decision-result error";
    container.innerHTML = `<div class="decision-mark">!</div><p class="eyebrow">Request rejected</p><h3>Verification not completed</h3><p class="decision-reason">${escapeHtml(reason)}</p>
        <div class="privacy-callout"><strong>Try another capture</strong><p>${escapeHtml(qualitySuggestion({ reason, status: "FAIL" }))}</p></div>
        ${result.quality_score != null ? `<div class="result-metrics"><div><small>Quality score</small><strong>${escapeHtml(result.quality_score)}</strong></div><div><small>Quality status</small><strong>${escapeHtml(result.quality_status || "FAIL")}</strong></div></div>` : ""}`;
}

function openCamera(target) {
    state.camera.target = target;
    state.camera.facingMode = "user";
    $("#camera-modal").classList.remove("hidden");
    $("#camera-error").classList.add("hidden");
    $("#camera-title").textContent = target === "enroll" ? "Capture enrollment photo" : "Capture verification photo";
    $("#camera-open").classList.remove("hidden");
    $("#camera-open").focus();
}

function cameraErrorMessage(error) {
    if (!window.isSecureContext) return "Camera access requires localhost or a secure HTTPS origin.";
    if (error?.name === "NotAllowedError" || error?.name === "SecurityError") return "Camera permission was denied. Allow access in the browser site controls and try again.";
    if (error?.name === "NotFoundError" || error?.name === "DevicesNotFoundError") return "No compatible camera is available on this device.";
    if (error?.name === "NotReadableError" || error?.name === "TrackStartError") return "The camera is unavailable or already in use by another application.";
    if (error?.name === "OverconstrainedError") return "The selected camera cannot satisfy the requested capture settings.";
    return "The camera could not be started. Check browser permissions and device availability.";
}

async function startCamera() {
    const errorBox = $("#camera-error");
    setMessage(errorBox);
    if (!navigator.mediaDevices?.getUserMedia) {
        setMessage(errorBox, window.isSecureContext ? "This browser does not support camera capture." : "Camera access requires localhost or HTTPS.", "error");
        return;
    }
    stopCameraTracks();
    try {
        const stream = await navigator.mediaDevices.getUserMedia({
            audio: false,
            video: { facingMode: { ideal: state.camera.facingMode }, width: { ideal: 1280 }, height: { ideal: 720 } },
        });
        state.camera.stream = stream;
        const video = $("#camera-video");
        video.srcObject = stream;
        await video.play();
        $(".camera-stage").classList.add("live");
        $("#camera-idle").classList.add("hidden");
        $("#camera-open").classList.add("hidden");
        $("#camera-capture").classList.remove("hidden");
        $("#camera-stop").classList.remove("hidden");
        const devices = await navigator.mediaDevices.enumerateDevices();
        $("#camera-switch").classList.toggle("hidden", devices.filter((item) => item.kind === "videoinput").length < 2);
    } catch (error) {
        setMessage(errorBox, cameraErrorMessage(error), "error");
        stopCameraTracks();
    }
}

function stopCameraTracks() {
    if (state.camera.stream) {
        state.camera.stream.getTracks().forEach((track) => track.stop());
        state.camera.stream = null;
    }
    const video = $("#camera-video");
    if (video) video.srcObject = null;
    $(".camera-stage")?.classList.remove("live");
    $("#camera-idle")?.classList.remove("hidden");
    $("#camera-open")?.classList.remove("hidden");
    $("#camera-capture")?.classList.add("hidden");
    $("#camera-stop")?.classList.add("hidden");
    $("#camera-switch")?.classList.add("hidden");
}

function closeCamera() {
    stopCameraTracks();
    $("#camera-modal")?.classList.add("hidden");
    state.camera.target = null;
}

async function capturePhoto() {
    if (!state.camera.stream || state.camera.busy) return;
    const video = $("#camera-video");
    if (!video.videoWidth || !video.videoHeight) {
        setMessage($("#camera-error"), "The camera frame is not ready. Wait a moment and try again.", "error");
        return;
    }
    state.camera.busy = true;
    $("#camera-capture").disabled = true;
    const canvas = $("#camera-canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
    try {
        const blob = await new Promise((resolve, reject) => canvas.toBlob((value) => value ? resolve(value) : reject(new Error("Capture failed")), "image/jpeg", 0.95));
        const file = new File([blob], `camera-${Date.now()}.jpg`, { type: "image/jpeg", lastModified: Date.now() });
        if (state.camera.target === "enroll") {
            await addEnrollmentFiles([file]);
            if (state.enroll.items.length >= state.enroll.count) closeCamera();
            else toast(`Captured ${state.enroll.items.length} of ${state.enroll.count}.`, "success");
        } else {
            await setVerificationFile(file);
            closeCamera();
        }
    } catch (error) {
        setMessage($("#camera-error"), "The browser could not capture this frame. Try again.", "error");
    } finally {
        state.camera.busy = false;
        $("#camera-capture").disabled = false;
    }
}

async function switchCamera() {
    state.camera.facingMode = state.camera.facingMode === "user" ? "environment" : "user";
    await startCamera();
}

function bindEvents() {
    $("#login-form").addEventListener("submit", handleLogin);
    $("#toggle-password").addEventListener("click", () => {
        const input = $("#login-password");
        const show = input.type === "password";
        input.type = show ? "text" : "password";
        $("#toggle-password").textContent = show ? "Hide" : "Show";
        $("#toggle-password").setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
    $("#forgot-password").addEventListener("click", () => $("#recovery-dialog").showModal());
    $("#recovery-close").addEventListener("click", () => $("#recovery-dialog").close());
    $("#logout-button").addEventListener("click", logout);
    $("#menu-button").addEventListener("click", () => $("#sidebar").classList.contains("open") ? closeSidebar() : openSidebar());
    $("#sidebar-scrim").addEventListener("click", closeSidebar);

    document.addEventListener("click", (event) => {
        const navigation = event.target.closest("[data-view], [data-go]");
        if (navigation) navigate(navigation.dataset.view || navigation.dataset.go);
        const remove = event.target.closest("[data-remove-enroll]");
        if (remove) {
            const index = Number(remove.dataset.removeEnroll);
            releaseItem(state.enroll.items[index]);
            state.enroll.items.splice(index, 1);
            renderEnrollSlots();
        }
        if (event.target.closest("[data-empty-slot]")) $("#enroll-file-input").click();
        const deleteButton = event.target.closest("[data-delete-user]");
        if (deleteButton) deleteIdentity(deleteButton.dataset.deleteUser);
    });

    $("#enroll-count-selector").addEventListener("click", (event) => {
        const button = event.target.closest("[data-count]");
        if (button) setEnrollmentCount(Number(button.dataset.count));
    });
    $("#enroll-upload-trigger").addEventListener("click", () => $("#enroll-file-input").click());
    $("#enroll-camera-trigger").addEventListener("click", () => openCamera("enroll"));
    $("#enroll-file-input").addEventListener("change", (event) => addEnrollmentFiles(event.target.files));
    $("#clear-enroll-images").addEventListener("click", clearEnrollment);
    $("#enroll-form").addEventListener("submit", submitEnrollment);

    $("#verify-upload-trigger").addEventListener("click", () => $("#verify-file-input").click());
    $("#verify-camera-trigger").addEventListener("click", () => openCamera("verify"));
    $("#verify-file-input").addEventListener("change", (event) => {
        const [file] = event.target.files;
        if (file) setVerificationFile(file);
    });
    $("#verify-submit").addEventListener("click", submitVerification);
    $("#refresh-users").addEventListener("click", refreshUsers);
    $("#refresh-activity").addEventListener("click", refreshActivity);

    $("#camera-open").addEventListener("click", startCamera);
    $("#camera-close").addEventListener("click", closeCamera);
    $("#camera-stop").addEventListener("click", stopCameraTracks);
    $("#camera-capture").addEventListener("click", capturePhoto);
    $("#camera-switch").addEventListener("click", switchCamera);
    $("#camera-modal").addEventListener("click", (event) => { if (event.target === $("#camera-modal")) closeCamera(); });

    window.addEventListener("beforeunload", stopCameraTracks);
    document.addEventListener("visibilitychange", () => { if (document.hidden) stopCameraTracks(); });
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && !$("#camera-modal").classList.contains("hidden")) closeCamera();
    });
}

document.addEventListener("DOMContentLoaded", () => {
    bindEvents();
    renderEnrollSlots();
    renderVerifyPreview();
    checkSession();
});
