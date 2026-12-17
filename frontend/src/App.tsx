import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ThemeProvider } from './contexts/ThemeContext';
import { ToastProvider } from './contexts/ToastContext';
import { AppShell } from './components/AppShell';
import { SkeletonBlock } from './components/GlassUI';
import {
  FaqPage,
  HowItWorksPage,
  LandingPage,
  LoginPage,
  PrivacySecurityPage,
  RegisterPage,
} from './pages/PublicPages';
import {
  MyReportsPage,
  PersonalDashboardPage,
  ReportFoundItemPage,
  ReportLostItemPage,
} from './pages/UserReportingPages';
import {
  MatchDetailPage,
  MyClaimsPage,
  NotificationsPage,
  OwnershipVerificationPage,
  PotentialMatchesPage,
  ProfilePrivacyPage,
  RecoveryHistoryPage,
  SecurePickupPage,
} from './pages/MatchingAndClaimPages';
import {
  AnalyticsPage,
  CustodianAuditHistoryPage,
  CustodianDashboardPage,
  CustodianInventoryPage,
  CustodianPendingClaimsPage,
  FraudRiskReviewPage,
  PrivateEvidenceReviewPage,
  SecureHandoverPage,
} from './pages/CustodianPages';
import {
  AdminCampusesPage,
  AdminDashboardPage,
  AdminSecurityLogsPage,
  AdminSettingsPage,
  AdminUsersPage,
} from './pages/AdminPages';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 10000,
    },
  },
});

const ProtectedRoute: React.FC<{ children: React.ReactNode; requiredRoles?: string[] }> = ({
  children,
  requiredRoles,
}) => {
  const { user, loading } = useAuth();
  if (loading) {
    return <SkeletonBlock className="h-64 w-full" />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (requiredRoles && !requiredRoles.some((r) => user.roles.includes(r))) {
    return <Navigate to="/dashboard" replace />;
  }
  return <>{children}</>;
};

export function AppRoutes() {
  return (
    <AppShell>
      <Routes>
        {/* Public Pages (1-6) */}
        <Route path="/" element={<LandingPage />} />
        <Route path="/how-it-works" element={<HowItWorksPage />} />
        <Route path="/privacy-security" element={<PrivacySecurityPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/faq" element={<FaqPage />} />

        {/* Authenticated User Pages (7-18) */}
        <Route path="/dashboard" element={<ProtectedRoute><PersonalDashboardPage /></ProtectedRoute>} />
        <Route path="/report-lost" element={<ProtectedRoute><ReportLostItemPage /></ProtectedRoute>} />
        <Route path="/report-found" element={<ProtectedRoute><ReportFoundItemPage /></ProtectedRoute>} />
        <Route path="/my-reports" element={<ProtectedRoute><MyReportsPage /></ProtectedRoute>} />
        <Route path="/matches" element={<ProtectedRoute><PotentialMatchesPage /></ProtectedRoute>} />
        <Route path="/matches/:matchId" element={<ProtectedRoute><MatchDetailPage /></ProtectedRoute>} />
        <Route path="/verify/:matchId" element={<ProtectedRoute><OwnershipVerificationPage /></ProtectedRoute>} />
        <Route path="/my-claims" element={<ProtectedRoute><MyClaimsPage /></ProtectedRoute>} />
        <Route path="/notifications" element={<ProtectedRoute><NotificationsPage /></ProtectedRoute>} />
        <Route path="/pickup/:claimId" element={<ProtectedRoute><SecurePickupPage /></ProtectedRoute>} />
        <Route path="/recovery-history" element={<ProtectedRoute><RecoveryHistoryPage /></ProtectedRoute>} />
        <Route path="/settings/profile" element={<ProtectedRoute><ProfilePrivacyPage /></ProtectedRoute>} />

        {/* Custodian Pages (19-26) */}
        <Route path="/custodian/dashboard" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><CustodianDashboardPage /></ProtectedRoute>} />
        <Route path="/custodian/inventory" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><CustodianInventoryPage /></ProtectedRoute>} />
        <Route path="/custodian/claims" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><CustodianPendingClaimsPage /></ProtectedRoute>} />
        <Route path="/custodian/claims/:claimId" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><PrivateEvidenceReviewPage /></ProtectedRoute>} />
        <Route path="/custodian/fraud" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><FraudRiskReviewPage /></ProtectedRoute>} />
        <Route path="/custodian/handover" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><SecureHandoverPage /></ProtectedRoute>} />
        <Route path="/custodian/history" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><CustodianAuditHistoryPage /></ProtectedRoute>} />
        <Route path="/custodian/analytics" element={<ProtectedRoute requiredRoles={['custodian', 'admin']}><AnalyticsPage /></ProtectedRoute>} />

        {/* Admin Pages (27-31) */}
        <Route path="/admin/dashboard" element={<ProtectedRoute requiredRoles={['admin']}><AdminDashboardPage /></ProtectedRoute>} />
        <Route path="/admin/users" element={<ProtectedRoute requiredRoles={['admin']}><AdminUsersPage /></ProtectedRoute>} />
        <Route path="/admin/campuses" element={<ProtectedRoute requiredRoles={['admin']}><AdminCampusesPage /></ProtectedRoute>} />
        <Route path="/admin/security-logs" element={<ProtectedRoute requiredRoles={['admin']}><AdminSecurityLogsPage /></ProtectedRoute>} />
        <Route path="/admin/settings" element={<ProtectedRoute requiredRoles={['admin']}><AdminSettingsPage /></ProtectedRoute>} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <BrowserRouter>
              <AppRoutes />
            </BrowserRouter>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
