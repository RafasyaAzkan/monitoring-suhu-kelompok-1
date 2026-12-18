const get = (id) => document.getElementById(id);
const out = (id, value) => { get(id).textContent = value; };
const number = (value, digits = 1) => value == null ? '—' :
  new Intl.NumberFormat('id-ID', { maximumFractionDigits: digits }).format(value);
const clock = (value) => value?.slice(11, 19) || '—';
const date = (value) => new Intl.DateTimeFormat('id-ID', {
  day: 'numeric', month: 'short', timeZone: 'Asia/Jakarta'
}).format(new Date(`${value}T12:00:00+07:00`));

const statuses = {
  success: ['Berhasil', 'good'], failed: ['Gagal', 'bad'], running: ['Berjalan', 'neutral'],
  retrying: ['Retry', 'warn'], accepted: ['Valid', 'good'], duplicate: ['Duplikat', 'warn'],
  invalid: ['Ditolak', 'bad']
};
const stamp = (value) => value ? `${date(value.slice(0, 10))}, ${clock(value)}` : '—';
const triggers = { startup: 'Mulai aplikasi', scheduled: 'Jadwal', manual: 'Manual' };
const reasons = {
  malformed_json: 'JSON tidak valid', invalid_shape: 'Struktur baris tidak valid',
  invalid_id: 'ID tidak valid', invalid_room: 'Ruang di luar cakupan', invalid_time: 'Waktu tidak valid',
  missing_temperature: 'Suhu kosong', invalid_temperature: 'Suhu bukan angka valid',
  invalid_unit: 'Satuan tidak didukung', out_of_range: 'Di luar 0–60 °C', duplicate_id: 'ID sudah diproses'
};

function formatStatus(node, label, color) {
  node.textContent = label;
  node.className = `pill ${color}`;
}

function badge(key) {
  const node = document.createElement('span');
  formatStatus(node, ...(statuses[key] || ['Menunggu', 'neutral']));
  return node;
}

function fillTable(id, items, columns, message) {
  const body = get(id);
  const content = document.createDocumentFragment();
  if (!items.length) {
    const row = document.createElement('tr');
    const cell = row.insertCell();
    cell.colSpan = columns.length;
    cell.className = 'empty';
    cell.textContent = message;
    content.append(row);
  }
  for (const item of items) {
    const row = document.createElement('tr');
    for (const column of columns) {
      const cell = row.insertCell();
      const value = column(item);
      if (value instanceof Node) cell.append(value);
      else cell.textContent = value;
    }
    content.append(row);
  }
  body.replaceChildren(content);
}

let windows = [];

function drawChart() {
  const canvas = get('stream-chart');
  const box = canvas.getBoundingClientRect();
  if (box.width < 1 || box.height < 1) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(box.width * ratio);
  canvas.height = Math.round(box.height * ratio);
  const context = canvas.getContext('2d');
  context.scale(ratio, ratio);
  const left = 42;
  const top = 14;
  const width = box.width - left - 28;
  const height = box.height - top - 27;
  if (width < 20) return;

  get('chart-empty').hidden = windows.length > 0;
  if (!windows.length) return;
  const low = Math.floor(Math.min(...windows.map((row) => row.min_c)) - 0.1);
  const high = Math.max(low + 2, Math.ceil(Math.max(...windows.map((row) => row.max_c)) + 0.1));
  const y = (value) => top + ((high - value) / (high - low)) * height;
  const time = (row) => new Date(row.minute_wib).getTime();
  const first = time(windows[0]);
  const last = time(windows.at(-1));
  const x = (row) => left + (last === first ? 0.5 : (time(row) - first) / (last - first)) * width;

  context.font = '11px "Segoe UI", Arial, sans-serif';
  context.textAlign = 'right';
  context.textBaseline = 'middle';
  for (let line = 0; line < 5; line++) {
    const value = low + ((high - low) * line) / 4;
    const level = y(value);
    context.strokeStyle = '#e4ebe6';
    context.beginPath();
    context.moveTo(left, level);
    context.lineTo(left + width, level);
    context.stroke();
    context.fillStyle = '#536660';
    context.fillText(number(value) + '°', left - 8, level);
  }
  context.textAlign = 'center';
  const slices = Math.min(windows.length, width > 400 ? 6 : 4);
  let previousLabel;
  for (let label = 0; label < slices; label++) {
    const index = slices === 1 ? 0 : Math.round(label * (windows.length - 1) / (slices - 1));
    const row = windows[index];
    if (previousLabel != null && x(row) - previousLabel < 31) continue;
    context.fillText(row.minute_wib.slice(11, 16), x(row), top + height + 16);
    previousLabel = x(row);
  }

  context.strokeStyle = '#14765b';
  context.lineWidth = 2.5;
  context.lineJoin = 'round';
  context.beginPath();
  for (const [index, row] of windows.entries()) {
    if (index === 0 || time(row) - time(windows[index - 1]) > 60000) {
      context.moveTo(x(row), y(row.avg_c));
    } else {
      context.lineTo(x(row), y(row.avg_c));
    }
  }
  context.stroke();
  for (const row of windows) {
    context.fillStyle = '#14765b';
    context.beginPath();
    context.arc(x(row), y(row.avg_c), 3.8, 0, Math.PI * 2);
    context.fill();
  }
  const latest = windows.at(-1);
  canvas.setAttribute('aria-label', `Rata-rata suhu pada ${windows.length} jendela. Jendela terbaru ${number(latest.avg_c, 2)} °C.`);
}

let previousAlerts = '';

function showNotifications(alerts) {
  const signature = JSON.stringify(alerts);
  if (signature === previousAlerts) return;
  previousAlerts = signature;
  const active = alerts.filter((alert) => !alert.resolved_at);
  const visible = active.length ? active.slice(0, 2) : alerts.slice(0, 1);
  get('notifications').replaceChildren(...visible.map((alert) => {
    const node = document.createElement('p');
    node.className = alert.resolved_at ? 'notice resolved' : 'notice';
    node.textContent = alert.resolved_at
      ? `Pulih pukul ${clock(alert.resolved_at)} WIB. ${alert.message}`
      : `${clock(alert.created_at)} WIB · ${alert.message}`;
    return node;
  }));
}

function render(data) {
  formatStatus(get('connection'), 'Layanan aktif', 'good');
  formatStatus(get('stream-state'), data.live ? 'Stream aktif' : 'Menunggu stream', data.live ? 'good' : 'neutral');
  out('updated', `${clock(data.now_wib)} WIB`);
  out('latest', number(data.latest?.temperature_c, 2));
  out('latest-time', data.latest ? `Dibaca ${clock(data.latest.observed_at)} WIB` : 'Menunggu pembacaan valid');
  out('valid-count', number(data.counts.accepted, 0));
  const batch = data.batch;
  out('raw-count', `${number(batch.csv_valid, 0)} CSV · ${number(batch.stream_valid, 0)} sensor`);
  out('batch-progress', `${number(batch.summarized, 0)} sampel direkap · ${number(batch.pending, 0)} valid menunggu batch`);
  const checkpoint = batch.run_id == null ? 'Belum ada batch berhasil' :
    `Batch #${batch.run_id} selesai ${stamp(batch.finished_at)} WIB · hingga Raw ID ${batch.last_raw_id}`;
  out('batch-detail', checkpoint);
  out('rejected-count', number(data.counts.invalid + data.counts.duplicate, 0));
  out('rejected-detail', `${data.counts.duplicate} duplikat · ${data.counts.invalid} ditolak dari ${number(data.counts.raw, 0)} pesan`);
  out('latency', number(data.metrics.avg_ms, 3));
  out('latency-samples', `Rata-rata ${data.metrics.samples} pesan streaming`);
  out('history-count', `${data.daily.length} hari`);
  out('window-info', `${data.minutes.length} dari maksimal 30 jendela`);
  windows = data.minutes;
  drawChart();

  fillTable('daily', data.daily, [(row) => date(row.date_wib), (row) => number(row.samples, 0), (row) => number(row.min_c),
    (row) => number(row.avg_c), (row) => number(row.max_c)], 'Menunggu batch');
  formatStatus(get('workflow-state'), ...(statuses[data.runs[0]?.status] || ['Menunggu', 'neutral']));
  showNotifications(data.alerts);
  fillTable('runs', data.runs, [(row) => `#${row.run_id}`, (row) => clock(row.started_at),
    (row) => triggers[row.trigger], (row) => badge(row.status), (row) => row.attempts,
    (row) => row.rows_read, (row) => row.duration_ms == null ? '—' : `${number(row.duration_ms)} ms`,
    (row) => row.detail || '—'], 'Menunggu eksekusi');
  fillTable('recent', data.recent, [(row) => `#${row.raw_id}`, (row) => stamp(row.received_at), (row) => stamp(row.observed_at),
    (row) => row.source === 'batch' ? 'CSV' : 'Sensor', (row) => row.input, (row) => number(row.temperature_c, 3),
    (row) => badge(row.outcome), (row) => reasons[row.reason] || '—',
    (row) => row.outcome !== 'accepted' ? 'Dikecualikan' :
      row.raw_id <= batch.last_raw_id ? 'Direkap' : 'Menunggu'], 'Menunggu data');
}

let refreshing = false;
async function refresh() {
  if (refreshing) return;
  refreshing = true;
  try {
    const response = await fetch('/api/dashboard', { signal: AbortSignal.timeout(4500) });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    render(await response.json());
  } catch (error) {
    formatStatus(get('connection'), 'Koneksi terputus', 'bad');
    formatStatus(get('stream-state'), 'Status tidak tersedia', 'neutral');
  } finally {
    refreshing = false;
  }
}

new ResizeObserver(drawChart).observe(get('stream-chart'));
refresh();
setInterval(refresh, 2000);
