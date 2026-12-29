/* ==========================================================
   EcoRoute IoT — Interactive Dashboard & Route Scripts
   ========================================================== */

document.addEventListener("DOMContentLoaded", function () {
    initSidebarToggle();
    initProgressBars();
    initSimulationButtonFeedback();
    initBinFilters();
    initCharts();
    initRouteMap();
    initLeafletMap();
    startLiveMonitoring();
});

/* ---------- Responsive Sidebar Drawer ---------- */
function initSidebarToggle() {
    const sidebar = document.getElementById("sidebar");
    const openBtn = document.getElementById("sidebarToggleBtn");
    const closeBtn = document.getElementById("sidebarCloseBtn");
    const backdrop = document.getElementById("sidebarBackdrop");

    if (!sidebar) return;

    function openSidebar() {
        sidebar.classList.add("open");
        if (backdrop) backdrop.classList.add("show");
        document.body.style.overflow = "hidden";
    }

    function closeSidebar() {
        sidebar.classList.remove("open");
        if (backdrop) backdrop.classList.remove("show");
        document.body.style.overflow = "";
    }

    if (openBtn) openBtn.addEventListener("click", openSidebar);
    if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
    if (backdrop) backdrop.addEventListener("click", closeSidebar);

    // Close drawer after tapping an in-page link on mobile
    sidebar.querySelectorAll(".sidebar-link").forEach(function (link) {
        link.addEventListener("click", function () {
            if (window.innerWidth < 992) {
                closeSidebar();
            }
        });
    });

    window.addEventListener("resize", function () {
        if (window.innerWidth >= 992) {
            closeSidebar();
        }
    });
}

/* ---------- Animated Fill Level Progress Bars ---------- */
function initProgressBars() {
    const bars = document.querySelectorAll(".progress-bar[data-fill]");
    if (!bars.length) return;

    requestAnimationFrame(function () {
        bars.forEach(function (bar) {
            const fill = parseFloat(bar.getAttribute("data-fill"));
            const clamped = Number.isFinite(fill) ? Math.max(0, Math.min(100, fill)) : 0;
            bar.style.width = clamped + "%";
        });
    });
}

/* ---------- Visual Feedback on Sensor Simulation Submit ---------- */
function initSimulationButtonFeedback() {
    const simForm = document.getElementById("updateReadingsForm");
    if (!simForm) return;

    simForm.addEventListener("submit", function () {
        const btn = simForm.querySelector("button[type='submit']");
        if (!btn) return;
        btn.classList.add("is-spinning");
        btn.disabled = true;
        const label = btn.querySelector(".btn-label");
        if (label) label.textContent = "Updating Sensors...";
    });
}

/* ---------- Live Search & Status Filtering ---------- */
function initBinFilters() {
    const searchInput = document.getElementById("binSearchInput");
    const statusFilter = document.getElementById("binStatusFilter");
    const clearBtn = document.getElementById("clearBinFilters");
    const tableBody = document.getElementById("binsTableBody");
    const countLabel = document.getElementById("visibleBinsCount");
    const emptyRow = document.getElementById("noBinsMatchRow");

    if (!tableBody) return;

    const rows = Array.from(tableBody.querySelectorAll("tr.bin-row"));
    const totalCount = rows.length;

    function applyFilters() {
        const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
        const filter = statusFilter ? statusFilter.value : "all";
        let visible = 0;

        rows.forEach(function (row) {
            const name = (row.getAttribute("data-name") || "").toLowerCase();
            const location = (row.getAttribute("data-location") || "").toLowerCase();
            const fill = parseInt(row.getAttribute("data-fill") || "0", 10);

            const priority = (row.getAttribute("data-priority") || "low").toLowerCase();
            const matchesQuery = !query || name.includes(query) || location.includes(query);
            let matchesFilter = true;

            if (filter === "normal") {
                matchesFilter = fill < 50;
            } else if (filter === "warning") {
                matchesFilter = fill >= 50 && fill < 80;
            } else if (filter === "critical") {
                matchesFilter = fill >= 80;
            } else if (filter === "high" || filter === "medium" || filter === "low") {
                matchesFilter = priority === filter;
            }

            if (matchesQuery && matchesFilter) {
                row.style.display = "";
                visible += 1;
            } else {
                row.style.display = "none";
            }
        });

        if (countLabel) {
            countLabel.textContent = "Showing " + visible + " of " + totalCount + " bins";
        }

        if (emptyRow) {
            emptyRow.classList.toggle("d-none", visible > 0);
        }
    }

    if (searchInput) searchInput.addEventListener("input", applyFilters);
    if (statusFilter) statusFilter.addEventListener("change", applyFilters);
    if (clearBtn) {
        clearBtn.addEventListener("click", function () {
            if (searchInput) searchInput.value = "";
            if (statusFilter) statusFilter.value = "all";
            applyFilters();
        });
    }

    applyFilters();
    applyBinFiltersFn = applyFilters;
}

let applyBinFiltersFn = null;
let fillChartInstance = null;
let odorChartInstance = null;
let predictionChartInstance = null;

/* ---------- Chart.js Analytics ---------- */
function initCharts() {
    const dataEl = document.getElementById("bins-data");
    const fillCanvas = document.getElementById("fillLevelChart");
    const odorCanvas = document.getElementById("odorLevelChart");
    const predictionCanvas = document.getElementById("predictionChart");

    if (!dataEl || (!fillCanvas && !odorCanvas && !predictionCanvas)) return;

    let bins = [];
    try {
        bins = JSON.parse(dataEl.textContent || "[]");
    } catch (err) {
        console.error("Failed to parse bin chart data:", err);
        return;
    }

    if (typeof Chart === "undefined") {
        document.querySelectorAll(".chart-fallback").forEach(function (el) {
            el.style.display = "block";
        });
        document.querySelectorAll(".chart-wrap").forEach(function (el) {
            el.style.display = "none";
        });
        return;
    }

    const labels = bins.map(function (b) { return b.bin_name; });
    const locations = bins.map(function (b) { return b.location; });
    const fillValues = bins.map(function (b) { return b.fill_level; });
    const odorValues = bins.map(function (b) { return b.odor_level; });

    const fillColors = fillValues.map(function (val) {
        if (val >= 80) return "#dc2626";
        if (val >= 50) return "#d97706";
        return "#16a34a";
    });

    const baseFont = {
        family: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
        size: 12
    };

    if (fillCanvas) {
        fillChartInstance = new Chart(fillCanvas.getContext("2d"), {
            type: "bar",
            data: {
                labels: labels,
                datasets: [{
                    label: "Fill Level (%)",
                    data: fillValues,
                    backgroundColor: fillColors,
                    borderRadius: 7,
                    borderSkipped: false,
                    maxBarThickness: 38
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: "#111c18",
                        padding: 10,
                        cornerRadius: 8,
                        callbacks: {
                            title: function (items) {
                                const idx = items[0].dataIndex;
                                return labels[idx] + " — " + locations[idx];
                            },
                            label: function (ctx) {
                                const val = ctx.parsed.y;
                                const state = val >= 80 ? "Collection Required" : (val >= 50 ? "Moderate" : "Normal");
                                return "Fill: " + val + "% (" + state + ")";
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { color: "#4b5e55", font: baseFont }
                    },
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: { color: "#e8efeb" },
                        ticks: {
                            color: "#4b5e55",
                            font: baseFont,
                            callback: function (v) { return v + "%"; }
                        }
                    }
                }
            }
        });
    }

    if (odorCanvas) {
        const ctx = odorCanvas.getContext("2d");
        const gradient = ctx.createLinearGradient(0, 0, 0, 260);
        gradient.addColorStop(0, "rgba(22, 163, 74, 0.28)");
        gradient.addColorStop(1, "rgba(22, 163, 74, 0.02)");

        odorChartInstance = new Chart(ctx, {
            type: "line",
            data: {
                labels: labels,
                datasets: [{
                    label: "Odor Level",
                    data: odorValues,
                    borderColor: "#15803d",
                    backgroundColor: gradient,
                    borderWidth: 2.5,
                    fill: true,
                    tension: 0.35,
                    pointRadius: 5,
                    pointHoverRadius: 7,
                    pointBorderWidth: 2,
                    pointBorderColor: "#ffffff",
                    pointBackgroundColor: odorValues.map(function (v) {
                        return v >= 70 ? "#ea580c" : "#16a34a";
                    })
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: "#111c18",
                        padding: 10,
                        cornerRadius: 8,
                        callbacks: {
                            title: function (items) {
                                const idx = items[0].dataIndex;
                                return labels[idx] + " — " + locations[idx];
                            },
                            label: function (ctx) {
                                const val = ctx.parsed.y;
                                return "Odor: " + val + (val >= 70 ? " (Air Quality Alert)" : " (Normal)");
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        grid: { display: false },
                        ticks: { color: "#4b5e55", font: baseFont }
                    },
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: { color: "#e8efeb" },
                        ticks: { color: "#4b5e55", font: baseFont }
                    }
                }
            }
        });
    }

    if (predictionCanvas) {
        const threshold = 80;
        const thresholdLinePlugin = {
            id: "simulatedPredictionThreshold",
            afterDatasetsDraw: function (chart) {
                const yScale = chart.scales.y;
                if (!yScale) return;
                const y = yScale.getPixelForValue(threshold);
                const ctx = chart.ctx;
                ctx.save();
                ctx.beginPath();
                ctx.setLineDash([6, 4]);
                ctx.strokeStyle = "#dc2626";
                ctx.lineWidth = 1.5;
                ctx.moveTo(chart.chartArea.left, y);
                ctx.lineTo(chart.chartArea.right, y);
                ctx.stroke();
                ctx.setLineDash([]);
                ctx.fillStyle = "#dc2626";
                ctx.font = "600 10px Inter, sans-serif";
                ctx.textAlign = "right";
                ctx.fillText("Collection threshold " + threshold + "% (SIM)", chart.chartArea.right - 4, y - 4);
                ctx.restore();
            }
        };

        predictionChartInstance = new Chart(predictionCanvas.getContext("2d"), {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Current Fill (SIM)",
                        data: bins.map(function (b) { return b.fill_level; }),
                        backgroundColor: "#0f766e",
                        borderRadius: 5,
                        maxBarThickness: 22
                    },
                    {
                        label: "Predicted +1h (SIM)",
                        data: bins.map(function (b) { return Number(b.predicted_fill_1h || 0); }),
                        backgroundColor: "#f59e0b",
                        borderRadius: 5,
                        maxBarThickness: 22
                    },
                    {
                        label: "Predicted +6h (SIM)",
                        data: bins.map(function (b) { return Number(b.predicted_fill_6h || 0); }),
                        backgroundColor: "#7c3aed",
                        borderRadius: 5,
                        maxBarThickness: 22
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: true,
                        position: "top",
                        labels: { color: "#4b5e55", font: baseFont, boxWidth: 12, usePointStyle: true }
                    },
                    tooltip: {
                        backgroundColor: "#111c18",
                        padding: 10,
                        cornerRadius: 8,
                        callbacks: {
                            title: function (items) {
                                const idx = items[0].dataIndex;
                                return labels[idx] + " — " + locations[idx] + " (SIMULATED DATA)";
                            },
                            label: function (ctx) {
                                return ctx.dataset.label + ": " + ctx.parsed.y + "%";
                            }
                        }
                    }
                },
                scales: {
                    x: { grid: { display: false }, ticks: { color: "#4b5e55", font: baseFont } },
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: { color: "#e8efeb" },
                        ticks: {
                            color: "#4b5e55",
                            font: baseFont,
                            callback: function (v) { return v + "%"; }
                        }
                    }
                }
            },
            plugins: [thresholdLinePlugin]
        });
    }
}

/* ---------- Campus Route Plot (lat/lng) ---------- */
function initRouteMap() {
    const svg = document.getElementById("routeMapSvg");
    const dataEl = document.getElementById("route-data");
    if (!svg || !dataEl) return;

    let payload;
    try { payload = JSON.parse(dataEl.textContent || "{}"); } catch (err) { console.error(err); return; }

    const ns = "http://www.w3.org/2000/svg";
    function el(tag, attrs, text) {
        const node = document.createElementNS(ns, tag);
        Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, attrs[k]); });
        if (text !== undefined) node.textContent = text;
        return node;
    }

    const width = 420, height = 340, pad = 44;
    const depot = payload.depot || [13.1660, 77.5338]; // [lat,lng]
    const stops = payload.stops || [];
    const allPts = [depot].concat(stops.map(function (s) { return s.coordinates; }));
    let minLat = Math.min.apply(null, allPts.map(function (p) { return p[0]; }));
    let maxLat = Math.max.apply(null, allPts.map(function (p) { return p[0]; }));
    let minLng = Math.min.apply(null, allPts.map(function (p) { return p[1]; }));
    let maxLng = Math.max.apply(null, allPts.map(function (p) { return p[1]; }));
    const latPad = Math.max((maxLat - minLat) * 0.18, 0.0004);
    const lngPad = Math.max((maxLng - minLng) * 0.18, 0.0004);
    minLat -= latPad; maxLat += latPad; minLng -= lngPad; maxLng += lngPad;

    function sx(lng) { return pad + ((lng - minLng) / (maxLng - minLng)) * (width - pad * 2); }
    function sy(lat) { return height - pad - ((lat - minLat) / (maxLat - minLat)) * (height - pad * 2); }

    const defs = el("defs");
    const marker = el("marker", { id: "routeArrow", viewBox: "0 0 10 10", refX: "8", refY: "5", markerWidth: "6", markerHeight: "6", orient: "auto-start-reverse" });
    marker.appendChild(el("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: "#16a34a" }));
    defs.appendChild(marker);
    svg.appendChild(defs);

    for (let i = 0; i <= 4; i++) {
        const gx = pad + (i / 4) * (width - pad * 2);
        const gy = pad + (i / 4) * (height - pad * 2);
        svg.appendChild(el("line", { x1: gx, y1: pad, x2: gx, y2: height - pad, stroke: "#e1ebe5", "stroke-width": "1" }));
        svg.appendChild(el("line", { x1: pad, y1: gy, x2: width - pad, y2: gy, stroke: "#e1ebe5", "stroke-width": "1" }));
    }

    const pathPoints = [depot].concat(stops.map(function (s) { return s.coordinates; })).concat([depot]);
    for (let i = 0; i < pathPoints.length - 1; i++) {
        const p1 = pathPoints[i], p2 = pathPoints[i + 1];
        const isReturn = i === pathPoints.length - 2;
        svg.appendChild(el("line", { x1: sx(p1[1]), y1: sy(p1[0]), x2: sx(p2[1]), y2: sy(p2[0]), stroke: isReturn ? "#111c18" : "#16a34a", "stroke-width": "2.6", "stroke-dasharray": isReturn ? "6 4" : "none", "marker-end": "url(#routeArrow)", opacity: "0.9" }));
    }

    stops.forEach(function (stop) {
        const cx = sx(stop.coordinates[1]), cy = sy(stop.coordinates[0]);
        svg.appendChild(el("circle", { cx: cx, cy: cy, r: "13", fill: "#16a34a", stroke: "#ffffff", "stroke-width": "2.5" }));
        svg.appendChild(el("text", { x: cx, y: cy + 4, "text-anchor": "middle", fill: "#ffffff", "font-size": "11", "font-weight": "700" }, String(stop.step)));
        svg.appendChild(el("text", { x: cx, y: cy - 18, "text-anchor": "middle", fill: "#17231e", "font-size": "10", "font-weight": "700" }, stop.bin_name));
    });

    const dx = sx(depot[1]), dy = sy(depot[0]);
    svg.appendChild(el("rect", { x: dx - 12, y: dy - 12, width: 24, height: 24, rx: 6, fill: "#111c18", stroke: "#ffffff", "stroke-width": "2.5" }));
    svg.appendChild(el("text", { x: dx, y: dy + 4, "text-anchor": "middle", fill: "#ffffff", "font-size": "10", "font-weight": "700" }, "D"));
    svg.appendChild(el("text", { x: dx + 18, y: dy + 4, fill: "#111c18", "font-size": "10", "font-weight": "700" }, "Depot"));
}

/* ---------- Interactive Leaflet.js OpenStreetMap Campus Map ---------- */
let campusMap = null;
let campusMarkers = {};
let campusDepotMarker = null;
let campusRouteLayer = null;
let campusOriginalRouteLayer = null;
let campusRouteVisible = true;
let campusMapPayload = null;

function initLeafletMap() {
    const mapContainer = document.getElementById("wasteBinMap");
    const dataEl = document.getElementById("map-data");
    const offlineFallback = document.getElementById("mapOfflineFallback");
    if (!mapContainer || !dataEl) return;

    if (typeof L === "undefined") {
        mapContainer.classList.add("d-none");
        if (offlineFallback) offlineFallback.classList.remove("d-none");
        return;
    }

    try { campusMapPayload = JSON.parse(dataEl.textContent || "{}"); } catch (err) { console.error(err); return; }

    const center = campusMapPayload.campus_center || [13.1682, 77.5354];
    const bounds = campusMapPayload.campus_bounds || [[13.1658, 77.5328], [13.1710, 77.5382]];

    campusMap = L.map(mapContainer, { center: center, zoom: 17, minZoom: 15, maxZoom: 19, scrollWheelZoom: true });

    const tiles = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
    }).addTo(campusMap);

    let tileErrorShown = false;
    tiles.on("tileerror", function () {
        if (tileErrorShown) return;
        tileErrorShown = true;
        showMapStatus("OpenStreetMap tiles could not be loaded (offline or blocked). Markers are still shown.", true);
    });

    L.rectangle(bounds, { color: "#15803d", weight: 2, opacity: 0.6, dashArray: "6 6", fillColor: "#16a34a", fillOpacity: 0.04, interactive: false }).addTo(campusMap);

    renderCampusMapData(campusMapPayload);
    campusMap.fitBounds(L.latLngBounds(bounds), { padding: [20, 20] });

    const fitBtn = document.getElementById("fitAllBinsBtn");
    if (fitBtn) fitBtn.addEventListener("click", function () { campusMap.fitBounds(L.latLngBounds(bounds), { padding: [20, 20] }); });

    const toggleRouteBtn = document.getElementById("toggleRouteLineBtn");
    if (toggleRouteBtn) {
        toggleRouteBtn.addEventListener("click", function () {
            campusRouteVisible = !campusRouteVisible;
            [campusRouteLayer, campusOriginalRouteLayer].forEach(function (layer) {
                if (layer) { if (campusRouteVisible) layer.addTo(campusMap); else campusMap.removeLayer(layer); }
            });
            toggleRouteBtn.innerHTML = campusRouteVisible ? '<i class="bi bi-eye-slash"></i><span>Hide Route Line</span>' : '<i class="bi bi-eye"></i><span>Show Route Line</span>';
        });
    }

    const refreshRouteBtn = document.getElementById("refreshRouteBtn");
    if (refreshRouteBtn) refreshRouteBtn.addEventListener("click", function () { refreshMapData(true); });

    // The live monitor binds a single AJAX submit handler for #updateReadingsForm.
    window.addEventListener("resize", function () { if (campusMap) campusMap.invalidateSize(); });
    setTimeout(function () { if (campusMap) campusMap.invalidateSize(); }, 150);
}

function escapeHtml(value) {
    return String(value === undefined || value === null ? "" : value)
        .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function showMapStatus(message, isError) {
    const box = document.getElementById("mapActionStatus");
    const text = document.getElementById("mapActionStatusText");
    if (!box || !text) return;
    text.textContent = message;
    box.classList.remove("d-none", "success", "danger", "sim");
    box.classList.add(isError ? "danger" : "success");
    const icon = box.querySelector("i");
    if (icon) icon.className = isError ? "bi bi-exclamation-triangle-fill" : "bi bi-check-circle-fill";
}

function statusKeyForFill(fill) {
    const value = Number(fill);
    if (value >= 80) return "critical";
    if (value >= 50) return "warning";
    return "normal";
}

function buildBinPopup(bin, orderMap, odorThreshold) {
    const statusKey = statusKeyForFill(bin.fill_level);
    const statusLabel = statusKey === "critical" ? "Critical" : (statusKey === "warning" ? "Warning" : "Normal");
    const stopNum = orderMap[bin.bin_name];
    const collectionText = bin.collection_required ? "Collection Required" : "Not Required";
    const odorAlert = Number(bin.odor_level) >= Number(odorThreshold) ? " (Alert)" : " (Normal)";
    const predictionRows = (bin.predicted_fill_1h !== null && bin.predicted_fill_1h !== undefined)
        ? '<div class="bin-popup-row"><span>SIM Predicted +1h</span><strong>' + escapeHtml(bin.predicted_fill_1h) + '%</strong></div>' +
          '<div class="bin-popup-row"><span>SIM Predicted +6h</span><strong>' + escapeHtml(bin.predicted_fill_6h) + '%</strong></div>' +
          '<div class="bin-popup-row"><span>SIM Priority</span><strong>' + escapeHtml(bin.priority || "Low") + '</strong></div>'
        : '';
    const coordNote = '<div class="bin-popup-coords">SIMULATED DATA &bull; Coord (provisional/simulated): ' + escapeHtml(Number(bin.lat).toFixed(6)) + ', ' + escapeHtml(Number(bin.lng).toFixed(6)) + '</div>';
    return '<div class="bin-popup">' +
        '<div class="bin-popup-header">' +
        '  <span class="bin-popup-title">' + escapeHtml(bin.location) + ' <small class="bin-popup-subtitle">(' + escapeHtml(bin.bin_name) + ')</small></span>' +
        '  <span class="status-badge ' + escapeHtml(statusKey) + '">' + statusLabel + '</span>' +
        '</div>' +
        '<div class="bin-popup-row"><span>Location</span><strong>' + escapeHtml(bin.location) + '</strong></div>' +
        '<div class="bin-popup-row"><span>Fill Level (SIM)</span><strong>' + escapeHtml(bin.fill_level) + '%</strong></div>' +
        '<div class="bin-popup-bar"><div class="bin-popup-bar-fill ' + escapeHtml(statusKey) + '" style="width:' + Math.max(0, Math.min(100, Number(bin.fill_level) || 0)) + '%"></div></div>' +
        '<div class="bin-popup-row"><span>Odor Level (SIM)</span><strong>' + escapeHtml(bin.odor_level) + odorAlert + '</strong></div>' +
        '<div class="bin-popup-row"><span>Status</span><strong>' + statusLabel + ' &middot; ' + escapeHtml(collectionText) + '</strong></div>' +
        predictionRows +
        (stopNum ? '<div class="bin-popup-row"><span>Route Stop</span><strong>#' + stopNum + '</strong></div>' : '') +
        coordNote + '</div>';
}

function renderCampusMapData(payload) {
    if (!campusMap || !payload) return;
    campusMapPayload = payload;

    const bins = payload.bins || [];
    const routeOrder = payload.route_order || [];
    const routePoints = payload.route_points || [];
    const odorThreshold = Number(payload.odor_threshold || 70);
    const orderMap = {};
    routeOrder.forEach(function (name, idx) { orderMap[name] = idx + 1; });

    const depotLatLng = payload.depot_latlng || [13.1660, 77.5338];
    const depotName = payload.depot_name || "Collection Depot";
    const depotNote = payload.depot_note || "Provisional (simulated)";
    const depotPopup = '<div class="bin-popup">' +
        '<div class="bin-popup-header"><span class="bin-popup-title">' + escapeHtml(depotName) + '</span><span class="badge text-bg-dark">Depot</span></div>' +
        '<div class="bin-popup-row"><span>Role</span><strong>Start / Return Point</strong></div>' +
        '<div class="bin-popup-row"><span>Coordinates</span><strong>' + Number(depotLatLng[0]).toFixed(6) + ', ' + Number(depotLatLng[1]).toFixed(6) + '</strong></div>' +
        '<div class="bin-popup-coords">Coord: ' + escapeHtml(depotNote) + '</div></div>';
    if (!campusDepotMarker) {
        const depotIcon = L.divIcon({ className: "bin-map-marker", html: '<div class="depot-pin">D</div>', iconSize: [32, 32], iconAnchor: [16, 16], popupAnchor: [0, -16] });
        campusDepotMarker = L.marker(depotLatLng, { icon: depotIcon, title: depotName }).addTo(campusMap).bindPopup(depotPopup);
        campusDepotMarker.bindTooltip(depotName, { permanent: true, direction: "bottom", offset: [0, 14], className: "depot-name-label", interactive: false });
    } else {
        campusDepotMarker.setPopupContent(depotPopup);
        if (Math.abs(campusDepotMarker.getLatLng().lat - depotLatLng[0]) > 1e-9 ||
            Math.abs(campusDepotMarker.getLatLng().lng - depotLatLng[1]) > 1e-9) {
            campusDepotMarker.setLatLng(depotLatLng);
        }
    }

    bins.forEach(function (bin) {
        const latlng = [Number(bin.lat), Number(bin.lng)];
        const statusKey = statusKeyForFill(bin.fill_level);
        const label = bin.marker_label || String(bin.bin_name).replace(/[^0-9]/g, "") || "B";
        const name = bin.location || bin.bin_name;
        const icon = L.divIcon({ className: "bin-map-marker", html: '<div class="bin-pin ' + escapeHtml(statusKey) + '"><span>' + escapeHtml(label) + '</span></div>', iconSize: [34, 34], iconAnchor: [17, 17], popupAnchor: [0, -18] });
        const popupHtml = buildBinPopup(bin, orderMap, odorThreshold);
        if (campusMarkers[bin.bin_name]) {
            const existing = campusMarkers[bin.bin_name];
            existing.setIcon(icon);
            existing.setPopupContent(popupHtml);
            existing.setTooltipContent(escapeHtml(name));
            // Simulated sensor ticks never move markers; only reposition on real calibration.
            if (Math.abs(existing.getLatLng().lat - latlng[0]) > 1e-9 ||
                Math.abs(existing.getLatLng().lng - latlng[1]) > 1e-9) {
                existing.setLatLng(latlng);
            }
        } else {
            const marker = L.marker(latlng, { icon: icon, title: name + " (" + bin.bin_name + ")" }).addTo(campusMap).bindPopup(popupHtml);
            marker.bindTooltip(escapeHtml(name), { permanent: true, direction: "top", offset: [0, -16], className: "bin-name-label", interactive: false });
            campusMarkers[bin.bin_name] = marker;
        }
    });

    if (campusRouteLayer) { campusMap.removeLayer(campusRouteLayer); campusRouteLayer = null; }
    if (campusOriginalRouteLayer) { campusMap.removeLayer(campusOriginalRouteLayer); campusOriginalRouteLayer = null; }

    function addSimulatedRouteLayer(points, opts, tooltipText) {
        if (!points || points.length < 2) return null;
        const latlngs = points.map(function (pt) { return [Number(pt[0]), Number(pt[1])]; });
        const layer = L.polyline(latlngs, opts).addTo(campusMap);
        layer.bindTooltip(tooltipText, { sticky: true });
        if (!campusRouteVisible) campusMap.removeLayer(layer);
        return layer;
    }

    // Baseline priority order (dotted slate) for visual comparison with the GA route.
    const originalPoints = payload.original_route_points || [];
    if (originalPoints.length >= 3 && (payload.original_order || []).join() !== routeOrder.join()) {
        campusOriginalRouteLayer = addSimulatedRouteLayer(
            originalPoints,
            { color: "#94a3b8", weight: 2.5, opacity: 0.8, dashArray: "2, 8" },
            "Original priority order (SIMULATED straight-line estimate): " + (payload.original_distance || 0) + " m"
        );
    }

    if (routePoints && routePoints.length >= 2) {
        campusRouteLayer = addSimulatedRouteLayer(
            routePoints,
            { color: "#15803d", weight: 4, opacity: 0.9, dashArray: "10, 8" },
            "Optimized GA route (SIMULATED straight-line estimate, not road navigation). Distance: " + (payload.route_distance || 0) + " m"
        );
    }

    updateRouteSummary(payload);
    updateMapStats(payload);
}

function updateMapStats(payload) {
    const setText = function (id, val) { const el = document.getElementById(id); if (el) el.textContent = String(val); };
    setText("statTotalBins", payload.total_bins ?? (payload.bins || []).length);
    setText("statNormalBins", payload.normal_count ?? 0);
    setText("statWarningBins", payload.warning_count ?? 0);
    setText("statCriticalBins", payload.critical_count ?? 0);
}

function updateRouteSummary(payload) {
    const subtitle = document.getElementById("routeSummarySubtitle");
    const comparisonLine = document.getElementById("routeComparisonLine");
    const chain = document.getElementById("routeChainBox");
    const routeOrder = payload.route_order || [];
    const originalOrder = payload.original_order || [];
    const originalDistance = payload.original_distance || 0;
    const savingsM = payload.savings_m || 0;
    const savingsPct = payload.savings_pct || 0;
    const locationByBin = {};
    (payload.bins || []).forEach(function (b) { locationByBin[b.bin_name] = b.location; });
    const depotName = payload.depot_name || "Collection Depot";
    const threshold = payload.threshold || 80;
    const distance = payload.route_distance || 0;
    if (subtitle) {
        subtitle.innerHTML = routeOrder.length > 0
            ? 'Genetic Algorithm route for ' + routeOrder.length + ' priority bin(s) &bull; Optimized SIMULATED distance: <strong>' + escapeHtml(distance) + ' m</strong> vs. original priority order <strong>' + escapeHtml(originalDistance) + ' m</strong>' +
              (savingsM > 0 ? ' &bull; saves <strong>' + escapeHtml(savingsM) + ' m (' + escapeHtml(savingsPct) + '%)</strong>' : '') +
              ' &bull; straight-line estimates, not road distances'
            : 'No bins currently reach or are predicted to reach ' + threshold + '% fill (or High priority). Route will appear when priority bins are detected.';
    }
    if (comparisonLine) {
        comparisonLine.innerHTML = routeOrder.length > 0
            ? 'Original priority order (SIM): ' + escapeHtml(originalOrder.join(' \u2192 ')) + ' (' + escapeHtml(originalDistance) + ' m) &nbsp;|&nbsp; Optimized GA order (SIM): ' + escapeHtml(routeOrder.join(' \u2192 ')) + ' (' + escapeHtml(distance) + ' m)'
            : 'No collection bins selected.';
    }
    if (chain) {
        let html = '<span class="route-chip depot"><i class="bi bi-building"></i>' + escapeHtml(depotName) + '</span>';
        routeOrder.forEach(function (name, idx) {
            const location = locationByBin[name] || name;
            html += '<i class="bi bi-arrow-right route-arrow"></i><span class="route-chip"><span class="text-danger">#' + (idx + 1) + '</span> ' + escapeHtml(location) + ' <small class="text-muted">(' + escapeHtml(name) + ')</small></span>';
        });
        html += '<i class="bi bi-arrow-right route-arrow"></i><span class="route-chip depot"><i class="bi bi-flag-fill"></i>' + escapeHtml(depotName) + '</span>';
        if (routeOrder.length === 0) html += '<span class="text-muted small ms-2">No priority bins selected.</span>';
        chain.innerHTML = html;
    }
}

function refreshMapData(showMessage) {
    return fetch('/api/map-data', { headers: { 'Accept': 'application/json' } })
        .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(function (data) { renderCampusMapData(data); if (showMessage) showMapStatus('SIMULATED DATA map refreshed. Route/colours updated (coordinates unchanged).', false); return data; })
        .catch(function (err) { console.error(err); if (showMessage) showMapStatus('Could not refresh map data: ' + err.message, true); });
}

/* ---------- Automatic SIMULATED DATA Live Monitoring (15s) ---------- */
const LIVE_REFRESH_MS = 15000;
const LIVE_REQUEST_TIMEOUT_MS = 10000;
let liveMonitorStarted = false;
let livePollTimer = null;
let liveRequestInFlight = false;
let liveStatusHideTimer = null;

function setLiveButtonBusy(busy) {
    const form = document.getElementById("updateReadingsForm");
    if (!form) return;
    const btn = form.querySelector("button[type='submit']");
    if (btn) {
        btn.disabled = busy;
        btn.classList.toggle("is-spinning", busy);
    }
    const label = btn ? btn.querySelector(".btn-label") : null;
    if (label) label.textContent = busy ? "Updating SIMULATED Data..." : "Update Sensor Readings";
}

function clearLiveStatus() {
    if (liveStatusHideTimer) { clearTimeout(liveStatusHideTimer); liveStatusHideTimer = null; }
    const box = document.getElementById("liveSyncStatus");
    if (box) box.classList.add("d-none");
}

function showLiveStatus(message, isError, autoHideMs) {
    const box = document.getElementById("liveSyncStatus");
    const text = document.getElementById("liveSyncStatusText");
    if (!box || !text) return;
    if (liveStatusHideTimer) { clearTimeout(liveStatusHideTimer); liveStatusHideTimer = null; }
    text.textContent = message;
    box.classList.remove("d-none", "success", "danger");
    box.classList.add(isError ? "danger" : "success");
    const icon = box.querySelector("i");
    if (icon) icon.className = isError ? "bi bi-exclamation-triangle-fill" : "bi bi-check-circle-fill";
    if (autoHideMs) {
        liveStatusHideTimer = setTimeout(clearLiveStatus, autoHideMs);
    }
}

function requestLiveData(manual) {
    if (liveRequestInFlight) {
        if (manual) showLiveStatus("A SIMULATED DATA refresh is already in progress; please wait.", false, 4000);
        return Promise.resolve(null);
    }

    liveRequestInFlight = true;
    setLiveButtonBusy(true);
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timeoutId = controller ? setTimeout(function () { controller.abort(); }, LIVE_REQUEST_TIMEOUT_MS) : null;

    return fetch("/api/live-data", {
        method: "POST",
        headers: { "X-Requested-With": "XMLHttpRequest", "Accept": "application/json" },
        cache: "no-store",
        credentials: "same-origin",
        signal: controller ? controller.signal : undefined
    }).then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
    }).then(function (data) {
        if (!data || data.ok !== true) throw new Error((data && data.message) || "invalid server response");
        applyLiveData(data);
        clearLiveStatus();
        if (manual) showLiveStatus("SIMULATED DATA refreshed — dashboard, map and route updated; coordinates unchanged.", false, 5000);
        return data;
    }).catch(function (err) {
        console.error("SIMULATED DATA refresh failed:", err);
        const reason = err && err.name === "AbortError" ? "request timed out" : (err && err.message ? err.message : "unknown error");
        showLiveStatus("SIMULATED DATA auto-refresh failed (" + reason + "). Showing last known readings; retrying every 15s.", true);
        return null;
    }).finally(function () {
        if (timeoutId) clearTimeout(timeoutId);
        liveRequestInFlight = false;
        setLiveButtonBusy(false);
    });
}

function scheduleLivePoll(delayMs) {
    if (!liveMonitorStarted) return;
    if (livePollTimer) { clearTimeout(livePollTimer); livePollTimer = null; }
    livePollTimer = setTimeout(function () {
        livePollTimer = null;
        if (document.hidden) { scheduleLivePoll(LIVE_REFRESH_MS); return; }
        const startedAt = Date.now();
        requestLiveData(false).finally(function () {
            const wait = Math.max(1000, LIVE_REFRESH_MS - (Date.now() - startedAt));
            scheduleLivePoll(wait);
        });
    }, delayMs);
}

function startLiveMonitoring() {
    if (liveMonitorStarted) return;
    liveMonitorStarted = true;

    const form = document.getElementById("updateReadingsForm");
    if (form) {
        form.addEventListener("submit", function (ev) {
            ev.preventDefault();
            ev.stopImmediatePropagation();
            requestLiveData(true);
        });
    }

    document.addEventListener("visibilitychange", function () {
        if (!document.hidden && !liveRequestInFlight && livePollTimer) {
            clearTimeout(livePollTimer);
            livePollTimer = null;
            scheduleLivePoll(0);
        }
    });
    window.addEventListener("beforeunload", function () {
        if (livePollTimer) { clearTimeout(livePollTimer); livePollTimer = null; }
    });

    scheduleLivePoll(LIVE_REFRESH_MS);
}

function applyLiveData(data) {
    updateNavigationLive(data);
    updateDashboardLive(data);
    updateMapLive(data);
    if (typeof document.dispatchEvent === "function" && typeof CustomEvent === "function") {
        document.dispatchEvent(new CustomEvent("simulated-live-update", { detail: data }));
    }
}

function updateDashboardLive(data) {
    const tableBody = document.getElementById("binsTableBody");
    if (!tableBody) return;

    const setText = function (id, val) { const el = document.getElementById(id); if (el) el.textContent = String(val); };
    setText("statTotalBins", data.total_bins);
    setText("statAverageFill", data.average_fill + "%");
    setText("statCollectionNeeded", data.collection_needed);
    setText("statOdorAlerts", data.odor_alerts);

    const avgBar = document.getElementById("avgFillBar");
    if (avgBar) {
        const avg = Number(data.average_fill) || 0;
        avgBar.setAttribute("data-fill", avg);
        avgBar.style.width = Math.max(0, Math.min(100, avg)) + "%";
        avgBar.classList.remove("low", "medium", "high");
        avgBar.classList.add(avg < 50 ? "low" : (avg < 80 ? "medium" : "high"));
    }

    const collectionFooter = document.getElementById("statCollectionFooter");
    if (collectionFooter) {
        collectionFooter.classList.remove("danger", "green");
        collectionFooter.classList.add(data.collection_needed > 0 ? "danger" : "green");
    }
    const collectionIcon = document.getElementById("statCollectionFooterIcon");
    if (collectionIcon) collectionIcon.className = "bi " + (data.collection_needed > 0 ? "bi-truck" : "bi-check-circle");
    setText("statCollectionFooterText", data.collection_needed > 0
        ? "Fill \u2265 " + data.threshold + "% Threshold"
        : "All Bins Below " + data.threshold + "%");

    const odorFooter = document.getElementById("statOdorFooter");
    if (odorFooter) {
        odorFooter.classList.remove("amber", "muted");
        odorFooter.classList.add(data.odor_alerts > 0 ? "amber" : "muted");
    }

    const odorThreshold = Number(data.odor_threshold || 70);
    const binByRow = {};
    (data.bins || []).forEach(function (b) { binByRow[b.bin_name] = b; });

    tableBody.querySelectorAll("tr.bin-row").forEach(function (row) {
        const bin = binByRow[row.getAttribute("data-name")];
        if (!bin) return;
        const fill = Number(bin.fill_level);
        const statusKey = statusKeyForFill(fill);
        const statusLabel = statusKey === "critical" ? "Critical" : (statusKey === "warning" ? "Warning" : "Normal");
        const barColor = statusKey === "critical" ? "high" : (statusKey === "warning" ? "medium" : "low");
        const isOdorAlert = Number(bin.odor_level) >= odorThreshold;

        row.setAttribute("data-fill", fill);
        row.setAttribute("data-odor", bin.odor_level);
        row.setAttribute("data-status", statusKey);

        const avatar = row.querySelector(".bin-avatar");
        if (avatar) {
            avatar.classList.remove("warning", "critical");
            if (statusKey !== "normal") avatar.classList.add(statusKey);
        }
        const fillPct = row.querySelector(".fill-pct");
        if (fillPct) {
            fillPct.textContent = fill + "%";
            fillPct.classList.remove("normal", "warning", "critical");
            fillPct.classList.add(statusKey);
        }
        const statusLabelEl = row.querySelector(".status-label");
        if (statusLabelEl) statusLabelEl.textContent = statusLabel;
        const bar = row.querySelector(".progress-bar");
        if (bar) {
            bar.setAttribute("data-fill", fill);
            bar.style.width = Math.max(0, Math.min(100, fill)) + "%";
            bar.classList.remove("low", "medium", "high");
            bar.classList.add(barColor);
        }
        const odorValue = row.querySelector(".odor-value");
        if (odorValue) odorValue.textContent = String(bin.odor_level);
        const odorBadge = row.querySelector(".odor-status");
        if (odorBadge) {
            odorBadge.textContent = isOdorAlert ? "Alert" : "Normal";
            odorBadge.classList.remove("odor-high", "odor-ok");
            odorBadge.classList.add(isOdorAlert ? "odor-high" : "odor-ok");
        }
        const statusBadge = row.querySelector('[data-label="Status"] .status-badge');
        if (statusBadge) {
            statusBadge.textContent = statusLabel;
            statusBadge.classList.remove("normal", "warning", "critical");
            statusBadge.classList.add(statusKey);
        }

        const priorityKey = String(bin.priority_key || "low").toLowerCase();
        const priorityLabel = bin.priority || "Low";
        row.setAttribute("data-priority", priorityKey);
        const pred1h = row.querySelector(".pred-1h");
        if (pred1h) pred1h.textContent = (bin.predicted_fill_1h !== null && bin.predicted_fill_1h !== undefined) ? bin.predicted_fill_1h + "%" : "--";
        const pred6h = row.querySelector(".pred-6h");
        if (pred6h) pred6h.textContent = (bin.predicted_fill_6h !== null && bin.predicted_fill_6h !== undefined) ? bin.predicted_fill_6h + "%" : "--";
        const priorityBadge = row.querySelector(".priority-badge");
        if (priorityBadge) {
            priorityBadge.textContent = priorityLabel;
            priorityBadge.classList.remove("priority-high", "priority-medium", "priority-low");
            priorityBadge.classList.add("priority-" + priorityKey);
            priorityBadge.setAttribute("title", "SIMULATED DATA priority: " + (bin.priority_reasons || []).join("; "));
        }
    });

    const counts = { High: 0, Medium: 0, Low: 0 };
    (data.predictions || data.bins || []).forEach(function (item) {
        if (item.priority && counts[item.priority] !== undefined) counts[item.priority] += 1;
    });
    setText("priorityHighCount", counts.High);
    setText("priorityMediumCount", counts.Medium);
    setText("priorityLowCount", counts.Low);

    if (typeof applyBinFiltersFn === "function") applyBinFiltersFn();
    updateChartsLive(data.bins || []);
}

function updateChartsLive(bins) {
    if (fillChartInstance) {
        fillChartInstance.data.datasets[0].data = bins.map(function (b) { return b.fill_level; });
        fillChartInstance.data.datasets[0].backgroundColor = bins.map(function (b) {
            return b.fill_level >= 80 ? "#dc2626" : (b.fill_level >= 50 ? "#d97706" : "#16a34a");
        });
        fillChartInstance.update("none");
    }
    if (odorChartInstance) {
        odorChartInstance.data.datasets[0].data = bins.map(function (b) { return b.odor_level; });
        odorChartInstance.data.datasets[0].pointBackgroundColor = bins.map(function (b) {
            return b.odor_level >= 70 ? "#ea580c" : "#16a34a";
        });
        odorChartInstance.update("none");
    }
    if (predictionChartInstance) {
        predictionChartInstance.data.datasets[0].data = bins.map(function (b) { return b.fill_level; });
        predictionChartInstance.data.datasets[1].data = bins.map(function (b) { return Number(b.predicted_fill_1h || 0); });
        predictionChartInstance.data.datasets[2].data = bins.map(function (b) { return Number(b.predicted_fill_6h || 0); });
        predictionChartInstance.update("none");
    }
}

function updateNavigationLive(data) {
    const collection = Number(data.nav_collection_count || 0);
    const alerts = data.nav_alert_bins || [];
    const alertCount = Number(data.nav_alert_count !== undefined ? data.nav_alert_count : alerts.length);

    const sidebarBadge = document.getElementById("navCollectionBadge");
    if (sidebarBadge) {
        sidebarBadge.textContent = String(collection);
        sidebarBadge.classList.toggle("d-none", collection === 0);
    }
    const bellCount = document.getElementById("navNotifCount");
    if (bellCount) {
        bellCount.textContent = String(alertCount);
        bellCount.classList.toggle("d-none", alertCount === 0);
    }
    const headerBadge = document.getElementById("navAlertCountBadge");
    if (headerBadge) {
        headerBadge.textContent = String(alertCount);
        headerBadge.classList.remove("text-bg-danger", "text-bg-success");
        headerBadge.classList.add(alertCount > 0 ? "text-bg-danger" : "text-bg-success");
    }

    const list = document.getElementById("navNotifList");
    if (!list) return;
    if (!alerts.length) {
        list.innerHTML = '<div class="p-3 text-center text-muted small"><i class="bi bi-check-circle text-success fs-5 d-block mb-1"></i>All bins are within normal thresholds (SIMULATED DATA).</div>';
        return;
    }
    const threshold = data.threshold || 80;
    const odorThreshold = data.odor_threshold || 70;
    const existingLink = list.querySelector("a[href]");
    const homeHref = existingLink ? existingLink.getAttribute("href") : "#bin-monitoring";
    let html = "";
    alerts.forEach(function (item) {
        const parts = [];
        if (item.is_full) parts.push("Fill " + item.fill_level + "% (\u2265 " + threshold + "%)");
        if (item.is_odor) parts.push("Odor " + item.odor_level + " (\u2265 " + odorThreshold + ")");
        html += '<a href="' + escapeHtml(homeHref) + '" class="notif-item">' +
            '<span class="notif-dot" style="background: ' + (item.is_full ? "#dc2626" : "#ea580c") + ';"></span>' +
            '<span><strong class="d-block">' + escapeHtml(item.bin_name) + ' &mdash; ' + escapeHtml(item.location) + '</strong>' +
            '<span class="text-muted">' + parts.map(escapeHtml).join(" &bull; ") + '</span></span></a>';
    });
    list.innerHTML = html;
}

function updateMapLive(data) {
    if (!campusMap) return;
    renderCampusMapData(data);
}
