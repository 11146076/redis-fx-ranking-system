async function loadRates() {
    const res = await fetch("/api/rates");
    const data = await res.json();

    const container = document.getElementById("rates");
    container.innerHTML = "";
    const currencyNames = {
    USD: "美元 USD",
    EUR: "歐元 EUR",
    JPY: "日圓 JPY",
    HKD: "港幣 HKD",
    GBP: "英鎊 GBP"
    };


    for (const curr in data) {
        const list = data[curr];

        let html = `
            <div class="currency-block">
                <div class="currency-title">${currencyNames[curr]}</div>
                <table class="rate-table">
                    <tr>
                        <th>排名</th>
                        <th>銀行</th>
                        <th>現金買入</th>
                        <th>現金賣出</th>
                    </tr>
        `;

        list.forEach((item, idx) => {
            html += `
                <tr class="${idx === 0 ? "rank-1" : ""}">
                    <td>${idx + 1}</td>
                    <td>${item.bank}</td>
                    <td>${item.buy}</td>
                    <td>${item.sell}</td>
                </tr>
            `;
        });

        html += "</table></div>";
        container.innerHTML += html;
    }
}

loadRates();
setInterval(loadRates, 5000); // 每 2 秒自動刷新
