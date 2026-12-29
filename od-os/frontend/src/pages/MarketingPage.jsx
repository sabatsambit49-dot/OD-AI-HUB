import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { marketingApi } from '../api/marketingApi';
import { card, input, primaryButton, reason } from '../components/work/shared';
import { ContentRow, STATUS } from '../components/marketing/ui';
import ContentModal from '../components/marketing/ContentModal';
import CalendarView from '../components/marketing/CalendarView';
import RecordsPanel from '../components/marketing/RecordsPanel';

const TABS = [['overview', 'Overview'], ['calendar', 'Calendar'], ['content', 'Content'], ['campaigns', 'Campaigns'], ['brands', 'Brands']];
const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);

const List = ({ title, items, empty, onOpen }) => (
  <section className={card}>
    <h2 className="font-headline font-bold text-on-surface mb-1">{title}</h2>
    {items.length === 0 ? <p className="text-sm text-on-surface-variant py-2">{empty}</p>
      : items.map((i) => <ContentRow key={i.id} item={i} onOpen={onOpen} />)}
  </section>
);

const MarketingPage = () => {
  const { user, loading } = useAuth();
  const [params, setParams] = useSearchParams();
  const [me, setMe] = useState(null);
  const [brands, setBrands] = useState([]);
  const [campaigns, setCampaigns] = useState([]);
  const [overview, setOverview] = useState(null);
  const [items, setItems] = useState([]);
  const [brandId, setBrandId] = useState('');
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const [version, setVersion] = useState(0);
  const [creating, setCreating] = useState(null);   // defaults for a new item

  const tab = TABS.some(([key]) => key === params.get('tab')) ? params.get('tab') : 'overview';
  const openId = Number(params.get('item')) || null;
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const open = (id) => setParams({ tab, item: String(id) });
  const close = () => { setCreating(null); setParams({ tab }); };

  useEffect(() => {
    setMe(null);
    setError('');
    if (user) marketingApi.me().then(setMe).catch((err) => setError(reason(err)));
  }, [user?.id]);

  useEffect(() => {
    if (!me) return;
    Promise.all([marketingApi.brands(), marketingApi.campaigns()])
      .then(([b, c]) => { setBrands(b); setCampaigns(c); })
      .catch((err) => setError(reason(err)));
  }, [me, version]);

  useEffect(() => {
    if (!me) return;
    const filter = { brand_id: brandId || undefined };
    if (tab === 'overview') marketingApi.overview({ ...filter, today: today() }).then(setOverview).catch((err) => setError(reason(err)));
    if (tab === 'content') marketingApi.content({ ...filter, status: status || undefined }).then(setItems).catch((err) => setError(reason(err)));
  }, [me, tab, brandId, status, version]);

  if (!user) return <div className="p-10 text-center text-on-surface-variant">{loading ? 'Loading…' : 'Sign in to open Marketing Studio.'}</div>;

  const canCreate = me?.rights.includes('create');
  const canManage = me?.rights.includes('manage');
  const lines = (pairs) => pairs.filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).join('\n') || 'No details yet.';

  return (
    <main className="max-w-6xl mx-auto w-full px-4 py-8 space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-headline text-3xl font-bold text-on-surface">Marketing Studio</h1>
        {me && (
          <div className="flex gap-2">
            <select aria-label="Brand" className={input} value={brandId} onChange={(e) => setBrandId(e.target.value)}>
              <option value="">All brands</option>
              {brands.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
            {canCreate && <button type="button" className={`${primaryButton} whitespace-nowrap`} onClick={() => setCreating(brandId ? { brand_id: Number(brandId) } : {})}>+ New content</button>}
          </div>
        )}
      </header>
      {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
      {me && (
        <>
          <div className="flex flex-wrap gap-2" role="tablist">
            {TABS.map(([key, label]) => (
              <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setParams({ tab: key })}
                className={`px-4 py-2 rounded-xl text-sm font-label font-semibold ${tab === key ? 'bg-primary text-on-primary' : 'bg-surface-container-high text-on-surface-variant'}`}>
                {label}
              </button>
            ))}
          </div>

          {tab === 'overview' && overview && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
                {Object.entries(STATUS).map(([key, [label]]) => (
                  <button key={key} type="button" className={`${card} !p-3 text-left`} onClick={() => { setStatus(key); setParams({ tab: 'content' }); }}>
                    <span className="block text-2xl font-bold text-on-surface">{overview.counts[key]}</span>
                    <span className="text-xs text-on-surface-variant">{label}</span>
                  </button>
                ))}
              </div>
              <List title="Publishing in the next 7 days" items={overview.upcoming} empty="Nothing dated this week." onOpen={open} />
              <List title="Waiting for review" items={overview.waiting} empty="Nothing is waiting." onOpen={open} />
              <List title="Assigned to me, not yet sent" items={overview.mine} empty="Nothing assigned to you." onOpen={open} />
            </div>
          )}

          {tab === 'calendar' && <CalendarView brandId={brandId} version={version} canCreate={canCreate} onOpen={open} onNew={setCreating} onError={setError} />}

          {tab === 'content' && (
            <div className={card}>
              <select aria-label="Status" className={`${input} !w-auto mb-2`} value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">Every status</option>
                {Object.entries(STATUS).map(([key, [label]]) => <option key={key} value={key}>{label}</option>)}
              </select>
              {items.length === 0 ? <p className="text-sm text-on-surface-variant py-3">No content here yet.</p>
                : items.map((i) => <ContentRow key={i.id} item={i} onOpen={open} />)}
            </div>
          )}

          {tab === 'campaigns' && (
            <RecordsPanel noun="campaign" canManage={canManage} onChanged={reload}
              records={campaigns.filter((c) => !brandId || c.brand_id === Number(brandId))}
              save={marketingApi.saveCampaign} remove={marketingApi.deleteCampaign}
              describe={(c) => lines([['Brand', c.brand_name], ['Objective', c.objective], ['Audience', c.audience],
                ['Dates', [c.start_date, c.end_date].filter(Boolean).join(' to ')], ['Budget', c.budget && `₹${c.budget.toLocaleString('en-IN')}`],
                ['Content published', `${c.content_published} of ${c.content_total}`], ['Results', c.results]])}
              fields={[{ key: 'name', label: 'Campaign name', required: true },
                { key: 'brand_id', label: 'Brand', required: true, number: true, options: brands.map((b) => [b.id, b.name]) },
                { key: 'objective', label: 'Objective', rows: 2 }, { key: 'audience', label: 'Target audience', rows: 2 },
                { key: 'start_date', label: 'Starts', type: 'date' }, { key: 'end_date', label: 'Ends', type: 'date' },
                { key: 'budget', label: 'Advertising budget (₹)', type: 'number' }, { key: 'results', label: 'Results', rows: 3 }]} />
          )}

          {tab === 'brands' && (
            <RecordsPanel noun="brand" canManage={canManage} onChanged={reload} records={brands}
              save={marketingApi.saveBrand} remove={marketingApi.deleteBrand}
              describe={(b) => lines([['About', b.description], ['Audience', b.audience], ['Tone', b.tone], ['Colours', b.colors],
                ['Fonts', b.fonts], ['Guidelines', b.guidelines], ['Links', b.links]])}
              fields={[{ key: 'name', label: 'Brand name', required: true }, { key: 'description', label: 'About the brand', rows: 3 },
                { key: 'audience', label: 'Target audience', rows: 2 }, { key: 'tone', label: 'Tone of voice' },
                { key: 'colors', label: 'Brand colours' }, { key: 'fonts', label: 'Fonts' },
                { key: 'guidelines', label: 'Content guidelines', rows: 4 }, { key: 'links', label: 'Logo, template and social links', rows: 3 }]} />
          )}

          {(creating || openId) && brands.length > 0 && (
            <ContentModal key={openId || 'new'} id={creating ? null : openId} me={me} brands={brands} campaigns={campaigns}
              defaults={creating || {}} onClose={close}
              onChanged={() => { reload(); }} />
          )}
        </>
      )}
    </main>
  );
};

export default MarketingPage;
