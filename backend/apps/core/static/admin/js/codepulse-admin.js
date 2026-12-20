(function () {
  "use strict";

  var STORAGE_KEY = "cp_sidebar_collapsed";
  var DESKTOP_QUERY = "(min-width: 901px)";
  var MOBILE_QUERY = "(max-width: 900px)";

  function isPersian() {
    return (document.documentElement.lang || "").toLowerCase().indexOf("fa") === 0;
  }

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
      best.setAttribute("aria-current", "page");
    }
  }

  function centerActiveLink() {
    var best = document.querySelector(".cp-sidebar a.cp-nav-link.is-active");
    var sidebarEl = document.querySelector(".cp-sidebar");
    if (!best || !sidebarEl || window.matchMedia(MOBILE_QUERY).matches) return;
    var linkRect = best.getBoundingClientRect();
    var barRect = sidebarEl.getBoundingClientRect();
    var target = sidebarEl.scrollTop + (linkRect.top - barRect.top) - (barRect.height - linkRect.height) / 2;
    sidebarEl.scrollTop = Math.max(0, Math.min(target, sidebarEl.scrollHeight - sidebarEl.clientHeight));
  }

  function addTableLabels() {
    var table = document.getElementById("result_list");
    if (!table) return;
    var headers = Array.prototype.slice.call(table.querySelectorAll("thead th"));
    if (!headers.length) return;
    var labels = headers.map(function (th) {
      var copy = th.cloneNode(true);
      copy.querySelectorAll("input, button, a[aria-label]").forEach(function (el) {
        el.remove();
      });
      return (copy.textContent || "").replace(/\s+/g, " ").trim();
    });
    var rowName = function (row) {
      var first = row.querySelector("th, td");
      return first ? (first.innerText || "").replace(/\s+/g, " ").trim().slice(0, 80) : "";
    };
    table.querySelectorAll("tbody tr").forEach(function (row) {
      Array.prototype.slice.call(row.children).forEach(function (cell, index) {
        if (cell.tagName !== "TD" && cell.tagName !== "TH") return;
        var label = labels[index] || "";
        if (label) cell.setAttribute("data-label", label);
        cell.querySelectorAll("input, select, textarea").forEach(function (control) {
          if (control.type === "hidden" || controlName(control)) return;
          var name = label || (isPersian() ? "فیلد" : "Field");
          var owner = rowName(row);
          if (owner && owner !== name) name += ": " + owner;
          control.setAttribute("aria-label", name);
        });
      });
    });
  }

  function controlName(el) {
    var name = (el.getAttribute("aria-label") || "").trim();
    if (name) return name;
    if (el.labels && el.labels.length) {
      name = Array.prototype.slice.call(el.labels).map(function (label) {
        return (label.innerText || "").trim() || (label.querySelector("img[alt]") ? label.querySelector("img[alt]").alt : "");
      }).join(" ").trim();
    }
    return name || (el.getAttribute("title") || "").trim();
  }

  function enhanceFieldLabels() {
    document.querySelectorAll("#changelist-search input[name='q'], #changelist-search input[type='search']").forEach(function (input) {
      if (input.hasAttribute("aria-label")) return;
      var submit = document.querySelector("#changelist-search input[type='submit']");
      input.setAttribute("aria-label", (submit && submit.value) || (isPersian() ? "جستجو" : "Search"));
    });

    document.querySelectorAll(".form-row input, .form-row select, .form-row textarea").forEach(function (el) {
      if (el.type === "hidden" || controlName(el)) return;
      var row = el.closest(".form-row");
      var label = row ? row.querySelector("label") : null;
      var text = label ? (label.innerText || "").replace(/\s+/g, " ").replace(/[:：]\s*$/, "").trim() : "";
      if (!text || /^\*$/.test(text)) {
        var group = el.closest(".flex-container");
        var groupLabel = group && group.parentElement ? group.parentElement.querySelector("label") : null;
        text = groupLabel ? (groupLabel.innerText || "").replace(/\s+/g, " ").replace(/[:：]\s*$/, "").trim() : "";
      }
      if (!text) text = el.name || (isPersian() ? "فیلد" : "Field");
      if (el.type === "time" || /_1$/.test(el.name || "")) text += isPersian() ? " (زمان)" : " (time)";
      el.setAttribute("aria-label", text);
    });

    document.querySelectorAll("a[id^='calendarlink'], a[id^='clocklink']").forEach(function (link) {
      if (controlName(link)) return;
      link.setAttribute("aria-label", link.id.indexOf("clocklink") === 0
        ? (isPersian() ? "باز کردن انتخاب زمان" : "Open time picker")
        : (isPersian() ? "باز کردن تقویم" : "Open calendar"));
    });
  }

  function addEmptyChangelistState() {
    var table = document.getElementById("result_list");
    if (!table) return;
    var body = table.querySelector("tbody");
    if (!body || body.querySelector("tr")) return;
    if (table.closest(".cp-empty-added")) return;
    var wrapper = table.closest(".results");
    if (!wrapper) return;
    wrapper.classList.add("cp-empty-added");
    var message = document.createElement("p");
    message.className = "cp-inline-empty";
    message.textContent = isPersian() ? "نتیجه‌ای یافت نشد." : "No results match this view.";
    wrapper.parentNode.insertBefore(message, wrapper);
    table.style.display = "none";
  }

  function setupSidebar() {
    var root = document.documentElement;
    var body = document.body;
    var sidebar = document.querySelector(".cp-sidebar");
    var overlay = document.querySelector("[data-cp-sidebar-close]");
    var menuToggle = document.querySelector("[data-cp-menu-toggle]");
    var collapseBtn = document.querySelector("[data-cp-sidebar-collapse]");
    var desktopQuery = window.matchMedia(DESKTOP_QUERY);
    var mobileQuery = window.matchMedia(MOBILE_QUERY);
    var lastFocused = null;

    function isCollapsed() {
      return root.classList.contains("cp-sidebar-collapsed");
    }

    function syncCollapseUi() {
      if (!collapseBtn) return;
      var collapsed = isCollapsed();
      var label = collapsed
        ? collapseBtn.getAttribute("data-label-expand") || (isPersian() ? "باز کردن نوار کناری" : "Expand sidebar")
        : collapseBtn.getAttribute("data-label-collapse") || (isPersian() ? "جمع کردن نوار کناری" : "Collapse sidebar");
      collapseBtn.setAttribute("aria-expanded", collapsed ? "false" : "true");
      if (!collapseBtn.getAttribute("data-label-expand")) {
        collapseBtn.setAttribute("data-label-expand", isPersian() ? "باز کردن نوار کناری" : "Expand sidebar");
        collapseBtn.setAttribute("data-label-collapse", isPersian() ? "جمع کردن نوار کناری" : "Collapse sidebar");
      }
      collapseBtn.setAttribute("aria-label", label);
      collapseBtn.setAttribute("title", label);

      document.querySelectorAll(".cp-sidebar a.cp-nav-link[data-tooltip]").forEach(function (link) {
        if (collapsed && desktopQuery.matches) {
          link.setAttribute("title", link.getAttribute("data-tooltip"));
        } else {
          link.removeAttribute("title");
        }
      });
    }

    function persistCollapsed(value) {
      try {
        window.localStorage.setItem(STORAGE_KEY, value ? "1" : "0");
      } catch (error) {}
    }

    if (collapseBtn) {
      syncCollapseUi();
      collapseBtn.addEventListener("click", function () {
        root.classList.toggle("cp-sidebar-collapsed");
        persistCollapsed(isCollapsed());
        syncCollapseUi();
      });
    }

    function isDrawerOpen() {
      return body.classList.contains("cp-nav-open");
    }

    function setDrawer(open, options) {
      options = options || {};
      body.classList.toggle("cp-nav-open", open);
      if (menuToggle) {
        menuToggle.setAttribute("aria-expanded", open ? "true" : "false");
        menuToggle.setAttribute("aria-label", open
          ? (isPersian() ? "بستن منو" : "Close navigation")
          : (isPersian() ? "باز کردن منو" : "Open navigation"));
      }
      if (overlay) overlay.hidden = !open;
      if (sidebar) sidebar.setAttribute("aria-hidden", open ? "false" : "true");
      if (open) {
        lastFocused = document.activeElement;
        var firstLink = sidebar ? sidebar.querySelector("a.cp-nav-link, button, input, select") : null;
        if (firstLink) firstLink.focus();
      } else if (options.restoreFocus && lastFocused && typeof lastFocused.focus === "function") {
        lastFocused.focus();
      }
    }

    if (sidebar) sidebar.setAttribute("aria-hidden", "true");
    if (menuToggle) {
      menuToggle.addEventListener("click", function () {
        setDrawer(!isDrawerOpen());
      });
    }
    if (overlay) {
      overlay.addEventListener("click", function () {
        setDrawer(false, { restoreFocus: true });
      });
    }
    if (sidebar) {
      sidebar.addEventListener("click", function (event) {
        var target = event.target.closest("a");
        if (target && mobileQuery.matches && isDrawerOpen()) {
          body.classList.remove("cp-nav-open");
          if (menuToggle) menuToggle.setAttribute("aria-expanded", "false");
          if (overlay) overlay.hidden = true;
        }
      });
    }

    document.addEventListener("keydown", function (event) {
      if (!isDrawerOpen()) return;
      if (event.key === "Escape") {
        event.preventDefault();
        setDrawer(false, { restoreFocus: true });
        return;
      }
      if (event.key === "Tab" && sidebar) {
        var focusable = Array.prototype.slice.call(
          sidebar.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])')
        ).filter(function (el) {
          return el.offsetParent !== null;
        });
        if (!focusable.length) return;
        var first = focusable[0];
        var last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    });

    function onViewportChange() {
      if (desktopQuery.matches && isDrawerOpen()) {
        setDrawer(false);
      }
      if (collapseBtn) collapseBtn.hidden = false;
      syncCollapseUi();
    }
    if (desktopQuery.addEventListener) {
      desktopQuery.addEventListener("change", onViewportChange);
      mobileQuery.addEventListener("change", onViewportChange);
    } else {
      desktopQuery.addListener(onViewportChange);
      mobileQuery.addListener(onViewportChange);
    }

    // If storage was blocked, the early script may not have run. Restore state here too.
    if (!isCollapsed()) {
      try {
        if (window.localStorage.getItem(STORAGE_KEY) === "1") {
          root.classList.add("cp-sidebar-collapsed");
          syncCollapseUi();
        }
      } catch (error) {}
    }
  }

  function setupLanguageSwitch() {
    document.querySelectorAll("[data-cp-language]").forEach(function (select) {
      select.addEventListener("change", function () {
        var form = select.closest("form");
        if (!form) return;
        if (typeof form.requestSubmit === "function") {
          form.requestSubmit();
        } else {
          form.submit();
        }
      });
    });
  }

  function setupSubmitStates() {
    document.addEventListener("submit", function (event) {
      var form = event.target;
      if (!(form instanceof HTMLFormElement)) return;

      if (form.hasAttribute("data-confirm")) {
        var text = form.getAttribute("data-confirm") || (isPersian() ? "آیا مطمئن هستید؟" : "Are you sure?");
        if (!window.confirm(text)) {
          event.preventDefault();
          return;
        }
      }

      if (form.getAttribute("data-cp-submitting") === "1") {
        event.preventDefault();
        return;
      }

      var method = (form.getAttribute("method") || "get").toLowerCase();
      if (method === "get") return;

      form.setAttribute("data-cp-submitting", "1");
      form.setAttribute("aria-busy", "true");
      var button = event.submitter || form.querySelector('button[type="submit"], input[type="submit"]');
      if (button) {
        button.classList.add("is-busy");
        button.setAttribute("aria-busy", "true");
      }
      // Re-enable if the browser keeps the page (validation, back button, download).
      window.setTimeout(function () {
        if (document.visibilityState === "visible") {
          form.removeAttribute("data-cp-submitting");
          form.removeAttribute("aria-busy");
          if (button) {
            button.classList.remove("is-busy");
            button.removeAttribute("aria-busy");
          }
        }
      }, 6000);
    });
  }

  function setupAccessButtons() {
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
  }

  // Date/time widgets add their calendar links on window load.
  window.addEventListener("load", enhanceFieldLabels);

  document.addEventListener("DOMContentLoaded", function () {
    markActiveLink();
    centerActiveLink();
    addTableLabels();
    enhanceFieldLabels();
    addEmptyChangelistState();
    setupSidebar();
    setupLanguageSwitch();
    setupSubmitStates();
    setupAccessButtons();
  });
})();
