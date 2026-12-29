import React, { useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import { Shield, FileText, RefreshCw } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { BackendHealthProvider } from './context/BackendHealthContext';
import Navbar from './components/common/Navbar';
import Footer from './components/common/Footer';
import ServerWakeupBanner from './components/common/ServerWakeupBanner';
import HomePage from './pages/HomePage';
import SearchResultsPage from './pages/SearchResultsPage';
import InstitutionPage from './pages/InstitutionPage';
import AnalyticsPage from './pages/AnalyticsPage';
import AdminConsolePage from './pages/AdminConsolePage';
import CourseMatrixPage from './pages/CourseMatrixPage';
import CoachingPage from './pages/CoachingPage';
import ProblemStatementsPage from './pages/ProblemStatementsPage';
import UsersAdminPage from './pages/UsersAdminPage';
import AdminInstitutionsPage from './pages/AdminInstitutionsPage';
import DailyPlanPage from './pages/DailyPlanPage';
import MyTasksPage from './pages/MyTasksPage';
import AboutPage from './pages/AboutPage';
import BlogPage from './pages/BlogPage';
import CareersPage from './pages/CareersPage';
import CertificateVerificationPage from './pages/CertificateVerificationPage';
import ContactPage from './pages/ContactPage';
import EventsPage from './pages/EventsPage';
import ForInstitutionsPage from './pages/ForInstitutionsPage';
import OurTeamPage from './pages/OurTeamPage';
import PillarLandingPage from './pages/PillarLandingPage';
import PolicyPage from './pages/PolicyPage';
import SuccessStoriesPage from './pages/SuccessStoriesPage';

const ProtectedRoute = ({ children, requireAdmin = false }) => {
  const { user, loading, isAdmin } = useAuth();
  if (loading) {
    return (
      <div className="flex justify-center items-center min-h-[50vh]">
        <span className="material-symbols-outlined animate-spin text-primary text-4xl">progress_activity</span>
      </div>
    );
  }
  if (!user) {
    return (
      <div className="max-w-lg mx-auto my-16 p-8 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl text-center shadow-sm">
        <span className="material-symbols-outlined text-4xl text-primary mb-2">lock</span>
        <h2 className="font-headline text-2xl font-bold text-on-surface mb-2">Sign In Required</h2>
        <p className="text-sm text-on-surface-variant mb-6">
          Please sign in using the button in the top navigation bar to access this section.
        </p>
        <Link to="/" className="px-5 py-2.5 rounded-xl bg-primary text-on-primary text-sm font-semibold">
          Back to Home
        </Link>
      </div>
    );
  }
  if (requireAdmin && !isAdmin) {
    return (
      <div className="max-w-lg mx-auto my-16 p-8 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl text-center shadow-sm">
        <span className="material-symbols-outlined text-4xl text-amber-500 mb-2">admin_panel_settings</span>
        <h2 className="font-headline text-2xl font-bold text-on-surface mb-2">Admin Access Required</h2>
        <p className="text-sm text-on-surface-variant mb-6">
          Only administrators can manage users and active sessions.
        </p>
        <Link to="/" className="px-5 py-2.5 rounded-xl bg-primary text-on-primary text-sm font-semibold">
          Back to Home
        </Link>
      </div>
    );
  }
  return children;
};

const NotFoundPage = () => (
  <div className="max-w-lg mx-auto my-20 p-8 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl text-center shadow-sm">
    <span className="material-symbols-outlined text-5xl text-primary/60 mb-3">explore_off</span>
    <h1 className="font-headline text-3xl font-bold text-on-surface mb-2">Page Not Found</h1>
    <p className="text-sm text-on-surface-variant mb-6">
      The page you requested does not exist or may have moved.
    </p>
    <Link to="/" className="inline-block px-6 py-2.5 rounded-xl bg-primary text-on-primary text-sm font-semibold">
      Return Home
    </Link>
  </div>
);

const RouteShell = ({ children }) => {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, [pathname]);

  return (
    <main key={pathname} className="flex-grow animate-page-enter">
      {children}
    </main>
  );
};

function App() {
  return (
    <BackendHealthProvider>
      <AuthProvider>
        <Router>
          <div className="flex flex-col min-h-screen bg-background text-on-background antialiased font-body">
            <ServerWakeupBanner />
            <Navbar />
            <RouteShell>
              <Routes>
                <Route path="/" element={<HomePage />} />
                <Route path="/search" element={<SearchResultsPage />} />
                <Route path="/institution/:id" element={<InstitutionPage />} />
                <Route path="/analytics" element={<AnalyticsPage />} />
                <Route path="/course-matrix" element={<CourseMatrixPage />} />
                <Route path="/coaching" element={<CoachingPage />} />
                <Route path="/problem-statements" element={<ProblemStatementsPage />} />
                <Route path="/about" element={<AboutPage />} />
                <Route path="/blog" element={<BlogPage />} />
                <Route path="/blog/:slug" element={<BlogPage />} />
                <Route path="/careers" element={<CareersPage />} />
                <Route path="/verify-certificate" element={<CertificateVerificationPage />} />
                <Route path="/contact" element={<ContactPage />} />
                <Route path="/events" element={<EventsPage />} />
                <Route path="/events/:slug" element={<EventsPage />} />
                <Route path="/for-institutions" element={<ForInstitutionsPage />} />
                <Route path="/our-team" element={<OurTeamPage />} />
                <Route path="/pillar/:slug" element={<PillarLandingPage />} />
                <Route path="/success-stories" element={<SuccessStoriesPage />} />
                <Route path="/privacy-policy" element={<PolicyPage slug="privacy-policy" title="Privacy Policy" icon={Shield} />} />
                <Route path="/refund-policy" element={<PolicyPage slug="refund-policy" title="Refund Policy" icon={RefreshCw} />} />
                <Route path="/terms" element={<PolicyPage slug="terms" title="Terms of Service" icon={FileText} />} />
                <Route
                  path="/management"
                  element={
                    <ProtectedRoute>
                      <AdminConsolePage />
                    </ProtectedRoute>
                  }
                />
                <Route path="/daily-plan" element={<ProtectedRoute><DailyPlanPage /></ProtectedRoute>} />
                <Route path="/my-tasks" element={<ProtectedRoute><MyTasksPage /></ProtectedRoute>} />
                <Route
                  path="/admin/institutions"
                  element={
                    <ProtectedRoute requireAdmin>
                      <AdminInstitutionsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin/users"
                  element={
                    <ProtectedRoute requireAdmin>
                      <UsersAdminPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/users"
                  element={
                    <ProtectedRoute requireAdmin>
                      <UsersAdminPage />
                    </ProtectedRoute>
                  }
                />
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </RouteShell>
            <Footer />
          </div>
        </Router>
      </AuthProvider>
    </BackendHealthProvider>
  );
}

export default App;
