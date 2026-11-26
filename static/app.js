const $ = (id) => document.getElementById(id);

function formatTime(value) {
  if (!value) return "-";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString("id-ID");
}

function renderRecent(rows) {
  const body = $("recentRows");
  body.replaceChildren();
  if (!rows || rows.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 3;
    td.textContent = "Belum ada kendaraan yang dihitung.";
    tr.appendChild(td);
    body.appendChild(tr);
    return;
  }
  rows.forEach((item) => {
    const tr = document.createElement("tr");
    [item.vehicle_type, item.direction, formatTime(item.counted_at)].forEach((value) => {
      const td = document.createElement("td");
      td.textContent = value ?? "-";
      tr.appendChild(td);
    });
    body.appendChild(tr);
  });
}

async function refreshDashboard() {
  try {
    const response = await fetch("/api/stats", { cache: "no-store" });
    if (!response.ok) throw new Error("API tidak merespons");
    const data = await response.json();

    $("grandTotal").textContent = data.grand_total ?? 0;
    $("cars").textContent = data.totals?.Mobil ?? 0;
    $("motorcycles").textContent = data.totals?.Motor ?? 0;
    $("heavy").textContent = (data.totals?.Bus ?? 0) + (data.totals?.Truk ?? 0);

    $("sessionCars").textContent = data.session_counts?.Mobil ?? 0;
    $("sessionMotorcycles").textContent = data.session_counts?.Motor ?? 0;
    $("sessionBus").textContent = data.session_counts?.Bus ?? 0;
    $("sessionTruck").textContent = data.session_counts?.Truk ?? 0;

    $("fps").textContent = data.fps ?? 0;
    $("message").textContent = data.message ?? "-";
    $("statusText").textContent = data.connected ? "CCTV terhubung" : "CCTV terputus";
    $("statusDot").className = data.connected ? "dot ok" : "dot bad";
    $("videoPlaceholder").style.display = data.connected ? "none" : "block";
    renderRecent(data.recent);
  } catch (error) {
    $("statusText").textContent = "Backend tidak tersedia";
    $("statusDot").className = "dot bad";
    $("message").textContent = "Tidak dapat mengambil data dari server.";
  }
}

refreshDashboard();
setInterval(refreshDashboard, 2000);
