const tempCard = document.getElementById("tempCard");
const humidityCard = document.getElementById("humidityCard");
const lightCard = document.getElementById("lightCard");
const modeCard = document.getElementById("modeCard");

const ventStateCard = document.getElementById("ventStateCard");
const shadeStateCard = document.getElementById("shadeStateCard");
const waterCard = document.getElementById("waterCard");

const wTempCard = document.getElementById("wTempCard");
const wHumidCard = document.getElementById("wHumidCard");
const wCloudCard = document.getElementById("wCloudCard");
const wPrecipCard = document.getElementById("wPrecipCard");
const weatherSource = document.getElementById("weatherSource");

const modeSelect = document.getElementById("modeSelect");
const latInput = document.getElementById("latInput");
const lonInput = document.getElementById("lonInput");

const geolocateBtn = document.getElementById("geolocateBtn");
const recommendBtn = document.getElementById("recommendBtn");

const openVentBtn = document.getElementById("openVentBtn");
const closeVentBtn = document.getElementById("closeVentBtn");
const openShadeBtn = document.getElementById("openShadeBtn");
const closeShadeBtn = document.getElementById("closeShadeBtn");

const agentOutput = document.getElementById("agentOutput");

function toSentence(text) {
  // formats sentence, captilizes first letter
  const value = String(text).trim();
  if (!value) return "None";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function formatConfidence(value) {
  const num = Number(value);
  if (Number.isNaN(num)) return "--";
  return `${Math.round(num * 100)}%`;
}

function renderAgentRecommendation(rec) {
  if (!rec) {
    agentOutput.innerHTML = '<p class="agent-empty">No recommendation yet.</p>';
    return;
  }

  const rows = [
    ["Vent", toSentence(rec.vent_command)],
    ["Shade", toSentence(rec.shade_command)],
    ["Water", `${Number(rec.water_ml || 0)} ml`],
    ["Confidence", formatConfidence(rec.confidence)],
    ["Notes", String(rec.notes || "--")],
    ["Explanation", String(rec.explanation || "--")],
    ["Risks", String(rec.risks || "--")],
  ];

  const grid = document.createElement("div");
  grid.className = "agent-grid";

  // Rows for each value
  rows.forEach(([label, value]) => {
    const row = document.createElement("div");
    row.className = "agent-row";

    const key = document.createElement("span");
    key.className = "agent-label";
    key.textContent = label;

    const val = document.createElement("span");
    val.className = "agent-value";
    val.textContent = value;

    row.appendChild(key);
    row.appendChild(val);
    grid.appendChild(row);
  });

  agentOutput.replaceChildren(grid);
}

async function api(path, method = "GET", body = null) {
  const opts = { method, headers: {} };
  if (body) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json();
}

function renderWeather(weather) {
  if (!weather) return;
  wTempCard.textContent = weather.outsideTempC != null ? `${weather.outsideTempC.toFixed(1)} °C` : "--";
  wHumidCard.textContent = weather.outsideHumidityPct != null ? `${weather.outsideHumidityPct.toFixed(0)} %` : "--";
  wCloudCard.textContent = weather.cloudCoverPct != null ? `${weather.cloudCoverPct.toFixed(0)} %` : "--";
  wPrecipCard.textContent = weather.precipProbNext3hPct != null ? `${weather.precipProbNext3hPct.toFixed(0)} %` : "--";
  weatherSource.textContent = `Source: ${weather.source || "unknown"} | Latitude ${weather.latitude}, Longitude ${weather.longitude}`;
}

function renderStatus(status) {
  const reading = status.latestReading;

  tempCard.textContent = reading ? `${reading.temperature_c.toFixed(1)} °C` : "--";
  humidityCard.textContent = reading ? `${reading.humidity_pct.toFixed(1)} %` : "--";
  lightCard.textContent = reading ? `${reading.light_pct.toFixed(0)} %` : "--";
  modeCard.textContent = status.mode;

  modeSelect.value = status.mode;

  // Actuator states
  const actuators = status.actuatorStates;
  ventStateCard.textContent = actuators.vent || "closed";
  ventStateCard.style.color = actuators.vent === "open" ? "#2f7a56" : "#e24a33";
  shadeStateCard.textContent = actuators.shade || "open";
  shadeStateCard.style.color = actuators.shade === "closed" ? "#e24a33" : "#2f7a56";

  // Water
  const waterMl = status.waterRecommendedMl || 0;
  waterCard.textContent = `${waterMl} ml`;

  if (status.weather) {
    if (document.activeElement !== latInput) latInput.value = status.weather.latitude;
    if (document.activeElement !== lonInput) lonInput.value = status.weather.longitude;
    renderWeather(status.weather);
  }

  if (status.latestRecommendation) {
    try {
      renderAgentRecommendation(status.latestRecommendation);
    } catch (_) { }
  }
}

async function refreshStatus() {
  const status = await api("/api/status");
  renderStatus(status);
}

async function fetchWeather() {
  try {
    const weather = await api("/api/weather");
    renderWeather(weather);
  } catch (_) {
  }
}

async function sendActuatorCommand(command) {
  try {
    await api("/api/actuator", "POST", { command });
    await refreshStatus();
  } catch (_) {
  }
}

function useGeolocation() {
  if (!navigator.geolocation) {
    return;
  }

  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      const latitude = parseFloat(pos.coords.latitude.toFixed(4));
      const longitude = parseFloat(pos.coords.longitude.toFixed(4));
      latInput.value = latitude;
      lonInput.value = longitude;

      try {
        await api("/api/control", "POST", {
          mode: modeSelect.value,
          latitude,
          longitude,
        });
        await fetchWeather();
      } catch (_) {
      }
    },
    () => { },
    { enableHighAccuracy: false, timeout: 10000 }
  );
}

async function saveControlSettings() {
  try {
    const out = await api("/api/control", "POST", {
      mode: modeSelect.value,
      latitude: parseFloat(latInput.value),
      longitude: parseFloat(lonInput.value),
    });
    modeCard.textContent = out.mode;
    await refreshStatus();
  } catch (_) {
  }
}

modeSelect.addEventListener("change", async () => {
  await saveControlSettings();
});

geolocateBtn.addEventListener("click", () => {
  useGeolocation();
});

// Actuator buttons
openVentBtn.addEventListener("click", () => sendActuatorCommand("open vent"));
closeVentBtn.addEventListener("click", () => sendActuatorCommand("close vent"));
openShadeBtn.addEventListener("click", () => sendActuatorCommand("open shade"));
closeShadeBtn.addEventListener("click", () => sendActuatorCommand("close shade"));

recommendBtn.addEventListener("click", async () => {
  if (recommendBtn.disabled) return;

  recommendBtn.disabled = true;
  const originalLabel = recommendBtn.textContent;
  recommendBtn.textContent = "Loading...";
  agentOutput.innerHTML = '<p class="agent-empty">Loading recommendation...</p>';

  try {
    const rec = await api("/api/agent/recommend", "POST");
    renderAgentRecommendation(rec);
  } catch (_) {
    agentOutput.innerHTML = '<p class="agent-empty">Could not load recommendation.</p>';
  } finally {
    recommendBtn.disabled = false;
    recommendBtn.textContent = originalLabel;
  }
});

const agentLogsContainer = document.getElementById("agentLogsContainer");
const sensorLogsContainer = document.getElementById("sensorLogsContainer");

async function fetchLogs() {
  try {
    const logs = await api("/api/logs");

    // Render agent logs
    if (logs.agent_logs && logs.agent_logs.length > 0) {
      let html = '<table class="logs-table"><tr><th>Time</th><th>Mode</th><th>Vent</th><th>Shade</th><th>Water</th></tr>';
      logs.agent_logs.forEach(log => {
        const time = new Date(log.timestamp).toLocaleTimeString();
        html += `<tr><td>${time}</td><td>${log.model_type}</td><td>${log.vent_command}</td><td>${log.shade_command}</td><td>${log.water_ml} ml</td></tr>`;
      });
      html += '</table>';
      agentLogsContainer.innerHTML = html;
    } else {
      agentLogsContainer.innerHTML = '<p class="agent-empty">No agent logs found.</p>';
    }

    // Render sensor logs
    if (logs.sensor_readings && logs.sensor_readings.length > 0) {
      let html = '<table class="logs-table"><tr><th>Time</th><th>Temp (°C)</th><th>Humidity (%)</th><th>Light (%)</th></tr>';
      logs.sensor_readings.forEach(log => {
        const time = new Date(log.timestamp).toLocaleTimeString();
        html += `<tr><td>${time}</td><td>${log.temperature_c.toFixed(1)}</td><td>${log.humidity_pct.toFixed(1)}</td><td>${log.light_pct.toFixed(1)}</td></tr>`;
      });
      html += '</table>';
      sensorLogsContainer.innerHTML = html;
    } else {
      sensorLogsContainer.innerHTML = '<p class="agent-empty">No sensor readings found.</p>';
    }
  } catch (_) {
  }
}

function connectSSE() {
  const sse = new EventSource("/api/stream");

  sse.onmessage = (event) => {
    try {
      const status = JSON.parse(event.data);
      renderStatus(status);
    } catch (_) {
    }
  };

  sse.onerror = () => {
    sse.close();
    setTimeout(connectSSE, 2000);
  };
}

(async function boot() {
  await refreshStatus();
  await fetchWeather();
  await fetchLogs();
  connectSSE();

  useGeolocation();
  setInterval(refreshStatus, 3000);
  setInterval(fetchLogs, 3000);

  setInterval(fetchWeather, 5 * 60 * 1000);
})();