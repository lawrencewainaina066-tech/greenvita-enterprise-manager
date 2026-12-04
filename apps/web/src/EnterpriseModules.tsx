import { useEffect, useState } from 'react';
import { apiGet, apiPost, apiPut, apiPatch } from './api';

type AnyRow = Record<string, any>;
const products = [
  { code: 'GV-NPK', name: 'GREENVITA NPK', unit: 'L' },
  { code: 'SR-001', name: 'SOILREVIVE', unit: 'L' },
  { code: 'BG-001', name: 'BIOGROW GRANULES', unit: 'kg' },
  { code: 'VM-001', name: 'VIGORMAX', unit: 'L' },
];
const today = () => new Date().toISOString().slice(0, 10);
function Input({ label, value, onChange, type = 'text', required = false }: { label: string; value: string; onChange: (v: string) => void; type?: string; required?: boolean }) {
  return <label>{label}<input required={required} type={type} value={value} onChange={e => onChange(e.target.value)} /></label>;
}
function Notice({ text, error = false }: { text: string; error?: boolean }) {
  return text ? <p role="status" className={error ? 'error' : 'module-status'}>{text}</p> : null;
}
function ModuleHeading({ eyebrow, title, description }: { eyebrow: string; title: string; description: string }) {
  return <div className="heading"><div><small>{eyebrow}</small><h1>{title}</h1><p>{description}</p></div></div>;
}
function Metric({ label, value }: { label: string; value: string | number }) {
  return <article className="card stat"><small>{label}</small><strong>{value}</strong></article>;
}

export function SalesModule() {
  const [customers, setCustomers] = useState<AnyRow[]>([]);
  const [orders, setOrders] = useState<AnyRow[]>([]);
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [location, setLocation] = useState('Nyandarua');
  const [customerId, setCustomerId] = useState('');
  const [productCode, setProductCode] = useState(products[0].code);
  const [quantity, setQuantity] = useState('10');
  const [unitPrice, setUnitPrice] = useState('0');
  const [orderNumber, setOrderNumber] = useState('GV-SO-001');
  const [message, setMessage] = useState('');
  const [error, setError] = useState(false);
  const [dispatch, setDispatch] = useState('');
  const [activeOrder, setActiveOrder] = useState('');
  const load = async () => { try { const [c, o] = await Promise.all([apiGet<AnyRow[]>('/sales/customers'), apiGet<AnyRow[]>('/sales/orders')]); setCustomers(c); setOrders(o); if (!customerId && c[0]) setCustomerId(String(c[0].id)); } catch (e: any) { setMessage(e.message); setError(true); } };
  useEffect(() => { void load(); }, []);
  const addCustomer = async (e: React.FormEvent) => { e.preventDefault(); setError(false); try { const c = await apiPost<AnyRow>('/sales/customers', { name, phone, location }); setName(''); setPhone(''); setMessage('Customer saved.'); await load(); setCustomerId(String(c.id)); } catch (x: any) { setMessage(x.message); setError(true); } };
  const addOrder = async (e: React.FormEvent) => { e.preventDefault(); setError(false); try { const p = products.find(x => x.code === productCode)!; await apiPost('/sales/orders', { order_number: orderNumber, customer_id: Number(customerId), product_code: p.code, product_name: p.name, quantity: Number(quantity), unit: p.unit, unit_price: Number(unitPrice) }); setMessage('Sales order created. It is not a payment receipt.'); await load(); } catch (x: any) { setMessage(x.message); setError(true); } };
  const updateStatus = async (order: AnyRow, status: string) => { try { await apiPatch('/sales/orders/' + encodeURIComponent(order.order_number) + '/status', { status, dispatch_reference: dispatch }); setMessage('Order updated.'); setError(false); setActiveOrder(''); setDispatch(''); await load(); } catch (x: any) { setMessage(x.message); setError(true); } };
  const openValue = orders.filter(o => o.status !== 'cancelled').reduce((s, o) => s + Number(o.total_value || 0), 0);
  return <><ModuleHeading eyebrow="COMMERCIAL / CUSTOMER OPERATIONS" title="Sales & Distribution" description="Manage customer records, sales orders and dispatch references. All values are recorded in KES." />
    <div className="stats"><Metric label="Customers" value={customers.length} /><Metric label="Sales orders" value={orders.length} /><Metric label="Order pipeline" value={'KES ' + openValue.toLocaleString('en-KE')} /></div>
    <div className="columns">
      <form className="card form-card" onSubmit={addCustomer}><h2>Register customer</h2><div className="form-grid"><Input required label="Customer / organisation" value={name} onChange={setName}/><Input label="Phone" value={phone} onChange={setPhone}/><Input label="Location" value={location} onChange={setLocation}/></div><button className="primary">Save customer</button></form>
      <form className="card form-card" onSubmit={addOrder}><h2>Create sales order</h2><div className="form-grid"><Input required label="Order number" value={orderNumber} onChange={setOrderNumber}/><label>Customer<select required value={customerId} onChange={e => setCustomerId(e.target.value)}><option value="">Select customer</option>{customers.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label><label>Product<select value={productCode} onChange={e => setProductCode(e.target.value)}>{products.map(p => <option key={p.code} value={p.code}>{p.name}</option>)}</select></label><Input required label="Quantity" type="number" value={quantity} onChange={setQuantity}/><Input required label="Unit price (KES)" type="number" value={unitPrice} onChange={setUnitPrice}/></div><button className="primary" disabled={!customers.length}>Create order</button></form>
    </div>
    <Notice text={message} error={error}/>
    <article className="card"><h2>Sales order register</h2>{orders.length ? orders.map(o => <div className="product" key={o.id}><div><b>{o.order_number} · {o.customer_name}</b><small>{o.product_name} · {o.quantity} {o.unit} × KES {Number(o.unit_price).toLocaleString('en-KE')} · KES {Number(o.total_value).toLocaleString('en-KE')}</small></div><div className="order-actions"><span className="tag">{o.status}</span>{o.status === 'pending' && <button onClick={() => updateStatus(o, 'confirmed')}>Confirm</button>}{o.status === 'confirmed' && <button onClick={() => setActiveOrder(o.order_number)}>Dispatch</button>}{activeOrder === o.order_number && <div className="dispatch-inline"><input placeholder="Dispatch reference" value={dispatch} onChange={e => setDispatch(e.target.value)}/><button onClick={() => updateStatus(o, 'dispatched')}>Save dispatch</button></div>}</div></div>) : <p>No orders recorded yet.</p>}</article>
    <p className="module-note">Order values represent a sales pipeline, not collected cash. Payment reconciliation and tax invoicing are not included in this presentation workflow.</p>
  </>;
}

export function FinanceModule() {
  const [summary, setSummary] = useState<AnyRow>({});
  const [entries, setEntries] = useState<AnyRow[]>([]);
  const [type, setType] = useState('expense');
  const [category, setCategory] = useState('Raw materials');
  const [description, setDescription] = useState('');
  const [amount, setAmount] = useState('0');
  const [reference, setReference] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState(false);
  const load = async () => { try { const [s, e] = await Promise.all([apiGet<AnyRow>('/finance/summary'), apiGet<AnyRow[]>('/finance/entries')]); setSummary(s); setEntries(e); } catch (x: any) { setMessage(x.message); setError(true); } };
  useEffect(() => { void load(); }, []);
  const save = async (e: React.FormEvent) => { e.preventDefault(); try { await apiPost('/finance/entries', { entry_type: type, category, description, amount: Number(amount), reference }); setDescription(''); setReference(''); setMessage('Finance entry recorded.'); setError(false); await load(); } catch (x: any) { setMessage(x.message); setError(true); } };
  return <><ModuleHeading eyebrow="FINANCE / MANAGEMENT ACCOUNTS" title="Finance" description="Record income and expenditure and review the basic management ledger."/>
    <div className="stats"><Metric label="Recorded income" value={'KES ' + Number(summary.income_kes || 0).toLocaleString('en-KE')}/><Metric label="Recorded expenses" value={'KES ' + Number(summary.expenses_kes || 0).toLocaleString('en-KE')}/><Metric label="Net recorded" value={'KES ' + Number(summary.net_kes || 0).toLocaleString('en-KE')}/></div>
    <form className="card form-card" onSubmit={save}><h2>Record financial entry</h2><div className="form-grid"><label>Entry type<select value={type} onChange={e => setType(e.target.value)}><option value="expense">Expense</option><option value="income">Income</option></select></label><Input required label="Category" value={category} onChange={setCategory}/><Input required label="Description" value={description} onChange={setDescription}/><Input required label="Amount (KES)" type="number" value={amount} onChange={setAmount}/><Input label="Reference" value={reference} onChange={setReference}/></div><button className="primary">Save entry</button></form>
    <Notice text={message} error={error}/>
    <article className="card"><h2>Finance ledger</h2>{entries.length ? entries.map(x => <div className="product" key={x.id}><div><b>{x.category} · {x.description}</b><small>{x.entry_type} · {x.reference || 'No reference'} · {x.entry_date ? new Date(x.entry_date).toLocaleDateString() : ''}</small></div><strong>{x.entry_type === 'expense' ? '−' : '+'} KES {Number(x.amount).toLocaleString('en-KE')}</strong></div>) : <p>No financial entries recorded.</p>}</article>
    <p className="module-note">This is a simple manually maintained management ledger, not double-entry accounting, a tax system, bank reconciliation or audited financial statements.</p>
  </>;
}

export function ReportsModule() {
  const [data, setData] = useState<AnyRow | null>(null);
  const [message, setMessage] = useState('');
  const load = () => apiGet<AnyRow>('/reports/summary').then(setData).catch((e: any) => setMessage(e.message));
  useEffect(() => { void load(); }, []);
  const download = () => {
    if (!data) return;
    const rows = [
      ['Section', 'Metric', 'Value'],
      ['Biomass', 'Harvest records', data.biomass.harvest_records],
      ['Biomass', 'Fresh biomass kg', data.biomass.fresh_kg],
      ['Biomass', 'Dry biomass kg', data.biomass.dry_kg],
      ['Inventory', 'Items', data.inventory.items],
      ['Inventory', 'Low stock items', data.inventory.low_stock_items],
      ['Production', 'Batches', data.production.batches],
      ['Sales', 'Orders', data.sales.orders],
      ['Sales', 'Order pipeline KES', data.sales.open_order_value_kes],
      ['Finance', 'Income KES', data.finance.income_kes],
      ['Finance', 'Expenses KES', data.finance.expenses_kes],
      ['Finance', 'Net KES', data.finance.net_kes],
      ['Research', 'Trials', data.research.trials],
    ];
    const csv = rows.map(row => row.map(v => '"' + String(v ?? '').replaceAll('"', '""') + '"').join(',')).join('\r\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    const a = document.createElement('a'); a.href = url; a.download = 'greenvita-presentation-report.csv'; a.click(); URL.revokeObjectURL(url);
  };
  if (!data) return <><ModuleHeading eyebrow="INTELLIGENCE / REPORTING" title="Reports" description="Consolidated operational and management summaries."/><Notice text={message}/></>;
  return <><ModuleHeading eyebrow="INTELLIGENCE / REPORTING" title="Reports" description="Live summaries from records stored in the presentation database."/>
    <div className="report-grid">
      <article className="card"><h2>Biomass</h2><Metric label="Harvest records" value={data.biomass.harvest_records}/><p>Fresh: {data.biomass.fresh_kg} kg · Dry: {data.biomass.dry_kg} kg</p></article>
      <article className="card"><h2>Inventory</h2><Metric label="Registered items" value={data.inventory.items}/><p>Low-stock items: {data.inventory.low_stock_items}</p></article>
      <article className="card"><h2>Production</h2><Metric label="Batches" value={data.production.batches}/></article>
      <article className="card"><h2>Sales</h2><Metric label="Orders" value={data.sales.orders}/><p>Order pipeline: KES {Number(data.sales.open_order_value_kes).toLocaleString('en-KE')}</p></article>
      <article className="card"><h2>Finance</h2><Metric label="Net recorded" value={'KES ' + Number(data.finance.net_kes).toLocaleString('en-KE')}/><p>Income: {data.finance.income_kes} · Expenses: {data.finance.expenses_kes}</p></article>
      <article className="card"><h2>Research</h2><Metric label="Crop trials" value={data.research.trials}/></article>
    </div>
    <div className="card"><button className="primary" onClick={download}>Export summary CSV</button><p className="module-note">Generated from live development records. This summary does not replace audited reports. {data.limitations?.join(' ')}</p></div>
  </>;
}

export function ResearchModule() {
  const [trials, setTrials] = useState<AnyRow[]>([]);
  const [trialCode, setTrialCode] = useState('TRIAL-001');
  const [title, setTitle] = useState('Maize organic-input response pilot');
  const [crop, setCrop] = useState('Maize');
  const [variety, setVariety] = useState('');
  const [site, setSite] = useState('Nyandarua');
  const [treatment, setTreatment] = useState('Experimental organic input at documented rate');
  const [control, setControl] = useState('Untreated control');
  const [hypothesis, setHypothesis] = useState('');
  const [startDate, setStartDate] = useState(today());
  const [selected, setSelected] = useState('');
  const [observations, setObservations] = useState<AnyRow[]>([]);
  const [metric, setMetric] = useState('Plant height');
  const [value, setValue] = useState('0');
  const [unit, setUnit] = useState('cm');
  const [plot, setPlot] = useState('PLOT-A');
  const [notes, setNotes] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState(false);
  const load = async () => { try { const rows = await apiGet<AnyRow[]>('/research/trials'); setTrials(rows); if (!selected && rows[0]) setSelected(String(rows[0].id)); } catch (e: any) { setMessage(e.message); setError(true); } };
  const loadObs = async (id: string) => { if (!id) { setObservations([]); return; } try { setObservations(await apiGet<AnyRow[]>('/research/trials/' + id + '/observations')); } catch (e: any) { setMessage(e.message); setError(true); } };
  useEffect(() => { void load(); }, []);
  useEffect(() => { void loadObs(selected); }, [selected]);
  const create = async (e: React.FormEvent) => { e.preventDefault(); try { await apiPost('/research/trials', { trial_code: trialCode, title, crop, variety, site, treatment, control, hypothesis, status: 'planned', start_date: startDate }); setMessage('Trial registered.'); setError(false); await load(); } catch (x: any) { setMessage(x.message); setError(true); } };
  const addObservation = async (e: React.FormEvent) => { e.preventDefault(); if (!selected) return; try { await apiPost('/research/trials/' + selected + '/observations', { observed_on: today(), plot_code: plot, metric, value: Number(value), unit, notes }); setMessage('Observation recorded.'); setError(false); setNotes(''); await loadObs(selected); } catch (x: any) { setMessage(x.message); setError(true); } };
  return <><ModuleHeading eyebrow="RESEARCH / AGRONOMY" title="Research & Crop Trials" description="Register controlled trials and capture dated field observations."/>
    <form className="card form-card" onSubmit={create}><h2>Register crop trial</h2><div className="form-grid"><Input required label="Trial code" value={trialCode} onChange={setTrialCode}/><Input required label="Trial title" value={title} onChange={setTitle}/><label>Crop<select value={crop} onChange={e => setCrop(e.target.value)}>{['Maize','Potatoes','Beans','Vegetables','Other'].map(x => <option key={x}>{x}</option>)}</select></label><Input label="Variety" value={variety} onChange={setVariety}/><Input label="Site" value={site} onChange={setSite}/><Input required label="Start date" type="date" value={startDate} onChange={setStartDate}/><Input required label="Treatment" value={treatment} onChange={setTreatment}/><Input required label="Control" value={control} onChange={setControl}/></div><label>Research hypothesis<textarea value={hypothesis} onChange={e => setHypothesis(e.target.value)} rows={3}/></label><button className="primary">Save trial plan</button></form>
    <Notice text={message} error={error}/>
    <article className="card"><h2>Trial register</h2>{trials.length ? trials.map(t => <div className="product" key={t.id}><div><b>{t.trial_code} · {t.title}</b><small>{t.crop} · {t.site} · Treatment: {t.treatment} · Control: {t.control}</small></div><button onClick={() => setSelected(String(t.id))}>{selected === String(t.id) ? 'Selected' : 'View observations'}</button></div>) : <p>No trials registered.</p>}</article>
    {selected && <><form className="card form-card" onSubmit={addObservation}><h2>Record observation</h2><div className="form-grid"><label>Selected trial<select value={selected} onChange={e => setSelected(e.target.value)}>{trials.map(t => <option key={t.id} value={t.id}>{t.trial_code} · {t.crop}</option>)}</select></label><Input label="Plot code" value={plot} onChange={setPlot}/><Input required label="Metric" value={metric} onChange={setMetric}/><Input required label="Measured value" type="number" value={value} onChange={setValue}/><Input label="Unit" value={unit} onChange={setUnit}/></div><label>Observation notes<textarea rows={2} value={notes} onChange={e => setNotes(e.target.value)}/></label><button className="primary">Save observation</button></form><article className="card"><h2>Observation log</h2>{observations.length ? observations.map(o => <div className="product" key={o.id}><div><b>{o.metric}: {o.value} {o.unit}</b><small>{o.observed_on} · {o.plot_code} · {o.notes}</small></div></div>) : <p>No observations recorded for this trial.</p>}</article></>}
    <p className="module-note">Record randomisation, replication, plot layout, application rates, weather and protocol details in the trial notes before field execution. Observations alone do not prove product efficacy.</p>
  </>;
}

export function AdministrationModule() {
  const [settings, setSettings] = useState<AnyRow>({ organisation_name: 'GREENVITA Enterprise', contact_email: '', phone: '', location: 'Nyandarua, Kenya', role_matrix: [] });
  const [message, setMessage] = useState('');
  const [error, setError] = useState(false);
  useEffect(() => { apiGet<AnyRow>('/admin/settings').then(setSettings).catch((e: any) => { setMessage(e.message); setError(true); }); }, []);
  const change = (key: string, value: string) => setSettings((s: AnyRow) => ({ ...s, [key]: value }));
  const save = async (e: React.FormEvent) => { e.preventDefault(); try { const next = await apiPut<AnyRow>('/admin/settings', { organisation_name: settings.organisation_name, contact_email: settings.contact_email, phone: settings.phone, location: settings.location }); setSettings(next); setMessage('Workspace profile saved.'); setError(false); } catch (x: any) { setMessage(x.message); setError(true); } };
  return <><ModuleHeading eyebrow="WORKSPACE / CONFIGURATION" title="Administration" description="Review the organisation profile and the proposed access model."/>
    <div className="offline-banner"><b>Development-only administration.</b><p>Authentication, enforced role permissions, invitations and security audit controls are not yet active. Do not use this module to manage real user access or publish sensitive information.</p></div>
    <form className="card form-card" onSubmit={save}><h2>Organisation profile</h2><div className="form-grid"><Input required label="Organisation name" value={settings.organisation_name || ''} onChange={v => change('organisation_name', v)}/><Input label="Contact email" value={settings.contact_email || ''} onChange={v => change('contact_email', v)}/><Input label="Phone" value={settings.phone || ''} onChange={v => change('phone', v)}/><Input label="Location" value={settings.location || ''} onChange={v => change('location', v)}/></div><button className="primary">Save workspace profile</button></form>
    <Notice text={message} error={error}/>
    <article className="card"><h2>Proposed access roles</h2>{(settings.role_matrix || []).map((r: AnyRow) => <div className="product" key={r.role}><b>{r.role}</b><span>{r.description}</span></div>)}</article>
    <article className="card"><h2>Environment status</h2><p>{settings.environment || 'Unknown'} environment</p><p>{settings.security_notice || 'Security controls require implementation.'}</p></article>
  </>;
}
