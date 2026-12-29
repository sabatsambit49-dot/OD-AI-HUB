import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, ArrowRight, Globe, Settings, BarChart3, School, GraduationCap, Calendar, ClipboardList, MapPin, Building2, Award, Layers, Mail, GitBranch, Layout } from 'lucide-react';
import api from '../api/client';
import CountUpNumber from '../components/common/CountUpNumber';
import RevealOnScroll from '../components/common/RevealOnScroll';

const HomePage = () => {
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    let cancelled = false;
    api.get('/stats/summary')
      .then((res) => {
        if (!cancelled) setSummary(res.data);
      })
      .catch(() => {
        // Leave null if backend is unreachable
      });
    return () => { cancelled = true; };
  }, []);

  const quickActions = [
    { icon: School, label: 'Institutions', path: '/management?tab=institutions', color: 'bg-terracotta', desc: 'Manage institutions hierarchy' },
    { icon: BarChart3, label: 'Analytics', path: '/analytics', color: 'bg-green-500', desc: 'View analytics & reports' },
    { icon: Layout, label: 'Course Matrix', path: '/course-matrix', color: 'bg-purple-500', desc: 'College course finder' },
    { icon: Calendar, label: 'Events', path: '/management?tab=events', color: 'bg-orange-500', desc: 'Manage events & news' },
    { icon: ClipboardList, label: 'Problem Statements', path: '/problem-statements', color: 'bg-pink-500', desc: 'Manage problem statements' },
    { icon: Settings, label: 'Management Console', path: '/management', color: 'bg-sandstone-soft', desc: 'Full management console' },
  ];

  const liveStats = [
    { label: 'Institutions', value: summary ? summary.institutions : null },
    { label: 'Courses', value: summary ? summary.courses : null },
    { label: 'Enquiries', value: summary ? summary.enquiries : null },
    { label: 'Approved Users', value: summary ? summary.users : null },
  ];

  const quickLinks = [
    { label: 'Institutions', path: '/management?tab=institutions', icon: School },
    { label: 'College Courses', path: '/management?tab=courses', icon: BookOpen },
    { label: 'Branches', path: '/management?tab=branches', icon: GitBranch },
    { label: 'Academic Years', path: '/management?tab=years', icon: GraduationCap },
    { label: 'States', path: '/management?tab=states', icon: Globe },
    { label: 'Cities', path: '/management?tab=cities', icon: MapPin },
    { label: 'Institution Types', path: '/management?tab=types', icon: Building2 },
    { label: 'Academy Courses', path: '/management?tab=academy_courses', icon: Award },
    { label: 'Academy Pillars', path: '/management?tab=academy_categories', icon: Layers },
    { label: 'Learner Enquiries', path: '/management?tab=enquiries', icon: Mail },
  ];

  return (
    <div className="min-h-screen bg-background">
      {/* Hero Section */}
      <section className="relative py-16 md:py-24 overflow-hidden hero-pattern border-b border-outline-variant/25">
        <div className="absolute inset-0 bg-gradient-to-br from-primary/6 via-transparent to-secondary/6 pointer-events-none" />
        <div className="absolute -top-24 -right-24 w-[28rem] h-[28rem] bg-primary/12 rounded-full blur-3xl pointer-events-none animate-float-slow" />
        <div className="absolute bottom-8 -left-16 w-80 h-80 bg-secondary/14 rounded-full blur-3xl pointer-events-none animate-float-reverse" />

        <div className="relative max-w-7xl mx-auto px-6 py-8 md:py-14">
          <div className="max-w-3xl mx-auto text-center">
            <div
              className="stagger-item inline-flex items-center gap-2.5 px-4 py-1.5 rounded-full bg-surface-container-lowest/90 border border-outline-variant/50 text-primary text-sm font-label font-semibold mb-6 shadow-sm backdrop-blur-sm"
              style={{ animationDelay: '40ms' }}
            >
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-primary opacity-75" />
                <span className="relative inline-flex rounded-full h-2 w-2 bg-primary" />
              </span>
              OD AI HUB Management Portal
            </div>
            <h1
              className="stagger-item font-headline text-4xl md:text-6xl font-bold leading-tight mb-6 text-on-surface tracking-tight"
              style={{ animationDelay: '110ms' }}
            >
              Management <span className="gradient-text">Dashboard</span>
            </h1>
            <p
              className="stagger-item text-on-surface-variant text-lg md:text-xl max-w-2xl mx-auto mb-10 leading-relaxed"
              style={{ animationDelay: '180ms' }}
            >
              Manage institutions, courses, analytics, and the external OD AI HUB website from a single unified console.
            </p>

            {/* Live Directory Summary */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10 max-w-4xl mx-auto">
              {liveStats.map((stat, i) => (
                <div
                  key={i}
                  className="stagger-item curator-card glass-panel rounded-2xl p-5 overflow-hidden group"
                  style={{ animationDelay: `${240 + i * 70}ms` }}
                >
                  <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-primary/0 via-primary/60 to-primary/0 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                  <div className="text-2xl md:text-3xl font-headline font-bold text-primary">
                    <CountUpNumber value={stat.value} />
                  </div>
                  <div className="text-xs font-label uppercase tracking-wider text-on-surface-variant mt-1.5 font-semibold">
                    {stat.label}
                  </div>
                </div>
              ))}
            </div>

            <div
              className="stagger-item flex flex-wrap justify-center gap-4"
              style={{ animationDelay: '520ms' }}
            >
              <Link
                to="/management"
                className="btn-curator inline-flex items-center gap-2 px-7 py-3.5 rounded-xl font-semibold text-white bg-gradient-to-r from-primary to-primary-container shadow-curator hover:shadow-terracotta-glow group"
              >
                Open Management Console
                <ArrowRight className="w-4 h-4 transition-transform duration-300 group-hover:translate-x-1" />
              </Link>
              <Link
                to="/analytics"
                className="btn-curator inline-flex items-center gap-2 px-7 py-3.5 rounded-xl font-semibold text-primary bg-surface-container-lowest/90 border border-primary/35 hover:border-primary hover:bg-primary/5 shadow-sm"
              >
                View Analytics
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Quick Actions */}
      <section className="py-16 bg-surface">
        <div className="max-w-7xl mx-auto px-6">
          <RevealOnScroll className="text-center mb-12">
            <h2 className="font-headline text-3xl font-bold text-on-surface mb-4">Quick Actions</h2>
            <p className="text-on-surface-variant max-w-2xl mx-auto">Quickly access the most common management tasks</p>
          </RevealOnScroll>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {quickActions.map((action, i) => (
              <RevealOnScroll key={i} delay={i * 65} className="h-full">
                <Link
                  to={action.path}
                  className="group curator-card h-full bg-surface-container-lowest rounded-2xl p-6 shadow-curator border border-outline-variant/35 text-left flex flex-col overflow-hidden"
                >
                  <div className={`w-12 h-12 rounded-xl flex items-center justify-center font-bold text-white mb-4 shadow-sm transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-3 ${action.color}`}>
                    <action.icon className="w-6 h-6" />
                  </div>
                  <h3 className="font-headline text-xl font-bold text-on-surface mb-2 group-hover:text-primary transition-colors">{action.label}</h3>
                  <p className="text-on-surface-variant text-sm mb-4 flex-1">{action.desc}</p>
                  <span className="inline-flex items-center gap-1.5 text-sm font-label font-semibold text-primary">
                    Open <ArrowRight className="w-4 h-4 transition-transform duration-300 group-hover:translate-x-1.5" />
                  </span>
                </Link>
              </RevealOnScroll>
            ))}
          </div>
        </div>
      </section>

      {/* Quick Links Grid */}
      <section className="py-16 bg-surface-container-low/80 border-y border-outline-variant/20">
        <div className="max-w-7xl mx-auto px-6">
          <RevealOnScroll className="text-center mb-12">
            <h2 className="font-headline text-3xl font-bold text-on-surface mb-4">Management Console</h2>
            <p className="text-on-surface-variant max-w-2xl mx-auto">Access all management features from the console</p>
          </RevealOnScroll>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
            {quickLinks.map((link, i) => (
              <RevealOnScroll key={i} delay={i * 40}>
                <Link
                  to={link.path}
                  className="group curator-card bg-surface-container-lowest rounded-xl p-4 border border-outline-variant/35 flex items-center gap-3"
                >
                  <div className="w-10 h-10 rounded-lg bg-primary/10 group-hover:bg-primary group-hover:text-white flex items-center justify-center transition-all duration-300 group-hover:scale-105">
                    <link.icon className="w-5 h-5 text-primary group-hover:text-white transition-colors duration-300" />
                  </div>
                  <span className="font-medium text-on-surface group-hover:text-primary transition-colors">{link.label}</span>
                </Link>
              </RevealOnScroll>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-16">
        <div className="max-w-3xl mx-auto px-6 text-center">
          <RevealOnScroll>
            <div className="relative overflow-hidden bg-gradient-to-br from-primary via-terracotta-hover to-primary-container rounded-3xl p-8 md:p-12 text-on-primary shadow-curator-lg">
              <div className="absolute -top-20 -right-20 w-64 h-64 rounded-full bg-white/10 blur-2xl pointer-events-none animate-float-slow" />
              <div className="relative">
                <h2 className="font-headline text-3xl md:text-4xl font-bold mb-4 text-white">Ready to Manage?</h2>
                <p className="text-on-primary/90 text-lg mb-7 max-w-xl mx-auto">
                  Access the full management console to manage institutions, courses, analytics, and the external website content.
                </p>
                <Link
                  to="/management"
                  className="btn-curator group inline-flex items-center gap-2 px-8 py-3.5 rounded-xl font-semibold text-primary bg-white hover:bg-surface-container-low shadow-md"
                >
                  Open Management Console
                  <ArrowRight className="w-5 h-5 transition-transform duration-300 group-hover:translate-x-1" />
                </Link>
              </div>
            </div>
          </RevealOnScroll>
        </div>
      </section>
    </div>
  );
};
export default HomePage;
