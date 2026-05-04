let chart, pieChart, lineChart;
let dashHourlyChart, dashInOutChart;
let weeklyChart, topAssetChart, peakTrendChart, monthlyChart, cumulativeChart;

let fullData = [];
let filteredData = [];
let currentPage = 1;
const rowsPerPage = 10;

let lastEventId = null;

// ------------------------------------------------------------------
// AUTO REFRESH
// ------------------------------------------------------------------
setInterval(() => {
    const search = document.getElementById("searchInput").value;
    const asset = document.getElementById("filterAsset").value;
    const action = document.getElementById("filterAction").value;
    if (search || asset || action) return;
    if (currentPage !== 1) return;
    loadData();
}, 5000);

// ------------------------------------------------------------------
// SECTION SWITCHING
// ------------------------------------------------------------------
function showSection(id, el) {
    document.querySelectorAll(".section").forEach(s => s.classList.remove("active"));
    document.getElementById(id).classList.add("active");
    document.querySelectorAll(".tab-link").forEach(a => a.classList.remove("active"));
    el.classList.add("active");
}

// ------------------------------------------------------------------
// DATA LOADING
// ------------------------------------------------------------------
function loadData() {
    const date = document.getElementById("date").value;
    fetch(`/api/logs?date=${date}`)
        .then(res => res.json())
        .then(data => {
            fullData = data;
            renderTableWithPagination(data);
            populateFilters(data);
            updateLiveCount(data);
            loadDashboardCharts(data);

            const assets = new Set();
            const assetCount = {};
            const hourCount = {};

            data.forEach(d => {
                assets.add(d.asset_id);
                assetCount[d.asset_id] = (assetCount[d.asset_id] || 0) + 1;
                const hour = new Date(d.timestamp).getHours();
                hourCount[hour] = (hourCount[hour] || 0) + 1;
            });

            const topAsset = Object.keys(assetCount).length
                ? Object.keys(assetCount).reduce((a, b) => assetCount[a] > assetCount[b] ? a : b)
                : "-";
            const peakHour = Object.keys(hourCount).length
                ? Object.keys(hourCount).reduce((a, b) => hourCount[a] > hourCount[b] ? a : b)
                : "-";

            document.getElementById("totalEntries").innerText = data.length;
            document.getElementById("uniqueAssets").innerText = assets.size;
            document.getElementById("topAsset").innerText = topAsset;
            document.getElementById("peakHour").innerText = peakHour === "-" ? "-" : `${peakHour}:00`;
        });

    loadAnalytics();
}

// ------------------------------------------------------------------
// TABLE / SEARCH / PAGINATION / FILTERS
// ------------------------------------------------------------------
function searchTable() {
    const q = document.getElementById("searchInput").value.toLowerCase();
    if (q === "") {
        renderTableWithPagination(fullData);
        return;
    }
    const result = fullData.filter(log =>
        String(log.asset_id).includes(q) ||
        String(log.asset_name || "").toLowerCase().includes(q) ||
        String(log.action).toLowerCase().includes(q)
    );
    renderTableWithPagination(result);
}

function renderTableWithPagination(data) {
    filteredData = data;
    currentPage = 1;
    paginateTable();
}

function paginateTable() {
    const tbody = document.getElementById("tableBody");
    const noData = document.getElementById("noData");
    tbody.innerHTML = "";

    const start = (currentPage - 1) * rowsPerPage;
    const pageData = filteredData.slice(start, start + rowsPerPage);

    noData.style.display = pageData.length === 0 ? "block" : "none";

    pageData.forEach(log => {
        const t = new Date(log.timestamp);
        tbody.innerHTML += `
        <tr class="fade-row">
            <td>${log.asset_id}</td>
            <td>${log.asset_name || "<span class='muted'>(unregistered)</span>"}</td>
            <td>${log.action}</td>
            <td>${t.toLocaleDateString()}</td>
            <td>${t.toLocaleTimeString()}</td>
        </tr>`;
    });

    document.getElementById("pageInfo").innerText =
        `Page ${currentPage} / ${Math.ceil(filteredData.length / rowsPerPage) || 1}`;
}

function nextPage() {
    if (currentPage < Math.ceil(filteredData.length / rowsPerPage)) {
        currentPage++;
        paginateTable();
    }
}

function prevPage() {
    if (currentPage > 1) {
        currentPage--;
        paginateTable();
    }
}

function populateFilters(data) {
    const assets = new Set();
    const actions = new Set();
    data.forEach(d => {
        assets.add(String(d.asset_id));
        actions.add(String(d.action));
    });

    const assetDropdown = document.getElementById("filterAsset");
    const actionDropdown = document.getElementById("filterAction");

    assetDropdown.innerHTML = '<option value="">All Assets</option>';
    actionDropdown.innerHTML = '<option value="">All Actions</option>';

    assets.forEach(v => assetDropdown.innerHTML += `<option value="${v}">${v}</option>`);
    actions.forEach(v => actionDropdown.innerHTML += `<option value="${v}">${v}</option>`);
}

function applyFilters() {
    const asset = document.getElementById("filterAsset").value;
    const action = document.getElementById("filterAction").value;
    const filtered = fullData.filter(log =>
        (!asset || String(log.asset_id) === asset) &&
        (!action || String(log.action) === action)
    );
    renderTableWithPagination(filtered);
}

function resetFilters() {
    document.getElementById("filterAsset").value = "";
    document.getElementById("filterAction").value = "";
    renderTableWithPagination(fullData);
}

// ------------------------------------------------------------------
// LIVE COUNT + POPUP
// ------------------------------------------------------------------
function animateValue(id, start, end, duration) {
    const obj = document.getElementById(id);
    const range = end - start;
    let startTime = null;
    function step(ts) {
        if (!startTime) startTime = ts;
        const progress = Math.min((ts - startTime) / duration, 1);
        obj.innerText = Math.floor(progress * range + start);
        if (progress < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
}

function showPopup(text, type) {
    const popup = document.getElementById("popup");
    popup.innerText = text;
    popup.className = "popup show " + type;
    setTimeout(() => popup.classList.remove("show"), 2000);
}

function updateLiveCount(data) {
    let count = 0;
    data.forEach(log => {
        if (log.action === "REMOVED") count++;
        if (log.action === "RETURNED") count--;
    });
    count = Math.max(0, count);

    const current = parseInt(document.getElementById("liveCount").innerText) || 0;
    animateValue("liveCount", current, count, 500);

    if (data.length === 0) return;

    let latestRemoved = null;
    let latestReturned = null;
    for (const log of data) {
        if (log.action === "REMOVED" && !latestRemoved) latestRemoved = log;
        if (log.action === "RETURNED" && !latestReturned) latestReturned = log;
        if (latestRemoved && latestReturned) break;
    }

    const currentId = (latestRemoved?.timestamp || "") + (latestReturned?.timestamp || "");
    if (lastEventId === null) {
        lastEventId = currentId;
        return;
    }
    if (currentId !== lastEventId) {
        lastEventId = currentId;
        const latest = data[0];
        const name = latest.asset_name || `Asset #${latest.asset_id}`;
        showPopup(`${latest.action}: ${name}`, latest.action === "REMOVED" ? "red" : "green");
    }
}

// ------------------------------------------------------------------
// DASHBOARD CHARTS
// ------------------------------------------------------------------
function loadDashboardCharts(data) {
    const hours = Array(24).fill(0);
    let removed = 0, returned = 0;

    data.forEach(log => {
        const d = new Date(log.timestamp);
        if (isNaN(d)) return;
        hours[d.getHours()]++;
        if (log.action === "REMOVED") removed++;
        if (log.action === "RETURNED") returned++;
    });

    if (dashHourlyChart) dashHourlyChart.destroy();
    if (dashInOutChart) dashInOutChart.destroy();

    dashHourlyChart = new Chart(document.getElementById("dashHourlyChart"), {
        type: "bar",
        data: { labels: [...Array(24).keys()], datasets: [{ label: "Hourly Activity", data: hours }] }
    });

    dashInOutChart = new Chart(document.getElementById("dashInOutChart"), {
        type: "pie",
        data: { labels: ["REMOVED", "RETURNED"], datasets: [{ data: [removed, returned] }] }
    });
}

// ------------------------------------------------------------------
// ANALYTICS
// ------------------------------------------------------------------
function loadAnalytics() {
    const date = document.getElementById("date").value;
    fetch(`/api/logs?date=${date}`)
        .then(res => res.json())
        .then(data => {
            const hours = Array(24).fill(0);
            const actions = {};
            const daily = {};

            data.forEach(log => {
                const d = new Date(log.timestamp);
                if (isNaN(d)) return;
                hours[d.getHours()]++;
                actions[log.action || "UNKNOWN"] = (actions[log.action || "UNKNOWN"] || 0) + 1;
                const day = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
                daily[day] = (daily[day] || 0) + 1;
            });

            if (chart) chart.destroy();
            if (pieChart) pieChart.destroy();
            if (lineChart) lineChart.destroy();

            chart = new Chart(document.getElementById("chart"), {
                type: "bar",
                data: { labels: [...Array(24).keys()], datasets: [{ label: "Events per Hour", data: hours }] }
            });

            pieChart = new Chart(document.getElementById("pieChart"), {
                type: "pie",
                data: { labels: Object.keys(actions), datasets: [{ data: Object.values(actions) }] }
            });

            const sortedDays = Object.entries(daily).sort((a, b) => new Date(a[0]) - new Date(b[0]));
            lineChart = new Chart(document.getElementById("lineChart"), {
                type: "line",
                data: {
                    labels: sortedDays.map(x => x[0]),
                    datasets: [{ label: "Daily Trend", data: sortedDays.map(x => x[1]), tension: 0.3 }]
                }
            });

            const weekly = Array(7).fill(0);
            const monthly = {};
            const assetCount = {};
            const peak = Array(24).fill(0);

            data.forEach(log => {
                const d = new Date(log.timestamp);
                if (isNaN(d)) return;
                weekly[d.getDay()]++;
                const month = `${d.getFullYear()}-${d.getMonth() + 1}`;
                monthly[month] = (monthly[month] || 0) + 1;
                assetCount[log.asset_id] = (assetCount[log.asset_id] || 0) + 1;
                peak[d.getHours()]++;
            });

            if (weeklyChart) weeklyChart.destroy();
            if (topAssetChart) topAssetChart.destroy();
            if (peakTrendChart) peakTrendChart.destroy();
            if (monthlyChart) monthlyChart.destroy();
            if (cumulativeChart) cumulativeChart.destroy();

            weeklyChart = new Chart(document.getElementById("weeklyChart"), {
                type: "bar",
                data: {
                    labels: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
                    datasets: [{ label: "Weekly Activity", data: weekly }]
                }
            });

            const topAssets = Object.entries(assetCount).sort((a, b) => b[1] - a[1]).slice(0, 5);
            topAssetChart = new Chart(document.getElementById("topAssetChart"), {
                type: "bar",
                data: {
                    labels: topAssets.map(x => x[0]),
                    datasets: [{ label: "Top Assets", data: topAssets.map(x => x[1]) }]
                }
            });

            peakTrendChart = new Chart(document.getElementById("peakTrendChart"), {
                type: "line",
                data: { labels: [...Array(24).keys()], datasets: [{ label: "Peak Activity", data: peak }] }
            });

            monthlyChart = new Chart(document.getElementById("monthlyChart"), {
                type: "bar",
                data: { labels: Object.keys(monthly), datasets: [{ label: "Monthly Events", data: Object.values(monthly) }] }
            });

            const sortedLogs = [...data].sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));
            const cumulative = [];
            const labels = [];
            let count = 0;
            sortedLogs.forEach(log => {
                count++;
                cumulative.push(count);
                labels.push(new Date(log.timestamp).toLocaleTimeString());
            });

            cumulativeChart = new Chart(document.getElementById("cumulativeChart"), {
                type: "line",
                data: {
                    labels,
                    datasets: [{ label: "Cumulative Events", data: cumulative, tension: 0.3 }]
                }
            });
        });
}

// ------------------------------------------------------------------
// DOWNLOADS / MODE
// ------------------------------------------------------------------
function downloadExcel() {
    const date = document.getElementById("date").value;
    window.open(`/download/excel?date=${date}`);
}

function downloadPDF() {
    const date = document.getElementById("date").value;
    window.open(`/download/pdf?date=${date}`);
}

function toggleMode() {
    document.body.classList.toggle("light");
}

// ------------------------------------------------------------------
// INIT
// ------------------------------------------------------------------
loadData();
