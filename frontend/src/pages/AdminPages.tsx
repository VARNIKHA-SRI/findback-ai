import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { MapPin, Settings, ShieldAlert, ShieldCheck, Users } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { useToast } from '../contexts/ToastContext';
import { AnalyticsOverview, CampusItem, UserPublic } from '../types/api';
import { GlassCard, SkeletonBlock, StatCard, StatusBadge } from '../components/GlassUI';

export const AdminDashboardPage: React.FC = () => {
  const { data: analytics, isLoading } = useQuery({
    queryKey: ['admin-analytics'],
    queryFn: () => apiFetch<AnalyticsOverview>('/analytics/overview'),
  });
  const { data: users = [] } = useQuery({
    queryKey: ['admin-users'],
    queryFn: () => apiFetch<UserPublic[]>('/admin/users'),
  });
  const { data: campuses = [] } = useQuery({
    queryKey: ['campuses'],
    queryFn: () => apiFetch<CampusItem[]>('/campuses'),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;
  const s = analytics?.summary;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold flex items-center gap-2">
        <ShieldCheck className="h-6 w-6 text-cyan-400" /> System Administration
      </h1>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Registered Users" value={users.length} icon={<Users className="h-5 w-5" />} />
        <StatCard label="Active Campuses / Venues" value={campuses.length} icon={<MapPin className="h-5 w-5" />} />
        <StatCard label="Active Lost Reports" value={s?.active_lost_reports ?? 0} />
        <StatCard label="Flagged Risk Claims" value={s?.flagged_claims ?? 0} icon={<ShieldAlert className="h-5 w-5" />} />
      </div>
    </div>
  );
};

export const AdminUsersPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const { data: users = [], isLoading } = useQuery({
    queryKey: ['admin-users'],
    queryFn: () => apiFetch<UserPublic[]>('/admin/users'),
  });
  const { data: campuses = [] } = useQuery({
    queryKey: ['campuses'],
    queryFn: () => apiFetch<CampusItem[]>('/campuses'),
  });
  const [badgeMap, setBadgeMap] = useState<Record<string, string>>({});
  const [campusMap, setCampusMap] = useState<Record<string, string>>({});

  const assignRoleMut = useMutation({
    mutationFn: ({ userId, roleName }: { userId: string; roleName: string }) =>
      apiFetch(`/admin/users/${userId}/roles`, { method: 'POST', body: JSON.stringify({ role_name: roleName }) }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['admin-users'] });
      pushToast('Role assigned', 'success');
    },
  });

  const assignCustMut = useMutation({
    mutationFn: ({ userId, campusId, badge }: { userId: string; campusId: string; badge: string }) =>
      apiFetch('/admin/custodians', {
        method: 'POST',
        body: JSON.stringify({ user_id: userId, campus_id: campusId, badge_number: badge }),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['admin-users'] });
      pushToast('Custodian provisioned to campus', 'success');
    },
    onError: (err) => pushToast('Assignment failed', 'error', (err as Error).message),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">User & Role Management</h1>
      <div className="space-y-3">
        {users.map((u) => (
          <GlassCard key={u.id} className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-semibold">{u.full_name}</p>
                <p className="text-xs text-slate-400">{u.email}</p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {u.roles.map((r) => <StatusBadge key={r} status={r} />)}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-white/10 text-xs">
              <button
                type="button"
                onClick={() => assignRoleMut.mutate({ userId: u.id, roleName: 'admin' })}
                className="px-3 py-1.5 rounded-lg bg-violet-500/20 border border-violet-400/35 text-violet-200"
              >
                Grant Admin
              </button>
              <select
                value={campusMap[u.id] || campuses[0]?.id || ''}
                onChange={(e) => setCampusMap((p) => ({ ...p, [u.id]: e.target.value }))}
                className="px-2.5 py-1.5 rounded-lg bg-slate-900 border border-white/15"
              >
                {campuses.map((c) => <option key={c.id} value={c.id}>{c.code}</option>)}
              </select>
              <input
                placeholder="Badge #"
                value={badgeMap[u.id] || ''}
                onChange={(e) => setBadgeMap((p) => ({ ...p, [u.id]: e.target.value }))}
                className="px-2.5 py-1.5 rounded-lg bg-white/5 border border-white/15 w-28"
              />
              <button
                type="button"
                onClick={() =>
                  assignCustMut.mutate({
                    userId: u.id,
                    campusId: campusMap[u.id] || campuses[0]?.id || '',
                    badge: badgeMap[u.id] || 'SEC-01',
                  })
                }
                className="px-3 py-1.5 rounded-lg bg-cyan-500/20 border border-cyan-400/35 text-cyan-200"
              >
                Assign Campus Custodian
              </button>
            </div>
          </GlassCard>
        ))}
      </div>
    </div>
  );
};

export const AdminCampusesPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const { data: campuses = [], isLoading } = useQuery({
    queryKey: ['campuses'],
    queryFn: () => apiFetch<CampusItem[]>('/campuses'),
  });

  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [venueType, setVenueType] = useState('college_campus');
  const [city, setCity] = useState('');

  const createCampus = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch('/campuses', {
        method: 'POST',
        body: JSON.stringify({ code, name, venue_type: venueType, city }),
      });
      setCode('');
      setName('');
      setCity('');
      void qc.invalidateQueries({ queryKey: ['campuses'] });
      pushToast('Campus / Venue created', 'success');
    } catch (err) {
      pushToast('Error', 'error', (err as Error).message);
    }
  };

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Campus & Multi-Venue Zone Management</h1>

      <GlassCard elevated>
        <form onSubmit={createCampus} className="grid sm:grid-cols-5 gap-3 items-end">
          <div>
            <label className="block text-xs mb-1">Code</label>
            <input required value={code} onChange={(e) => setCode(e.target.value)} placeholder="AIRPORT-MAA" className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs" />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs mb-1">Venue Name</label>
            <input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Chennai International Terminal" className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs" />
          </div>
          <div>
            <label className="block text-xs mb-1">Type</label>
            <select value={venueType} onChange={(e) => setVenueType(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-white/15 text-xs">
              <option value="college_campus">College Campus</option>
              <option value="railway_station">Railway Station</option>
              <option value="airport">Airport</option>
              <option value="shopping_mall">Shopping Mall</option>
              <option value="library">Public Library</option>
            </select>
          </div>
          <div className="flex gap-2">
            <input required value={city} onChange={(e) => setCity(e.target.value)} placeholder="City" className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs" />
            <button type="submit" className="px-4 py-2 rounded-xl bg-cyan-400 text-slate-950 font-semibold text-xs shrink-0">
              Add
            </button>
          </div>
        </form>
      </GlassCard>

      <div className="grid md:grid-cols-2 gap-4">
        {campuses.map((c) => (
          <GlassCard key={c.id} className="space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{c.name}</h2>
              <span className="text-xs font-mono text-cyan-400">{c.code}</span>
            </div>
            <p className="text-xs text-slate-400">{c.venue_type.replace(/_/g, ' ')} • {c.city}</p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {c.zones.map((z) => (
                <span key={z.id} className="px-2 py-0.5 rounded-lg bg-white/5 border border-white/10 text-[11px]">
                  {z.code}: {z.name}
                </span>
              ))}
            </div>
          </GlassCard>
        ))}
      </div>
    </div>
  );
};

export const AdminSecurityLogsPage: React.FC = () => {
  const { data, isLoading } = useQuery({
    queryKey: ['admin-audit-logs'],
    queryFn: () =>
      apiFetch<{
        audit_logs: Array<{ id: string; action: string; resource_type: string; resource_id: string; created_at: string }>;
        security_events: Array<{ id: string; event_type: string; severity: string; ip_address: string | null; created_at: string }>;
      }>('/admin/audit-logs'),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Security Activity & Audit Logs</h1>
      <div className="grid lg:grid-cols-2 gap-5">
        <GlassCard className="space-y-2.5">
          <h2 className="font-semibold text-sm text-amber-300">Security Events ({data?.security_events.length || 0})</h2>
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {data?.security_events.map((ev) => (
              <div key={ev.id} className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-xs flex items-center justify-between">
                <div>
                  <p className="font-semibold">{ev.event_type}</p>
                  <p className="text-slate-400">{ev.ip_address || 'internal'} • {new Date(ev.created_at).toLocaleString()}</p>
                </div>
                <StatusBadge status={ev.severity} />
              </div>
            ))}
          </div>
        </GlassCard>

        <GlassCard className="space-y-2.5">
          <h2 className="font-semibold text-sm text-cyan-300">Audit Trail ({data?.audit_logs.length || 0})</h2>
          <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
            {data?.audit_logs.map((l) => (
              <div key={l.id} className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-xs">
                <p className="font-semibold">{l.action}</p>
                <p className="text-slate-400">{l.resource_type} • {new Date(l.created_at).toLocaleString()}</p>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </div>
  );
};

export const AdminSettingsPage: React.FC = () => {
  const { data: settings = [], isLoading } = useQuery({
    queryKey: ['admin-settings'],
    queryFn: () => apiFetch<Array<{ key: string; value: Record<string, unknown>; description: string }>>('/admin/settings'),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-4 max-w-3xl">
      <h1 className="text-2xl font-bold flex items-center gap-2">
        <Settings className="h-6 w-6 text-cyan-400" /> Application Settings
      </h1>
      {settings.map((s) => (
        <GlassCard key={s.key} className="space-y-1.5">
          <h2 className="font-semibold text-sm font-mono text-cyan-300">{s.key}</h2>
          <p className="text-xs text-slate-400">{s.description}</p>
          <pre className="text-xs bg-slate-950/70 p-3 rounded-xl overflow-x-auto border border-white/10">
            {JSON.stringify(s.value, null, 2)}
          </pre>
        </GlassCard>
      ))}
    </div>
  );
};
