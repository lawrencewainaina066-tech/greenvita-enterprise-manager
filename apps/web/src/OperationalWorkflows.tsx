import { useEffect, useState, type FormEvent } from 'react';
import { apiGet, apiPatch, apiPost } from './api';

type Harvest = {
  id: number;
  species: string;
  plot_code: string;
  fresh_kg: number;
  dry_kg: number;
  dm_percent: number;
  harvested_at: string;
};

type InventoryItem = {
  id: number;
  name: string;
  category: string;
  quantity: number;
  unit: string;
  reorder_level: number;
  low_stock: boolean;
};

type Movement = {
  id: number;
  movement_type: string;
  quantity_delta: number;
  balance_after: number;
  reason: string;
  reference: string;
  created_at: string;
};

type Batch = {
  id: number;
  batch_code: string;
  product_code: string;
  product_name: string;
  target_quantity: number;
  unit: string;
  status: string;
};

type BatchHistory = {
  previous_status: string;
  new_status: string;
  reason: string;
  created_at: string;
};

type LabResult = {
  id: number;
  parameter: string;
  result_value: number;
  unit: string;
  method: string;
  laboratory: string;
  created_at: string;
};

type Trial = {
  id: number;
  trial_code: string;
  title: string;
  crop: string;
  variety: string;
  location: string;
  treatment: string;
  control_description: string;
  replication_count: number;
  duration_days: number;
  start_date: string;
  status: string;
  notes: string;
};

type Observation = {
  id: number;
  observation_date: string;
  plot_code: string;
  measurement: string;
  value: number;
  unit: string;
  notes: string;
};

function Field({ label, value, onChange, type = 'text', ...inputProps }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  min?: number;
  step?: number | string;
}) {
  return <label>{label}<input type={type} value={value} onChange={event => onChange(event.target.value)} required {...inputProps}/></label>;
}

function Feedback({ error, message }: { error: string; message: string }) {
  return <>{error && <p className="error" role="alert">{error}</p>}{message && <p role="status">{message}</p>}</>;
}

function useRecords<T>(path: string) {
  const [records, setRecords] = useState<T[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const reload = async () => {
    setLoading(true);
    try {
      setRecords(await apiGet<T[]>(path));
      setError('');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load records.');
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => { void reload(); }, [path]);
  return { records, setRecords, error, setError, loading, reload };
}

export function BiomassWorkflow() {
  const { records, error, setError, loading, reload } = useRecords<Harvest>('/biomass/harvests');
  const [species, setSpecies] = useState('Tithonia diversifolia');
  const [plot, setPlot] = useState('');
  const [fresh, setFresh] = useState('');
  const [dry, setDry] = useState('');
  const [notes, setNotes] = useState('');
  const [message, setMessage] = useState('');
  const save = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      await apiPost('/biomass/harvests', { species, plot_code: plot, fresh_kg: Number(fresh), dry_kg: Number(dry), notes });
      setMessage('Harvest recorded.');
      setFresh('');
      setDry('');
      setNotes('');
      await reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save harvest.');
    }
  };
  return <><div className="heading"><div><small>OPERATIONS / FARM MANAGEMENT</small><h1>Biomass farm</h1><p>Record measured weights and review recent harvests.</p></div></div>
    <form className="card form-card" onSubmit={save}><div className="form-grid">
      <label>Species<select value={species} onChange={event => setSpecies(event.target.value)}><option>Tithonia diversifolia</option><option>Calliandra calothyrsus</option><option>Tagasaste</option><option>Other</option></select></label>
      <Field label="Plot code" value={plot} onChange={setPlot}/>
      <Field label="Fresh weight (kg)" type="number" min={0.01} step={0.01} value={fresh} onChange={setFresh}/>
      <Field label="Dry weight (kg)" type="number" min={0.01} step={0.01} value={dry} onChange={setDry}/>
      <Field label="Notes" value={notes} onChange={setNotes}/>
    </div><button className="primary" type="submit">Save harvest</button><Feedback error={error} message={message}/></form>
    <article className="card"><h2>Recent harvests</h2>{loading ? <p>Loading harvest records…</p> : records.length === 0 ? <p>No harvests recorded yet.</p> : records.map(record =>
      <div className="product" key={record.id}><div><b>{record.species} · {record.plot_code}</b><small>{new Date(record.harvested_at).toLocaleString()}</small></div><span>{record.fresh_kg} kg fresh · {record.dry_kg} kg dry ({record.dm_percent}%)</span></div>)}</article>
  </>;
}

export function InventoryWorkflow() {
  const inventory = useRecords<InventoryItem>('/inventory');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('raw_material');
  const [quantity, setQuantity] = useState('0');
  const [unit, setUnit] = useState('kg');
  const [reorder, setReorder] = useState('0');
  const [selectedId, setSelectedId] = useState('');
  const [movementType, setMovementType] = useState('receipt');
  const [movementQuantity, setMovementQuantity] = useState('');
  const [reason, setReason] = useState('');
  const [reference, setReference] = useState('');
  const [movements, setMovements] = useState<Movement[]>([]);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (!selectedId) { setMovements([]); return; }
    let active = true;
    apiGet<Movement[]>(`/inventory/${selectedId}/movements`)
      .then(rows => { if (active) { setMovements(rows); setError(''); } })
      .catch(reason => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load stock movements.'); });
    return () => { active = false; };
  }, [selectedId, inventory.records]);

  const addItem = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      const created = await apiPost<{ id: number }>('/inventory', {
        name, category, quantity: Number(quantity), unit, reorder_level: Number(reorder),
      });
      setName('');
      setMessage('Inventory item created.');
      await inventory.reload();
      setSelectedId(String(created.id));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to create inventory item.');
    }
  };
  const saveMovement = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedId) return;
    setError('');
    setMessage('');
    try {
      await apiPost(`/inventory/${selectedId}/movements`, {
        movement_type: movementType,
        quantity: Number(movementQuantity),
        reason,
        reference,
      });
      setMessage('Stock movement recorded.');
      setMovementQuantity('');
      setReason('');
      setReference('');
      await inventory.reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to record stock movement.');
    }
  };
  return <><div className="heading"><div><small>OPERATIONS / STOCK CONTROL</small><h1>Inventory</h1><p>Maintain on-hand balances with an auditable movement history.</p></div></div>
    <form className="card form-card" onSubmit={addItem}><h2>Register material</h2><div className="form-grid">
      <Field label="Material name" value={name} onChange={setName}/>
      <label>Category<select value={category} onChange={event => setCategory(event.target.value)}><option value="raw_material">Raw material</option><option value="packaging">Packaging</option><option value="consumable">Consumable</option><option value="other">Other</option></select></label>
      <Field label="Opening balance" type="number" min={0} step={0.01} value={quantity} onChange={setQuantity}/>
      <label>Unit<select value={unit} onChange={event => setUnit(event.target.value)}><option>kg</option><option>L</option><option>units</option></select></label>
      <Field label="Reorder level" type="number" min={0} step={0.01} value={reorder} onChange={setReorder}/>
    </div><button className="primary" type="submit">Add material</button></form>
    <article className="card"><h2>Stock register</h2>{inventory.error && <p className="error" role="alert">{inventory.error}</p>}{inventory.loading ? <p>Loading inventory…</p> : inventory.records.length === 0 ? <p>No materials registered.</p> : inventory.records.map(item =>
      <div className="product" key={item.id}><div><b>{item.name}</b><small>{item.category} · reorder at {item.reorder_level} {item.unit}</small></div><span>{item.quantity} {item.unit}{item.low_stock ? ' · LOW STOCK' : ''}</span></div>)}</article>
    <article className="card form-card"><h2>Record stock movement</h2><div className="form-grid">
      <label>Material<select value={selectedId} onChange={event => setSelectedId(event.target.value)} required><option value="">Select material</option>{inventory.records.map(item => <option key={item.id} value={item.id}>{item.name} ({item.quantity} {item.unit})</option>)}</select></label>
      <label>Movement type<select value={movementType} onChange={event => setMovementType(event.target.value)}><option value="receipt">Receipt</option><option value="issue">Issue</option><option value="adjustment">Set counted balance</option></select></label>
      <Field label={movementType === 'adjustment' ? 'Counted balance' : 'Quantity'} type="number" min={movementType === 'adjustment' ? 0 : 0.01} step={0.01} value={movementQuantity} onChange={setMovementQuantity}/>
      <Field label="Reason" value={reason} onChange={setReason}/>
      <Field label="Reference (optional)" value={reference} onChange={setReference}/>
    </div><button className="primary" onClick={saveMovement} disabled={!selectedId}>Record movement</button><Feedback error={error} message={message}/></article>
    <article className="card"><h2>Movement history</h2>{selectedId && movements.map(item =>
      <div className="product" key={item.id}><div><b>{item.movement_type} · {item.reason}</b><small>{item.reference || 'No reference'} · {new Date(item.created_at).toLocaleString()}</small></div><span>{item.quantity_delta > 0 ? '+' : ''}{item.quantity_delta} · balance {item.balance_after}</span></div>)}
      {selectedId && movements.length === 0 && <p>No movements recorded for this item.</p>}
    </article>
  </>;
}

const nextBatchStatuses: Record<string, string[]> = {
  planned: ['in_production'],
  in_production: ['awaiting_qc'],
  awaiting_qc: ['released', 'rejected', 'in_production'],
  rejected: ['in_production'],
  released: [],
};

export function ProductionWorkflow() {
  const batches = useRecords<Batch>('/batches');
  const [code, setCode] = useState('');
  const [productName, setProductName] = useState('GREENVITA NPK');
  const [quantity, setQuantity] = useState('');
  const [unit, setUnit] = useState('L');
  const [selectedCode, setSelectedCode] = useState('');
  const [history, setHistory] = useState<BatchHistory[]>([]);
  const [nextStatus, setNextStatus] = useState('');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (!selectedCode) { setHistory([]); return; }
    let active = true;
    apiGet<BatchHistory[]>(`/batches/${encodeURIComponent(selectedCode)}/history`)
      .then(rows => { if (active) { setHistory(rows); setError(''); } })
      .catch(reason => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load batch history.'); });
    return () => { active = false; };
  }, [selectedCode, batches.records]);

  const create = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setMessage('');
    const productCode = productName === 'GREENVITA NPK' ? 'GV-NPK' : productName === 'SOILREVIVE' ? 'SR-001' : productName === 'BIOGROW GRANULES' ? 'BG-001' : 'VM-001';
    try {
      await apiPost('/batches', { batch_code: code, product_code: productCode, product_name: productName, target_quantity: Number(quantity), unit });
      setMessage('Production batch created in planned status.');
      setCode('');
      setQuantity('');
      await batches.reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to create production batch.');
    }
  };
  const updateStatus = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedCode || !nextStatus) return;
    setError('');
    setMessage('');
    try {
      await apiPatch(`/batches/${encodeURIComponent(selectedCode)}/status`, { status: nextStatus, reason });
      setMessage(`Batch moved to ${nextStatus}.`);
      setReason('');
      setNextStatus('');
      await batches.reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update batch status.');
    }
  };
  const selectedBatch = batches.records.find(batch => batch.batch_code === selectedCode);
  const availableStatuses = selectedBatch ? nextBatchStatuses[selectedBatch.status] || [] : [];
  return <><div className="heading"><div><small>OPERATIONS / MANUFACTURING</small><h1>Production batches</h1><p>Track batch progression and review every status change.</p></div></div>
    <form className="card form-card" onSubmit={create}><h2>Create batch</h2><div className="form-grid">
      <Field label="Batch code" value={code} onChange={setCode}/>
      <label>Product<select value={productName} onChange={event => setProductName(event.target.value)}><option>GREENVITA NPK</option><option>SOILREVIVE</option><option>BIOGROW GRANULES</option><option>VIGORMAX</option></select></label>
      <Field label="Target quantity" type="number" min={0.01} step={0.01} value={quantity} onChange={setQuantity}/>
      <label>Unit<select value={unit} onChange={event => setUnit(event.target.value)}><option>L</option><option>kg</option><option>units</option></select></label>
    </div><button className="primary" type="submit">Create batch</button><Feedback error={error} message={message}/></form>
    <article className="card"><h2>Batch register</h2>{batches.error && <p className="error" role="alert">{batches.error}</p>}{batches.loading ? <p>Loading batches…</p> : batches.records.length === 0 ? <p>No production batches recorded.</p> : batches.records.map(batch =>
      <div className="product" key={batch.id}><div><b>{batch.batch_code} · {batch.product_name}</b><small>{batch.product_code}</small></div><span>{batch.target_quantity} {batch.unit} · {batch.status}</span></div>)}</article>
    <form className="card form-card" onSubmit={updateStatus}><h2>Progress a batch</h2><div className="form-grid">
      <label>Batch<select value={selectedCode} onChange={event => { setSelectedCode(event.target.value); setNextStatus(''); }} required><option value="">Select batch</option>{batches.records.map(batch => <option key={batch.id} value={batch.batch_code}>{batch.batch_code} · {batch.status}</option>)}</select></label>
      <label>Next status<select value={nextStatus} onChange={event => setNextStatus(event.target.value)} required disabled={!availableStatuses.length}><option value="">Select next status</option>{availableStatuses.map(status => <option key={status} value={status}>{status.replace('_', ' ')}</option>)}</select></label>
      <Field label="Reason for change" value={reason} onChange={setReason}/>
    </div><p>Release is a human decision and requires at least one recorded laboratory result.</p><button className="primary" type="submit" disabled={!nextStatus}>Update status</button></form>
    <article className="card"><h2>Status history {selectedCode && `· ${selectedCode}`}</h2>{history.map((event, index) =>
      <div className="product" key={`${event.created_at}-${index}`}><div><b>{event.previous_status} → {event.new_status}</b><small>{event.reason}</small></div><span>{new Date(event.created_at).toLocaleString()}</span></div>)}
      {selectedCode && history.length === 0 && <p>No status history available.</p>}
    </article>
  </>;
}

export function QualityWorkflow() {
  const batches = useRecords<Batch>('/batches');
  const [batchCode, setBatchCode] = useState('');
  const [parameter, setParameter] = useState('pH');
  const [value, setValue] = useState('');
  const [unit, setUnit] = useState('');
  const [method, setMethod] = useState('');
  const [laboratory, setLaboratory] = useState('');
  const [results, setResults] = useState<LabResult[]>([]);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  useEffect(() => {
    if (!batchCode) { setResults([]); return; }
    let active = true;
    apiGet<LabResult[]>(`/quality/results/${encodeURIComponent(batchCode)}`)
      .then(rows => { if (active) { setResults(rows); setError(''); } })
      .catch(reason => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load laboratory results.'); });
    return () => { active = false; };
  }, [batchCode]);
  const save = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      await apiPost('/quality/results', {
        batch_code: batchCode, parameter, result_value: Number(value), unit, method, laboratory,
      });
      setMessage('Laboratory result recorded; this does not approve the batch.');
      setValue('');
      const updated = await apiGet<LabResult[]>(`/quality/results/${encodeURIComponent(batchCode)}`);
      setResults(updated);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to record laboratory result.');
    }
  };
  return <><div className="heading"><div><small>OPERATIONS / QUALITY ASSURANCE</small><h1>Quality control</h1><p>Record and review laboratory results against an open batch.</p></div></div>
    <form className="card form-card" onSubmit={save}><div className="form-grid">
      <label>Batch<select value={batchCode} onChange={event => setBatchCode(event.target.value)} required><option value="">Select batch</option>{batches.records.map(batch => <option key={batch.id} value={batch.batch_code}>{batch.batch_code} · {batch.status}</option>)}</select></label>
      <label>Parameter<select value={parameter} onChange={event => setParameter(event.target.value)}>{['pH', 'EC', 'Total nitrogen', 'Phosphorus', 'Potassium', 'Moisture', 'Organic carbon', 'C:N ratio', 'Heavy metals', 'Microbial test', 'Germination index'].map(name => <option key={name}>{name}</option>)}</select></label>
      <Field label="Result value" type="number" step="any" value={value} onChange={setValue}/>
      <Field label="Unit" value={unit} onChange={setUnit}/>
      <Field label="Method" value={method} onChange={setMethod}/>
      <Field label="Laboratory" value={laboratory} onChange={setLaboratory}/>
    </div><button className="primary" type="submit" disabled={!batchCode}>Record result</button><Feedback error={error} message={message}/><div className="warning">Human approval and appropriate testing are required before any batch release.</div></form>
    <article className="card"><h2>Recorded results {batchCode && `· ${batchCode}`}</h2>{results.map(result =>
      <div className="product" key={result.id}><div><b>{result.parameter}: {result.result_value} {result.unit}</b><small>{result.method} · {result.laboratory}</small></div><span>{new Date(result.created_at).toLocaleString()}</span></div>)}
      {batchCode && results.length === 0 && <p>No laboratory results recorded for this batch.</p>}
    </article>
  </>;
}

export function ResearchWorkflow() {
  const trials = useRecords<Trial>('/research/trials');
  const [code, setCode] = useState('');
  const [title, setTitle] = useState('');
  const [crop, setCrop] = useState('');
  const [variety, setVariety] = useState('');
  const [location, setLocation] = useState('');
  const [treatment, setTreatment] = useState('');
  const [control, setControl] = useState('Untreated control');
  const [replications, setReplications] = useState('3');
  const [duration, setDuration] = useState('90');
  const [startDate, setStartDate] = useState(new Date().toISOString().slice(0, 10));
  const [selectedCode, setSelectedCode] = useState('');
  const [observations, setObservations] = useState<Observation[]>([]);
  const [observationDate, setObservationDate] = useState(new Date().toISOString().slice(0, 10));
  const [plotCode, setPlotCode] = useState('');
  const [measurement, setMeasurement] = useState('');
  const [observationValue, setObservationValue] = useState('');
  const [observationUnit, setObservationUnit] = useState('');
  const [observationNotes, setObservationNotes] = useState('');
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (!selectedCode) { setObservations([]); return; }
    let active = true;
    apiGet<Observation[]>(`/research/trials/${encodeURIComponent(selectedCode)}/observations`)
      .then(rows => { if (active) { setObservations(rows); setError(''); } })
      .catch(reason => { if (active) setError(reason instanceof Error ? reason.message : 'Unable to load trial observations.'); });
    return () => { active = false; };
  }, [selectedCode, trials.records]);

  const createTrial = async (event: FormEvent) => {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      await apiPost('/research/trials', {
        trial_code: code, title, crop, variety, location, treatment, control_description: control,
        replication_count: Number(replications), duration_days: Number(duration), start_date: startDate, notes: '',
      });
      setMessage('Trial registered.');
      setCode('');
      setTitle('');
      await trials.reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to create the crop trial.');
    }
  };
  const addObservation = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedCode) return;
    setError('');
    setMessage('');
    try {
      await apiPost(`/research/trials/${encodeURIComponent(selectedCode)}/observations`, {
        observation_date: observationDate, plot_code: plotCode, measurement,
        value: Number(observationValue), unit: observationUnit, notes: observationNotes,
      });
      setMessage('Trial observation recorded.');
      setObservationValue('');
      setObservationNotes('');
      setObservations(await apiGet<Observation[]>(`/research/trials/${encodeURIComponent(selectedCode)}/observations`));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to record the observation.');
    }
  };
  const updateTrialStatus = async (trial: Trial, status: string) => {
    setError('');
    setMessage('');
    try {
      await apiPatch(`/research/trials/${encodeURIComponent(trial.trial_code)}/status?status_value=${encodeURIComponent(status)}`);
      setMessage(`${trial.trial_code} marked ${status}.`);
      await trials.reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update trial status.');
    }
  };
  const selectedTrial = trials.records.find(trial => trial.trial_code === selectedCode);
  return <><div className="heading"><div><small>RESEARCH / FIELD STUDIES</small><h1>Research & Crop Trials</h1><p>Register trials, record measurements, and close completed studies.</p></div></div>
    <form className="card form-card" onSubmit={createTrial}><h2>Register a controlled trial</h2><div className="form-grid">
      <Field label="Trial code" value={code} onChange={setCode}/>
      <Field label="Title" value={title} onChange={setTitle}/>
      <Field label="Crop" value={crop} onChange={setCrop}/>
      <Field label="Variety (optional)" value={variety} onChange={setVariety}/>
      <Field label="Location (optional)" value={location} onChange={setLocation}/>
      <Field label="Treatment" value={treatment} onChange={setTreatment}/>
      <Field label="Control description" value={control} onChange={setControl}/>
      <Field label="Replications" type="number" min={2} value={replications} onChange={setReplications}/>
      <Field label="Duration (days)" type="number" min={1} value={duration} onChange={setDuration}/>
      <Field label="Start date" type="date" value={startDate} onChange={setStartDate}/>
    </div><button className="primary" type="submit">Create trial</button><Feedback error={error} message={message}/></form>
    <article className="card"><h2>Trial register</h2>{trials.error && <p className="error" role="alert">{trials.error}</p>}{trials.loading ? <p>Loading trials…</p> : trials.records.map(trial =>
      <div className="product" key={trial.id}><div><b>{trial.trial_code} · {trial.title}</b><small>{trial.crop} · {trial.location || 'Location not set'} · {trial.duration_days} days · {trial.replication_count} replications</small></div><div><span>{trial.status}</span>{trial.status !== 'completed' && trial.status !== 'cancelled' && <select aria-label={`Update status for ${trial.trial_code}`} defaultValue="" onChange={event => { if (event.target.value) void updateTrialStatus(trial, event.target.value); }}><option value="">Change status</option><option value="active">Active</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select>}</div></div>)}</article>
    <form className="card form-card" onSubmit={addObservation}><h2>Record trial observation</h2><div className="form-grid">
      <label>Trial<select value={selectedCode} onChange={event => setSelectedCode(event.target.value)} required><option value="">Select trial</option>{trials.records.filter(trial => trial.status !== 'completed' && trial.status !== 'cancelled').map(trial => <option key={trial.id} value={trial.trial_code}>{trial.trial_code} · {trial.title}</option>)}</select></label>
      <Field label="Observation date" type="date" value={observationDate} onChange={setObservationDate}/>
      <Field label="Plot code" value={plotCode} onChange={setPlotCode}/>
      <Field label="Measurement" value={measurement} onChange={setMeasurement}/>
      <Field label="Value" type="number" step="any" value={observationValue} onChange={setObservationValue}/>
      <Field label="Unit" value={observationUnit} onChange={setObservationUnit}/>
      <Field label="Notes (optional)" value={observationNotes} onChange={setObservationNotes}/>
    </div><button className="primary" type="submit" disabled={!selectedCode}>Save observation</button></form>
    <article className="card"><h2>Observations {selectedTrial && `· ${selectedTrial.trial_code}`}</h2>{observations.map(row =>
      <div className="product" key={row.id}><div><b>{row.measurement}: {row.value} {row.unit}</b><small>{row.observation_date} · Plot {row.plot_code}{row.notes ? ` · ${row.notes}` : ''}</small></div></div>)}
      {selectedCode && observations.length === 0 && <p>No observations recorded for this trial.</p>}
    </article>
  </>;
}
