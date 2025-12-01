const ws = new WebSocket("ws://127.0.0.1:8000/ws/rates");

let rates = {};
let currentCurr = "USD";

async function loadInitialData() {
    try {
        const res = await fetch("/api/rates");
        const data = await res.json();

        rates = data;   // 修正這裡
        updateTime(Math.floor(Date.now() / 1000));
        render();

    } catch (e) {
        console.error("❌ /api/rates 載入失敗", e);
    }
}


ws.onmessage = (event) => {
    const data = JSON.parse(event.data);

    updateRate(data);
    render();

    updateTime(Math.floor(Date.now() / 1000)); // 來自 WS → 更新時間
};


function updateRate(data) {
    const { bank, currency, buy, sell } = data;

    if (!rates[currency]) rates[currency] = { buy: [], sell: [] };

    rates[currency].buy = rates[currency].buy.filter(x => x.bank !== bank);
    rates[currency].buy.push({ bank, rate: buy });
    rates[currency].buy.sort((a, b) => b.rate - a.rate);

    rates[currency].sell = rates[currency].sell.filter(x => x.bank !== bank);
    rates[currency].sell.push({ bank, rate: sell });
    rates[currency].sell.sort((a, b) => a.rate - b.rate);
}

// ---------------------------------------------------------
// ⭐ 查歷史 API
// ---------------------------------------------------------
document.getElementById("btn-history").onclick = async () => {
    const historyDom = document.getElementById("history");
    if (!historyDom) return;  // ⭐避免報錯

    const res = await fetch(`/api/history/${currentCurr}`);
    const data = await res.json();

    historyDom.innerHTML = `
        <h3>${currName(currentCurr)} 歷史紀錄（最新 100 筆）</h3>
        ${data.history.map(x =>
            `<div>${x.bank} | 買入 ${x.buy} | 賣出 ${x.sell}</div>`
        ).join("")}
    `;
};


document.querySelectorAll(".tab").forEach(btn => {
    btn.addEventListener("click", () => {
        currentCurr = btn.dataset.curr;
        document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");

        render();
    });
});


function render() {
    const container = document.getElementById("rates");
    container.innerHTML = "";

    const data = rates[currentCurr];
    if (!data) {
        container.innerHTML = "<p>資料載入中...</p>";
        return;
    }

    const buyList = data.buy;
    const sellList = data.sell;

    let html = `
        <div class="rate-column">
            <div class="currency-title">現鈔買入 (${currName(currentCurr)} → 台幣)</div>
            <table class="rate-table">
                <tr><th>排行</th><th>銀行</th><th>匯率</th></tr>
    `;
    buyList.forEach((item, i) => {
        html += `
            <tr class="${i === 0 ? "rank-1" : ""}">
                <td>${i + 1}</td>
                <td>${item.bank}</td>
                <td>${item.rate}</td>
            </tr>`;
    });
    html += `</table></div>`;

    html += `
        <div class="rate-column">
            <div class="currency-title">現鈔賣出（台幣 → ${currName(currentCurr)}）</div>
            <table class="rate-table">
                <tr><th>排行</th><th>銀行</th><th>匯率</th></tr>
    `;
    sellList.forEach((item, i) => {
        html += `
            <tr class="${i === 0 ? "rank-1" : ""}">
                <td>${i + 1}</td>
                <td>${item.bank}</td>
                <td>${item.rate}</td>
            </tr>`;
    });
    html += `</table></div>`;

    container.innerHTML = html;
}

function currName(code) {
    return {
        "USD": "美金",
        "JPY": "日圓",
        "CNY": "人民幣",
        "EUR": "歐元",
        "GBP": "英鎊"
    }[code] || code;
}

function updateTime(ts) {
    if (!ts) return;
    const d = new Date(ts * 1000);
    document.getElementById("update-time").textContent =
        "最後更新（資料）：" + d.toLocaleString("zh-TW");
}

