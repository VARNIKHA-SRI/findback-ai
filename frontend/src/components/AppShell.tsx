import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Bell,
  ChevronRight,
  ClipboardCheck,
  FileSearch,
  History,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Moon,
  PlusCircle,
  QrCode,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
  UserCheck,
  Users,
  X,
  BarChart3,
  PackageCheck,
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { apiFetch } from '../lib/api';
import { NotificationItem } from '../types/api';
import { BrandLogo } from './BrandLogo';

interface NavEntry {
  to: string;
  label: string;
  icon: React.ReactNode;
}

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout, hasRole } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const { data: notifications = [] } = useQuery({
    queryKey: ['notifications-unread-badge'],
    queryFn: () => apiFetch<NotificationItem[]>('/notifications?unread_only=true'),
    enabled: Boolean(user),
    refetchInterval: 30000,
  });

  const userLinks: NavEntry[] = [
    { to: '/dashboard', label: 'Personal Dashboard', icon: <LayoutDashboard className="h-4 w-4" /> },
    { to: '/report-lost', label: 'Report Lost Item', icon: <PlusCircle className="h-4 w-4" /> },
    { to: '/report-found', label: 'Report Found Item', icon: <PackageCheck className="h-4 w-4" /> },
    { to: '/my-reports', label: 'My Reports', icon: <FileSearch className="h-4 w-4" /> },
    { to: '/matches', label: 'Potential Matches', icon: <Sparkles className="h-4 w-4" /> },
    { to: '/my-claims', label: 'My Claims', icon: <ClipboardCheck className="h-4 w-4" /> },
    { to: '/notifications', label: 'Notifications', icon: <Bell className="h-4 w-4" /> },
    { to: '/recovery-history', label: 'Recovery History', icon: <History className="h-4 w-4" /> },
    { to: '/settings/profile', label: 'Profile & Privacy', icon: <Settings className="h-4 w-4" /> },
  ];

  const custodianLinks: NavEntry[] = hasRole('custodian') || hasRole('admin')
    ? [
        { to: '/custodian/dashboard', label: 'Custodian Desk', icon: <UserCheck className="h-4 w-4" /> },
        { to: '/custodian/inventory', label: 'Found Inventory', icon: <PackageCheck className="h-4 w-4" /> },
        { to: '/custodian/claims', label: 'Pending Claims', icon: <ClipboardCheck className="h-4 w-4" /> },
        { to: '/custodian/fraud', label: 'Fraud Risk Review', icon: <ShieldAlert className="h-4 w-4" /> },
        { to: '/custodian/handover', label: 'Secure Handover', icon: <QrCode className="h-4 w-4" /> },
        { to: '/custodian/history', label: 'Handover Audit', icon: <History className="h-4 w-4" /> },
        { to: '/custodian/analytics', label: 'Analytics', icon: <BarChart3 className="h-4 w-4" /> },
      ]
    : [];

  const adminLinks: NavEntry[] = hasRole('admin')
    ? [
        { to: '/admin/dashboard', label: 'Admin Overview', icon: <ShieldCheck className="h-4 w-4" /> },
        { to: '/admin/users', label: 'Users & Roles', icon: <Users className="h-4 w-4" /> },
        { to: '/admin/campuses', label: 'Campuses & Zones', icon: <MapPin className="h-4 w-4" /> },
        { to: '/admin/security-logs', label: 'Security & Audit Logs', icon: <ShieldAlert className="h-4 w-4" /> },
        { to: '/admin/settings', label: 'App Settings', icon: <Settings className="h-4 w-4" /> },
      ]
    : [];

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const renderLinks = (entries: NavEntry[], heading: string) => {
    if (entries.length === 0) return null;
    return (
      <div className="mb-5">
        <p className="px-3 mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          {heading}
        </p>
        <div className="space-y-1">
          {entries.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between px-3 py-2 rounded-xl text-sm font-medium transition ${
                  isActive
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-400/35'
                    : 'text-slate-700 dark:text-slate-300 hover:bg-white/10'
                }`
              }
            >
              <span className="flex items-center gap-2.5">
                {item.icon}
                {item.label}
              </span>
              {item.to === '/notifications' && notifications.length > 0 && (
                <span className="px-1.5 py-0.5 text-[10px] rounded-full bg-cyan-500 text-slate-950 font-bold">
                  {notifications.length}
                </span>
              )}
            </NavLink>
          ))}
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-4 focus:py-2 focus:bg-cyan-500 focus:text-slate-950 focus:rounded-lg"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-40 liquid-glass border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            {user && (
              <button
                type="button"
                onClick={() => setMobileOpen((v) => !v)}
                aria-label="Toggle navigation menu"
                className="lg:hidden p-2 rounded-xl hover:bg-white/10"
              >
                {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
            )}
            <Link to={user ? '/dashboard' : '/'}>
              <BrandLogo />
            </Link>
          </div>

          <nav aria-label="Public navigation" className="hidden md:flex items-center gap-5 text-sm font-medium text-slate-600 dark:text-slate-300">
            <Link to="/how-it-works" className="hover:text-cyan-400 transition">How It Works</Link>
            <Link to="/privacy-security" className="hover:text-cyan-400 transition">Privacy & Security</Link>
            <Link to="/faq" className="hover:text-cyan-400 transition">Help & FAQ</Link>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              className="p-2 rounded-xl liquid-glass hover:border-cyan-400/40"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4 text-amber-300" /> : <Moon className="h-4 w-4 text-slate-700" />}
            </button>

            {user ? (
              <div className="flex items-center gap-2">
                <Link
                  to="/notifications"
                  aria-label="Notifications"
                  className="relative p-2 rounded-xl liquid-glass hover:border-cyan-400/40"
                >
                  <Bell className="h-4 w-4" />
                  {notifications.length > 0 && (
                    <span className="absolute -top-1 -right-1 h-4 w-4 rounded-full bg-cyan-400 text-[10px] font-bold text-slate-950 flex items-center justify-center">
                      {notifications.length}
                    </span>
                  )}
                </Link>
                <div className="hidden sm:flex flex-col text-right mr-1">
                  <span className="text-xs font-semibold text-slate-900 dark:text-white">{user.full_name}</span>
                  <span className="text-[10px] uppercase tracking-wider text-cyan-400">
                    {user.roles.join(' • ')}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/10 hover:bg-red-500/20 border border-white/15 hover:border-red-400/40 transition"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Sign Out</span>
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  to="/login"
                  className="px-3.5 py-2 rounded-xl text-sm font-medium hover:bg-white/10 transition"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-1 px-4 py-2 rounded-xl text-sm font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950 shadow-glow hover:opacity-95 transition"
                >
                  Get Started <ChevronRight className="h-4 w-4" />
                </Link>
              </div>
            )}
          </div>
        </div>
      </header>

      <div className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 flex gap-6">
        {user && (
          <aside
            aria-label="Application Sidebar"
            className={`${
              mobileOpen ? 'fixed inset-y-16 left-0 z-30 w-72 p-4 liquid-glass overflow-y-auto' : 'hidden'
            } lg:block lg:static lg:w-64 lg:shrink-0`}
          >
            <div className="liquid-glass rounded-2xl p-3.5 sticky top-22">
              {user.is_demo && (
                <div className="mb-4 px-3 py-2 rounded-xl bg-amber-500/15 border border-amber-400/30 text-[11px] text-amber-200">
                  Demo Mode Account — synthetic evaluation dataset
                </div>
              )}
              {renderLinks(userLinks, 'Recovery Workspace')}
              {renderLinks(custodianLinks, 'Custodian Desk')}
              {renderLinks(adminLinks, 'Administration')}
            </div>
          </aside>
        )}

        <main id="main-content" className="flex-1 min-w-0">
          {children}
        </main>
      </div>
    </div>
  );
};
