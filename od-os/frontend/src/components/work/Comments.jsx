import React, { useState } from 'react';
import { formatDate, input, primaryButton } from './shared';

// Web addresses in a comment become links; everything else stays plain text.
const Linkified = ({ text }) => text.split(/(https?:\/\/[^\s]+)/g).map((part, i) => (
  /^https?:\/\//.test(part)
    ? <a key={i} href={part} target="_blank" rel="noopener noreferrer" className="text-primary underline break-all">{part}</a>
    : part
));

// onSend resolves to true when the comment was saved.
const Comments = ({ comments, onSend }) => {
  const [note, setNote] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    if (await onSend(note)) setNote('');
  };
  return (
    <>
      {comments.map((c) => (
        <p key={c.id} className="bg-surface-container-low rounded-xl px-3 py-2 text-sm">
          <b>{c.author?.username || 'Removed user'}</b> <span className="text-xs text-on-surface-variant">{formatDate(c.created_at)}</span><br />
          <span className="whitespace-pre-line"><Linkified text={c.body} /></span>
        </p>
      ))}
      <form onSubmit={submit} className="flex gap-2">
        <input required aria-label="Comment" placeholder="Write a reply or paste a link" value={note} onChange={(e) => setNote(e.target.value)} className={input} />
        <button type="submit" className={primaryButton}>Send</button>
      </form>
    </>
  );
};

export default Comments;
