/* =====================================================================
   SCRIPT.JS — global UI behaviors: dark mode toggle, alert auto-dismiss,
   tooltip init, small convenience helpers used across pages.
===================================================================== */
(function () {
  "use strict";

  /* ---------------- DARK MODE ---------------- */
  var root = document.documentElement;
  var toggleBtn = document.getElementById("darkModeToggle");
  var STORAGE_KEY = "sl-theme";

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    if (toggleBtn) {
      var icon = toggleBtn.querySelector("i");
      if (icon) {
        icon.className = theme === "dark" ? "fa-solid fa-sun" : "fa-solid fa-moon";
      }
    }
  }

  var savedTheme = localStorage.getItem(STORAGE_KEY);
  if (savedTheme) {
    applyTheme(savedTheme);
  } else {
    var prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(prefersDark ? "dark" : "light");
  }

  if (toggleBtn) {
    toggleBtn.addEventListener("click", function () {
      var current = root.getAttribute("data-theme") === "dark" ? "dark" : "light";
      var next = current === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem(STORAGE_KEY, next);
    });
  }

  /* ---------------- ALERT AUTO-DISMISS ---------------- */
  document.addEventListener("DOMContentLoaded", function () {
    var alerts = document.querySelectorAll(".sl-alert");
    alerts.forEach(function (el) {
      setTimeout(function () {
        if (window.bootstrap && window.bootstrap.Alert) {
          var instance = window.bootstrap.Alert.getOrCreateInstance(el);
          instance.close();
        } else {
          el.style.display = "none";
        }
      }, 6000);
    });

    /* Star-rating quick UI: highlight on hover/select for .sl-star-input groups */
    document.querySelectorAll(".sl-star-input").forEach(function (group) {
      var stars = group.querySelectorAll("[data-star]");
      stars.forEach(function (star) {
        star.addEventListener("click", function () {
          var val = star.getAttribute("data-star");
          var hidden = group.parentElement.querySelector('select[name="rating"]');
          if (hidden) hidden.value = val;
          stars.forEach(function (s) {
            s.classList.toggle("active", parseInt(s.getAttribute("data-star"), 10) <= parseInt(val, 10));
          });
        });
      });
    });

    /* Confirm before destructive actions (delete book, etc.) */
    document.querySelectorAll("[data-confirm]").forEach(function (el) {
      el.addEventListener("click", function (e) {
        if (!window.confirm(el.getAttribute("data-confirm"))) {
          e.preventDefault();
        }
      });
    });
  });
})();
