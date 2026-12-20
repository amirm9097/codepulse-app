(function () {
  "use strict";

  function markActiveLink() {
    var links = Array.prototype.slice.call(document.querySelectorAll(".cp-sidebar a.cp-nav-link"));
    var path = window.location.pathname;
    var best = null;
    var bestLength = -1;
    links.forEach(function (link) {
      var url;
      try {
        url = new URL(link.href, window.location.origin);
      } catch (error) {
        return;
      }
      if (url.origin !== window.location.origin) return;
      var target = url.pathname;
      var isMatch = target === path || (target !== "/" && path.indexOf(target) === 0);
      if (!isMatch) return;
      if (link.classList.contains("cp-nav-dashboard") && target !== path) return;
      if (target.length > bestLength) {
        best = link;
        bestLength = target.length;
      }
    });
    if (best) {
      best.classList.add("is-active");
      var sidebarEl = document.querySelector(".cp-sidebar");
      if (sidebarEl) {
        var linkRect = best.getBoundingClientRect();
        var barRect = sidebarEl.getBoundingClientRect();
        var target =
          sidebarEl.scrollTop +
          (linkRect.top - barRect.top) -
          (barRect.height - linkRect.height) / 2;
        sidebarEl.scrollTop = Math.max(
          0,
          Math.min(target, sidebarEl.scrollHeight - sidebarEl.clientHeight)
        );
      }
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    markActiveLink();

    var toggle = document.querySelector("[data-cp-menu-toggle]");
    if (toggle) {
      toggle.addEventListener("click", function () {
        document.body.classList.toggle("cp-nav-open");
      });
    }

    var sidebar = document.querySelector(".cp-sidebar");
    if (sidebar) {
      sidebar.addEventListener("click", function (event) {
        var target = event.target.closest("a");
        if (target) document.body.classList.remove("cp-nav-open");
      });
    }

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") document.body.classList.remove("cp-nav-open");
    });

    // Destructive actions need one clear confirmation.
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        if (!window.confirm(form.getAttribute("data-confirm") || "Are you sure?")) {
          event.preventDefault();
        }
      });
    });

    // Admin access checkboxes: select all / clear all inside one admin card.
    document.querySelectorAll("[data-cp-check-all]").forEach(function (button) {
      button.addEventListener("click", function () {
        var form = button.closest("form");
        if (!form) return;
        form.querySelectorAll('input[type="checkbox"][name="sections"]').forEach(function (box) {
          box.checked = true;
        });
      });
    });
    document.querySelectorAll("[data-cp-check-none]").forEach(function (button) {
      button.addEventListener("click", function () {
        var form = button.closest("form");
        if (!form) return;
        form.querySelectorAll('input[type="checkbox"][name="sections"]').forEach(function (box) {
          box.checked = false;
        });
      });
    });
  });
})();
