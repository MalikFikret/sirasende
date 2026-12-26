// Display board: warn when the numbers may be old.
(() => {
  const offline = document.getElementById("offline");
  document.body.addEventListener("htmx:afterSwap", () => { offline.hidden = true; });
  for (const name of ["htmx:sendError", "htmx:responseError"]) {
    document.body.addEventListener(name, () => { offline.hidden = false; });
  }
})();
