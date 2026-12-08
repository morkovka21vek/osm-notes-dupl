(function () {
  "use strict";

  function setButtonState(button, text) {
    var original = button.dataset.originalText || button.textContent;
    button.dataset.originalText = original;
    button.textContent = text;
    window.setTimeout(function () {
      button.textContent = original;
    }, 1400);
  }

  function fallbackCopy(value) {
    var field = document.createElement("textarea");
    field.value = value;
    field.setAttribute("readonly", "");
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    field.select();
    var copied = false;
    try {
      copied = document.execCommand("copy");
    } catch (_error) {
      copied = false;
    }
    field.remove();
    return copied;
  }

  document.querySelectorAll("[data-copy]").forEach(function (button) {
    button.addEventListener("click", async function () {
      var value = button.getAttribute("data-copy") || "";
      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(value);
          setButtonState(button, "Copied");
        } else {
          setButtonState(button, fallbackCopy(value) ? "Copied" : "Copy failed");
        }
      } catch (_error) {
        setButtonState(button, fallbackCopy(value) ? "Copied" : "Copy failed");
      }
    });
  });

  var countryFilter = document.getElementById("country-filter");
  if (countryFilter) {
    var countryLinks = Array.from(document.querySelectorAll(".country-link"));
    countryFilter.addEventListener("input", function () {
      var query = countryFilter.value.trim().toLowerCase();
      countryLinks.forEach(function (link) {
        link.hidden = !link.textContent.toLowerCase().includes(query);
      });
    });
  }

  var groupFilter = document.getElementById("group-filter");
  if (groupFilter) {
    var groups = Array.from(document.querySelectorAll(".duplicate-group"));
    var count = document.getElementById("result-count");
    var empty = document.getElementById("no-results");

    function filterGroups() {
      var query = groupFilter.value.trim().toLowerCase();
      var visible = 0;
      groups.forEach(function (group) {
        var matches = (group.dataset.search || "").toLowerCase().includes(query);
        group.hidden = !matches;
        if (matches) visible += 1;
      });
      if (count) count.textContent = visible + " / " + groups.length + " groups";
      if (empty) empty.classList.toggle("hidden", visible !== 0);
    }

    groupFilter.addEventListener("input", filterGroups);
    filterGroups();
  }
})();
