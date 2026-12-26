// Restaurant panel: ticket dialog, printing, copy buttons and error messages.
(() => {
  const toast = document.getElementById("toast");
  let toastTimer;

  function showError(text) {
    toast.textContent = text; // textContent: never interpreted as HTML
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; }, 6000);
  }

  // The server answers errors with a short plain text.
  document.body.addEventListener("htmx:responseError", (event) => {
    const xhr = event.detail.xhr;
    const isText = (xhr.getResponseHeader("Content-Type") || "").startsWith("text/plain");
    const isShort = xhr.responseText.length < 200 && !xhr.responseText.includes("<");
    showError(isText || isShort ? xhr.responseText : "İşlem yapılamadı. Sayfayı yenileyin.");
  });
  document.body.addEventListener("htmx:sendError", () => {
    showError("Sunucuya ulaşılamıyor. Hiçbir değişiklik kaydedilmedi.");
  });

  const dialog = document.getElementById("ticket");
  if (dialog) {
    document.body.addEventListener("htmx:afterSwap", (event) => {
      if (event.detail.target.id !== "ticket-body") return;
      dialog.classList.remove("paper-58");
      if (!dialog.open) dialog.showModal();
      document.getElementById("note").value = "";
    });
    dialog.addEventListener("change", (event) => {
      if (event.target.name === "paper") {
        dialog.classList.toggle("paper-58", event.target.value === "58");
      }
    });
    dialog.addEventListener("click", (event) => {
      if (event.target.closest("[data-print]")) window.print();
      if (event.target.closest("[data-close]")) dialog.close();
    });
  }

  document.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-copy]");
    if (!button) return;
    const label = button.textContent;
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      button.textContent = "Kopyalandı";
    } catch {
      button.textContent = "Kopyalanamadı";
    }
    setTimeout(() => { button.textContent = label; }, 2000);
  });
})();
