"use strict";

const $ = (id) => document.getElementById(id);
const activityForm = $("activity-form");
const profileForm = $("profile-form");

let currentUser = null;
let busy = false;

const number = new Intl.NumberFormat("fr-FR", {
    maximumFractionDigits: 2
});

function format(value) {
    return value == null ? "--" : number.format(value);
}

function duration(minutes) {
    if (minutes == null) return "--";

    return `${Math.floor(minutes / 60)} h ${String(
        minutes % 60
    ).padStart(2, "0")}`;
}

function status(message, error = false) {
    $("status").textContent = message;
    $("status").classList.toggle("error", error);
}

function setBusy(value) {
    busy = value;

    profileForm.querySelector("button").disabled = value;

    $("user-id").disabled = value;

    $("export-button").disabled = value || currentUser === null;

    $("sync-button").disabled =
        value || currentUser === null;

    activityForm.querySelectorAll("input").forEach(input => {
        input.disabled = value || currentUser === null;
    });
}

async function api(path, options = {}) {
    const response = await fetch(`/api${path}`, {
        ...options,
        cache: "no-store",
        signal: AbortSignal.timeout(15000)
    });

    if (!response.ok) {
        const data = await response.json().catch(() => ({}));

        const detail = typeof data.detail === "string"
            ? data.detail
            : "Requête refusée ou service indisponible";

        throw new Error(`HTTP ${response.status}: ${detail}`);
    }

    return response.json();
}

function renderMetrics(event) {
    $("steps").textContent = format(event.steps);
    $("distance").textContent = format(event.distance_km);
    $("sleep").textContent = duration(event.sleep_minutes);
    $("heart").textContent = format(event.heart_rate_avg);
    $("weight").textContent = format(event.weight_kg);
    $("calories").textContent = format(event.calories);
}

function renderChart(events) {
    const chart = $("chart");
    chart.replaceChildren();

    const recent = events.slice(0, 7).reverse();

    const max = Math.max(
        10000,
        ...recent.map(event => event.steps || 0)
    );

    for (const event of recent) {
        const row = document.createElement("div");
        row.className = "chart-row";

        const date = document.createElement("span");
        date.textContent = new Date(
            event.created_at
        ).toLocaleDateString("fr-FR", {
            day: "2-digit",
            month: "2-digit"
        });

        const bar = document.createElement("progress");
        bar.max = max;
        bar.value = event.steps || 0;
        bar.setAttribute(
            "aria-label",
            `Activité du ${date.textContent}`
        );

        const value = document.createElement("span");
        value.textContent = format(event.steps);

        row.append(date, bar, value);
        chart.append(row);
    }
}

function renderHistory(events) {
    const tbody = $("history");
    tbody.replaceChildren();

    for (const event of events) {
        const row = document.createElement("tr");

        const values = [
            new Date(event.created_at)
                .toLocaleString("fr-FR"),
            format(event.steps),
            `${format(event.distance_km)} km`,
            duration(event.sleep_minutes),
            `${format(event.weight_kg)} kg`,
            `${format(event.heart_rate_avg)} bpm`
        ];

        for (const value of values) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.append(cell);
        }

        tbody.append(row);
    }
}

async function loadProfile(userId) {
    const [user, events] = await Promise.all([
        api(`/users/${userId}`),
        api(`/activities?user_id=${userId}&limit=30`)
    ]);

    currentUser = user;

    const name = user.full_name || "Utilisateur";

    $("greeting").textContent = `Bonjour, ${name}`;

    $("profile").textContent =
        `${user.email} | Utilisateur n° ${user.id}`;

    const latest = events[0] || {};

    renderMetrics(latest);
    renderChart(events);
    renderHistory(events);

    activityForm.reset();

    for (const input of activityForm.querySelectorAll("input")) {
        input.value = latest[input.name] ?? "";
    }
}

async function selectProfile(userId) {
    if (busy) return;

    currentUser = null;
    setBusy(true);
    status("Chargement du profil...");

    try {
        await loadProfile(userId);
        status("Profil chargé depuis PostgreSQL.");
    } catch (error) {
        $("greeting").textContent = "Profil indisponible";
        $("profile").textContent = "";
        renderMetrics({});
        renderChart([]);
        renderHistory([]);
        activityForm.reset();
        status(error.message, true);
    } finally {
        setBusy(false);
    }
}

profileForm.addEventListener("submit", (event) => {
    event.preventDefault();

    selectProfile(Number($("user-id").value));
});

activityForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (busy || !currentUser) return;

    const userId = currentUser.id;

    const payload = {
        user_id: userId
    };

    for (const input of activityForm.querySelectorAll("input")) {
        payload[input.name] = Number(input.value);
    }

    setBusy(true);
    status("Synchronisation des mesures...");

    try {
        await api("/activities", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });
    } catch (error) {
        status(
            `Enregistrement non confirmé : ${error.message}. ` +
            "Rechargez le profil avant de réessayer.",
            true
        );
        setBusy(false);
        return;
    }

    try {
        await loadProfile(userId);
        status("Mesures enregistrées avec succès dans PostgreSQL.");
    } catch (error) {
        status(
            "Mesures enregistrées, mais actualisation impossible. " +
            "Rechargez le profil.",
            true
        );
    } finally {
        setBusy(false);
    }
});

selectProfile(4821);


// Export des données personnelles fictives.

$("export-button").addEventListener("click", async () => {
    if (busy || !currentUser) return;

    const userId = currentUser.id;
    const message = $("export-status");

    setBusy(true);

    message.textContent =
        "Génération de votre export en cours...";

    try {
        const response = await fetch(
            `/api/users/${userId}/exports`,
            {
                method: "POST",
                cache: "no-store",
                signal: AbortSignal.timeout(60000)
            }
        );

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");
        link.href = url;
        link.download = `smartlife-${userId}.json`;

        document.body.append(link);
        link.click();
        link.remove();

        setTimeout(() => URL.revokeObjectURL(url), 1000);

        message.textContent =
            "Export enregistré dans MinIO. " +
            "Téléchargement lancé.";

    } catch (error) {
        message.textContent =
            `Échec de l'export : ${error.message}`;

    } finally {
        setBusy(false);
    }
});
