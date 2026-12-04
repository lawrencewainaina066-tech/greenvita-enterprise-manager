const DEVELOPMENT_API_BASE = 'http://localhost:8000/api/v1';
const API_BASE = (
  import.meta.env.VITE_API_URL ||
  (import.meta.env.DEV ? DEVELOPMENT_API_BASE : '')
).trim().replace(/\/$/, '');

type DemoState = {
  nextId: number; harvests: any[]; inventory: any[]; movements: Record<string, any[]>;
  batches: any[]; history: Record<string, any[]>; lab: any[]; customers: any[];
  orders: any[]; finance: any[]; trials: any[]; observations: Record<string, any[]>;
  settings: any;
};
const DEMO_KEY = 'greenvita_presentation_demo_v1';
function initialDemoState(): DemoState {
  const now = new Date().toISOString();
  return {
    nextId: 20,
    harvests: [
      { id: 1, species: 'Tithonia diversifolia', plot_code: 'DEMO-PLOT-A', fresh_kg: 120, dry_kg: 24, dm_percent: 20, notes: 'Synthetic presentation record', harvested_at: now },
      { id: 2, species: 'Calliandra calothyrsus', plot_code: 'DEMO-PLOT-B', fresh_kg: 80, dry_kg: 24, dm_percent: 30, notes: 'Synthetic presentation record', harvested_at: now }
    ],
    inventory: [
      { id: 3, name: 'Tithonia biomass', category: 'raw_material', quantity: 180, unit: 'kg', reorder_level: 40, low_stock: false },
      { id: 4, name: 'Packaging containers', category: 'packaging', quantity: 35, unit: 'units', reorder_level: 50, low_stock: true }
    ],
    movements: { '3': [], '4': [] },
    batches: [
      { id: 5, batch_code: 'GV-DEMO-001', product_code: 'GV-NPK', product_name: 'GREENVITA NPK', target_quantity: 50, unit: 'L', status: 'awaiting_qc' }
    ],
    history: { 'GV-DEMO-001': [{ previous_status: 'none', new_status: 'planned', reason: 'Synthetic demo batch', created_at: now }, { previous_status: 'planned', new_status: 'in_production', reason: 'Demo production started', created_at: now }, { previous_status: 'in_production', new_status: 'awaiting_qc', reason: 'Demo batch awaiting QC', created_at: now }] },
    lab: [{ id: 6, batch_code: 'GV-DEMO-001', parameter: 'pH', result_value: 6.4, unit: 'pH', method: 'Illustrative demo value', laboratory: 'Demo only', created_at: now }],
    customers: [
      { id: 7, name: 'DEMO – Kipipiri Growers Group', phone: '0700000000', email: '', location: 'Kipipiri, Nyandarua' },
      { id: 8, name: 'DEMO – Rironi Market Garden', phone: '0700000001', email: '', location: 'Rironi, Nyandarua' }
    ],
    orders: [
      { id: 9, order_number: 'GV-DEMO-SO-001', customer_id: 7, customer_name: 'DEMO – Kipipiri Growers Group', product_code: 'BG-001', product_name: 'BIOGROW GRANULES', quantity: 20, unit: 'kg', unit_price: 150, total_value: 3000, status: 'pending', dispatch_reference: '', created_at: now }
    ],
    finance: [
      { id: 10, entry_type: 'income', category: 'Demo sales receipt', description: 'Illustrative income entry', amount: 12500, reference: 'DEMO-INC-001', entry_date: now },
      { id: 11, entry_type: 'expense', category: 'Raw materials', description: 'Illustrative biomass collection cost', amount: 4200, reference: 'DEMO-EXP-001', entry_date: now },
      { id: 12, entry_type: 'expense', category: 'Transport', description: 'Illustrative delivery cost', amount: 1800, reference: 'DEMO-EXP-002', entry_date: now }
    ],
    trials: [
      { id: 13, trial_code: 'DEMO-MZ-001', title: 'Maize organic-input observation pilot', crop: 'Maize', variety: 'Demo variety', site: 'Nyandarua demonstration plot', treatment: 'Illustrative treatment group', control: 'Untreated comparison group', hypothesis: 'Example hypothesis only; not a validated protocol.', status: 'active', start_date: now.slice(0, 10), end_date: '' }
    ],
    observations: { '13': [{ id: 14, observed_on: now.slice(0, 10), plot_code: 'DEMO-T1', metric: 'Plant height', value: 32, unit: 'cm', notes: 'Synthetic observation; not real field data.' }] },
    settings: { organisation_name: 'GREENVITA Enterprise (Demo)', contact_email: 'demo@example.test', phone: '', location: 'Nyandarua, Kenya' }
  };
}
function readDemo(): DemoState {
  try {
    const raw = window.localStorage.getItem(DEMO_KEY);
    if (raw) return JSON.parse(raw) as DemoState;
  } catch { /* use fresh in-browser demo data */ }
  const state = initialDemoState();
  try { window.localStorage.setItem(DEMO_KEY, JSON.stringify(state)); } catch { /* storage may be unavailable */ }
  return state;
}
function writeDemo(state: DemoState): void {
  try { window.localStorage.setItem(DEMO_KEY, JSON.stringify(state)); } catch { /* state remains available for this request */ }
}
function demoRequest<T>(path: string, init?: RequestInit): T {
  const method = (init?.method || 'GET').toUpperCase();
  const clean = path.split('?')[0].replace(/^\//, '');
  const parts = clean.split('/');
  const body = init?.body ? JSON.parse(String(init.body)) : {};
  const state = readDemo();
  const now = () => new Date().toISOString();
  const fail = (message: string): never => { throw new Error(message); };
  const save = (value: any): T => { writeDemo(state); return value as T; };
  if (clean === 'health') return { status: 'demo', service: 'greenvita-browser-demo', database: 'browser-local' } as T;
  if (clean === 'dashboard') return {
    harvest_records: state.harvests.length,
    fresh_biomass_kg: state.harvests.reduce((s, x) => s + Number(x.fresh_kg), 0),
    inventory_items: state.inventory.length,
    low_stock_items: state.inventory.filter(x => Number(x.quantity) <= Number(x.reorder_level)).length,
    production_batches: state.batches.length,
    batches_in_progress: state.batches.filter(x => ['planned', 'in_production', 'awaiting_qc'].includes(x.status)).length
  } as T;
  if (clean === 'biomass/harvests' && method === 'GET') return state.harvests as T;
  if (clean === 'biomass/harvests' && method === 'POST') {
    if (!(body.fresh_kg > 0 && body.dry_kg > 0 && body.dry_kg <= body.fresh_kg)) fail('Enter valid fresh and dry weights.');
    const row = { id: state.nextId++, ...body, dm_percent: Math.round(body.dry_kg / body.fresh_kg * 10000) / 100, harvested_at: now(), notes: body.notes || 'Browser demo record' };
    state.harvests.unshift(row); return save(row);
  }
  if (clean === 'inventory' && method === 'GET') return state.inventory as T;
  if (clean === 'inventory' && method === 'POST') {
    if (state.inventory.some(x => x.name.toLowerCase() === String(body.name).toLowerCase())) fail('An inventory item with this name already exists.');
    const row = { id: state.nextId++, category: 'raw_material', reorder_level: 0, ...body, low_stock: Number(body.quantity) <= Number(body.reorder_level || 0) };
    state.inventory.push(row); state.movements[String(row.id)] = body.quantity > 0 ? [{ movement_type: 'receipt', quantity_delta: body.quantity, balance_after: body.quantity, reason: 'Opening balance', reference: 'DEMO-OPENING', created_at: now() }] : [];
    return save(row);
  }
  if (parts[0] === 'inventory' && parts.length === 3 && parts[2] === 'movements' && method === 'GET') return (state.movements[parts[1]] || []) as T;
  if (parts[0] === 'inventory' && parts.length === 3 && parts[2] === 'movements' && method === 'POST') {
    const item = state.inventory.find(x => String(x.id) === parts[1]); if (!item) fail('Inventory item not found.');
    const old = Number(item.quantity); const next = body.movement_type === 'receipt' ? old + body.quantity : body.movement_type === 'issue' ? old - body.quantity : Number(body.quantity);
    if (next < 0) fail('Insufficient stock for this issue.');
    item.quantity = next; item.low_stock = next <= Number(item.reorder_level);
    const row = { id: state.nextId++, movement_type: body.movement_type, quantity_delta: next - old, balance_after: next, reason: body.reason, reference: body.reference || '', created_at: now() };
    (state.movements[parts[1]] ||= []).unshift(row); return save(row);
  }
  if (clean === 'batches' && method === 'GET') return state.batches as T;
  if (clean === 'batches' && method === 'POST') {
    if (state.batches.some(x => x.batch_code === body.batch_code)) fail('Batch code already exists.');
    const row = { id: state.nextId++, ...body, status: 'planned' }; state.batches.unshift(row);
    state.history[row.batch_code] = [{ previous_status: 'none', new_status: 'planned', reason: 'Created in browser demo', created_at: now() }]; return save(row);
  }
  if (parts[0] === 'batches' && parts.length === 3 && parts[2] === 'status' && method === 'PATCH') {
    const batch = state.batches.find(x => x.batch_code === parts[1]); if (!batch) fail('Production batch not found.');
    const allowed: Record<string, string[]> = { planned: ['in_production'], in_production: ['awaiting_qc'], awaiting_qc: ['released', 'rejected', 'in_production'], rejected: ['in_production'], released: [] };
    if (!(allowed[batch.status] || []).includes(body.status)) fail('That batch status transition is not allowed.');
    if (body.status === 'released' && !state.lab.some(x => x.batch_code === batch.batch_code)) fail('Record at least one lab result before release consideration.');
    const previous = batch.status; batch.status = body.status;
    (state.history[batch.batch_code] ||= []).push({ previous_status: previous, new_status: body.status, reason: body.reason, created_at: now() });
    return save({ batch_code: batch.batch_code, previous_status: previous, status: batch.status });
  }
  if (parts[0] === 'batches' && parts.length === 3 && parts[2] === 'history') return (state.history[parts[1]] || []) as T;
  if (clean === 'quality/results' && method === 'POST') {
    const batch = state.batches.find(x => x.batch_code === body.batch_code); if (!batch) fail('Production batch not found.');
    if (['released', 'rejected'].includes(batch.status)) fail('Cannot add results to a closed batch.');
    const row = { id: state.nextId++, ...body, created_at: now() }; state.lab.unshift(row); return save(row);
  }
  if (parts[0] === 'quality' && parts[1] === 'results' && parts[2] && method === 'GET') return state.lab.filter(x => x.batch_code === parts[2]) as T;
  if (clean === 'formulations/calculate' && method === 'POST') {
    const scale = Number(body.target_volume_litres) / 100; const total = Number(body.dry_matter_per_100l_kg || 10) * scale;
    const shares: Record<string, number> = { Tithonia: .6, Calliandra: .25, Tagasaste: .15 };
    const moisture: Record<string, number> = { Tithonia: Number(body.tithonia_dm_percent), Calliandra: Number(body.calliandra_dm_percent), Tagasaste: Number(body.tagasaste_dm_percent) };
    const ingredients = Object.entries(shares).map(([material, share]) => ({ material, dry_matter_kg: Math.round(total * share * 1000) / 1000, dry_matter_percent: moisture[material], fresh_weight_kg: Math.round(total * share / (moisture[material] / 100) * 1000) / 1000 }));
    return { formulation: 'GV-001', target_volume_litres: body.target_volume_litres, total_dry_matter_kg: total, ingredients, status: 'research_calculation', warning: 'Experimental browser-demo calculation only. Not a product specification or approval.' } as T;
  }
  if (clean === 'ai/ask' && method === 'POST') return { status: 'demo_offline', answer: 'GREENVITA AI is not connected in the public browser-only demo. The question was not sent to an AI provider. Connect the local development API and Ollama to demonstrate live AI.' } as T;
  if (clean === 'sales/customers' && method === 'GET') return state.customers as T;
  if (clean === 'sales/customers' && method === 'POST') { const row = { id: state.nextId++, ...body }; state.customers.push(row); return save(row); }
  if (clean === 'sales/orders' && method === 'GET') return state.orders as T;
  if (clean === 'sales/orders' && method === 'POST') {
    if (state.orders.some(x => x.order_number === body.order_number)) fail('Order number already exists.');
    const customer = state.customers.find(x => x.id === Number(body.customer_id)); if (!customer) fail('Customer not found.');
    const row = { id: state.nextId++, ...body, customer_name: customer.name, total_value: Number(body.quantity) * Number(body.unit_price), status: 'pending', dispatch_reference: '', created_at: now() };
    state.orders.unshift(row); return save(row);
  }
  if (parts[0] === 'sales' && parts[1] === 'orders' && parts[2] && parts[3] === 'status' && method === 'PATCH') {
    const order = state.orders.find(x => x.order_number === decodeURIComponent(parts[2])); if (!order) fail('Sales order not found.');
    const allowed: Record<string, string[]> = { pending: ['confirmed', 'cancelled'], confirmed: ['dispatched', 'cancelled'], dispatched: [], cancelled: [] };
    if (!(allowed[order.status] || []).includes(body.status)) fail('That sales order status transition is not allowed.');
    if (body.status === 'dispatched' && !String(body.dispatch_reference || '').trim()) fail('A dispatch reference is required before dispatch.');
    order.status = body.status; order.dispatch_reference = body.dispatch_reference || order.dispatch_reference; return save(order);
  }
  if (clean === 'finance/entries' && method === 'GET') return state.finance as T;
  if (clean === 'finance/entries' && method === 'POST') { const row = { id: state.nextId++, ...body, entry_date: now() }; state.finance.unshift(row); return save(row); }
  if (clean === 'finance/summary') {
    const income = state.finance.filter(x => x.entry_type === 'income').reduce((s, x) => s + Number(x.amount), 0);
    const expenses = state.finance.filter(x => x.entry_type === 'expense').reduce((s, x) => s + Number(x.amount), 0);
    return { income_kes: income, expenses_kes: expenses, net_kes: income - expenses, currency: 'KES', note: 'Browser-local demo entries only; not bank-reconciled.' } as T;
  }
  if (clean === 'research/trials' && method === 'GET') return state.trials as T;
  if (clean === 'research/trials' && method === 'POST') { if (state.trials.some(x => x.trial_code === body.trial_code)) fail('Trial code already exists.'); const row = { id: state.nextId++, ...body }; state.trials.unshift(row); state.observations[String(row.id)] = []; return save(row); }
  if (parts[0] === 'research' && parts[1] === 'trials' && parts[2] && parts[3] === 'observations' && method === 'GET') return (state.observations[parts[2]] || []) as T;
  if (parts[0] === 'research' && parts[1] === 'trials' && parts[2] && parts[3] === 'observations' && method === 'POST') {
    if (!state.trials.some(x => String(x.id) === parts[2])) fail('Crop trial not found.');
    const row = { id: state.nextId++, ...body }; (state.observations[parts[2]] ||= []).unshift(row); return save(row);
  }
  if (clean === 'reports/summary') {
    const income = state.finance.filter(x => x.entry_type === 'income').reduce((s, x) => s + Number(x.amount), 0);
    const expenses = state.finance.filter(x => x.entry_type === 'expense').reduce((s, x) => s + Number(x.amount), 0);
    return {
      generated_from: 'browser-local presentation data',
      biomass: { harvest_records: state.harvests.length, fresh_kg: state.harvests.reduce((s, x) => s + Number(x.fresh_kg), 0), dry_kg: state.harvests.reduce((s, x) => s + Number(x.dry_kg), 0) },
      inventory: { items: state.inventory.length, low_stock_items: state.inventory.filter(x => Number(x.quantity) <= Number(x.reorder_level)).length },
      production: { batches: state.batches.length },
      sales: { orders: state.orders.length, open_order_value_kes: state.orders.filter(x => x.status !== 'cancelled').reduce((s, x) => s + Number(x.total_value), 0) },
      finance: { income_kes: income, expenses_kes: expenses, net_kes: income - expenses },
      research: { trials: state.trials.length }, currency: 'KES',
      limitations: ['Browser-local demonstration data only.', 'Sales pipeline is not collected cash.', 'Finance is not audited or bank-reconciled.', 'Trial observations do not prove efficacy.']
    } as T;
  }
  if (clean === 'admin/settings' && method === 'GET') return { ...state.settings, environment: 'browser-demo', security_notice: 'Browser-only demo settings. Authentication and role enforcement are not active.', role_matrix: [{ role: 'owner', description: 'Organisation ownership (planned)' }, { role: 'admin', description: 'Administration and configuration (planned)' }, { role: 'operator', description: 'Operational records (planned)' }, { role: 'viewer', description: 'Read-only access (planned)' }] } as T;
  if (clean === 'admin/settings' && method === 'PUT') { state.settings = { ...body }; return save({ ...state.settings, environment: 'browser-demo', security_notice: 'Browser-only demo settings. Authentication and role enforcement are not active.', role_matrix: [{ role: 'owner', description: 'Organisation ownership (planned)' }, { role: 'admin', description: 'Administration and configuration (planned)' }, { role: 'operator', description: 'Operational records (planned)' }, { role: 'viewer', description: 'Read-only access (planned)' }] }); }
  return fail('This workflow is not available in browser demo mode.');
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (!API_BASE) return demoRequest<T>(path, init);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path.startsWith('/') ? path : `/${path}`}`, {
      ...init,
      headers: { Accept: 'application/json', ...(init?.body ? { 'Content-Type': 'application/json' } : {}), ...init?.headers },
    });
  } catch {
    throw new Error('Cannot reach the GREENVITA API. Start the local backend or check the hosted API service and its CORS configuration.');
  }
  const raw = await response.text();
  let data: any = null;
  if (raw) { try { data = JSON.parse(raw); } catch { data = { detail: raw.slice(0, 300) }; } }
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail) ? detail.map((item: any) => item.msg || JSON.stringify(item)).join('; ') : typeof detail === 'string' ? detail : `API request failed (${response.status}).`;
    throw new Error(message);
  }
  return data as T;
}
export function apiGet<T>(path: string): Promise<T> { return request<T>(path, { method: 'GET' }); }
export function apiPost<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> { return request<T>(path, { method: 'POST', body: JSON.stringify(body), signal }); }
export function apiPut<T>(path: string, body: unknown): Promise<T> { return request<T>(path, { method: 'PUT', body: JSON.stringify(body) }); }
export function apiPatch<T>(path: string, body: unknown): Promise<T> { return request<T>(path, { method: 'PATCH', body: JSON.stringify(body) }); }
