const language = document.getElementById('catalog-language');
const tier = document.getElementById('catalog-tier');
const search = document.getElementById('catalog-search');
const rows = document.getElementById('catalog-rows');
const status = document.getElementById('catalog-status');
let catalog = [];
let pending = 0;
const fmt = new Intl.NumberFormat('en-US', {maximumFractionDigits:0});
function cell(text, cls='') { const td=document.createElement('td'); td.textContent=String(text||''); if(cls)td.className=cls;return td; }
function render() {
  const q=search.value.trim().toLocaleLowerCase();
  const visible=catalog.filter(p=>String(p.name||'').toLocaleLowerCase().includes(q));
  rows.replaceChildren(...visible.map(p=>{
    const tr=document.createElement('tr');
    const values=[cell(p.name),cell(String(p.catalog_label||'unknown').replace(/_/g,' ')),
      cell(p.daily_visits_snapshot==null?'Not available':`~${fmt.format(p.daily_visits_snapshot)}`),
      cell([p.snapshot_month,p.snapshot_provider,p.coverage].filter(Boolean).join(' · ')||'Not available','detail')];
    ['Publisher','Internal label','Daily visits estimate','Snapshot / provider'].forEach((label,i)=>values[i].dataset.label=label);
    tr.append(...values);
    return tr;
  }));
  status.textContent=`${visible.length} of ${catalog.length} curated candidate${catalog.length===1?'':'s'} shown. This is not a live feed-health check.`;
}
async function load() {
  const serial=++pending;
  status.textContent='Loading curated candidates...';
  const params=new URLSearchParams({source_language:language.value,factuality:tier.value});
  try {
    const response=await fetch(`/api/source_catalog?${params}`);
    if(!response.ok)throw new Error(`HTTP ${response.status}`);
    const data=await response.json();if(serial!==pending)return;
    catalog=Array.isArray(data.publishers)?data.publishers:[];render();
  } catch (_) {if(serial!==pending)return;catalog=[];rows.replaceChildren();status.textContent='Catalog unavailable. The backend did not return its publisher list.';}
}
language.addEventListener('change',load);tier.addEventListener('change',load);search.addEventListener('input',render);load();
