"use strict";
const page = document.querySelector("#page");
const dataset = document.querySelector("#dataset");
const theme = document.querySelector("#theme");
const esc = value => String(value ?? "—").replace(/[&<>"']/g, c => ({
  "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
}[c]));
const fmt = value => typeof value === "number" ? value.toLocaleString("en", {maximumFractionDigits:2}) : value;
const names = {
  overview: "Retail overview", data: "Datasets", forecast: "Demand forecasting",
  inventory: "Inventory intelligence", scenario: "Scenario simulator", anomalies: "Sales anomalies",
  copilot: "Decision copilot", knowledge: "Knowledge base", approvals: "Reorder approvals"
};
let active = "overview";
let generation = 0;

function url(endpoint, values = {}) {
  return "/api/" + endpoint + "?" + new URLSearchParams({dataset:dataset.value || "0", ...values});
}
async function api(endpoint, values = {}, body) {
  const options = body ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : {};
  const res = await fetch(url(endpoint, values), options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

const card = (title, content) => '<div class="card"><h2>' + esc(title) + '</h2>' + content + '</div>';
const metrics = items => '<div class="grid">' + Object.entries(items).map(([label,value]) =>
  '<div class="metric">' + esc(label) + '<strong>' + esc(fmt(value)) + '</strong></div>').join("") + '</div>';
function table(rows, cols) {
  if (!rows.length) return "<p>No records to display.</p>";
  return '<table><thead><tr>' + cols.map(([,label]) => '<th scope="col">' + esc(label) + '</th>').join("")
    + '</tr></thead><tbody>' + rows.map(row => '<tr>' + cols.map(([key]) =>
    '<td>' + esc(fmt(row[key])) + '</td>').join("") + '</tr>').join("") + '</tbody></table>';
}
const columns = obj => Object.entries(obj);
const stockCols = columns({product:"Product",store:"Store",stock:"On hand",lead_days:"Lead days",risk:"Risk",days_remaining:"Days left",reorder_qty:"Reorder units"});
const pointCols = columns({date:"Date",demand:"Units",low:"Low",high:"High"});

function chart(target, observed, predicted = []) {
  const canvas = target.querySelector("canvas");
  if (!canvas || !observed.length) return;
  const ctx = canvas.getContext("2d");
  const themeStyle = getComputedStyle(document.documentElement);
  const points = [...observed, ...predicted];
  const max = Math.max(1, ...points.map(item => item.high ?? item.demand));
  const x = i => 54 + i * (canvas.width - 72) / Math.max(1, points.length - 1);
  const y = n => 190 - n * 156 / max;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.font = "13px system-ui";
  for (let i=0;i<=4;i++) {
    const level = max*i/4;
    ctx.strokeStyle = themeStyle.getPropertyValue("--line");
    ctx.beginPath(); ctx.moveTo(54,y(level)); ctx.lineTo(canvas.width-16,y(level)); ctx.stroke();
    ctx.fillStyle = themeStyle.getPropertyValue("--muted");
    ctx.fillText(Math.round(level), 5, y(level)+4);
  }
  if (predicted.length) {
    ctx.beginPath();
    predicted.forEach((item,i) => i ? ctx.lineTo(x(observed.length+i),y(item.high))
      : ctx.moveTo(x(observed.length+i),y(item.high)));
    for (let i=predicted.length-1;i>=0;i--) ctx.lineTo(x(observed.length+i),y(predicted[i].low));
    ctx.fillStyle = "rgba(223,128,52,.22)"; ctx.fill();
  }
  for (const [items,start,color] of [[observed,0,themeStyle.getPropertyValue("--accent")],
    [predicted,observed.length,"#c66d27"]]) {
    if (!items.length) continue;
    ctx.beginPath(); ctx.lineWidth=2.5; ctx.strokeStyle=color;
    items.forEach((item,i)=> i ? ctx.lineTo(x(start+i),y(item.demand)) : ctx.moveTo(x(start+i),y(item.demand)));
    ctx.stroke();
  }
  ctx.fillStyle = themeStyle.getPropertyValue("--muted");
  ctx.fillText(points[0].date,54,215);
  ctx.fillText(points.at(-1).date,canvas.width-103,215);
}
const chartTag = '<canvas width="900" height="228" role="img" aria-label="Daily units over time"></canvas>';
const number = (name, label, min, max) => '<label>' + label + '<input name="' + name + '" type="number" value="0" min="' + min + '" max="' + max + '" required></label>';
const sourceCards = results => results.length ? results.map(source =>
  '<article><strong>' + esc(source.title) + '</strong><p>' + esc(source.excerpt) + '</p></article>').join("")
  : "<p>No matching policy passages.</p>";

async function loadDatasets(selected = dataset.value) {
  dataset.innerHTML = (await api("datasets")).map(row => '<option value="' + row.id + '">' + esc(row.title) + '</option>').join("");
  dataset.value = selected || "0";
}
function submit(form, operation) {
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const output = form.parentElement.querySelector("output");
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    output.innerHTML = "<p>Working…</p>";
    try { await operation(new FormData(form), output); }
    catch (error) { output.innerHTML = '<p class="alert">' + esc(error.message) + '</p>'; }
    finally { button.disabled = false; }
  });
}

async function render() {
  const id = ++generation;
  const mode = active;
  for (const button of document.querySelectorAll("nav button")) {
    if (button.dataset.page === active) button.setAttribute("aria-current","page");
    else button.removeAttribute("aria-current");
  }
  page.innerHTML = '<h1>' + esc(names[active]) + '</h1>';
  const target = document.createElement("div");
  target.innerHTML = "<p>Loading…</p>";
  page.append(target);
  page.setAttribute("aria-busy","true");
  try {
    if (mode === "overview") {
      const [data, inventory] = await Promise.all([api("analytics"),api("inventory")]);
      target.innerHTML = '<p>' + (dataset.value === "0" ? 'Synthetic retail data · ' : '') + 'Demand and replenishment across your stores.</p>'
        + metrics({"Products":data.products,"Historical units":data.total_sales,"Stores":Object.keys(data.stores).length,
          "Shortage risks":inventory.filter(row=>["Critical","High"].includes(row.risk)).length})
        + card("Daily sales",chartTag)
        + card("Units by category",metrics(data.categories)) + card("Units by store",metrics(data.stores));
      chart(target,data.trend);
    } else if (mode === "data") {
      const rows = await api("preview");
      target.innerHTML = card("Import a dataset", '<p>Use the sample export as the CSV schema. Forecasting requires consecutive daily observations per product and store.</p>'
        + '<form><label>Dataset title<input name="title" required maxlength="100"></label>'
        + '<label>CSV file<input name="file" type="file" accept=".csv" required></label><button type="submit" class="primary">Import CSV</button></form><output></output>')
        + card("Recent observations", '<p><a href="' + esc(url("export")) + '">Export active dataset</a></p>'
        + table(rows,Object.keys(rows[0] || {}).map(key=>[key,key])));
      submit(target.querySelector("form"),async fields => {
        const file = fields.get("file");
        if (file.size > 1_750_000) throw new Error("Choose a CSV under 1.75 MB");
        const result = await api("datasets",{}, {title:fields.get("title"),csv:await file.text()});
        await loadDatasets(String(result.id)); await render();
      });
    } else if (mode === "inventory") {
      target.innerHTML = card("Replenishment by product and store",table(await api("inventory"),stockCols));
    } else if (mode === "anomalies") {
      const data = await api("analytics");
      target.innerHTML = card("Sales outside recent patterns",table(data.anomalies,
        columns({date:"Date",product:"Product",store:"Store",sales:"Units",typical:"Rolling median",score:"Robust score"})));
    } else if (mode === "knowledge") {
      target.innerHTML = card("Add policy text", '<form><label>Document title<input name="title" maxlength="100" required></label>'
        + '<label class="wide">Document text<textarea name="body" maxlength="100000" required></textarea></label>'
        + '<button type="submit" class="primary">Index document</button></form><output></output>')
        + card("Indexed documents", table(await api("documents"),columns({title:"Title"})))
        + card("Test policy retrieval",'<form><label>Search query<input name="q" required maxlength="2000"></label>'
        + '<button type="submit" class="primary">Search</button></form><output></output>');
      const [add, search] = target.querySelectorAll("form");
      submit(add,async fields => { await api("documents",{},Object.fromEntries(fields)); await render(); });
      submit(search,async (fields,out) => { out.innerHTML = sourceCards(await api("retrieve",Object.fromEntries(fields))); });
    } else if (mode === "approvals") {
      const rows = await api("approvals");
      target.innerHTML = rows.length ? rows.map(item => card("Proposal #" + item.id,
        table([item.evidence],stockCols) + '<p>Status · ' + esc(item.status) + '</p>'
        + (item.status === "pending" ? '<div class="actions"><button data-id="' + item.id + '" data-status="approved">Approve</button>'
        + '<button data-id="' + item.id + '" data-status="rejected">Reject</button></div><output></output>' : ""))).join("")
        : "<p>No proposals yet. Create one through the decision copilot.</p>";
      target.querySelectorAll("[data-status]").forEach(button=>button.onclick=async()=>{
        button.disabled = true;
        try { await api("approvals",{}, {id:button.dataset.id,status:button.dataset.status}); await render(); }
        catch (error) { button.closest(".card").querySelector("output").textContent=error.message; button.disabled=false; }
      });
    } else {
      const series = await api("series");
      const options = series.map(({product,store},index) =>
        '<option value="' + index + '">' + esc(product + " · " + store) + '</option>').join("");
      let extra = "";
      if (mode === "forecast") extra = '<label>Horizon<select name="horizon"><option>7</option><option>14</option><option>30</option></select></label>';
      if (mode === "scenario") extra = number("change","Demand change (%)",-100,300)
        + number("delay","Extra lead days",0,90) + number("stock","Inventory adjustment",-100000,100000);
      if (mode === "copilot") extra = '<label class="wide">Business question<textarea name="question" maxlength="2000" required>What does the replenishment policy say about critical shortage risk?</textarea></label>'
        + '<label><span><input type="checkbox" name="propose"> Create a proposal if reorder is recommended</span></label>';
      target.innerHTML = card("Product and store", '<form><label>Retail series<select name="series" required>'
        + options + '</select></label>' + extra + '<button type="submit" class="primary">'
        + ({forecast:"Run forecast",scenario:"Compare scenario",copilot:"Review decision"}[mode])
        + '</button></form><output></output>');
      const form = target.querySelector("form");
      submit(form,async (fields,out)=>{
        const values = Object.fromEntries(fields);
        const key = series[Number(values.series)];
        if (mode === "forecast") {
          const params = {...key,horizon:values.horizon};
          const result = await api("forecast",params);
          const compared = result.comparisons.map(row=>({model:row.model, validation:row.validation.mae,
            mae:row.test.mae,rmse:row.test.rmse,wape:row.test.wape === null ? null : 100*row.test.wape,bias:row.test.bias}));
          out.innerHTML = card("Forecast", metrics({"Selected model":result.model,"Held-out interval coverage":Math.round(100*result.coverage)+"%"})
            + '<p>Observed in green. Forecast and empirical residual band in orange.</p>' + chartTag
            + '<p><a href="' + esc(url("forecast",{...params,export:1})) + '">Export forecast CSV</a></p>'
            + table(result.points,pointCols))
            + card("Chronological model comparison",table(compared,columns({model:"Model",validation:"Validation MAE",mae:"Test MAE",rmse:"Test RMSE",wape:"Test WAPE (%)",bias:"Test bias"})));
          chart(out,result.history,result.points);
        } else if (mode === "scenario") {
          const result = await api("scenario",{...key,...values});
          out.innerHTML = "<p>Simulated demand changes are assumptions and do not establish causal effects.</p>"
            + table([{case:"Baseline",...result.baseline},{case:"Scenario",...result.scenario}],
              [["case","Case"],...stockCols,["demand","Daily demand"],["safety_stock","Safety stock"]]);
        } else {
          const result = await api("copilot",{}, {...key,dataset:dataset.value,question:values.question,propose:values.propose === "on"});
          out.innerHTML = card("Inventory recommendation",table([result.inventory],stockCols)
            + (result.proposal ? "<p>Created pending proposal #" + result.proposal + ".</p>" : ""))
            + card("Seven-day forecast · " + result.model,table(result.forecast,pointCols))
            + card("Policy evidence",sourceCards(result.citations));
        }
      });
      if (mode !== "copilot") form.requestSubmit();
    }
  } catch (error) { target.innerHTML = '<p class="alert">' + esc(error.message) + '</p>'; }
  finally { if (generation === id) page.setAttribute("aria-busy","false"); }
}

theme.onclick = () => {
  const dark = document.documentElement.classList.toggle("dark");
  theme.setAttribute("aria-pressed",String(dark)); theme.textContent = dark ? "Light theme" : "Dark theme";
  render();
};
dataset.onchange = render;
document.querySelectorAll("nav button").forEach(button => button.onclick = () => {
  active=button.dataset.page; render();
});
loadDatasets().then(render).catch(error => {
  page.textContent=error.message; page.setAttribute("aria-busy","false");
});
