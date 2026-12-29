/* ==========================================================
   EcoRoute IoT — SIMULATED DATA Analytics Page Charts
   Fetches dynamic SQLite-backed data from Flask analytics APIs.
   ========================================================== */

(function () {
    "use strict";

    const ANALYTICS_CHART_IDS = [
        "analyticsCurrentFillChart",
        "analyticsFillTrendChart",
        "analyticsOdorTrendChart",
        "analyticsPredictionChart",
        "analyticsPriorityChart",
        "analyticsActivityChart"
    ];
    const chartInstances = {};
    let analyticsRefreshInFlight = false;
    let liveAnalyticsTimer = null;

    const FONT = {
        family: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
        size: 11
    };
    const TOOLTIP = {
        backgroundColor: "#111c18",
        padding: 10,
        cornerRadius: 8,
        titleFont: FONT,
        bodyFont: FONT
    };

    function el(id) { return document.getElementById(id); }
    function setText(id, value) {
        const node = el(id);
        if (node) node.textContent = String(value);
    }

    function thresholdLinePlugin(value, color, label) {
        return {
            id: "analyticsThreshold_" + label.replace(/[^a-z0-9]/gi, ""),
            afterDatasetsDraw: function (chart) {
                const yScale = chart.scales && chart.scales.y;
                if (!yScale) return;
                const ctx = chart.ctx;
                const y = yScale.getPixelForValue(value);
                ctx.save();
                ctx.beginPath();
                ctx.setLineDash([6, 4]);
                ctx.strokeStyle = color;
                ctx.lineWidth = 1.5;
                ctx.moveTo(chart.chartArea.left, y);
                ctx.lineTo(chart.chartArea.right, y);
                ctx.stroke();
                ctx.setLineDash([]);
                ctx.fillStyle = color;
                ctx.font = "600 10px Inter, sans-serif";
                ctx.fillText(label + " " + value, chart.chartArea.left + 6, y - 5);
                ctx.restore();
            }
        };
    }

    function setChartState(canvasId, hasData, emptyMessage) {
        const canvas = el(canvasId);
        if (!canvas) return;
        const body = canvas.closest(".eco-card-body");
        const wrap = canvas.closest(".chart-wrap");
        if (!body) return;
        const offline = typeof Chart === "undefined";
        const showCanvas = hasData && !offline;
        const emptyEl = body.querySelector(".chart-empty");
        if (emptyEl) {
            emptyEl.textContent = emptyMessage || "No SIMULATED DATA available for this selection.";
            emptyEl.classList.toggle("d-none", offline || showCanvas);
        }
        if (wrap) wrap.classList.toggle("d-none", !showCanvas);
    }

    function upsertChart(canvasId, config, hasData, emptyMessage) {
        setChartState(canvasId, hasData, emptyMessage);
        if (!hasData || typeof Chart === "undefined") return;
        const canvas = el(canvasId);
        if (!canvas || !canvas.getContext) return;
        if (chartInstances[canvasId]) {
            chartInstances[canvasId].destroy();
            delete chartInstances[canvasId];
        }
        config.options = Object.assign({
            responsive: true,
            maintainAspectRatio: false,
            plugins: { tooltip: TOOLTIP }
        }, config.options || {});
        chartInstances[canvasId] = new Chart(canvas.getContext("2d"), config);
    }

    function showAnalyticsError(message) {
        const banner = el("analyticsError");
        const text = el("analyticsErrorText");
        if (text) text.textContent = "Analytics data could not be loaded (" + message + "). Showing last known data; retrying.";
        if (banner) banner.classList.remove("d-none");
    }

    function hideAnalyticsError() {
        const banner = el("analyticsError");
        if (banner) banner.classList.add("d-none");
    }

    function buildFilterQuery() {
        const days = el("analyticsDaysFilter");
        const date = el("analyticsDateFilter");
        const bin = el("analyticsBinFilter");
        const params = new URLSearchParams();
        if (date && date.value) {
            params.set("date", date.value);
        } else if (days && days.value) {
            params.set("days", days.value);
        }
        if (bin && bin.value && bin.value !== "all") {
            params.set("bin_id", bin.value);
        }
        const query = params.toString();
        return query ? "?" + query : "";
    }

    function renderSummary(summary, filters, currentBins) {
        if (!summary) return;
        setText("analyticsTotalBins", summary.total_bins);
        setText("analyticsAvgFill", summary.average_fill + "%");
        setText("analyticsCriticalBins", summary.critical_bins);
        setText("analyticsHighPriorityBins", summary.high_priority_bins);
        setText("analyticsTotalCollections", summary.total_collections);

        const counts = summary.priority_counts || { High: 0, Medium: 0, Low: 0 };
        setText("analyticsHighCount", counts.High);
        setText("analyticsMediumCount", counts.Medium);
        setText("analyticsLowCount", counts.Low);

        setText("analyticsCollectionsFooter", "SIMULATED resets in window");
        if (filters) {
            const bounds = filters.available_start
                ? " (" + String(filters.available_start).slice(0, 10) + " to " + String(filters.available_end).slice(0, 10) + ")"
                : "";
            setText("analyticsWindowNote", filters.label + " \u2022 " + summary.history_rows +
                " SIMULATED SQLite readings available" + bounds);
        }
        const activityBadge = el("analyticsActivityBadge");
        if (activityBadge) activityBadge.textContent = summary.total_collections + " Collections (SIM)";
        return currentBins;
    }

    function renderCharts(summaryData, historyData) {
        const currentBins = (summaryData && summaryData.current_bins) || [];
        const threshold = Number((summaryData && summaryData.threshold) || 80);
        const odorThreshold = Number((summaryData && summaryData.odor_threshold) || 70);
        const history = (historyData && historyData.history_trend) || { labels: [], fill: [], odor: [] };
        const activity = (historyData && historyData.collection_activity) ||
            { labels: [], collections: [], odor_alerts: [] };

        // 1. Current fill level of all 10 bins
        upsertChart("analyticsCurrentFillChart", {
            type: "bar",
            data: {
                labels: currentBins.map(function (b) { return b.bin_name; }),
                datasets: [{
                    label: "Current Fill Level (SIMULATED %)",
                    data: currentBins.map(function (b) { return b.fill_level; }),
                    backgroundColor: currentBins.map(function (b) {
                        return b.fill_level >= threshold ? "#dc2626" : (b.fill_level >= 50 ? "#d97706" : "#16a34a");
                    }),
                    borderRadius: 6,
                    borderSkipped: false,
                    maxBarThickness: 34
                }]
            },
            options: {
                plugins: {
                    legend: { display: false },
                    tooltip: Object.assign({}, TOOLTIP, {
                        callbacks: {
                            title: function (items) {
                                const idx = items[0].dataIndex;
                                return currentBins[idx].bin_name + " \u2014 " + currentBins[idx].location;
                            },
                            label: function (ctx) {
                                return "SIMULATED Fill: " + ctx.parsed.y + "% | Priority: " +
                                    currentBins[ctx.dataIndex].priority;
                            }
                        }
                    })
                },
                scales: {
                    x: { grid: { display: false }, ticks: { color: "#4b5e55", font: FONT } },
                    y: {
                        beginAtZero: true, max: 100,
                        grid: { color: "#e8efeb" },
                        ticks: { color: "#4b5e55", font: FONT, callback: function (v) { return v + "%"; } }
                    }
                }
            }
        }, currentBins.length > 0, "No current simulated bin readings available.");

        // 2. Historical fill-level trends
        const hasHistory = history.labels && history.labels.length > 0;
        setText("analyticsTrendGranularity", hasHistory ?
            ("SIMULATED " + history.granularity + " \u2022 " + history.reading_count + " rows") : "NO HISTORY");
        setText("analyticsFillTrendSubtitle", "SIMULATED DATA \u2014 " + (history.bin_filter || "All bins") +
            " average historical fill from bin_history");
        setText("analyticsOdorTrendSubtitle", "SIMULATED DATA \u2014 " + (history.bin_filter || "All bins") +
            " average historical odor from bin_history");
        upsertChart("analyticsFillTrendChart", {
            type: "line",
            data: {
                labels: history.labels,
                datasets: [{
                    label: "SIMULATED Average Fill (%)",
                    data: history.fill,
                    borderColor: "#0f766e",
                    backgroundColor: "rgba(15, 118, 110, 0.16)",
                    borderWidth: 2.5,
                    fill: true,
                    tension: 0.3,
                    pointRadius: 2.5,
                    pointHoverRadius: 5
                }]
            },
            options: {
                plugins: {
                    legend: { display: false },
                    tooltip: Object.assign({}, TOOLTIP, {
                        callbacks: { label: function (ctx) { return "SIMULATED Fill: " + ctx.parsed.y + "%"; } }
                    })
                },
                scales: {
                    x: { grid: { display: false }, ticks: { color: "#4b5e55", font: FONT, maxTicksLimit: 10 } },
                    y: {
                        beginAtZero: true, max: 100,
                        grid: { color: "#e8efeb" },
                        ticks: { color: "#4b5e55", font: FONT, callback: function (v) { return v + "%"; } }
                    }
                }
            },
            plugins: [thresholdLinePlugin(threshold, "#dc2626", "Threshold")]
        }, hasHistory, "No simulated historical readings match the selected date filter.");

        // 3. Odor-level trends
        upsertChart("analyticsOdorTrendChart", {
            type: "line",
            data: {
                labels: history.labels,
                datasets: [{
                    label: "SIMULATED Average Odor Index",
                    data: history.odor,
                    borderColor: "#ea580c",
                    backgroundColor: "rgba(234, 88, 12, 0.14)",
                    borderWidth: 2.5,
                    fill: true,
                    tension: 0.3,
                    pointRadius: 2.5,
                    pointHoverRadius: 5
                }]
            },
            options: {
                plugins: {
                    legend: { display: false },
                    tooltip: Object.assign({}, TOOLTIP, {
                        callbacks: {
                            label: function (ctx) {
                                return "SIMULATED Odor: " + ctx.parsed.y +
                                    (ctx.parsed.y >= odorThreshold ? " (Alert)" : " (Normal)");
                            }
                        }
                    })
                },
                scales: {
                    x: { grid: { display: false }, ticks: { color: "#4b5e55", font: FONT, maxTicksLimit: 10 } },
                    y: { beginAtZero: true, max: 100, grid: { color: "#e8efeb" }, ticks: { color: "#4b5e55", font: FONT } }
                }
            },
            plugins: [thresholdLinePlugin(odorThreshold, "#dc2626", "Odor Alert")]
        }, hasHistory, "No simulated historical odor readings match the selected date filter.");

        // 4. Predicted fill levels (+1h / +6h)
        const validPredictions = currentBins.some(function (b) {
            return b.predicted_fill_1h !== null && b.predicted_fill_1h !== undefined ||
                b.predicted_fill_6h !== null && b.predicted_fill_6h !== undefined;
        });
        upsertChart("analyticsPredictionChart", {
            type: "bar",
            data: {
                labels: currentBins.map(function (b) { return b.bin_name; }),
                datasets: [
                    {
                        label: "Current Fill (SIMULATED)",
                        data: currentBins.map(function (b) { return b.fill_level; }),
                        backgroundColor: "#0f766e", borderRadius: 4, maxBarThickness: 20
                    },
                    {
                        label: "Predicted +1h (SIMULATED)",
                        data: currentBins.map(function (b) { return b.predicted_fill_1h; }),
                        backgroundColor: "#f59e0b", borderRadius: 4, maxBarThickness: 20
                    },
                    {
                        label: "Predicted +6h (SIMULATED)",
                        data: currentBins.map(function (b) { return b.predicted_fill_6h; }),
                        backgroundColor: "#7c3aed", borderRadius: 4, maxBarThickness: 20
                    }
                ]
            },
            options: {
                plugins: {
                    legend: { display: true, labels: { color: "#4b5e55", boxWidth: 12, font: FONT } },
                    tooltip: Object.assign({}, TOOLTIP, {
                        callbacks: {
                            label: function (ctx) {
                                return ctx.dataset.label + ": " +
                                    (ctx.parsed.y === null ? "N/A" : ctx.parsed.y + "%");
                            }
                        }
                    })
                },
                scales: {
                    x: { grid: { display: false }, ticks: { color: "#4b5e55", font: FONT } },
                    y: {
                        beginAtZero: true, max: 100,
                        grid: { color: "#e8efeb" },
                        ticks: { color: "#4b5e55", font: FONT, callback: function (v) { return v + "%"; } }
                    }
                }
            }
        }, validPredictions, "No simulated predictions available.");

        // 5. Collection priority distribution
        const pc = (summaryData && summaryData.summary && summaryData.summary.priority_counts) ||
            { High: 0, Medium: 0, Low: 0 };
        const priorityValues = [pc.High || 0, pc.Medium || 0, pc.Low || 0];
        const hasPriority = priorityValues.some(function (v) { return v > 0; });
        upsertChart("analyticsPriorityChart", {
            type: "doughnut",
            data: {
                labels: ["High (SIMULATED)", "Medium (SIMULATED)", "Low (SIMULATED)"],
                datasets: [{
                    data: priorityValues,
                    backgroundColor: ["#dc2626", "#d97706", "#16a34a"],
                    borderColor: "#ffffff",
                    borderWidth: 3,
                    hoverOffset: 6
                }]
            },
            options: {
                cutout: "62%",
                plugins: {
                    legend: { display: true, position: "bottom", labels: { color: "#4b5e55", boxWidth: 12, font: FONT } },
                    tooltip: Object.assign({}, TOOLTIP, {
                        callbacks: { label: function (ctx) { return ctx.label + ": " + ctx.parsed + " bins"; } }
                    })
                }
            }
        }, hasPriority, "No simulated priority data available.");

        // 6. Collection activity statistics
        const hasActivity = activity.labels && activity.labels.length > 0 &&
            (activity.collections.some(function (v) { return v > 0; }) ||
                activity.odor_alerts.some(function (v) { return v > 0; }));
        upsertChart("analyticsActivityChart", {
            type: "bar",
            data: {
                labels: activity.labels,
                datasets: [
                    {
                        label: "SIMULATED Collection Resets",
                        data: activity.collections,
                        backgroundColor: "#16a34a",
                        borderRadius: 5,
                        maxBarThickness: 28
                    },
                    {
                        label: "SIMULATED Odor Alert Readings",
                        data: activity.odor_alerts,
                        backgroundColor: "#ea580c",
                        borderRadius: 5,
                        maxBarThickness: 28
                    }
                ]
            },
            options: {
                plugins: {
                    legend: { display: true, labels: { color: "#4b5e55", boxWidth: 12, font: FONT } },
                    tooltip: Object.assign({}, TOOLTIP, {
                        callbacks: { label: function (ctx) { return ctx.dataset.label + ": " + ctx.parsed.y; } }
                    })
                },
                scales: {
                    x: { grid: { display: false }, ticks: { color: "#4b5e55", font: FONT, maxTicksLimit: 10 } },
                    y: {
                        beginAtZero: true,
                        grid: { color: "#e8efeb" },
                        ticks: { color: "#4b5e55", font: FONT, precision: 0 }
                    }
                }
            }
        }, hasActivity, "No simulated collection activity in the selected window.");
    }

    function fetchAnalyticsJson(url) {
        return fetch(url, {
            method: "GET",
            headers: { Accept: "application/json", "X-Requested-With": "XMLHttpRequest" },
            cache: "no-store",
            credentials: "same-origin"
        }).then(function (response) {
            if (!response.ok) throw new Error("HTTP " + response.status);
            return response.json();
        }).then(function (data) {
            if (!data || data.ok !== true) throw new Error("invalid analytics response");
            return data;
        });
    }

    function refreshAnalytics() {
        if (analyticsRefreshInFlight) return Promise.resolve(null);
        analyticsRefreshInFlight = true;
        const query = buildFilterQuery();
        return fetchAnalyticsJson("/api/analytics" + query).then(function (payload) {
            renderSummary(payload.summary, payload.filters, payload.current_bins);
            renderCharts(payload, payload);
            hideAnalyticsError();
            return payload;
        }).catch(function (err) {
            console.error("Analytics refresh failed:", err);
            showAnalyticsError(err && err.message ? err.message : "unknown error");
            return null;
        }).finally(function () {
            analyticsRefreshInFlight = false;
        });
    }

    function handleOfflineCharts() {
        if (typeof Chart !== "undefined") return;
        ANALYTICS_CHART_IDS.forEach(function (id) { setChartState(id, false, ""); });
        document.querySelectorAll("#analyticsCharts .chart-fallback").forEach(function (node) {
            node.style.display = "block";
        });
    }

    function initAnalytics() {
        if (!el("analyticsCharts")) return;

        handleOfflineCharts();

        const applyBtn = el("analyticsApplyFilters");
        const resetBtn = el("analyticsResetFilters");
        const refreshBtn = el("analyticsRefreshBtn");
        const retryBtn = el("analyticsRetryBtn");
        const dateInput = el("analyticsDateFilter");
        const daysSelect = el("analyticsDaysFilter");
        const binSelect = el("analyticsBinFilter");

        if (applyBtn) applyBtn.addEventListener("click", refreshAnalytics);
        if (resetBtn) resetBtn.addEventListener("click", function () {
            if (daysSelect) daysSelect.value = "7";
            if (dateInput) dateInput.value = "";
            if (binSelect) binSelect.value = "all";
            refreshAnalytics();
        });
        if (refreshBtn) refreshBtn.addEventListener("click", refreshAnalytics);
        if (retryBtn) retryBtn.addEventListener("click", refreshAnalytics);
        if (dateInput) dateInput.addEventListener("change", refreshAnalytics);
        if (daysSelect) daysSelect.addEventListener("change", function () {
            if (dateInput) dateInput.value = "";
            refreshAnalytics();
        });
        if (binSelect) binSelect.addEventListener("change", refreshAnalytics);

        // New SIMULATED readings are generated by /api/live-data every 15s and
        // via the "Update Sensor Readings" button. app.js dispatches this event
        // once the live payload has been applied.
        document.addEventListener("simulated-live-update", function () {
            if (liveAnalyticsTimer) clearTimeout(liveAnalyticsTimer);
            liveAnalyticsTimer = setTimeout(refreshAnalytics, 150);
        });

        refreshAnalytics();
    }

    window.refreshAnalytics = refreshAnalytics;
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initAnalytics);
    } else {
        initAnalytics();
    }
})();
