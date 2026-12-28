// Customer page: sound, vibration and title change when the order is ready.
(() => {
  const alerts = document.getElementById("alerts");
  const enable = document.getElementById("enable-alerts");
  const keepAwake = document.getElementById("keep-awake");
  const offline = document.getElementById("offline");
  let audio = null;
  let wakeLock = null;

  const status = () => document.getElementById("order-status").dataset.status;
  const waitingTitle = document.title;
  let shown = status(); // The status that the customer saw last.

  // Three double beeps, made by the browser itself (no sound file to load).
  function ring() {
    if (!audio) return;
    for (let i = 0; i < 6; i += 1) {
      const start = audio.currentTime + Math.floor(i / 2) * 0.9 + (i % 2) * 0.25;
      const tone = audio.createOscillator();
      const volume = audio.createGain();
      tone.frequency.value = i % 2 ? 1175 : 880;
      volume.gain.setValueAtTime(0.0001, start);
      volume.gain.exponentialRampToValueAtTime(0.6, start + 0.02);
      volume.gain.exponentialRampToValueAtTime(0.0001, start + 0.22);
      tone.connect(volume).connect(audio.destination);
      tone.start(start);
      tone.stop(start + 0.25);
    }
  }

  async function requestWakeLock() {
    try {
      wakeLock = await navigator.wakeLock.request("screen");
    } catch {
      keepAwake.checked = false;
    }
  }

  // Browsers allow sound only after a tap, so the customer decides.
  enable.addEventListener("click", async () => {
    audio = new (window.AudioContext || window.webkitAudioContext)();
    await audio.resume();
    enable.hidden = true;
    document.getElementById("alerts-on").hidden = false;
  });

  if ("wakeLock" in navigator) {
    document.getElementById("keep-awake-row").hidden = false;
    keepAwake.addEventListener("change", () => {
      if (keepAwake.checked) requestWakeLock();
      else if (wakeLock) wakeLock.release();
    });
    // The browser drops the lock when the page is hidden; take it again.
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible" && keepAwake.checked) requestWakeLock();
    });
  }

  function update() {
    const current = status();
    const changed = current !== shown; // The page keeps polling, so ring only once.
    shown = current;
    alerts.hidden = current !== "PREPARING";
    document.title = current === "READY" ? alerts.dataset.readyTitle : waitingTitle;
    if (current === "READY" && changed) {
      ring();
      if (audio && navigator.vibrate) navigator.vibrate([400, 150, 400, 150, 800]);
    }
    if (alerts.hidden && wakeLock) wakeLock.release();
    if (current === "PREPARING" && changed && keepAwake.checked) requestWakeLock();
  }

  document.body.addEventListener("htmx:afterSettle", () => {
    offline.hidden = true;
    update();
  });
  for (const name of ["htmx:sendError", "htmx:responseError"]) {
    document.body.addEventListener(name, () => { offline.hidden = false; });
  }
  update();
})();
