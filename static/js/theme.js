(function () {
  var root = document.documentElement;
  var key = root.dataset.themeKey || "family-finance-theme";
  var media = window.matchMedia("(prefers-color-scheme: dark)");
  var buttons = document.querySelectorAll("[data-theme-choice]");
  var themeControl = document.querySelector("[data-theme-control]");

  function applyTheme(choice, persist) {
    var validChoice = ["light", "dark", "system"].indexOf(choice) !== -1 ? choice : "system";
    root.dataset.themeChoice = validChoice;
    root.dataset.theme = validChoice === "system" ? (media.matches ? "dark" : "light") : validChoice;

    buttons.forEach(function (button) {
      button.setAttribute("aria-pressed", String(button.dataset.themeChoice === validChoice));
    });

    if (persist) {
      try {
        localStorage.setItem(key, validChoice);
      } catch (error) {
        if (error.name !== "SecurityError") throw error;
      }
    }
  }

  function setThemeOptionsOpen(open) {
    if (!themeControl) return;
    themeControl.classList.toggle("is-open", open);
    buttons.forEach(function (button) {
      button.setAttribute(
        "aria-expanded",
        String(open && button.getAttribute("aria-pressed") === "true")
      );
    });
  }

  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      if (root.dataset.sidebarCollapsed === "true" && themeControl) {
        if (button.getAttribute("aria-pressed") === "true") {
          setThemeOptionsOpen(!themeControl.classList.contains("is-open"));
          return;
        }
        applyTheme(button.dataset.themeChoice, true);
        setThemeOptionsOpen(false);
        buttons.forEach(function (option) {
          if (option.getAttribute("aria-pressed") === "true") option.focus();
        });
        return;
      }
      applyTheme(button.dataset.themeChoice, true);
    });
  });

  document.addEventListener("click", function (event) {
    if (themeControl && !themeControl.contains(event.target)) setThemeOptionsOpen(false);
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || !themeControl || !themeControl.classList.contains("is-open")) {
      return;
    }
    setThemeOptionsOpen(false);
    buttons.forEach(function (button) {
      if (button.getAttribute("aria-pressed") === "true") button.focus();
    });
  });

  var updateSystemTheme = function () {
    if (root.dataset.themeChoice === "system") applyTheme("system", false);
  };
  if (media.addEventListener) {
    media.addEventListener("change", updateSystemTheme);
  } else {
    media.addListener(updateSystemTheme);
  }

  applyTheme(root.dataset.themeChoice || "system", false);
})();
