const reportMode = document.getElementById("reportMode");
const reportYear = document.getElementById("reportYear");
const reportMonth = document.getElementById("reportMonth");
const reportYearControl = document.getElementById("reportYearControl");
const reportMonthControl = document.getElementById("reportMonthControl");
const customDateControls = document.getElementById("customDateControls");
const reportStartDate = document.getElementById("reportStartDate");
const reportEndDate = document.getElementById("reportEndDate");
const customGranularity = document.getElementById("customGranularity");
const status = document.getElementById("dashboardStatus");

let revenueChart = null;
let salesChart = null;
let stockStatusChart = null;
let stockAgeChart = null;

if (typeof Chart !== "undefined") {
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
}

function formatDateInput(value) {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getReportSelection() {
  const year = Number(reportYear.value);
  if (reportMode.value !== "custom" && (!Number.isInteger(year) || year < 2000 || year > 9999)) {
    return { error: "Vui lòng nhập năm hợp lệ (từ 2000 trở đi)." };
  }

  if (reportMode.value === "year") {
    return {
      start_date: `${year}-01-01`,
      end_date: `${year}-12-31`,
      granularity: "month",
    };
  }

  if (reportMode.value === "month") {
    const month = Number(reportMonth.value);
    const lastDay = new Date(year, month, 0).getDate();
    return {
      start_date: `${year}-${String(month).padStart(2, "0")}-01`,
      end_date: `${year}-${String(month).padStart(2, "0")}-${lastDay}`,
      granularity: "day",
    };
  }

  if (!reportStartDate.value || !reportEndDate.value) {
    return { error: "Hãy chọn ngày bắt đầu và ngày kết thúc." };
  }
  if (reportStartDate.value > reportEndDate.value) {
    return { error: "Ngày bắt đầu phải trước hoặc bằng ngày kết thúc." };
  }

  const granularity = customGranularity.value;
  if (granularity === "day") {
    const start = new Date(`${reportStartDate.value}T00:00:00`);
    const end = new Date(`${reportEndDate.value}T00:00:00`);
    if ((end - start) / 86400000 > 366) {
      return { error: "Báo cáo theo ngày tối đa 367 ngày; hãy chọn gom theo tháng." };
    }
  }

  return {
    start_date: reportStartDate.value,
    end_date: reportEndDate.value,
    granularity,
  };
}

function updateReportControls() {
  const isCustom = reportMode.value === "custom";
  reportYearControl.hidden = isCustom;
  reportMonthControl.hidden = reportMode.value !== "month";
  customDateControls.hidden = !isCustom;
}

window.getDashboardReportSelection = getReportSelection;

const today = new Date();
reportYear.value = today.getFullYear();
reportMonth.value = String(today.getMonth() + 1);
reportEndDate.value = formatDateInput(today);
const customStart = new Date(today);
customStart.setDate(today.getDate() - 29);
reportStartDate.value = formatDateInput(customStart);
updateReportControls();

function formatVnd(value) {
  return `${new Intl.NumberFormat("vi-VN").format(value ?? 0)} ₫`;
}

function compactVnd(value) {
  if (Math.abs(value) >= 1_000_000_000) {
    return `${(value / 1_000_000_000).toFixed(1)} tỷ`;
  }
  if (Math.abs(value) >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(0)} tr`;
  }
  return new Intl.NumberFormat("vi-VN").format(value);
}

async function fetchJson(url, label) {
  const controller = new AbortController();
  let timeout;
  const request = (async () => {
    const response = await fetch(url, {
      credentials: "same-origin",
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });

    const contentType = response.headers.get("content-type") || "";
    if (response.redirected) {
      throw new Error("Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.");
    }
    if (!response.ok) {
      throw new Error(`Dashboard API trả về HTTP ${response.status}.`);
    }
    if (!contentType.includes("application/json")) {
      throw new Error("API không trả dữ liệu JSON.");
    }

    return await response.json();
  })();

  const deadline = new Promise((_, reject) => {
    timeout = setTimeout(() => {
      controller.abort();
      reject(new Error(`${label} không phản hồi sau 10 giây.`));
    }, 10000);
  });

  try {
    return await Promise.race([request, deadline]);
  } finally {
    clearTimeout(timeout);
  }
}

function drawMonthlyCharts(rows, granularity) {
  const labels = rows.map((row) => row.label);
  const revenue = rows.map((row) => row.revenue_vnd);
  const profit = rows.map((row) => row.gross_profit_vnd);
  const sold = rows.map((row) => row.sold_count);
  const unit = granularity === "day" ? "ngày" : "tháng";
  document.getElementById("revenueChartTitle").textContent =
    `Doanh thu và lãi gộp theo ${unit}`;
  document.getElementById("salesChartTitle").textContent =
    `Số xe bán theo ${unit}`;

  if (revenueChart) {
    revenueChart.data.labels = labels;
    revenueChart.data.datasets[0].data = revenue;
    revenueChart.data.datasets[1].data = profit;
    revenueChart.update();
  } else {
    revenueChart = new Chart(document.getElementById("revenueChart"), {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Doanh thu",
            data: revenue,
            backgroundColor: "#3478c5",
            yAxisID: "y",
          },
          {
            type: "line",
            label: "Lãi gộp",
            data: profit,
            borderColor: "#19a974",
            backgroundColor: "#19a974",
            tension: 0.3,
            yAxisID: "y1",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "bottom" },
          tooltip: {
            callbacks: {
              label: (item) =>
                `${item.dataset.label}: ${formatVnd(item.parsed.y)}`,
            },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            ticks: { callback: compactVnd },
          },
          y1: {
            beginAtZero: true,
            position: "right",
            grid: { drawOnChartArea: false },
            ticks: { callback: compactVnd },
          },
        },
      },
    });
  }

  if (salesChart) {
    salesChart.data.labels = labels;
    salesChart.data.datasets[0].data = sold;
    salesChart.update();
  } else {
    salesChart = new Chart(document.getElementById("salesChart"), {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Xe đã bán",
            data: sold,
            backgroundColor: "#f2a541",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
      },
    });
  }
}

function drawInventoryCharts(data) {
  const statusLabels = data.stock_status.map((item) => item.label);
  const statusCounts = data.stock_status.map((item) => item.count);
  const ageLabels = data.stock_age.map((item) => item.label);
  const ageCounts = data.stock_age.map((item) => item.count);

  if (stockStatusChart) {
    stockStatusChart.data.labels = statusLabels;
    stockStatusChart.data.datasets[0].data = statusCounts;
    stockStatusChart.update();
  } else {
    stockStatusChart = new Chart(document.getElementById("stockStatusChart"), {
      type: "doughnut",
      data: {
        labels: statusLabels,
        datasets: [
          {
            data: statusCounts,
            backgroundColor: ["#3478c5", "#f2a541", "#19a974", "#94a3b8"],
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: "bottom" },
          tooltip: {
            callbacks: {
              label: (item) =>
                `${item.label}: ${new Intl.NumberFormat("vi-VN").format(item.parsed)} xe`,
            },
          },
        },
      },
    });
  }

  if (stockAgeChart) {
    stockAgeChart.data.labels = ageLabels;
    stockAgeChart.data.datasets[0].data = ageCounts;
    stockAgeChart.update();
  } else {
    stockAgeChart = new Chart(document.getElementById("stockAgeChart"), {
      type: "bar",
      data: {
        labels: ageLabels,
        datasets: [
          {
            label: "Số xe",
            data: ageCounts,
            backgroundColor: "#7b61a8",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { beginAtZero: true, ticks: { precision: 0 } },
        },
      },
    });
  }
}

async function refreshDashboard() {
  status.textContent = "Đang tải số liệu...";
  const selection = getReportSelection();
  if (selection.error) {
    status.textContent = selection.error;
    return;
  }
  const query = new URLSearchParams(selection).toString();
  const errors = [];
  let results;
  try {
    results = await Promise.allSettled([
      fetchJson(`/dashboard/data/summary?${query}`, "Thẻ tổng quan"),
      fetchJson(`/dashboard/data/monthly?${query}`, "Biểu đồ bán hàng"),
      fetchJson("/dashboard/data/inventory", "Biểu đồ kho"),
    ]);
  } catch (error) {
    status.textContent = `Không thể tải dashboard: ${error.message}`;
    return;
  }

  if (results[0].status === "fulfilled") {
    const summary = results[0].value;
    document.getElementById("revenueKpi").textContent = formatVnd(
      summary.revenue_vnd,
    );
    document.getElementById("profitKpi").textContent = formatVnd(
      summary.gross_profit_vnd,
    );
    document.getElementById("soldKpi").textContent = new Intl.NumberFormat(
      "vi-VN",
    ).format(summary.sold_count);
    document.getElementById("stockKpi").textContent = new Intl.NumberFormat(
      "vi-VN",
    ).format(summary.stock_count);
  } else {
    errors.push(`Thẻ tổng quan: ${results[0].reason.message}`);
  }

  if (results[1].status === "fulfilled") {
    try {
      drawMonthlyCharts(results[1].value.series, selection.granularity);
    } catch (error) {
      errors.push(`Biểu đồ bán hàng: ${error.message}`);
    }
  } else {
    errors.push(`Biểu đồ bán hàng: ${results[1].reason.message}`);
  }

  if (results[2].status === "fulfilled") {
    try {
      drawInventoryCharts(results[2].value);
    } catch (error) {
      errors.push(`Biểu đồ kho: ${error.message}`);
    }
  } else {
    errors.push(`Biểu đồ kho: ${results[2].reason.message}`);
  }

  status.textContent = errors.length
    ? errors.join(" | ")
    : `Đã cập nhật lúc ${new Intl.DateTimeFormat("vi-VN", { timeStyle: "medium" }).format(new Date())}. Tự làm mới mỗi 30 giây.`;
}

[
  reportMode,
  reportYear,
  reportMonth,
  reportStartDate,
  reportEndDate,
  customGranularity,
].forEach((control) => {
  control.addEventListener("change", () => {
    updateReportControls();
    refreshDashboard();
  });
});
refreshDashboard();
setInterval(refreshDashboard, 30000);
