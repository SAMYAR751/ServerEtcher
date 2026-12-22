const $ = id => document.getElementById(id);
let latestIP = null;
let toastTimer = null;

function toast(message) {
  const el = $('toast');
  el.textContent = message;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), 2200);
}
function setStatus(id, status, dotId, labelId) {
  const el = $(id);
  if (!el) return;
  const online = status === 'online';
  el.textContent = online ? 'ONLINE' : status === 'offline' ? 'OFFLINE' : 'UNKNOWN';
  el.className = 'status ' + (online ? 'green' : status === 'offline' ? 'red' : 'amber');
  if (dotId) $(dotId).className = 'dot ' + (online ? 'is-online' : status === 'offline' ? 'is-offline' : '');
  if (labelId) $(labelId).textContent = online ? 'سرویس در دسترس است' : status === 'offline' ? 'سرویس پاسخ نمی‌دهد' : 'وضعیت نامشخص';
}
function bar(id, value) {
  const n = Math.max(0, Math.min(100, Number(value) || 0));
  $(id).style.width = n + '%';
  $(id).parentElement.classList.toggle('hot', n >= 85);
}
function formatDuration(seconds) {
  const d = Math.floor(seconds / 86400), h = Math.floor(seconds % 86400 / 3600), m = Math.floor(seconds % 3600 / 60);
  return `${d} روز، ${h} ساعت و ${m} دقیقه`;
}
function formatDate(value) {
  if (!value) return '--';
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? '--' : d.toLocaleString('fa-IR');
}
async function refresh(manual = false) {
  const btn = $('refreshBtn');
  if (manual) { btn.disabled = true; btn.classList.add('loading'); }
  try {
    const response = await fetch('/api/status', { cache: 'no-store' });
    if (!response.ok) throw new Error('status request failed');
    const data = await response.json();
    if (data.status === 'starting') return;
    const ip = data.public_ip || {};
    latestIP = ip.ip || null;
    $('ip').textContent = latestIP || 'نامشخص';
    $('ipdetail').textContent = latestIP || 'نامشخص';
    $('ipmeta').textContent = ip.status === 'online' ? 'آدرس خروجی اینترنت شناسایی شد' : 'سرویس تشخیص IP در دسترس نیست';
    $('ipsource').textContent = 'منبع: ' + (ip.source ? new URL(ip.source).hostname : 'نامشخص');
    $('ipversion').textContent = ip.ip_version ? `IPv${ip.ip_version}` : 'IPv —';
    $('ipchecked').textContent = 'آخرین بررسی: ' + (ip.checked_at ? new Date(ip.checked_at).toLocaleTimeString('fa-IR') : '--');
    const ping = data.internet_ping || {};
    $('ping').textContent = ping.latency_ms == null ? 'نامشخص' : `${ping.latency_ms} ms`;
    $('pingmeta').textContent = ping.note || 'مقصد بررسی: ' + (ping.target || '1.1.1.1');
    setStatus('mc', data.minecraft.status, 'mcdot', 'mclabel');
    setStatus('web', data.website.status, 'webdot', 'weblabel');
    $('mc2').textContent = data.minecraft.status.toUpperCase();
    $('web2').textContent = data.website.status.toUpperCase();
    $('mclat').textContent = data.minecraft.latency_ms == null ? '--' : `${data.minecraft.latency_ms} ms`;
    $('weblat').textContent = data.website.latency_ms == null ? '--' : `${data.website.latency_ms} ms`;
    $('gateway').textContent = 'فقط محلی';
    const system = data.system || {};
    $('cpu').textContent = `${system.cpu_percent ?? '--'}%`;
    $('ram').textContent = `${system.ram_percent ?? '--'}%`;
    $('disk').textContent = `${system.disk_percent ?? '--'}%`;
    bar('cpubar', system.cpu_percent); bar('rambar', system.ram_percent); bar('diskbar', system.disk_percent);
    $('ramtext').textContent = `${system.ram_used_gb ?? '--'} / ${system.ram_total_gb ?? '--'} GB`;
    $('disktext').textContent = `${system.disk_used_gb ?? '--'} / ${system.disk_total_gb ?? '--'} GB`;
    $('uptime').textContent = system.uptime_seconds == null ? '--' : formatDuration(system.uptime_seconds);
    $('boottime').textContent = system.boot_time ? formatDate(system.boot_time) : '--';
    $('lastcheck').textContent = formatDate(data.checked_at);
    $('clock').textContent = new Date().toLocaleTimeString('fa-IR');
    if (manual) toast('اطلاعات با موفقیت بروزرسانی شد');
    await loadHistory();
  } catch (error) {
    console.error(error);
    if (manual) toast('ارتباط با سرویس محلی برقرار نشد');
  } finally {
    if (manual) { btn.disabled = false; btn.classList.remove('loading'); }
  }
}
async function copyIP() {
  if (!latestIP) return toast('هنوز IP شناسایی نشده است');
  try {
    await navigator.clipboard.writeText(latestIP);
    toast('IP عمومی کپی شد');
  } catch {
    const input = document.createElement('textarea');
    input.value = latestIP; document.body.appendChild(input); input.select();
    document.execCommand('copy'); input.remove(); toast('IP عمومی کپی شد');
  }
}
async function loadHistory() {
  try {
    const response = await fetch('/api/history', { cache: 'no-store' });
    const items = await response.json();
    const values = items.map(item => item.data?.internet_ping?.latency_ms).filter(value => Number.isFinite(value)).slice(-45);
    const chart = $('chart');
    if (!values.length) { chart.innerHTML = '<span>هنوز داده قابل رسم وجود ندارد.</span>'; $('chartmeta').textContent = 'بدون داده'; return; }
    const max = Math.max(20, ...values);
    chart.innerHTML = values.map(value => `<i title="${Number(value).toFixed(1)} ms" style="height:${Math.max(5, value / max * 100)}%"></i>`).join('');
    $('chartmeta').textContent = `${values.length} نمونه · کمینه ${Math.min(...values).toFixed(1)} ms · بیشینه ${Math.max(...values).toFixed(1)} ms`;
  } catch (error) { console.warn(error); }
}
function escapeHTML(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
}
async function loadEvents() {
  try {
    const response = await fetch('/api/events', { cache: 'no-store' });
    const items = await response.json();
    $('eventslist').innerHTML = items.length ? items.map(item => `<div class="event"><span class="event-level ${escapeHTML(item.level)}"></span><span class="event-copy"><b>${escapeHTML(item.title)}</b><small>${escapeHTML(item.detail || '')}</small></span><time>${escapeHTML(formatDate(item.created_at))}</time></div>`).join('') : 'هنوز رویدادی ثبت نشده است.';
  } catch (error) { console.warn(error); }
}

// Navigation highlight follows the visible section.
const sections = [...document.querySelectorAll('main section[id]')];
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        document.querySelectorAll('.sidebar nav a').forEach(link => link.classList.toggle('active', link.getAttribute('href') === `#${entry.target.id}`));
      }
    });
  }, { rootMargin: '-25% 0px -65% 0px' });
  sections.forEach(section => observer.observe(section));
}

refresh(); loadEvents();
setInterval(() => refresh(false), 10000);
setInterval(loadEvents, 20000);
setInterval(() => { $('clock').textContent = new Date().toLocaleTimeString('fa-IR'); }, 1000);

async function apiCall(url, method = 'GET', body = null) {
  const options = { method, headers: { 'Content-Type': 'application/json' }, cache: 'no-store' };
  if (body) options.body = JSON.stringify(body);
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || data.message || 'درخواست ناموفق بود');
  return data;
}
async function createServer() {
  const status = $('builderStatus');
  const payload = { name: $('serverName').value, version: $('serverVersion').value,
    ram_mb: Number($('serverRam').value), mode: $('serverMode').value };
  status.textContent = 'در حال دریافت فایل‌های رسمی Paper…';
  try {
    const result = await apiCall('/api/servers/create', 'POST', payload);
    status.textContent = `ساخته شد: ${result.path} · Paper build ${result.build} · برای شروع EULA را بررسی کنید.`;
    toast('سرور با موفقیت ساخته شد'); await loadServers();
  } catch (error) { status.textContent = error.message; toast(error.message); }
}
async function loadServers() {
  const root = $('serverList');
  try {
    const data = await apiCall('/api/servers');
    $('builderStatus').textContent = `مسیر ذخیره‌سازی: ${data.root}`;
    if (!data.servers.length) { root.innerHTML = '<div class="server-empty">هنوز سروری ساخته نشده است. از بخش «ساخت سرور» شروع کنید.</div>'; return; }
    root.innerHTML = data.servers.map(s => `<article class="server-card" data-server="${escapeHTML(s.name)}"><div><b>${escapeHTML(s.name)} <span class="pill">${s.running ? 'RUNNING' : 'STOPPED'}</span></b><small>${escapeHTML(s.path)} · ${s.eula_accepted ? 'EULA تأیید شده' : 'نیازمند بررسی EULA'}</small></div><div class="server-actions"><button onclick="serverAction('${escapeHTML(s.name)}','start')">▶ اجرا</button><button class="stop" onclick="serverAction('${escapeHTML(s.name)}','stop')">■ توقف</button><button class="ghost" onclick="showServerLog('${escapeHTML(s.name)}')">کنسول</button><button class="export" onclick="exportServer('${escapeHTML(s.name)}')">بسته انتقال</button><button class="ghost" onclick="backupServer('${escapeHTML(s.name)}')">بکاپ</button><label class="plugin-pick">افزودن JAR<input type="file" accept=".jar,application/java-archive" onchange="installPlugin('${escapeHTML(s.name)}',this)"></label><button class="ghost" onclick="showPlugins('${escapeHTML(s.name)}')">افزونه‌ها</button></div><pre class="server-log" id="log-${escapeHTML(s.name)}" hidden></pre></article>`).join('');
  } catch (error) { root.textContent = error.message; }
}
async function serverAction(name, action) {
  try { const result = await apiCall(`/api/servers/${encodeURIComponent(name)}/${action}`, 'POST'); toast(result.message || 'انجام شد'); await loadServers(); }
  catch (error) { toast(error.message); }
}
async function showServerLog(name) {
  const box = $(`log-${name}`); box.hidden = false; box.textContent = 'در حال دریافت گزارش…';
  try { const data = await apiCall(`/api/servers/${encodeURIComponent(name)}/status`); box.textContent = data.log || 'هنوز خروجی ثبت نشده است.'; box.scrollTop = box.scrollHeight; }
  catch (error) { box.textContent = error.message; }
}
async function exportServer(name) {
  try { await apiCall(`/api/servers/${encodeURIComponent(name)}/export-public`, 'POST');
    window.location.href = `/api/servers/${encodeURIComponent(name)}/bundle`;
    toast('بستهٔ انتقال به هاست آماده شد');
  } catch (error) { toast(error.message); }
}
loadServers();

async function installPlugin(name, input) {
  const file = input.files && input.files[0]; if (!file) return;
  if (!file.name.toLowerCase().endsWith('.jar') || file.size > 25 * 1024 * 1024) { toast('فقط JAR حداکثر 25MB'); input.value=''; return; }
  try {
    const data = await new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(',')[1]); reader.onerror = reject; reader.readAsDataURL(file); });
    const result = await apiCall(`/api/servers/${encodeURIComponent(name)}/plugins/install`, 'POST', { filename: file.name, data });
    toast(result.message);
  } catch (error) { toast(error.message); } finally { input.value=''; }
}
async function showPlugins(name) {
  try { const data = await apiCall(`/api/servers/${encodeURIComponent(name)}/plugins`);
    const names = data.plugins.map(x => `${x.name} (${x.size_mb} MB)`).join('\n');
    alert(data.plugins.length ? `افزونه‌های ${name}:\n${names}` : 'هیچ افزونه‌ای نصب نشده است.');
  } catch (error) { toast(error.message); }
}

async function loadHosting(){
  try{
    const [s,d,pub]=await Promise.all([fetch('/api/hosting/status').then(r=>r.json()),fetch('/api/hosting/diagnostics').then(r=>r.json()),fetch('/api/hosting/deployment').then(r=>r.json())]);
    document.getElementById('hostingMode').value=s.mode;
    document.getElementById('websitePort').value=s.website_port||8088;
    if(!document.getElementById('websiteDir').value) document.getElementById('websiteDir').value=s.website_dir||'';
    document.getElementById('hostingStatus').textContent=`حالت فعال: ${s.mode_info.title} · پنل: ${s.admin_bind}`;
    document.getElementById('websiteState').textContent=s.website_running?'در حال اجرا':'متوقف';
    const link=document.getElementById('websiteLink'); link.href=s.website_url||'#'; link.textContent=s.website_url||'';
    const deps=[['Java',d.java],['PHP',d.php],['MySQL CLI',d.mysql],['Apache',d.apache],['Python',d.python]];
    document.getElementById('dependencyList').innerHTML=deps.map(([n,x])=>`<div class="service"><b>${n}</b><span class="pill ${x.installed?'ok':'warn'}">${x.installed?'نصب است':'نصب نیست'}</span><small>${x.version||'برای این قابلیت لازم است'}</small></div>`).join('');
    const m=d.machine||{};
    document.getElementById('machineSummary').innerHTML=`<div class="service"><b>سیستم‌عامل</b><small>${m.os||'نامشخص'}</small></div><div class="service"><b>پردازنده</b><small>${m.processor||'نامشخص'} · ${m.cpu_threads||'?'} رشته</small></div><div class="service"><b>RAM</b><small>${m.ram_total_gb??'?'} GB کل · ${m.ram_available_gb??'?'} GB آزاد</small></div><div class="service"><b>فضای آزاد دیسک</b><small>${m.disk_free_gb??'?'} GB</small></div>`;
    document.getElementById('deploymentStatus').textContent=pub.note+' | ارائه‌دهنده متصل: '+(pub.provider_connected?'بله':'خیر');
    document.getElementById('installRecommendations').innerHTML='<b>راهنمای نصب ابزارهای موردنیاز</b>'+d.recommendations.map(x=>`<div class="event"><b>${x.name}</b><span>${x.needed}</span><a href="${x.url}" target="_blank" rel="noopener">وب‌سایت رسمی ↗</a></div>`).join('');
  }catch(e){document.getElementById('hostingStatus').textContent='خطا در دریافت وضعیت: '+e.message;}
}
async function saveHostingSettings(){
  const body={mode:document.getElementById('hostingMode').value,website_dir:document.getElementById('websiteDir').value.trim(),website_port:Number(document.getElementById('websitePort').value||8088)};
  try{const r=await fetch('/api/hosting/settings',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const x=await r.json();if(!r.ok)throw new Error(x.detail||'خطا');toast('تنظیمات میزبانی ذخیره شد');loadHosting();}catch(e){toast(e.message);}
}
async function websiteAction(action){
  try{const r=await fetch(`/api/hosting/website/${action}`,{method:'POST'});const x=await r.json();if(!r.ok)throw new Error(x.detail||'خطا');toast(action==='start'?'وب‌سایت محلی اجرا شد':'وب‌سایت متوقف شد');loadHosting();}catch(e){toast(e.message);}
}
window.addEventListener('DOMContentLoaded',loadHosting);

async function applyHostingProfile(){
  const mode=document.getElementById('hostingMode').value;
  try{const r=await fetch('/api/hosting/profile/apply',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})});const x=await r.json();if(!r.ok)throw new Error(x.detail||'خطا');toast(`پروفایل اعمال شد؛ ${x.servers_updated.length} سرور به‌روزرسانی شد`);loadHosting();}catch(e){toast(e.message);}
}
async function exportWebsiteBundle(){
  try{const r=await fetch('/api/hosting/website/export',{method:'POST'});const x=await r.json();if(!r.ok)throw new Error(x.detail||'خطا');window.location.href=x.download;toast('بستهٔ انتقال وب‌سایت ساخته شد');}catch(e){toast(e.message);}
}


// Navigation and desktop polish
(function setupNavigation(){
  const links=[...document.querySelectorAll('.sidebar nav a[href^="#"]')];
  const sections=links.map(a=>document.querySelector(a.getAttribute('href'))).filter(Boolean);
  if(!('IntersectionObserver' in window)) return;
  const observer=new IntersectionObserver(entries=>{
    const visible=entries.filter(e=>e.isIntersecting).sort((a,b)=>b.intersectionRatio-a.intersectionRatio)[0];
    if(!visible) return;
    links.forEach(a=>a.classList.toggle('active',a.getAttribute('href')==='#'+visible.target.id));
  },{rootMargin:'-18% 0px -68% 0px',threshold:[0,.15,.35]});
  sections.forEach(section=>observer.observe(section));
})();


// Server list search is client-side and never sends search text to the local API.
function filterServers(){
  const query=(document.getElementById('serverSearch')?.value||'').trim().toLocaleLowerCase();
  document.querySelectorAll('#serverList .server-card').forEach(card=>{
    card.hidden=!card.dataset.server.toLocaleLowerCase().includes(query);
  });
}

async function backupServer(name){
  try{const result=await apiCall(`/api/servers/${encodeURIComponent(name)}/backup`,'POST');toast(`بکاپ ساخته شد: ${result.filename}`);}
  catch(error){toast(error.message);}
}
