// Statistics page: bar chart of orders per hour, and the custom date fields.
(() => {
  const period = document.getElementById("period");
  const toggle = () => {
    document.querySelectorAll(".field.custom").forEach((field) => {
      field.hidden = period.value !== "custom";
    });
  };
  period.addEventListener("change", toggle);
  toggle();

  const canvas = document.getElementById("hours-chart");
  if (!canvas) return;
  const hours = JSON.parse(document.getElementById("hours-data").textContent);
  const used = hours.map((count, hour) => (count ? hour : null)).filter((hour) => hour !== null);
  const labels = [];
  for (let hour = used[0]; hour <= used[used.length - 1]; hour += 1) labels.push(hour);
  Chart.defaults.font.family = "Barlow, system-ui, sans-serif";
  Chart.defaults.font.size = 14;
  Chart.defaults.color = "#55616e";
  new Chart(canvas, {
    type: "bar",
    data: {
      labels: labels.map((hour) => `${String(hour).padStart(2, "0")}:00`),
      datasets: [{ data: labels.map((hour) => hours[hour]), backgroundColor: "#17212b", borderRadius: 4 }],
    },
    options: {
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false } },
        y: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "#e6eaee" } },
      },
    },
  });
})();
