"use strict";

const $ = (id) => document.getElementById(id);
const names = ["", "مسئلهٔ اول: زمان تأمین ثابت", "مسئلهٔ دوم: زمان تأمین متغیر", "مسئلهٔ سوم: کمترین هزینه"];
const descriptions = ["", "تقاضای هر دوره و مدت انتظار برای دریافت سفارش را وارد کنید.", "احتمال تقاضا و احتمال زمان‌های مختلف دریافت سفارش را وارد کنید.", "توزیع تقاضا در کل زمان تأمین و هزینه‌ها را وارد کنید."];
const examples = {
  "1": {demand:[[1,20],[2,40],[3,30],[4,10]], lead_time:"2", service_level:"94", time_unit:"هفته", goods:"countable"},
  "2": {demand:[[0,20],[1,40],[2,30],[3,10]], lead:[[1,20],[2,50],[3,30]], service_level:"90", time_unit:"روز", goods:"countable"},
  "3": {demand:[[60,6],[65,12],[70,19],[75,26],[80,20],[85,10],[90,7]], annual_demand:"10000", order_quantity:"2000", shortage_cost:"5000", holding_cost:"1000", money_unit:"ریال", goods:"countable"}
};
const fields = {goods:"goods",lead_time:"lead-time",service_level:"service-level",time_unit:"time-unit",annual_demand:"annual-demand",order_quantity:"order-quantity",shortage_cost:"shortage-cost",holding_cost:"holding-cost",money_unit:"money-unit"};
const drafts = {};
let model = "1", revision = 0, requestId = 0;
const formatter = new Intl.NumberFormat("fa-IR", {maximumFractionDigits:6});
function f(n) {
  const rounded = Number(n.toFixed(6));
  return (rounded !== n ? "≈ " : "") + formatter.format(n);
}
function plain(n) { return formatter.format(n); }
function numeric(raw) {
  return Number(String(raw).replace(/[۰-۹]/g, d=>"۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/[٠-٩]/g,d=>"٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/٫/g,".").replace(/[٬,]/g,""));
}
function invalidate() {
  revision++;
  $("results").hidden = true;
  $("error").hidden = true;
}
function row(kind, value="", probability="") {
  const tr = document.createElement("tr");
  const count = $(kind+"-rows").children.length + 1;
  for (const [field, content, title] of [["value",value,kind==="lead"?"زمان تأمین":"تقاضا"],["probability",probability,"احتمال به درصد"]]) {
    const td = document.createElement("td"), input = document.createElement("input");
    input.type="text"; input.inputMode="decimal"; input.value=content; input.dataset.field=field;
    input.setAttribute("aria-label",`${title}، ردیف ${plain(count)}`);
    td.append(input); tr.append(td);
  }
  const td=document.createElement("td"), button=document.createElement("button");
  button.type="button"; button.className="delete-row"; button.textContent="×";
  button.setAttribute("aria-label",`حذف ردیف ${plain(count)} از جدول ${kind==="lead"?"زمان تأمین":"تقاضا"}`);
  button.addEventListener("click",()=>{tr.remove();invalidate();totals(kind);relabel(kind);});
  td.append(button);tr.append(td);$(kind+"-rows").append(tr);
}
function relabel(kind) {
  [...$(kind+"-rows").children].forEach((tr,i)=>{
    tr.querySelector('[data-field="value"]').setAttribute("aria-label",`${kind==="lead"?"زمان تأمین":"تقاضا"}، ردیف ${plain(i+1)}`);
    tr.querySelector('[data-field="probability"]').setAttribute("aria-label",`احتمال به درصد، ردیف ${plain(i+1)}`);
    tr.querySelector("button").setAttribute("aria-label",`حذف ردیف ${plain(i+1)} از جدول ${kind==="lead"?"زمان تأمین":"تقاضا"}`);
  });
}
function totals(kind) {
  const inputs=[...$(kind+"-rows").querySelectorAll('[data-field="probability"]')];
  const total=inputs.reduce((s,input)=>s+numeric(input.value),0);
  const valid=inputs.length>0 && inputs.every(input=>input.value.trim()!=="" && numeric(input.value)>=0) && Number.isFinite(total) && Math.abs(total-100)<1e-8;
  $(kind+"-total").textContent=`جمع احتمال‌ها: ${Number.isFinite(total)?plain(total):"—"}٪`;
  $(kind+"-total").classList.toggle("valid",valid);
}
function readRows(kind) {
  return [...$(kind+"-rows").children].map(tr=>({value:tr.querySelector('[data-field="value"]').value,probability:tr.querySelector('[data-field="probability"]').value}));
}
function collect() {
  const data={model,demand:readRows("demand"),lead:readRows("lead")};
  for(const [key,id] of Object.entries(fields))data[key]=$(id).value;
  return data;
}
function load(data) {
  invalidate();
  for(const kind of ["demand","lead"]) {
    $(kind+"-rows").replaceChildren();
    for(const item of data[kind] || []) row(kind,Array.isArray(item)?item[0]:item.value,Array.isArray(item)?item[1]:item.probability);
    totals(kind);
  }
  for(const [key,id] of Object.entries(fields)) if(data[key]!==undefined) $(id).value=data[key];
  $("model-title").textContent=names[model];
  $("model-description").textContent=descriptions[model];
  $("lead-table").hidden=model!=="2";
  $("fixed-lead-field").hidden=model!=="1";
  $("service-fields").hidden=model==="3";
  $("cost-fields").hidden=model!=="3";
  $("demand-title").textContent=model==="3"?"تقاضا در کل زمان تأمین":"تقاضا در هر دوره";
  $("demand-hint").textContent=model==="3"?"مقدار مصرف کل در فاصلهٔ سفارش تا دریافت کالا و احتمال آن را وارد کنید.":"هر مقدار احتمالی تقاضا و درصد احتمال آن را در یک ردیف بنویسید.";
  document.querySelectorAll(".model-tab").forEach(button=>{
    const active=button.dataset.model===model;button.classList.toggle("active",active);
    if(active)button.setAttribute("aria-current","page");else button.removeAttribute("aria-current");
  });
}
$("enter").addEventListener("click",()=>{$("welcome").hidden=true;$("workspace").hidden=false;window.scrollTo(0,0);$("workspace-title").focus({preventScroll:true});});
$("home").addEventListener("click",()=>{$("workspace").hidden=true;$("welcome").hidden=false;window.scrollTo(0,0);$("enter").focus({preventScroll:true});});
document.querySelectorAll(".model-tab").forEach(button=>button.addEventListener("click",()=>{
  if(button.dataset.model===model)return;
  drafts[model]=collect();model=button.dataset.model;
  load(drafts[model]||examples[model]);
  $("sample-note").textContent=drafts[model]?"داده‌های واردشدهٔ شما حفظ شده‌اند.":"داده‌های نمونهٔ جزوه وارد شده‌اند. همهٔ عددها قابل تغییرند.";
}));
$("load-example").addEventListener("click",()=>{load(examples[model]);$("sample-note").textContent="مثال جزوه دوباره بارگذاری شد. می‌توانید عددها را تغییر دهید.";});
for(const kind of ["demand","lead"]) {
  $("add-"+kind).addEventListener("click",()=>{
    if($(kind+"-rows").children.length>=40){showError("هر جدول حداکثر ۴۰ ردیف می‌تواند داشته باشد.");return;}
    row(kind);invalidate();totals(kind);$(kind+"-rows").lastElementChild.querySelector("input").focus();
  });
  $(kind+"-rows").addEventListener("input",()=>{invalidate();totals(kind);$("sample-note").textContent="داده‌ها تغییر کرده‌اند. برای دیدن نتیجهٔ جدید، محاسبه را بزنید.";});
}
$("calculator").addEventListener("input",event=>{if(!event.target.closest("tbody"))invalidate();});
$("calculator").addEventListener("change",invalidate);
function showError(message) {$("error").textContent=message;$("error").hidden=false;}
function appendStep(text) {const li=document.createElement("li");li.textContent=text;$("steps").append(li);}
function appendEquation(prefix, equation, suffix="") {
  const li=document.createElement("li"), math=document.createElement("bdi");
  math.dir="ltr";math.className="formula";math.textContent=equation;
  li.append(document.createTextNode(prefix+" "),math,document.createTextNode(suffix));
  $("steps").append(li);
}
function renderCalculationSteps(result, input) {
  $("steps").replaceChildren();
  if(result.model==="1") appendStep(`میانگین تقاضای هر ${input.time_unit}: ${f(result.period_demand_mean)}؛ زمان تأمین: ${f(result.lead_mean)} ${input.time_unit}. میانگین تقاضا در زمان تأمین = ${f(result.mean)}.`);
  if(result.model==="2") appendStep(`میانگین تقاضای هر ${input.time_unit}: ${f(result.period_demand_mean)}؛ میانگین زمان تأمین: ${f(result.lead_mean)} ${input.time_unit}. حاصل‌ضرب این دو = ${f(result.mean)}.`);
  if(result.model!=="3") {
    appendStep(`احتمال تقاضا در کل زمان تأمین محاسبه و جمع شد. اولین مقداری که احتمال تجمعی آن به ${f(result.target)}٪ می‌رسد یا بیشتر می‌شود، ${f(result.quantile)} است.`);
    if(result.baseline_applied)appendStep(`برای منفی نشدن ذخیرهٔ احتیاطی${result.countable?" و صحیح بودن نقطهٔ سفارش":""}، نقطهٔ سفارش به ${f(result.reorder_point)} افزایش یافت.`);
    appendEquation("ذخیرهٔ احتیاطی برابر نقطهٔ سفارش منهای میانگین تقاضاست:",`${f(result.reorder_point)} − ${f(result.mean)} = ${f(result.safety_stock)}`);
    appendStep(`سطح خدمت واقعی در این نقطه ${f(result.service_level)}٪ است و از سطح خدمت درخواستی کمتر نیست.`);
  } else {
    appendStep(`میانگین تقاضا در زمان تأمین، با ضرب هر تقاضا در احتمال آن و جمع حاصل‌ها، برابر ${f(result.mean)} است.`);
    appendStep(`میانگین تعداد سفارش در سال = تقاضای سالانه ÷ مقدار هر سفارش = ${f(result.orders)}. این میانگین گرد نمی‌شود.`);
    appendStep("برای هر نقطهٔ سفارش، کمبود مورد انتظار با جمعِ «مقدار کسری × احتمال آن» حساب می‌شود. هزینهٔ سالانهٔ کمبود = کمبود مورد انتظار × هزینهٔ کمبود هر واحد × تعداد سفارش سالانه.");
    appendStep("هزینهٔ سالانهٔ نگهداری = ذخیرهٔ احتیاطی × هزینهٔ نگهداری سالانهٔ هر واحد. مجموع دو هزینه برای تمام نقاط مؤثر مقایسه می‌شود.");
    appendEquation("کمترین مجموع هزینه:",`${f(result.holding_cost)} + ${f(result.shortage_cost)} = ${f(result.total_cost)}`,` ${input.money_unit}، در نقطهٔ سفارش ${f(result.reorder_point)}. سطح خدمت این انتخاب ${f(result.service_level)}٪ است.`);
    appendEquation("ذخیرهٔ احتیاطی:",`${f(result.reorder_point)} − ${f(result.mean)} = ${f(result.safety_stock)}`);
  }
}
function resultRow(tbody, values, className="") {
  const tr=document.createElement("tr");tr.className=className;
  for(const value of values){const td=document.createElement("td");td.textContent=value;tr.append(td);}
  tbody.append(tr);
}
function render(result, input) {
  const cost=result.model==="3", money=input.money_unit;
  $("r-result").textContent=f(result.reorder_point);
  $("ss-result").textContent=f(result.safety_stock);
  $("third-label").textContent=cost?"کمترین هزینهٔ سالانه":"سطح خدمت واقعی";
  $("third-result").textContent=cost?f(result.total_cost):f(result.service_level)+"٪";
  $("third-hint").textContent=cost?`${money}، مجموع هزینهٔ نگهداری و کمبود`:`احتمال کمبود: ${f(result.risk)}٪`;
  $("result-explanation").textContent=`نقطهٔ سفارش مجدد ${f(result.reorder_point)} و میانگین تقاضا در زمان تأمین ${f(result.mean)} است؛ بنابراین ذخیرهٔ احتیاطی برابر ${f(result.safety_stock)} می‌شود.`;
  renderCalculationSteps(result,input);
  $("scenario-section").hidden=!cost;$("scenario-rows").replaceChildren();
  if(cost){
    $("scenario-hint").textContent=`همهٔ هزینه‌ها به ${money} هستند. ردیف‌های سبز کمترین هزینه را دارند؛ در تساوی، نقطهٔ سفارش کوچک‌تر انتخاب می‌شود.`;
    for(const s of result.scenarios)resultRow($("scenario-rows"),[f(s.r),f(s.safety_stock),f(s.holding),f(s.shortage_cost),f(s.total)],s.best?"best":"");
  }
  $("distribution-rows").replaceChildren();
  for(const d of result.distribution)resultRow($("distribution-rows"),[f(d.demand),f(d.probability),f(d.cumulative)],d.demand===result.quantile?"chosen":"");
  $("results").hidden=false;$("results").focus({preventScroll:true});$("results").scrollIntoView({behavior:"auto",block:"start"});
}
$("calculator").addEventListener("submit",async event=>{
  event.preventDefault();invalidate();
  const thisRevision=revision,id=++requestId,input=collect(),button=$("calculate");
  button.disabled=true;button.textContent=window.inventoryCalculator && !window.inventoryCalculator.isReady?"در حال آماده‌سازی محاسبه…":"در حال محاسبه…";
  try {
    let result, ok=true;
    if(window.inventoryCalculator) {
      result=await window.inventoryCalculator.calculate(input);
    } else {
      const response=await fetch("/api/calculate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(input)});
      result=await response.json();ok=response.ok;
    }
    if(thisRevision!==revision || id!==requestId)return;
    if(!ok || result.error){showError(result.error||"محاسبه انجام نشد.");return;}
    render(result,input);
  }catch(error){if(thisRevision===revision)showError(window.inventoryCalculator?"محاسبه انجام نشد. صفحه را تازه کنید و دوباره امتحان کنید.":"ارتباط با برنامه برقرار نشد. مطمئن شوید برنامهٔ پایتون در حال اجراست.");}
  finally{if(id===requestId){button.disabled=false;button.textContent="محاسبهٔ نتیجه";}}
});
$("print").addEventListener("click",()=>window.print());
load(examples[model]);
