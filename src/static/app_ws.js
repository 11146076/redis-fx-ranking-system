const ws = new WebSocket("ws://127.0.0.1:8000/ws/rates");

let rates = {};
let currentCurr = "USD";

// ---------------------------------------------------------
// 首次載入：呼叫 /api/rates 拿目前排行榜 + 漲跌
// ---------------------------------------------------------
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

// ---------------------------------------------------------
// WebSocket 即時更新：有新資料就更新該銀行 + 重新排序
// ---------------------------------------------------------
ws.onopen = () => {
    console.log("🌐 WebSocket 已連線");
};

ws.onclose = () => {
    console.log("❌ WebSocket 已斷線");
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    updateRate(data);
    render();
    updateTime(Math.floor(Date.now() / 1000));
};

function updateRate(data) {
    const { bank, currency, buy, sell, trend_buy, trend_sell } = data;

    if (!rates[currency]) {
        rates[currency] = { buy: [], sell: [] };
    }

    // 買入：高到低
    let buyList = rates[currency].buy.filter(x => x.bank !== bank);
    buyList.push({ bank, rate: buy, trend: trend_buy || "same" });
    buyList.sort((a, b) => b.rate - a.rate);
    rates[currency].buy = buyList;

    // 賣出：低到高
    let sellList = rates[currency].sell.filter(x => x.bank !== bank);
    sellList.push({ bank, rate: sell, trend: trend_sell || "same" });
    sellList.sort((a, b) => a.rate - b.rate);
    rates[currency].sell = sellList;
}

// ---------------------------------------------------------
// 幣別 Tab 切換 + active 樣式
// ---------------------------------------------------------
document.querySelectorAll(".tab").forEach(btn => {
    btn.addEventListener("click", () => {
        currentCurr = btn.dataset.curr;
        setActiveTab(currentCurr);
        render();
    });
});

function setActiveTab(curr) {
    document.querySelectorAll(".tab").forEach(b => {
        if (b.dataset.curr === curr) b.classList.add("active");
        else b.classList.remove("active");
    });
}

// ---------------------------------------------------------
// 畫面渲染：左右兩欄（現鈔買入 / 現鈔賣出）
// ---------------------------------------------------------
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
        <div class="rate-column">
          <div class="currency-title">現鈔買入（${currName(currentCurr)} → 台幣）</div>
          <table class="rate-table">
            <tr><th>排行</th><th>銀行</th><th>匯率</th></tr>
    `;

    // ⭐ 並列排名（買入）
    let lastRate = null;
    let rank = 0;
    let displayRank = 0;

    buyList.forEach((item) => {
        rank++;
        if (item.rate !== lastRate) {
            displayRank = rank;   // 新匯率 → 更新排名
            lastRate = item.rate;
        }

        html += `
            <tr class="${displayRank === 1 ? "rank-1" : ""}">
                <td>${displayRank}</td>
                <td>${item.bank}</td>
                <td>
                    ${item.rate}
                    <span class="trend ${item.trend || "same"}">${trendIcon(item.trend)}</span>
                </td>
            </tr>
        `;
    });

    html += `
          </table>
        </div>

        <div class="rate-column">
          <div class="currency-title">現鈔賣出（台幣 → ${currName(currentCurr)}）</div>
          <table class="rate-table">
            <tr><th>排行</th><th>銀行</th><th>匯率</th></tr>
    `;

    // ⭐ 並列排名（賣出）
    let lastRateS = null;
    let rankS = 0;
    let displayRankS = 0;

    sellList.forEach((item) => {
        rankS++;
        if (item.rate !== lastRateS) {
            displayRankS = rankS;
            lastRateS = item.rate;
        }

        html += `
            <tr class="${displayRankS === 1 ? "rank-1" : ""}">
                <td>${displayRankS}</td>
                <td>${item.bank}</td>
                <td>
                    ${item.rate}
                    <span class="trend ${item.trend || "same"}">${trendIcon(item.trend)}</span>
                </td>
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


// ---------------------------------------------------------
// 工具函式
// ---------------------------------------------------------
function currName(code) {
    return {
        "USD": "美金",
        "JPY": "日圓",
        "CNY": "人民幣",
        "EUR": "歐元",
        "GBP": "英鎊"
    }[code] || code;
}

function trendIcon(trend) {
    if (trend === "up") return "🔺";
    if (trend === "down") return "🔻";
    return "";
}

function updateTime(ts) {
    if (!ts) return;
    const d = new Date(ts * 1000);
    document.getElementById("update-time").textContent =
        "最後更新（資料）：" + d.toLocaleString("zh-TW");
}

async function loadSummary() {
    try {
        const res = await fetch("/api/summary");
        const data = await res.json();

        let html = `<table class="rate-table">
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

        html += "</table>";

        document.getElementById("summary").innerHTML = html;

    } catch (err) {
        console.error("summary error", err);
    }
}

loadSummary();
// ============================
// 匯率小計算機
// ============================

function getTopRates() {
    const data = rates[currentCurr];
    if (!data) return null;

    const topBuy = data.sell.length > 0 ? data.sell[0] : null;  // 台幣→外幣（賣出榜第一低）
    const topSell = data.buy.length > 0 ? data.buy[0] : null;  // 外幣→台幣（買入榜第一高）

    return { topBuy, topSell };
}

document.getElementById("calc-buy").onclick = () => {
    const amount = Number(document.getElementById("calc-amount").value);
    if (!amount || amount <= 0) {
        return alert("請輸入正確的金額！");
    }

    const { topBuy } = getTopRates();
    if (!topBuy) return;

    const result = amount / topBuy.rate;   // 台幣 → 外幣
    document.getElementById("calc-result").textContent =
        `以 ${topBuy.bank} 的匯率 ${topBuy.rate}，可買到：約 ${result.toFixed(4)} ${currentCurr}`;
};

document.getElementById("calc-sell").onclick = () => {
    const amount = Number(document.getElementById("calc-amount").value);
    if (!amount || amount <= 0) {
        return alert("請輸入正確的金額！");
    }

    const { topSell } = getTopRates();
    if (!topSell) return;

    const result = amount * topSell.rate;   // 外幣 → 台幣
    document.getElementById("calc-result").textContent =
        `以 ${topSell.bank} 的匯率 ${topSell.rate}，可換回：約 ${result.toFixed(2)} 台幣`;
};
