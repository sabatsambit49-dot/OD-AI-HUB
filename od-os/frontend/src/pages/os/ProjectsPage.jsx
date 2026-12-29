import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { osApi } from '../../api/osApi';
import { card, primaryButton } from '../../components/work/shared';
import { Chip, Empty, Page, label, useLoad } from '../../components/os/common';
import ProjectForm from '../../components/os/ProjectForm';

const ProjectsPage = () => {
  const { data, error, reload } = useLoad(() => osApi.projects(), []);
  const [adding, setAdding] = useState(false);
  return (
    <Page title="Projects" error={error}
      actions={data?.can_create && <button type="button" className={primaryButton} onClick={() => setAdding(true)}>+ New project</button>}>
      {data && data.projects.length === 0 && <Empty>You are not on any project yet.</Empty>}
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {data?.projects.map((p) => (
          <Link key={p.id} to={`/os/projects/${p.id}`} className={`${card} block space-y-2 hover:bg-surface-container-low`}>
            <div className="flex justify-between gap-2">
              <h2 className="font-headline font-bold">{p.name}</h2>
              <Chip>{label(p.status)}</Chip>
            </div>
            <p className="text-xs text-on-surface-variant">{p.key} · {p.organisation} · Lead: {p.lead || 'none'}{p.due_date ? ` · Due ${p.due_date}` : ''}</p>
            <div className="h-2 rounded-full bg-surface-container-high overflow-hidden">
              <div className="h-full bg-primary" style={{ width: `${p.tasks_total ? (100 * p.tasks_done) / p.tasks_total : 0}%` }} />
            </div>
            <p className="text-xs">{p.tasks_done} of {p.tasks_total} tasks done</p>
          </Link>
        ))}
      </div>
      {adding && <ProjectForm onClose={() => setAdding(false)} onSaved={() => { setAdding(false); reload(); }} />}
    </Page>
  );
};

export default ProjectsPage;
