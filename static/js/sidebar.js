(function () {
  var root = document.documentElement;
  var sidebar = document.getElementById("primary-sidebar");
  if (!sidebar) return;

  var toggle = sidebar.querySelector(".sidebar-toggle");
  var storageKey = "family-finance-sidebar-collapsed";
  if (!toggle) return;

  function readCollapsedPreference() {
    try {
      return localStorage.getItem(storageKey) === "true";
    } catch (error) {
      if (error.name !== "SecurityError") throw error;
      return false;
    }
  }

  function setCollapsed(collapsed, persist) {
    if (collapsed) {
      root.dataset.sidebarCollapsed = "true";
    } else {
      delete root.dataset.sidebarCollapsed;
    }
    var label = collapsed ? "Expandir menú" : "Contraer menú";
    toggle.setAttribute("aria-expanded", String(!collapsed));
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
    if (persist) {
      try {
        localStorage.setItem(storageKey, String(collapsed));
      } catch (error) {
        if (error.name !== "SecurityError") throw error;
      }
    }
  }

  setCollapsed(readCollapsedPreference(), false);
  toggle.addEventListener("click", function () {
    setCollapsed(root.dataset.sidebarCollapsed !== "true", true);
  });

})();
