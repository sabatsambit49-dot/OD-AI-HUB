import React, { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { chatApi } from '../../api/osExtraApi';
import { useOs } from '../../context/OsContext';
import { card, input, primaryButton, quietButton, reason } from '../../components/work/shared';
import { Empty, Page } from '../../components/os/common';

const ChatPage = () => {
  const info = useOs();
  const [params, setParams] = useSearchParams();
  const [channels, setChannels] = useState([]);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [adding, setAdding] = useState(null);
  const [tick, setTick] = useState(0);
  const end = useRef(null);
  const current = Number(params.get('channel')) || channels[0]?.id;

  useEffect(() => { const t = setInterval(() => setTick((v) => v + 1), 4000); return () => clearInterval(t); }, []);
  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const list = await chatApi.channels();
        if (cancelled) return;
        setChannels(list);
        const id = Number(params.get('channel')) || list[0]?.id;
        if (!id) return;
        const rows = await chatApi.messages(id);
        if (cancelled) return;
        setMessages(rows);
        // only mark as read what the person can actually see
        if (rows.length && !document.hidden) await chatApi.read(id, rows[rows.length - 1].id);
      } catch (err) { if (!cancelled) setError(reason(err)); }
    };
    load();
    return () => { cancelled = true; };
  }, [params, tick]);
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }); }, [messages.length, current]);

  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    try { await chatApi.send(current, text); setText(''); setTick((v) => v + 1); } catch (err) { setError(reason(err)); }
  };
  const create = async (e) => {
    e.preventDefault();
    try {
      const out = await chatApi.add(adding);
      setAdding(null);
      setParams({ channel: out.id });
    } catch (err) { setError(reason(err)); }
  };

  return (
    <Page title="Team chat" error={error} actions={<button type="button" className={quietButton} onClick={() => setAdding({ name: '', private: false, member_ids: [] })}>+ Channel</button>}>
      {adding && (
        <form onSubmit={create} className={`${card} space-y-2`}>
          <input required aria-label="Channel name" placeholder="Channel name" className={input} value={adding.name} onChange={(e) => setAdding({ ...adding, name: e.target.value })} />
          <label className="flex gap-2 text-sm"><input type="checkbox" checked={adding.private} onChange={(e) => setAdding({ ...adding, private: e.target.checked })} />Private — only the people I choose</label>
          {adding.private && (
            <select multiple aria-label="Members" className={`${input} h-32`} onChange={(e) => setAdding({ ...adding, member_ids: [...e.target.selectedOptions].map((o) => Number(o.value)) })}>
              {(info?.people || []).map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}
            </select>
          )}
          <div className="flex gap-2 justify-end"><button type="button" className={quietButton} onClick={() => setAdding(null)}>Cancel</button><button type="submit" className={primaryButton}>Create</button></div>
        </form>
      )}
      <div className="flex flex-wrap gap-2">
        {channels.map((c) => (
          <button key={c.id} type="button" title={c.members.join(', ')} onClick={() => setParams({ channel: c.id })}
            className={`${quietButton} ${c.id === current ? '!bg-primary !text-on-primary' : ''}`}>
            {c.private ? '🔒 ' : '# '}{c.name}{c.unread && c.id !== current ? ` (${c.unread})` : ''}
          </button>
        ))}
      </div>
      <div className={`${card} h-[55vh] overflow-y-auto space-y-3`}>
        {messages.length === 0 && <Empty>No messages yet.</Empty>}
        {messages.map((m) => (
          <div key={m.id} className={m.mine ? 'text-right' : ''}>
            <p className="text-xs text-on-surface-variant">{m.mine ? 'You' : m.by} · {new Date(m.at).toLocaleString()}</p>
            <p className={`inline-block text-left rounded-xl px-3 py-2 text-sm whitespace-pre-wrap break-words max-w-[85%] ${m.mine ? 'bg-primary text-on-primary' : 'bg-surface-container-high'}`}>{m.body}</p>
            {m.read_by.length > 0 && <p className="text-[11px] text-on-surface-variant">Read by {m.read_by.join(', ')}</p>}
          </div>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={send} className="flex gap-2">
        <input aria-label="Message" placeholder="Write a message… use @name to alert someone" maxLength={4000} className={input} value={text} onChange={(e) => setText(e.target.value)} />
        <button type="submit" className={primaryButton} disabled={!current}>Send</button>
      </form>
    </Page>
  );
};

export default ChatPage;
