import { useAuth } from '../../context/AuthContext';
import { useOs } from '../../context/OsContext';

const MODULE_SECTIONS = ['Workspace', 'People', 'Learning', 'Internships', 'Finance'];

export const ICONS = {
  Dashboard: 'dashboard', 'OD Intelligence': 'smart_toy', Work: 'task_alt', Marketing: 'campaign', Workspace: 'folder_open',
  People: 'groups', Learning: 'school', Internships: 'badge', Finance: 'payments', 'College directory': 'account_balance', System: 'settings',
};

export const slug = (title) => title.toLowerCase().replace(/ /g, '-');

// Every section this person may open, with its pages. The sidebar and the home page both use this.
export default function useSections() {
  const { user, isViewer, canEnterData } = useAuth();
  const info = useOs();
  if (!user) return [];
  const can = (permission) => info?.admin || info?.permissions.includes(permission);
  const modules = Object.entries(info?.modules || {});
  return [
    ['Dashboard', [['/os', 'Dashboard', 'dashboard']]],
    ['OD Intelligence', [['/os/ai', 'AI Agents', 'smart_toy'], can('ai.train') && ['/os/training', 'Training', 'school']]],
    ['Work', [['/work', 'My Work', 'task_alt'], ['/os/projects', 'Projects', 'view_kanban'], ['/os/calendar', 'Calendar', 'calendar_month'],
      ['/os/approvals', 'Approvals', 'approval'], ['/os/attendance', 'Attendance', 'schedule'], ['/os/chat', 'Team chat', 'forum'],
      can('projects.manage') && ['/os/github', 'GitHub', 'code']]],
    ['Marketing', [user.can_market && ['/marketing', 'Marketing Studio', 'campaign'], user.can_market && ['/os/social', 'Social performance', 'trending_up'], ['/resources', 'Resources', 'construction']]],
    ...MODULE_SECTIONS.map((section) => [section, modules.filter(([, m]) => m.section === section).map(([kind, m]) => [`/os/m/${kind}`, m.label])]),
    ['College directory', [['/search', 'Institutions'], ['/course-matrix', 'Course Matrix'], ['/analytics', 'Analytics Hub'],
      ['/coaching', 'Coaching'], ['/problem-statements', 'Problem Statements'],
      (!isViewer || canEnterData) && ['/management', 'Management Console']]],
    ['System', [['/os/reports', 'Reports'], ['/account', 'Account security'], ['/os/portal', 'Learning portal'], user.role === 'admin' && ['/os/access', 'Access'], user.role === 'admin' && ['/admin/users', 'Users'],
      user.role === 'admin' && ['/os/audit', 'Audit log'], ['/public', 'Public website']]],
  ].map(([title, links]) => ({ title, links: links.filter(Boolean) })).filter((s) => s.links.length > 0);
}
