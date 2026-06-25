/* =====================================================================
   CHARTS.JS — initializes the two Chart.js charts on the student
   analytics page. Expects window.slAnalyticsData to be set inline
   by analytics.html with months_labels/months_data/genre_labels/genre_data.
===================================================================== */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    var data = window.slAnalyticsData;
    if (!data || typeof Chart === "undefined") return;

    var root = document.documentElement;
    var ink = getComputedStyle(root).getPropertyValue("--ink").trim() || "#21262D";
    var brass = getComputedStyle(root).getPropertyValue("--brass").trim() || "#C08A3E";
    var sage = getComputedStyle(root).getPropertyValue("--sage").trim() || "#5C7A5C";
    var hairline = getComputedStyle(root).getPropertyValue("--hairline").trim() || "#DCD3BF";

    var palette = [brass, sage, "#B5474B", "#6B4226", "#7C8FA6", "#9C7BB0"];

    var monthsCanvas = document.getElementById("monthsChart");
    if (monthsCanvas && data.monthsLabels.length) {
      new Chart(monthsCanvas, {
        type: "bar",
        data: {
          labels: data.monthsLabels,
          datasets: [
            {
              label: "Books read",
              data: data.monthsData,
              backgroundColor: brass,
              borderRadius: 6,
              maxBarThickness: 36,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: ink }, grid: { display: false } },
            y: { beginAtZero: true, ticks: { color: ink, stepSize: 1 }, grid: { color: hairline } },
          },
        },
      });
    } else if (monthsCanvas) {
      monthsCanvas.replaceWith(emptyMessage("No monthly reading data yet — return a book to see this chart fill in."));
    }

    var genreCanvas = document.getElementById("genreChart");
    if (genreCanvas && data.genreLabels.length) {
      new Chart(genreCanvas, {
        type: "doughnut",
        data: {
          labels: data.genreLabels,
          datasets: [{ data: data.genreData, backgroundColor: palette, borderWidth: 0 }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom", labels: { color: ink } } },
        },
      });
    } else if (genreCanvas) {
      genreCanvas.replaceWith(emptyMessage("No genre data yet — borrow a few books to build your reading profile."));
    }
  });

  function emptyMessage(text) {
    var div = document.createElement("div");
    div.className = "sl-empty-state";
    div.innerHTML = '<i class="fa-solid fa-chart-pie"></i><p class="mb-0">' + text + "</p>";
    return div;
  }
})();
