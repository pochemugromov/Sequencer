let appState = null;
let selectedTrackIndex = 0;
let selectedStepIndex = 0;
let pollTimer = null;
let debounceTimers = {};
let errorTimer = null;
let randomizationOpen = false;
let audioContext = null;
let masterGain = null;
let delayNode = null;
let delayFeedback = null;
let sampleBuffers = new Map();
let loadingSamples = new Map();
let lastBrowserStep = null;

const STEP_COUNT = 16;
const DEFAULT_STEP = {
    enabled: false,
    pitch: 60,
    velocity: 100,
    pan: 0,
    delay_mix: 0,
};

const PARAM_CONFIG = {
    pitch: { label: "Pitch", min: 0, max: 127, step: 1, endpoint: "pitch", bodyKey: "pitch", decimals: 0 },
    velocity: { label: "Velocity", min: 0, max: 127, step: 1, endpoint: "velocity", bodyKey: "velocity", decimals: 0 },
    pan: { label: "Pan", min: -1, max: 1, step: 0.01, endpoint: "pan", bodyKey: "pan", decimals: 2 },
    delay_mix: { label: "Delay Mix", min: 0, max: 1, step: 0.01, endpoint: "delay-mix", bodyKey: "delay_mix", decimals: 2 },
};

const FALLBACK_TRACKS = [
    { name: "Kick", short: "K" },
    { name: "Snare", short: "S" },
    { name: "Hi-Hat", short: "H" },
    { name: "Crash", short: "C" },
];
let trackMetadata = [...FALLBACK_TRACKS];
let trackUnlocked = trackMetadata.map(() => true);

function init() {
    document.getElementById("playButton").addEventListener("click", play);
    document.getElementById("pauseButton").addEventListener("click", pause);
    document.getElementById("stopButton").addEventListener("click", stop);
    const bpmInput = document.getElementById("bpmInput");
    bpmInput.disabled = false;
    bpmInput.removeAttribute("title");
    bpmInput.addEventListener("input", (event) => {
        const value = Number(event.target.value);
        debounce("bpm", () => updateBpm(value), 260);
    });
    bpmInput.addEventListener("change", (event) => {
        cancelDebounce("bpm");
        updateBpm(Number(event.target.value));
    });
    fetchState().finally(startPolling);
}

async function fetchState() {
    try {
        const response = await fetch("/state", { cache: "no-store" });
        if (!response.ok) {
            throw new Error(`GET /state failed: ${response.status}`);
        }
        appState = normalizeState(await response.json());
        handleBrowserPlaybackTick();
        clearError();
        render();
    } catch (error) {
        showError("Backend is unavailable. Check that Flask is running.");
        render();
    }
}

function normalizeState(state) {
    if (Array.isArray(state.track_meta)) {
        trackMetadata = state.track_meta.map((track, index) => ({
            id: track.id ?? index,
            name: track.name || FALLBACK_TRACKS[index]?.name || `Track ${index + 1}`,
            short: track.short || FALLBACK_TRACKS[index]?.short || String(index + 1),
            sample: track.sample || "",
            csound_table: track.csound_table,
            osc_instrument: track.osc_instrument,
        }));
        syncTrackUnlockState();
    }
    if (Array.isArray(state.tracks)) {
        return state;
    }
    return {
        bpm: state.bpm,
        transport: state.playing ? "playing" : "stopped",
        current_step: state.current_step || 0,
        tracks: [state.steps || []],
    };
}

function syncTrackUnlockState() {
    while (trackUnlocked.length < trackMetadata.length) {
        trackUnlocked.push(true);
    }
    if (trackUnlocked.length > trackMetadata.length) {
        trackUnlocked = trackUnlocked.slice(0, trackMetadata.length);
    }
}

function startPolling() {
    stopPolling();
    const delay = appState && appState.transport === "playing" ? 150 : 750;
    pollTimer = window.setTimeout(async () => {
        await fetchState();
        startPolling();
    }, delay);
}

function stopPolling() {
    if (pollTimer !== null) {
        window.clearTimeout(pollTimer);
        pollTimer = null;
    }
}

function render() {
    renderTransport();
    renderGrid();
    renderInspector();
}

function renderTransport() {
    const statusPill = document.getElementById("statusPill");
    const transport = appState ? appState.transport : "loading";
    const status = transport.charAt(0).toUpperCase() + transport.slice(1);
    const bpm = appState ? appState.bpm : "--";
    const currentStep = appState ? appState.current_step + 1 : "--";
    const bpmInput = document.getElementById("bpmInput");

    document.getElementById("transportStatus").textContent = status;
    document.getElementById("bpmDisplay").textContent = bpm;
    document.getElementById("currentStepDisplay").textContent = currentStep;
    if (document.activeElement !== bpmInput) {
        bpmInput.value = appState ? appState.bpm : 120;
    }
    statusPill.classList.toggle("is-playing", transport === "playing");
    statusPill.classList.toggle("is-paused", transport === "paused");
}

function renderGrid() {
    const loading = document.getElementById("loadingState");
    const grid = document.getElementById("sequencerGrid");
    if (!appState) {
        loading.style.display = "block";
        grid.innerHTML = "";
        return;
    }

    loading.style.display = "none";
    grid.innerHTML = "";

    getTrackMetadata().forEach((track, trackIndex) => {
        const steps = getTrack(trackIndex);
        const isUnlocked = trackUnlocked[trackIndex];
        const row = document.createElement("div");
        row.className = `track-row${isUnlocked ? "" : " is-locked"}`;

        const label = document.createElement("div");
        label.className = "track-label";
        const activeCount = steps.filter((step) => step.enabled).length;
        if (!isUnlocked) {
            label.classList.add("is-off");
        }
        label.innerHTML = `
            <button class="track-power" type="button" title="${isUnlocked ? "Lock" : "Unlock"} ${track.name} track" aria-label="${isUnlocked ? "Lock" : "Unlock"} ${track.name} track" aria-pressed="${isUnlocked}">
                ${powerIcon()}
            </button>
            <span>${track.name}</span>
            <small>${trackStatusText(track, activeCount, isUnlocked)}</small>
        `;
        label.querySelector(".track-power").addEventListener("click", () => toggleTrack(trackIndex));
        row.appendChild(label);

        for (let index = 0; index < STEP_COUNT; index += 1) {
            if (index > 0 && index % 4 === 0) {
                const spacer = document.createElement("div");
                spacer.className = "step-group-spacer";
                spacer.setAttribute("aria-hidden", "true");
                row.appendChild(spacer);
            }
            const step = steps[index] || {};
            const cell = document.createElement("button");
            cell.type = "button";
            cell.className = "step-cell";
            cell.textContent = String(index + 1);
            cell.setAttribute("aria-label", `${track.name} step ${index + 1}`);
            cell.setAttribute("aria-pressed", String(Boolean(step.enabled)));
            if (step.enabled) {
                cell.classList.add("is-on");
            }
            if (trackIndex === selectedTrackIndex && index === selectedStepIndex) {
                cell.classList.add("is-selected");
            }
            if (appState.transport === "playing" && index === appState.current_step) {
                cell.classList.add("is-current");
            }
            if (isUnlocked) {
                cell.addEventListener("click", () => toggleStep(trackIndex, index));
            } else {
                cell.disabled = true;
            }
            row.appendChild(cell);
        }
        grid.appendChild(row);
    });
}

function renderInspector() {
    const inspector = document.getElementById("inspector");
    const step = getSelectedStep();
    if (!appState || !step) {
        inspector.innerHTML = '<p class="inspector-empty">Loading sequencer state...</p>';
        return;
    }
    if (inspector.contains(document.activeElement) && document.activeElement.matches("input")) {
        return;
    }

    const track = getTrackMetadata()[selectedTrackIndex];
    inspector.innerHTML = `
        <div class="step-title">
            <div>
                <span class="muted">${track.name} - ${track.sample || "Browser audio"}</span>
                <strong>${selectedStepIndex + 1}</strong>
            </div>
            <label class="switch" title="Enable step">
                <input id="enabledToggle" type="checkbox" ${step.enabled ? "checked" : ""}>
                <span></span>
            </label>
        </div>
        <div class="inspector-actions">
            <button class="secondary-button preview-action" id="previewStepButton" type="button">Preview sound</button>
            <button class="secondary-button" id="resetStepButton" type="button">Reset step</button>
            <button class="secondary-button danger-action" id="resetTrackButton" type="button">Reset ALL</button>
        </div>
        <div class="control-stack" id="paramControls"></div>
        <div id="randomization"></div>
    `;

    document.getElementById("enabledToggle").addEventListener("change", (event) => {
        setStepEnabled(selectedTrackIndex, selectedStepIndex, event.target.checked);
    });
    document.getElementById("previewStepButton").addEventListener("click", () => {
        previewStep(selectedTrackIndex, selectedStepIndex);
    });
    document.getElementById("resetStepButton").addEventListener("click", () => {
        resetStep(selectedTrackIndex, selectedStepIndex);
    });
    document.getElementById("resetTrackButton").addEventListener("click", () => {
        resetTrack(selectedTrackIndex);
    });

    const controls = document.getElementById("paramControls");
    Object.entries(PARAM_CONFIG).forEach(([param, config]) => {
        const control = document.createElement("div");
        control.className = "control";
        const value = Number(step[param]);
        const displayValue = formatValue(value, config);
        control.innerHTML = `
            <div class="control-head">
                <span class="control-label">${config.label}</span>
                <span class="control-value" data-value-for="${param}">${displayValue}</span>
            </div>
            <div class="control-inputs">
                <input type="range" min="${config.min}" max="${config.max}" step="${config.step}" value="${value}" data-param="${param}">
                <input class="number-input" type="number" min="${config.min}" max="${config.max}" step="${config.step}" value="${displayValue}" data-param="${param}">
            </div>
        `;
        controls.appendChild(control);
    });

    controls.querySelectorAll("input[data-param]").forEach((input) => {
        input.addEventListener("input", (event) => {
            const param = event.target.dataset.param;
            const value = coerceParamValue(param, event.target.value);
            syncParamInputs(param, value);
            debounce(`param:${selectedTrackIndex}:${selectedStepIndex}:${param}`, () => {
                updateStepParam(selectedTrackIndex, selectedStepIndex, param, value);
            }, 220);
        });
        input.addEventListener("change", (event) => {
            const param = event.target.dataset.param;
            const value = coerceParamValue(param, event.target.value);
            cancelDebounce(`param:${selectedTrackIndex}:${selectedStepIndex}:${param}`);
            updateStepParam(selectedTrackIndex, selectedStepIndex, param, value);
        });
    });

    renderRandomization();
}

function renderRandomization() {
    const container = document.getElementById("randomization");
    const step = getSelectedStep();
    if (!container || !step) {
        return;
    }
    const rows = Object.keys(PARAM_CONFIG).map((param) => {
        const randomize = step.randomize && step.randomize[param] ? step.randomize[param] : { enabled: false };
        return `
            <div class="switch-row">
                <span class="toggle-label">${PARAM_CONFIG[param].label}</span>
                <label class="switch" title="Randomize ${PARAM_CONFIG[param].label}">
                    <input type="checkbox" data-random-param="${param}" ${randomize.enabled ? "checked" : ""}>
                    <span></span>
                </label>
            </div>
        `;
    }).join("");

    container.innerHTML = `
        <details class="random-panel" ${randomizationOpen ? "open" : ""}>
            <summary>Randomization</summary>
            <div class="random-list">${rows}</div>
        </details>
    `;

    const details = container.querySelector(".random-panel");
    details.addEventListener("toggle", () => {
        randomizationOpen = details.open;
    });

    container.querySelectorAll("input[data-random-param]").forEach((input) => {
        input.addEventListener("change", (event) => {
            updateRandomize(selectedTrackIndex, selectedStepIndex, event.target.dataset.randomParam, event.target.checked);
        });
    });
}

async function postJson(url, body) {
    const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(data.error || `Request failed: ${response.status}`);
    }
    return data;
}

async function play() {
    try {
        await unlockAudio();
        await postJson("/play", {});
        lastBrowserStep = null;
        await fetchState();
        startPolling();
    } catch (error) {
        showError(error.message);
    }
}

async function pause() {
    try {
        await postJson("/pause", {});
        lastBrowserStep = null;
        await fetchState();
        startPolling();
    } catch (error) {
        showError(error.message);
    }
}

async function stop() {
    try {
        await postJson("/stop", {});
        lastBrowserStep = null;
        await fetchState();
        startPolling();
    } catch (error) {
        showError(error.message);
    }
}

async function updateBpm(value) {
    if (!Number.isFinite(value) || value <= 0) {
        showError("BPM must be a positive number.");
        return;
    }
    try {
        await postJson("/bpm", { bpm: value });
        if (appState) {
            appState.bpm = value;
        }
        clearError();
        renderTransport();
    } catch (error) {
        showError(error.message);
        await fetchState();
    }
}

async function toggleStep(trackIndex, stepIndex) {
    selectedTrackIndex = trackIndex;
    selectedStepIndex = stepIndex;
    const step = getStep(trackIndex, stepIndex);
    await setStepEnabled(trackIndex, stepIndex, !step.enabled);
}

async function toggleTrack(trackIndex) {
    selectedTrackIndex = trackIndex;
    const shouldUnlock = !trackUnlocked[trackIndex];
    if (shouldUnlock) {
        trackUnlocked[trackIndex] = true;
        clearError();
        render();
        return;
    }

    try {
        await Promise.all(getTrack(trackIndex).map((_step, stepIndex) => {
            return postJson(`/track/${trackIndex}/step/${stepIndex}/enabled`, { enabled: false });
        }));
        getTrack(trackIndex).forEach((step) => {
            step.enabled = false;
        });
        trackUnlocked[trackIndex] = false;
        clearError();
        render();
    } catch (error) {
        showError(error.message);
        await fetchState();
    }
}

async function setStepEnabled(trackIndex, stepIndex, enabled) {
    try {
        await postJson(`/track/${trackIndex}/step/${stepIndex}/enabled`, { enabled });
        getStep(trackIndex, stepIndex).enabled = enabled;
        clearError();
        render();
    } catch (error) {
        showError(error.message);
        await fetchState();
    }
}

async function updateStepParam(trackIndex, stepIndex, param, value) {
    const config = PARAM_CONFIG[param];
    if (!config) {
        return;
    }
    const clamped = clamp(value, config.min, config.max);
    const bodyValue = config.decimals === 0 ? Math.round(clamped) : clamped;
    try {
        await postJson(`/track/${trackIndex}/step/${stepIndex}/${config.endpoint}`, { [config.bodyKey]: bodyValue });
        getStep(trackIndex, stepIndex)[param] = bodyValue;
        clearError();
        renderGrid();
    } catch (error) {
        showError(error.message);
        await fetchState();
    }
}

async function updateRandomize(trackIndex, stepIndex, param, enabled) {
    try {
        await postJson(`/track/${trackIndex}/step/${stepIndex}/randomize`, { param, enabled });
        getStep(trackIndex, stepIndex).randomize[param].enabled = enabled;
        clearError();
    } catch (error) {
        showError(error.message);
        await fetchState();
    }
}

async function resetStep(trackIndex, stepIndex) {
    try {
        await Promise.all([
            postJson(`/track/${trackIndex}/step/${stepIndex}/enabled`, { enabled: DEFAULT_STEP.enabled }),
            postJson(`/track/${trackIndex}/step/${stepIndex}/pitch`, { pitch: DEFAULT_STEP.pitch }),
            postJson(`/track/${trackIndex}/step/${stepIndex}/velocity`, { velocity: DEFAULT_STEP.velocity }),
            postJson(`/track/${trackIndex}/step/${stepIndex}/pan`, { pan: DEFAULT_STEP.pan }),
            postJson(`/track/${trackIndex}/step/${stepIndex}/delay-mix`, { delay_mix: DEFAULT_STEP.delay_mix }),
            ...Object.keys(PARAM_CONFIG).map((param) => {
                return postJson(`/track/${trackIndex}/step/${stepIndex}/randomize`, { param, enabled: false });
            }),
        ]);
        await fetchState();
        clearError();
    } catch (error) {
        showError(error.message);
        await fetchState();
    }
}

async function resetTrack(trackIndex) {
    try {
        await postJson(`/track/${trackIndex}/reset`, {});
        selectedTrackIndex = trackIndex;
        selectedStepIndex = 0;
        await fetchState();
        clearError();
    } catch (error) {
        showError(error.message);
        await fetchState();
    }
}

async function previewStep(trackIndex, stepIndex) {
    try {
        await unlockAudio();
        await playBrowserStep(trackIndex, stepIndex);
        clearError();
    } catch (error) {
        showError(error.message);
    }
}

async function unlockAudio() {
    if (!audioContext) {
        const AudioContextClass = window.AudioContext || window.webkitAudioContext;
        if (!AudioContextClass) {
            throw new Error("Web Audio is not supported in this browser.");
        }
        audioContext = new AudioContextClass();
        masterGain = audioContext.createGain();
        masterGain.gain.value = 0.92;
        delayNode = audioContext.createDelay(1.0);
        delayNode.delayTime.value = 0.32;
        delayFeedback = audioContext.createGain();
        delayFeedback.gain.value = 0.42;
        delayNode.connect(delayFeedback);
        delayFeedback.connect(delayNode);
        delayNode.connect(masterGain);
        masterGain.connect(audioContext.destination);
    }
    if (audioContext.state === "suspended") {
        await audioContext.resume();
    }
    await loadAllSamples();
}

async function loadAllSamples() {
    await Promise.all(getTrackMetadata().map((track) => loadSample(track)));
}

async function loadSample(track) {
    if (!track || !track.sample || sampleBuffers.has(track.sample)) {
        return sampleBuffers.get(track?.sample);
    }
    if (loadingSamples.has(track.sample)) {
        return loadingSamples.get(track.sample);
    }
    const loadTask = fetch(`/samples/${encodeURIComponent(track.sample)}`, { cache: "force-cache" })
        .then((response) => {
            if (!response.ok) {
                throw new Error(`Could not load sample: ${track.sample}`);
            }
            return response.arrayBuffer();
        })
        .then((arrayBuffer) => audioContext.decodeAudioData(arrayBuffer))
        .then((buffer) => {
            sampleBuffers.set(track.sample, buffer);
            loadingSamples.delete(track.sample);
            return buffer;
        })
        .catch((error) => {
            loadingSamples.delete(track.sample);
            throw error;
        });
    loadingSamples.set(track.sample, loadTask);
    return loadTask;
}

function handleBrowserPlaybackTick() {
    if (!audioContext || !appState || appState.transport !== "playing") {
        return;
    }
    const stepIndex = appState.current_step;
    if (stepIndex === lastBrowserStep) {
        return;
    }
    lastBrowserStep = stepIndex;
    getTrackMetadata().forEach((_track, trackIndex) => {
        const step = getStep(trackIndex, stepIndex);
        if (step && step.enabled && trackUnlocked[trackIndex]) {
            playBrowserStep(trackIndex, stepIndex).catch((error) => showError(error.message));
        }
    });
}

async function playBrowserStep(trackIndex, stepIndex) {
    const track = getTrackMetadata()[trackIndex];
    const step = getStep(trackIndex, stepIndex);
    if (!track || !step) {
        return;
    }
    const buffer = await loadSample(track);
    if (!buffer) {
        return;
    }

    const source = audioContext.createBufferSource();
    const gain = audioContext.createGain();
    const wetGain = audioContext.createGain();
    const panner = audioContext.createStereoPanner ? audioContext.createStereoPanner() : null;
    const velocity = clamp(Number(step.velocity) || 0, 0, 127) / 127;
    const pan = clamp(Number(step.pan) || 0, -1, 1);
    const delayMix = clamp(Number(step.delay_mix) || 0, 0, 1);
    const pitch = Number(step.pitch) || 60;

    source.buffer = buffer;
    source.playbackRate.value = Math.pow(2, (pitch - 60) / 12);
    gain.gain.value = velocity;
    wetGain.gain.value = velocity * delayMix;

    source.connect(gain);
    source.connect(wetGain);
    wetGain.connect(delayNode);
    if (panner) {
        panner.pan.value = pan;
        gain.connect(panner);
        panner.connect(masterGain);
    } else {
        gain.connect(masterGain);
    }
    source.start();
}

function powerIcon() {
    return `
        <svg class="track-power-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <path d="M12 3.5v8" />
            <path d="M7.05 7.35a7 7 0 1 0 9.9 0" />
        </svg>
    `;
}

function getTrackMetadata() {
    return trackMetadata.length ? trackMetadata : FALLBACK_TRACKS;
}

function trackStatusText(track, activeCount, isUnlocked) {
    if (!isUnlocked) {
        return "locked";
    }
    const sample = track.sample ? track.sample.replace(".wav", "") : "Csound";
    const count = activeCount ? `${activeCount} active` : "ready";
    return `${sample} - ${count}`;
}

function getTrack(trackIndex) {
    return appState && appState.tracks && appState.tracks[trackIndex] ? appState.tracks[trackIndex] : [];
}

function getStep(trackIndex, stepIndex) {
    return getTrack(trackIndex)[stepIndex];
}

function getSelectedStep() {
    return getStep(selectedTrackIndex, selectedStepIndex);
}

function showError(message) {
    const toast = document.getElementById("errorToast");
    toast.textContent = message;
    toast.classList.add("is-visible");
    if (errorTimer !== null) {
        window.clearTimeout(errorTimer);
    }
    errorTimer = window.setTimeout(clearError, 4200);
}

function clearError() {
    const toast = document.getElementById("errorToast");
    toast.classList.remove("is-visible");
    if (errorTimer !== null) {
        window.clearTimeout(errorTimer);
        errorTimer = null;
    }
}

function debounce(key, fn, delay) {
    if (debounceTimers[key]) {
        window.clearTimeout(debounceTimers[key]);
    }
    debounceTimers[key] = window.setTimeout(() => {
        delete debounceTimers[key];
        fn();
    }, delay);
}

function cancelDebounce(key) {
    if (debounceTimers[key]) {
        window.clearTimeout(debounceTimers[key]);
        delete debounceTimers[key];
    }
}

function coerceParamValue(param, rawValue) {
    const config = PARAM_CONFIG[param];
    const parsed = config.decimals === 0 ? parseInt(rawValue, 10) : parseFloat(rawValue);
    if (Number.isNaN(parsed)) {
        return config.min;
    }
    const clamped = clamp(parsed, config.min, config.max);
    return config.decimals === 0 ? Math.round(clamped) : Number(clamped.toFixed(config.decimals));
}

function syncParamInputs(param, value) {
    const config = PARAM_CONFIG[param];
    const formatted = formatValue(value, config);
    document.querySelectorAll(`[data-param="${param}"]`).forEach((input) => {
        if (input !== document.activeElement) {
            input.value = formatted;
        }
    });
    const valueNode = document.querySelector(`[data-value-for="${param}"]`);
    if (valueNode) {
        valueNode.textContent = formatted;
    }
}

function formatValue(value, config) {
    return config.decimals === 0 ? String(Math.round(value)) : Number(value).toFixed(config.decimals);
}

function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
}

window.addEventListener("beforeunload", stopPolling);
document.addEventListener("DOMContentLoaded", init);
