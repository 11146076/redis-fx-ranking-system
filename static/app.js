// ======================================================
// WebSocket + API
// ======================================================
const ws = new WebSocket("ws://127.0.0.1:8000/ws/rates");

let rates = {};
let currentCurr = "USD";

// ======================================================
// 初次載入資料
// ======================================================
async function loadInitialData() {
    try {
        const res = await fetch("/api/rates");
        const data = await res.json();

        rates = data;
        setActiveTab(currentCurr);
        render();
        updateTime(Math.floor(Date.now() / 1000));
    } catch (e) {
        console.error("❌ /api/rates 載入失敗", e);
    }
}
loadInitialData();

// ======================================================
// WebSocket 即時更新
// ======================================================
ws.onopen = () => {
    console.log("🌐 WebSocket 已連線");
    const s = document.getElementById("ws-status");
    s.classList.add("connected");
    s.innerHTML = `<span class="status-dot"></span> 即時連線`;
};

ws.onclose = () => {
    const s = document.getElementById("ws-status");
    s.classList.remove("connected");
    s.innerHTML = `<span class="status-dot"></span> 已斷線`;
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    updateRate(data);
    render();
    updateTime(Math.floor(Date.now() / 1000));
};

// ======================================================
// 更新單筆資料 + 排序
// ======================================================
function updateRate(data) {
    const { bank, currency, buy, sell, trend_buy, trend_sell } = data;

    if (!rates[currency]) {
        rates[currency] = { buy: [], sell: [] };
    }

    // 外幣 → 台幣（買入）高 → 低
    let buyList = rates[currency].buy.filter(x => x.bank !== bank);
    buyList.push({ bank, rate: buy, trend: trend_buy });
    buyList.sort((a, b) => b.rate - a.rate);
    rates[currency].buy = buyList;

    // 台幣 → 外幣（賣出）低 → 高
    let sellList = rates[currency].sell.filter(x => x.bank !== bank);
    sellList.push({ bank, rate: sell, trend: trend_sell });
    sellList.sort((a, b) => a.rate - b.rate);
    rates[currency].sell = sellList;
}

// ======================================================
// 幣別 Tab
// ======================================================
document.querySelectorAll(".tab").forEach(btn => {
    btn.addEventListener("click", () => {
        currentCurr = btn.dataset.curr;
        setActiveTab(currentCurr);
        render();
    });
});

function setActiveTab(curr) {
    document.querySelectorAll(".tab").forEach(b => {
        b.classList.toggle("active", b.dataset.curr === curr);
    });
}

// ======================================================
// 渲染匯率（左右兩欄）
// ======================================================
function render() {
    const container = document.getElementById("rates");
    container.innerHTML = "";

    const data = rates[currentCurr];
    if (!data) {
        container.innerHTML = "<p>資料載入中...</p>";
        return;
    }

    const buyList = data.buy || [];
    const sellList = data.sell || [];

    let html = `
      <div class="rate-columns">

        <!-- 左欄：買入 -->
        <div class="rate-column">
          <div class="currency-title">
              現鈔買入
              <span class="currency-subtitle">（${currName(currentCurr)} → 台幣）</span>
          </div>
          <table class="rate-table">
            <tr><th>排行</th><th>銀行</th><th>匯率</th></tr>
    `;

    buyList.forEach((item, i) => {
        html += `
            <tr class="${i === 0 ? "rank-top-buy" : ""}">
              <td>${i + 1}</td>
              <td>${item.bank}</td>
              <td>${item.rate} ${trendIcon(item.trend)}</td>
            </tr>
        `;
    });

    html += `
          </table>
        </div>

        <!-- 右欄：賣出 -->
        <div class="rate-column">
          <div class="currency-title">
              現鈔賣出
              <span class="currency-subtitle">（台幣 → ${currName(currentCurr)}）</span>
          </div>
          <table class="rate-table">
            <tr><th>排行</th><th>銀行</th><th>匯率</th></tr>
    `;

    sellList.forEach((item, i) => {
        html += `
            <tr class="${i === 0 ? "rank-top-sell" : ""}">
              <td>${i + 1}</td>
              <td>${item.bank}</td>
              <td>${item.rate} ${trendIcon(item.trend)}</td>
            </tr>
        `;
    });

    html += `
          </table>
        </div>

      </div>
    `;

    container.innerHTML = html;
}

// ======================================================
// 匯率換算機
// ======================================================
document.getElementById("toggle-calc").addEventListener("click", () => {
    document.getElementById("calc-box").classList.toggle("hidden");
});

document.getElementById("calc-buy").addEventListener("click", () => {
    const amt = parseFloat(document.getElementById("calc-amount").value);
    if (!amt) return;

    const best = rates[currentCurr]?.sell?.[0];
    if (!best) return;

    const result = (amt / best.rate).toFixed(4);

    document.getElementById("calc-result").textContent =
        `以 ${best.bank} 的匯率 ${best.rate}，${amt} 台幣可買到約 ${result} ${currName(currentCurr)}（不含手續費）`;
});

document.getElementById("calc-sell").addEventListener("click", () => {
    const amt = parseFloat(document.getElementById("calc-amount").value);
    if (!amt) return;

    const best = rates[currentCurr]?.buy?.[0];
    if (!best) return;

    const result = (amt * best.rate).toFixed(2);

    document.getElementById("calc-result").textContent =
        `${amt} ${currName(currentCurr)} 可換得約 ${result} 台幣（以 ${best.bank} 匯率 ${best.rate}）`;
});

// ======================================================
// 總平均統計
// ======================================================
document.getElementById("toggle-summary").addEventListener("click", async () => {
    const box = document.getElementById("summary");
    box.classList.toggle("hidden");

    if (!box.classList.contains("hidden")) {
        await loadSummaryData();
    }
});

async function loadSummaryData() {
    try {
        const res = await fetch("/api/summary");
        const data = await res.json();
        renderSummaryTable(data);
    } catch (err) {
        console.error("summary API error", err);
    }
}

function renderSummaryTable(data) {
    let html = `
        <table class="rate-table">
            <tr>
                <th>貨幣</th>
                <th>買入平均</th>
                <th>賣出平均</th>
                <th>最高買入</th>
                <th>最低賣出</th>
            </tr>
    `;

    for (const curr of Object.keys(data)) {
        const b = data[curr].buy;
        const s = data[curr].sell;

        html += `
            <tr>
                <td>${currName(curr)}</td>
                <td>${b.avg}</td>
                <td>${s.avg}</td>
                <td>${b.max}</td>
                <td>${s.min}</td>
            </tr>
        `;
    }

    html += `</table>`;
    document.getElementById("summary").innerHTML = html;
}

// ======================================================
// 工具
// ======================================================
function currName(code) {
    return {
        USD: "美金",
        JPY: "日圓",
        CNY: "人民幣",
        EUR: "歐元",
        GBP: "英鎊"
    }[code] || code;
}

function trendIcon(trend) {
    if (trend === "up") return `<span class="trend up">🔺</span>`;
    if (trend === "down") return `<span class="trend down">🔻</span>`;
    return `<span class="trend steady"></span>`;
}

function updateTime(ts) {
    const d = new Date(ts * 1000);
    document.getElementById("update-time").textContent =
        "最後更新：" + d.toLocaleString("zh-TW");
}
