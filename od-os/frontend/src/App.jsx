import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { OsProvider } from './context/OsContext';
import { useAuth } from './context/AuthContext';
import Shell from './components/os/Shell';
import OsHome from './pages/os/HomePage';
import ModulePage from './pages/os/ModulePage';
import ApprovalsPage from './pages/os/ApprovalsPage';
import ProjectsPage from './pages/os/ProjectsPage';
import ProjectBoardPage from './pages/os/ProjectBoardPage';
import CalendarPage from './pages/os/CalendarPage';
import AiPage from './pages/os/AiPage';
import AttendancePage from './pages/os/AttendancePage';
import AccountPage from './pages/os/AccountPage';
import AccessPage from './pages/os/AccessPage';
import ChatPage from './pages/os/ChatPage';
import PortalPage from './pages/os/PortalPage';
import SocialPage from './pages/os/SocialPage';
import GithubPage from './pages/os/GithubPage';
import TrainingPage from './pages/os/TrainingPage';
import { HomeSections, SectionPage } from './pages/os/SectionsPage';
import { AuditPage, ReportsPage, SearchPage } from './pages/os/SimplePages';
import { AuthProvider } from './context/AuthContext';
import { BackendHealthProvider } from './context/BackendHealthContext';
import Navbar from './components/common/Navbar';
import useCardTables from './components/common/useCardTables';
import Footer from './components/common/Footer';
import HomePage from './pages/HomePage';
import SearchResultsPage from './pages/SearchResultsPage';
import InstitutionPage from './pages/InstitutionPage';
import AnalyticsPage from './pages/AnalyticsPage';
import AdminConsolePage from './pages/AdminConsolePage';
import CourseMatrixPage from './pages/CourseMatrixPage';
import CoachingPage from './pages/CoachingPage';
import ProblemStatementsPage from './pages/ProblemStatementsPage';
import UsersAdminPage from './pages/UsersAdminPage';
import AboutPage from './pages/AboutPage';
import ContactPage from './pages/ContactPage';
import PolicyPage from './pages/PolicyPage';
import NotFoundPage from './pages/NotFoundPage';
import WorkPage from './pages/WorkPage';
import MarketingPage from './pages/MarketingPage';
import ResourcesPage from './pages/ResourcesPage';
import { FileText, Shield } from 'lucide-react';
function Layout() {
  const { user } = useAuth();
  useCardTables();
  const signedIn = (page) => (user ? page : <p className="p-10 text-center text-on-surface-variant">Sign in to open this page.</p>);
  const pages = (
              <Routes>
                <Route path="/" element={user?.is_staff ? <HomeSections /> : <HomePage />} />
                <Route path="/os/s/:name" element={signedIn(<SectionPage />)} />
                <Route path="/public" element={<HomePage />} />
                <Route path="/os" element={user ? <OsHome /> : <HomePage />} />
                <Route path="/os/m/:kind" element={signedIn(<ModulePage />)} />
                <Route path="/os/approvals" element={signedIn(<ApprovalsPage />)} />
                <Route path="/os/projects" element={signedIn(<ProjectsPage />)} />
                <Route path="/os/projects/:id" element={signedIn(<ProjectBoardPage />)} />
                <Route path="/os/ai" element={signedIn(<AiPage />)} />
                <Route path="/os/calendar" element={signedIn(<CalendarPage />)} />
                <Route path="/os/attendance" element={signedIn(<AttendancePage />)} />
                <Route path="/account" element={<AccountPage />} />
                <Route path="/os/access" element={signedIn(<AccessPage />)} />
                <Route path="/os/chat" element={signedIn(<ChatPage />)} />
                <Route path="/os/portal" element={signedIn(<PortalPage />)} />
                <Route path="/os/social" element={signedIn(<SocialPage />)} />
                <Route path="/os/github" element={signedIn(<GithubPage />)} />
                <Route path="/os/training" element={signedIn(<TrainingPage />)} />
                <Route path="/os/search" element={signedIn(<SearchPage />)} />
                <Route path="/os/reports" element={signedIn(<ReportsPage />)} />
                <Route path="/os/audit" element={signedIn(<AuditPage />)} />
                <Route path="/search" element={<SearchResultsPage />} />
                <Route path="/institution/:id" element={<InstitutionPage />} />
                <Route path="/analytics" element={<AnalyticsPage />} />
                <Route path="/course-matrix" element={<CourseMatrixPage />} />
                <Route path="/coaching" element={<CoachingPage />} />
                <Route path="/problem-statements" element={<ProblemStatementsPage />} />
                <Route path="/work" element={<WorkPage />} />
                <Route path="/marketing" element={<MarketingPage />} />
                <Route path="/resources" element={<ResourcesPage />} />
                <Route path="/management" element={<AdminConsolePage />} />
                <Route path="/admin/users" element={<UsersAdminPage />} />
                <Route path="/users" element={<UsersAdminPage />} />
                <Route path="/about" element={<AboutPage />} />
                <Route path="/contact" element={<ContactPage />} />
                <Route path="/privacy-policy" element={<PolicyPage key="privacy" slug="privacy-policy" title="Privacy Policy" icon={Shield} />} />
                <Route path="/terms" element={<PolicyPage key="terms" slug="terms" title="Terms of Service" icon={FileText} />} />
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
  );
  if (user?.is_staff) return <Shell>{pages}</Shell>;
  return (
    <div className="flex flex-col min-h-screen bg-background text-on-background antialiased font-body">
      <Navbar />
      <div className="flex-grow">{pages}</div>
      <Footer />
    </div>
  );
}

function App() {
  return (
    <BackendHealthProvider>
      <AuthProvider>
        <OsProvider>
          <Router>
            <Layout />
          </Router>
        </OsProvider>
      </AuthProvider>
    </BackendHealthProvider>
  );
}

export default App;