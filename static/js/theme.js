(function () {
  var root = document.documentElement;
  var key = root.dataset.themeKey || "family-finance-theme";
  var media = window.matchMedia("(prefers-color-scheme: dark)");
  var buttons = document.querySelectorAll("[data-theme-choice]");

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

  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      applyTheme(button.dataset.themeChoice, true);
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
