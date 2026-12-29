/* ==========================================================
   EcoRoute IoT — Collection History & Report Management
   Explicit user-marked SIMULATED DATA collections from SQLite.
   ========================================================== */

(function () {
    "use strict";

    let historyState = {
        search: "", bin_name: "all", date_from: "", date_to: "",
        sort_by: "collected_at", sort_dir: "desc", page: 1, per_page: 10,
    };
    let historyInFlight = false;
    let markInFlight = false;
    let statusTimer = null;

    function el(id) { return document.getElementById(id); }
    function setText(id, value) {
        const node = el(id);
        if (node) node.textContent = String(value);
    }
    function node(tag, className, text) {
        const n = document.createElement(tag);
        if (className) n.className = className;
        if (text !== undefined && text !== null) n.textContent = String(text);
        return n;
    }

    function buildQuery(includePage) {
        const params = new URLSearchParams();
        params.set("search", historyState.search || "");
        params.set("bin_name", historyState.bin_name || "all");
        params.set("date_from", historyState.date_from || "");
        params.set("date_to", historyState.date_to || "");
        params.set("sort_by", historyState.sort_by || "collected_at");
        params.set("sort_dir", historyState.sort_dir || "desc");
        if (includePage !== false) {
            params.set("page", String(historyState.page || 1));
            params.set("per_page", String(historyState.per_page || 10));
        }
        return params.toString();
    }

    function showError(message) {
        const banner = el("collectionError");
        if (banner) banner.classList.remove("d-none");
        setText("collectionErrorText", "Collection data could not be loaded (" + message + "). Showing last known data.");
    }

    function hideError() {
        const banner = el("collectionError");
        if (banner) banner.classList.add("d-none");
    }

    function showActionStatus(message, isError) {
        const banner = el("collectionActionStatus");
        const text = el("collectionActionStatusText");
        if (!banner || !text) return;
        text.textContent = message;
        banner.classList.remove("d-none", "success", "danger");
        banner.classList.add(isError ? "danger" : "success");
        if (statusTimer) clearTimeout(statusTimer);
        statusTimer = setTimeout(function () { banner.classList.add("d-none"); }, 6000);
    }

    function renderSummary(data) {
        const s = data.stats || {};
        setText("collectionTotal", s.total_collections || 0);
        setText("collectionToday", s.collections_today || 0);
        setText("collectionTotalFill", (s.total_fill_collected || 0) + "%");
        setText("collectionAvgFill", (s.avg_fill_at_collection || 0) + "%");
        setText("collectionAvgOdor", s.avg_odor_at_collection || 0);
        setText("collectionDistinctBins", s.distinct_bins || 0);
        setText("collectionRouteRecords", s.records_with_route || 0);
        setText("collectionFilterNote", "Showing " + data.total_matching +
            " matching collection record(s) \u2022 " + (s.total_collections || 0) + " total");
    }

    function renderRows(records) {
        const tbody = el("collectionHistoryBody");
        if (!tbody) return;
        tbody.querySelectorAll("tr.collection-record-row").forEach(function (r) { r.remove(); });
        const emptyRow = el("collectionEmptyRow");
        const emptyText = el("collectionEmptyText");

        (records || []).forEach(function (rec) {
            const tr = node("tr", "collection-record-row");
            const fillClass = rec.fill_level >= 80 ? "critical" : (rec.fill_level >= 50 ? "warning" : "normal");

            const tdId = node("td", "", "#" + rec.id);
            tdId.setAttribute("data-label", "ID");

            const tdBin = node("td");
            tdBin.setAttribute("data-label", "Bin / Location");
            tdBin.appendChild(node("strong", "", rec.bin_name));
            tdBin.appendChild(node("div", "small text-muted", "Bin ID " + rec.bin_id));

            const tdFill = node("td");
            tdFill.setAttribute("data-label", "Fill at Collection");
            tdFill.appendChild(node("span", "fill-pct " + fillClass, rec.fill_level + "%"));

            const tdOdor = node("td", "", rec.odor_level);
            tdOdor.setAttribute("data-label", "Odor");

            const tdTime = node("td", "text-nowrap", rec.collected_at);
            tdTime.setAttribute("data-label", "Collected At");

            const tdRoute = node("td");
            tdRoute.setAttribute("data-label", "Route");
            if (rec.route_id) {
                tdRoute.appendChild(node("span", "badge rounded-pill text-bg-light border", rec.route_id));
                if (rec.route_details) tdRoute.appendChild(node("div", "small text-muted", rec.route_details));
            } else {
                tdRoute.appendChild(node("span", "text-muted small", "\u2014"));
            }

            const tdDist = node("td");
            tdDist.setAttribute("data-label", "Est. Distance");
            if (rec.estimated_route_distance !== null && rec.estimated_route_distance !== undefined) {
                const span = node("span", "text-nowrap", rec.estimated_route_distance + " m ");
                span.appendChild(node("small", "text-muted", "(SIM)"));
                tdDist.appendChild(span);
            } else {
                tdDist.appendChild(node("span", "text-muted small", "\u2014"));
            }

            const tdSource = node("td");
            tdSource.setAttribute("data-label", "Source");
            tdSource.appendChild(node("span", "badge rounded-pill text-bg-light border small", "SIMULATED (user-marked)"));

            [tdId, tdBin, tdFill, tdOdor, tdTime, tdRoute, tdDist, tdSource].forEach(function (td) {
                tr.appendChild(td);
            });
            tbody.insertBefore(tr, emptyRow);
        });

        if (emptyRow && emptyText) {
            const hasFilters = !!(historyState.search || historyState.bin_name !== "all" ||
                historyState.date_from || historyState.date_to);
            emptyText.textContent = (records && records.length)
                ? ""
                : (hasFilters
                    ? "No collection records match the current filters."
                    : "No collection records yet. Use \u201cMark as Collected\u201d above to record one.");
            emptyRow.classList.toggle("d-none", !!(records && records.length));
        }
    }

    function renderPagination(data) {
        setText("collectionPageInfo", "Page " + data.page + " of " + data.total_pages +
            " \u2022 " + data.total_matching + " record(s)");
        const prev = el("collectionPrevBtn");
        const next = el("collectionNextBtn");
        if (prev) prev.disabled = data.page <= 1;
        if (next) next.disabled = data.page >= data.total_pages;
        document.querySelectorAll(".sort-header").forEach(function (btn) {
            const active = btn.getAttribute("data-sort") === data.filters.sort_by;
            btn.classList.toggle("text-success", active);
        });
    }

    function refreshCollectionHistory() {
        if (historyInFlight) return Promise.resolve(null);
        historyInFlight = true;
        return fetch("/api/collection-history?" + buildQuery(true), {
            method: "GET",
            headers: { Accept: "application/json", "X-Requested-With": "XMLHttpRequest" },
            cache: "no-store",
            credentials: "same-origin",
        }).then(function (response) {
            if (!response.ok) throw new Error("HTTP " + response.status);
            return response.json();
        }).then(function (data) {
            if (!data || data.ok !== true) throw new Error("invalid response");
            historyState.page = data.page;
            historyState.per_page = data.per_page;
            renderSummary(data);
            renderRows(data.records);
            renderPagination(data);
            hideError();
            return data;
        }).catch(function (err) {
            console.error("Collection history refresh failed:", err);
            showError(err && err.message ? err.message : "unknown error");
            return null;
        }).finally(function () {
            historyInFlight = false;
        });
    }

    function updateTileFromBin(bin) {
        const tile = document.querySelector('.collection-bin-tile[data-bin-id="' + bin.id + '"]');
        if (!tile) return;
        const fill = Number(bin.fill_level);
        const tileFill = tile.querySelector(".tile-fill");
        const tileOdor = tile.querySelector(".tile-odor");
        const badge = tile.querySelector(".status-badge");
        if (tileFill) tileFill.textContent = fill + "%";
        if (tileOdor) tileOdor.textContent = String(bin.odor_level);
        if (badge) {
            const key = fill >= 80 ? "critical" : (fill >= 50 ? "warning" : "normal");
            badge.className = "status-badge " + key;
            badge.textContent = key === "critical" ? "Critical" : (key === "warning" ? "Warning" : "Normal");
        }
    }

    function readFiltersFromDom() {
        const search = el("collectionSearch");
        const bin = el("collectionBinFilter");
        const from = el("collectionDateFrom");
        const to = el("collectionDateTo");
        const perPage = el("collectionPerPage");
        historyState.search = search ? search.value.trim() : "";
        historyState.bin_name = bin ? bin.value : "all";
        historyState.date_from = from ? from.value : "";
        historyState.date_to = to ? to.value : "";
        if (perPage) historyState.per_page = parseInt(perPage.value, 10) || 10;
    }

    function syncExportLink() {
        const link = el("exportCsvBtn");
        if (link) link.setAttribute("href", "/api/collection-history/export?" + buildQuery(false));
    }

    function initCollectionHistory() {
        if (!el("collectionHistoryBody")) return;

        const applyBtn = el("collectionApplyFilters");
        const resetBtn = el("collectionResetFilters");
        const retryBtn = el("collectionRetryBtn");
        const perPage = el("collectionPerPage");
        const attachRoute = el("attachRouteContext");

        if (applyBtn) applyBtn.addEventListener("click", function () {
            readFiltersFromDom();
            historyState.page = 1;
            syncExportLink();
            refreshCollectionHistory();
        });
        if (resetBtn) resetBtn.addEventListener("click", function () {
            historyState = {
                search: "", bin_name: "all", date_from: "", date_to: "",
                sort_by: "collected_at", sort_dir: "desc", page: 1, per_page: 10,
            };
            const search = el("collectionSearch");
            const bin = el("collectionBinFilter");
            const from = el("collectionDateFrom");
            const to = el("collectionDateTo");
            if (search) search.value = "";
            if (bin) bin.value = "all";
            if (from) from.value = "";
            if (to) to.value = "";
            if (perPage) perPage.value = "10";
            syncExportLink();
            refreshCollectionHistory();
        });
        if (retryBtn) retryBtn.addEventListener("click", refreshCollectionHistory);
        if (perPage) perPage.addEventListener("change", function () {
            readFiltersFromDom();
            historyState.page = 1;
            syncExportLink();
            refreshCollectionHistory();
        });
        if (el("collectionPrevBtn")) el("collectionPrevBtn").addEventListener("click", function () {
            historyState.page = Math.max(1, historyState.page - 1);
            refreshCollectionHistory();
        });
        if (el("collectionNextBtn")) el("collectionNextBtn").addEventListener("click", function () {
            historyState.page = (historyState.page || 1) + 1;
            refreshCollectionHistory();
        });

        document.querySelectorAll(".sort-header").forEach(function (btn) {
            btn.addEventListener("click", function () {
                const col = btn.getAttribute("data-sort");
                if (historyState.sort_by === col) {
                    historyState.sort_dir = historyState.sort_dir === "asc" ? "desc" : "asc";
                } else {
                    historyState.sort_by = col;
                    historyState.sort_dir = "desc";
                }
                historyState.page = 1;
                syncExportLink();
                refreshCollectionHistory();
            });
        });

        document.querySelectorAll(".mark-collected-btn").forEach(function (btn) {
            btn.addEventListener("click", function () {
                if (markInFlight) return;
                markInFlight = true;
                btn.disabled = true;
                const payload = {
                    bin_id: btn.getAttribute("data-bin-id"),
                    attach_route: attachRoute && attachRoute.checked,
                };
                fetch("/api/collections/mark", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        Accept: "application/json",
                        "X-Requested-With": "XMLHttpRequest",
                    },
                    body: JSON.stringify(payload),
                    credentials: "same-origin",
                }).then(function (response) {
                    return response.json().then(function (data) {
                        if (!response.ok || data.ok !== true) {
                            throw new Error(data.error || "HTTP " + response.status);
                        }
                        return data;
                    });
                }).then(function (data) {
                    const rec = data.record;
                    showActionStatus("SIMULATED DATA: " + rec.bin_name + " marked as collected (record #" +
                        rec.id + ", fill " + rec.fill_level + "%). Bin reset to " +
                        rec.reset_fill_level + "% fill / " + rec.reset_odor_level + " odor." +
                        (rec.route_id ? " Route context: " + rec.route_id + "." : ""), false);
                    updateTileFromBin({
                        id: rec.bin_id,
                        fill_level: rec.reset_fill_level,
                        odor_level: rec.reset_odor_level,
                    });
                    return refreshCollectionHistory();
                }).catch(function (err) {
                    console.error("Mark as collected failed:", err);
                    showActionStatus("Could not record collection: " +
                        (err && err.message ? err.message : "unknown error"), true);
                }).finally(function () {
                    markInFlight = false;
                    btn.disabled = false;
                });
            });
        });

        // Keep quick-action tile readings in sync with 15s simulated ticks.
        document.addEventListener("simulated-live-update", function (ev) {
            const bins = ev && ev.detail && ev.detail.bins;
            if (Array.isArray(bins)) bins.forEach(updateTileFromBin);
        });

        syncExportLink();
        refreshCollectionHistory();
    }

    window.refreshCollectionHistory = refreshCollectionHistory;
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initCollectionHistory);
    } else {
        initCollectionHistory();
    }
})();
