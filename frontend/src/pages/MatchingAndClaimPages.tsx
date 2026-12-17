import React, { useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Bell, CheckCheck, History, Lock, QrCode, ShieldCheck, Sparkles, Upload } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { HandoverTokenPass, MatchItem, NotificationItem, OwnershipClaim } from '../types/api';
import { EmptyState, ErrorState, GlassCard, SkeletonBlock, StatusBadge } from '../components/GlassUI';

export const PotentialMatchesPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const lostId = searchParams.get('lost_report_id') || '';
  const [bandFilter, setBandFilter] = useState('');
  const [minScore, setMinScore] = useState(0);

  const queryPath = `/matches?min_score=${minScore}${lostId ? `&lost_report_id=${lostId}` : ''}${bandFilter ? `&band=${bandFilter}` : ''}`;
  const { data: matches = [], isLoading, error, refetch } = useQuery({
    queryKey: ['matches', queryPath],
    queryFn: () => apiFetch<MatchItem[]>(queryPath),
  });

  if (isLoading) return <div className="space-y-4"><SkeletonBlock /><SkeletonBlock className="h-44" /></div>;
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => void refetch()} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Stage 1: Potential Matches</h1>
          <p className="text-sm text-slate-400">
            Ranked heuristics across public-safe attributes. High scores assist discovery—they never bypass private verification.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Filter by match band"
            value={bandFilter}
            onChange={(e) => setBandFilter(e.target.value)}
            className="px-3 py-2 rounded-xl bg-slate-900 border border-white/15 text-xs"
          >
            <option value="">All Bands</option>
            <option value="strong_candidate">Strong Candidate (85+)</option>
            <option value="potential_candidate">Potential Candidate (65-84)</option>
            <option value="low_relevance">Low Relevance (&lt;65)</option>
          </select>
          <select
            aria-label="Minimum relevance score"
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="px-3 py-2 rounded-xl bg-slate-900 border border-white/15 text-xs"
          >
            <option value={0}>Score: All</option>
            <option value={65}>Score ≥ 65</option>
            <option value={85}>Score ≥ 85</option>
          </select>
        </div>
      </div>

      {matches.length === 0 ? (
        <EmptyState
          title="No matching candidates found"
          description="Try lowering the score filter or check back as new found items are logged at campus security desks."
        />
      ) : (
        <div className="space-y-4">
          {matches.map((m) => (
            <GlassCard key={m.id} elevated className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-start gap-4">
                {m.found_summary?.image_url && (
                  <img
                    src={m.found_summary.image_url}
                    alt={m.found_summary.item_name}
                    className="h-20 w-20 rounded-xl object-cover border border-white/15 shrink-0"
                  />
                )}
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-lg font-semibold">{m.found_summary?.item_name}</h2>
                    <StatusBadge status={m.band} />
                  </div>
                  <p className="text-xs text-slate-400">
                    Found at {m.found_summary?.zone_name} • Desk: {m.found_summary?.desk_location}
                  </p>
                  <p className="text-xs text-slate-300 max-w-2xl">{m.explanation_text}</p>
                </div>
              </div>
              <div className="flex md:flex-col items-center md:items-end justify-between gap-3 shrink-0">
                <div className="text-right">
                  <p className="text-2xl font-extrabold text-cyan-400">{m.overall_score.toFixed(1)}</p>
                  <p className="text-[10px] uppercase tracking-wider text-slate-400">Relevance / 100</p>
                </div>
                <div className="flex gap-2">
                  <Link
                    to={`/matches/${m.id}`}
                    className="px-3.5 py-2 rounded-xl text-xs font-semibold liquid-glass hover:border-cyan-400/40"
                  >
                    Explain Lens
                  </Link>
                  <Link
                    to={`/verify/${m.id}`}
                    className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950"
                  >
                    Verify Ownership
                  </Link>
                </div>
              </div>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const MatchDetailPage: React.FC = () => {
  const { matchId } = useParams<{ matchId: string }>();
  const { data: match, isLoading, error } = useQuery({
    queryKey: ['match-detail', matchId],
    queryFn: () => apiFetch<MatchItem>(`/matches/${matchId}`),
    enabled: Boolean(matchId),
  });

  if (isLoading) return <SkeletonBlock className="h-80 w-full" />;
  if (error || !match) return <ErrorState message={(error as Error)?.message || 'Match not found'} />;

  const chartData = match.components.map((c) => ({
    name: c.component_name.toUpperCase(),
    score: c.is_available && c.raw_score !== null ? Math.round(c.raw_score * 100) : 0,
    contribution: Number(c.weighted_contribution.toFixed(1)),
    available: c.is_available,
  }));

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs text-cyan-400 font-semibold">
            <Sparkles className="h-3.5 w-3.5" /> Innovation 3: Explainable AI Match Lens
          </span>
          <h1 className="text-2xl font-bold mt-1">{match.found_summary?.item_name}</h1>
          <p className="text-xs text-slate-400">Model: {match.model_version}</p>
        </div>
        <div className="text-right">
          <div className="text-3xl font-extrabold text-cyan-400">{match.overall_score.toFixed(1)} / 100</div>
          <StatusBadge status={match.band} />
        </div>
      </div>

      <GlassCard elevated>
        <h2 className="text-sm font-semibold mb-3">Signal-by-Signal Score Breakdown (%)</h2>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
              <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
              <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={12} />
              <Tooltip
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#22d3ee', borderRadius: 12 }}
              />
              <Bar dataKey="score" name="Raw Component Score (%)" fill="#22D3EE" radius={[6, 6, 0, 0]} />
              <Bar dataKey="contribution" name="Weighted Points" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </GlassCard>

      <div className="grid sm:grid-cols-2 gap-4">
        {match.components.map((c) => (
          <GlassCard key={c.component_name}>
            <div className="flex items-center justify-between">
              <span className="font-semibold capitalize">{c.component_name} Signal</span>
              {c.is_available ? (
                <span className="text-sm font-bold text-cyan-400">
                  {((c.raw_score ?? 0) * 100).toFixed(0)}%
                </span>
              ) : (
                <span className="text-xs text-amber-300">Unavailable (Weight Redistributed)</span>
              )}
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Configured Weight: {(c.weight_configured * 100).toFixed(0)}% → Effective Weight:{' '}
              {(c.weight_effective * 100).toFixed(1)}% (+{c.weighted_contribution.toFixed(1)} pts)
            </p>
            <p className="text-[11px] text-slate-300 mt-2 font-mono break-all">
              {JSON.stringify(c.details_json)}
            </p>
          </GlassCard>
        ))}
      </div>

      <GlassCard className="flex flex-wrap items-center justify-between gap-4 border-violet-400/30">
        <div className="max-w-xl">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <Lock className="h-4 w-4 text-violet-400" /> Ready for Stage 2 Ownership Verification?
          </h3>
          <p className="text-xs text-slate-300 mt-1">
            Hidden distinguishing details are sealed in the Blind Proof Vault. Submit private proof that only the true owner knows.
          </p>
        </div>
        <Link
          to={`/verify/${match.id}`}
          className="px-5 py-2.5 rounded-xl font-semibold text-sm bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950"
        >
          Proceed to Stage 2 Verification
        </Link>
      </GlassCard>
    </div>
  );
};

export const OwnershipVerificationPage: React.FC = () => {
  const { matchId } = useParams<{ matchId: string }>();
  const navigate = useNavigate();
  const { pushToast } = useToast();
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [evidenceImg, setEvidenceImg] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const { data: match, isLoading } = useQuery({
    queryKey: ['match-verify', matchId],
    queryFn: () => apiFetch<MatchItem>(`/matches/${matchId}`),
    enabled: Boolean(matchId),
  });

  const { data: promptRes } = useQuery({
    queryKey: ['verification-prompts'],
    queryFn: () => apiFetch<{ prompts: Array<{ key: string; prompt: string }> }>('/verification/prompts'),
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!match) return;
    setSubmitting(true);
    try {
      const claim = await apiFetch<OwnershipClaim>('/claims', {
        method: 'POST',
        body: JSON.stringify({
          found_report_id: match.found_report_id,
          lost_report_id: match.lost_report_id,
          match_id: match.id,
          answers,
        }),
      });
      if (evidenceImg) {
        const fd = new FormData();
        fd.append('file', evidenceImg);
        await apiFetch(`/claims/${claim.id}/evidence-image`, { method: 'POST', body: fd });
      }
      pushToast('Ownership claim submitted', 'success', 'A campus custodian will review your private proof.');
      navigate('/my-claims');
    } catch (err) {
      pushToast('Claim submission failed', 'error', err instanceof Error ? err.message : 'Error');
    } finally {
      setSubmitting(false);
    }
  };

  if (isLoading) return <SkeletonBlock className="h-72 w-full" />;
  if (!match) return <ErrorState message="Candidate match not found." />;

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div>
        <span className="text-xs font-semibold text-violet-400">Stage 2 • Blind Proof Vault Submission</span>
        <h1 className="text-2xl font-bold mt-1">Verify Ownership: {match.found_summary?.item_name}</h1>
        <p className="text-sm text-slate-400">
          Your responses are encrypted and shown only to authorized campus custodians. We never reveal hidden item traits.
        </p>
      </div>

      <GlassCard elevated>
        <form onSubmit={handleSubmit} className="space-y-4">
          {promptRes?.prompts.map((p) => (
            <div key={p.key}>
              <label htmlFor={`q-${p.key}`} className="block text-xs font-semibold mb-1.5">
                {p.prompt}
              </label>
              <textarea
                id={`q-${p.key}`}
                rows={2}
                value={answers[p.key] || ''}
                onChange={(e) => setAnswers((prev) => ({ ...prev, [p.key]: e.target.value }))}
                placeholder="Provide specific private proof..."
                className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 focus:border-violet-400 outline-none text-sm"
              />
            </div>
          ))}

          <div>
            <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 cursor-pointer text-xs font-medium">
              <Upload className="h-4 w-4 text-violet-400" />
              <span>{evidenceImg ? evidenceImg.name : 'Attach Private Proof Image (receipt / earlier photo, optional)'}</span>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="sr-only"
                onChange={(e) => setEvidenceImg(e.target.files?.[0] || null)}
              />
            </label>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-3 rounded-xl font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950 disabled:opacity-60"
          >
            {submitting ? 'Encrypting & Submitting Claim...' : 'Submit Private Ownership Claim'}
          </button>
        </form>
      </GlassCard>
    </div>
  );
};

export const MyClaimsPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const [extraText, setExtraText] = useState<Record<string, string>>({});

  const { data: claims = [], isLoading, error, refetch } = useQuery({
    queryKey: ['my-claims'],
    queryFn: () => apiFetch<OwnershipClaim[]>('/claims/mine'),
  });

  const extraMut = useMutation({
    mutationFn: ({ claimId, text }: { claimId: string; text: string }) =>
      apiFetch(`/claims/${claimId}/additional-evidence`, {
        method: 'POST',
        body: JSON.stringify({ answers: { additional_proof: text } }),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['my-claims'] });
      pushToast('Additional proof submitted', 'success');
    },
    onError: (err) => pushToast('Submission failed', 'error', (err as Error).message),
  });

  if (isLoading) return <SkeletonBlock className="h-60 w-full" />;
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => void refetch()} />;

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">My Ownership Claims</h1>
      {claims.length === 0 ? (
        <EmptyState title="No claims submitted yet" description="Discover a candidate match first, then submit private verification evidence." />
      ) : (
        <div className="space-y-4">
          {claims.map((c) => (
            <GlassCard key={c.id} className="space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h2 className="font-semibold text-lg">{c.found_summary?.item_name || 'Claimed Item'}</h2>
                  <p className="text-xs text-slate-400">
                    Desk: {c.found_summary?.desk_location} • Submitted {new Date(c.created_at).toLocaleString()}
                  </p>
                </div>
                <StatusBadge status={c.status} />
              </div>

              {c.decision_reason && (
                <p className="text-xs text-slate-300 bg-white/5 p-3 rounded-xl border border-white/10">
                  Custodian note: {c.decision_reason}
                </p>
              )}

              {c.status === 'additional_evidence_requested' && (
                <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-400/30 space-y-2">
                  <p className="text-xs font-semibold text-amber-200">
                    Additional Verification Requested: {c.additional_info_prompt}
                  </p>
                  <div className="flex gap-2">
                    <input
                      value={extraText[c.id] || ''}
                      onChange={(e) => setExtraText((p) => ({ ...p, [c.id]: e.target.value }))}
                      placeholder="Enter additional private proof..."
                      className="flex-1 px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs"
                    />
                    <button
                      type="button"
                      onClick={() => extraMut.mutate({ claimId: c.id, text: extraText[c.id] || '' })}
                      className="px-4 py-2 rounded-xl bg-amber-400 text-slate-950 text-xs font-semibold"
                    >
                      Submit
                    </button>
                  </div>
                </div>
              )}

              {c.status === 'approved' && (
                <div className="flex justify-end">
                  <Link
                    to={`/pickup/${c.id}`}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-emerald-400 text-slate-950 text-xs font-bold"
                  >
                    <QrCode className="h-4 w-4" /> Open Secure Pickup Pass
                  </Link>
                </div>
              )}
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const SecurePickupPage: React.FC = () => {
  const { claimId } = useParams<{ claimId: string }>();
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['pickup-pass', claimId],
    queryFn: () => apiFetch<HandoverTokenPass>(`/handover/claim/${claimId}`),
    enabled: Boolean(claimId),
  });

  if (isLoading) return <SkeletonBlock className="h-72 w-full" />;
  if (error || !data) return <ErrorState message={(error as Error)?.message || 'Pickup pass unavailable'} onRetry={() => void refetch()} />;

  return (
    <div className="max-w-lg mx-auto space-y-5">
      <GlassCard elevated className="text-center space-y-4">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/35 text-emerald-300 text-xs font-semibold">
          <ShieldCheck className="h-4 w-4" /> One-Time Secure Return Pass
        </div>
        <h1 className="text-2xl font-bold">Authorized Pickup Token</h1>
        <p className="text-xs text-slate-400">Location: {data.custody_location}</p>

        {data.is_used ? (
          <div className="p-4 rounded-2xl bg-emerald-500/15 border border-emerald-400/35 text-emerald-200 text-sm">
            This pickup pass has already been redeemed and the item has been marked returned.
          </div>
        ) : (
          <>
            {data.qr_image_data_url && (
              <div className="bg-white p-4 rounded-2xl inline-block mx-auto">
                <img src={data.qr_image_data_url} alt="Single-use pickup QR code" className="h-52 w-52" />
              </div>
            )}
            <div className="p-3 rounded-xl bg-white/5 border border-white/15">
              <p className="text-[11px] uppercase tracking-wider text-slate-400">Manual Pickup Code</p>
              <p className="text-2xl font-mono font-bold tracking-widest text-cyan-300 mt-1">{data.short_code}</p>
            </div>
            {data.qr_payload && (
              <div className="p-2.5 rounded-xl bg-slate-900/80 border border-white/10 text-[10px] font-mono break-all text-slate-400">
                QR Payload: {data.qr_payload}
              </div>
            )}
            <p className="text-xs text-amber-300">
              Expires at: {new Date(data.expires_at).toLocaleString()} • Single-use only (contains zero PII).
            </p>
          </>
        )}
      </GlassCard>
    </div>
  );
};

export const NotificationsPage: React.FC = () => {
  const qc = useQueryClient();
  const { data: items = [], isLoading } = useQuery({
    queryKey: ['notifications-all'],
    queryFn: () => apiFetch<NotificationItem[]>('/notifications'),
  });

  const markRead = useMutation({
    mutationFn: (id: string) => apiFetch(`/notifications/${id}/read`, { method: 'PATCH' }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['notifications-all'] });
      void qc.invalidateQueries({ queryKey: ['notifications-unread-badge'] });
    },
  });

  const markAll = useMutation({
    mutationFn: () => apiFetch('/notifications/read-all', { method: 'POST' }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['notifications-all'] });
      void qc.invalidateQueries({ queryKey: ['notifications-unread-badge'] });
    },
  });

  if (isLoading) return <SkeletonBlock className="h-48 w-full" />;

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Bell className="h-6 w-6 text-cyan-400" /> Notifications
        </h1>
        {items.some((n) => !n.is_read) && (
          <button
            type="button"
            onClick={() => markAll.mutate()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/10 hover:bg-white/15"
          >
            <CheckCheck className="h-4 w-4" /> Mark All Read
          </button>
        )}
      </div>

      {items.length === 0 ? (
        <EmptyState title="All caught up" description="Match discoveries, claim updates, and handover alerts will appear here." />
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <GlassCard key={n.id} className={n.is_read ? 'opacity-70' : 'border-cyan-400/40'}>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="font-semibold text-sm">{n.title}</h2>
                  <p className="text-xs text-slate-300 mt-1">{n.message}</p>
                  <p className="text-[11px] text-slate-500 mt-1">{new Date(n.created_at).toLocaleString()}</p>
                </div>
                <div className="flex items-center gap-2">
                  {n.link_url && (
                    <Link to={n.link_url} className="text-xs text-cyan-400 hover:underline">Open</Link>
                  )}
                  {!n.is_read && (
                    <button
                      type="button"
                      onClick={() => markRead.mutate(n.id)}
                      className="text-xs px-2.5 py-1 rounded-lg bg-cyan-500/20 text-cyan-300"
                    >
                      Mark read
                    </button>
                  )}
                </div>
              </div>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const RecoveryHistoryPage: React.FC = () => {
  const { data: items = [], isLoading } = useQuery({
    queryKey: ['recovery-history'],
    queryFn: () =>
      apiFetch<Array<{ claim_id: string; item_name: string; category: string; desk_location: string; recovered_at: string }>>(
        '/recovery-history'
      ),
  });

  if (isLoading) return <SkeletonBlock className="h-48 w-full" />;

  return (
    <div className="max-w-3xl mx-auto space-y-4">
      <h1 className="text-2xl font-bold flex items-center gap-2">
        <History className="h-6 w-6 text-emerald-400" /> Recovery History
      </h1>
      {items.length === 0 ? (
        <EmptyState title="No completed handovers yet" description="Items securely returned to you will be archived here." />
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <GlassCard key={item.claim_id} className="flex items-center justify-between">
              <div>
                <h2 className="font-semibold">{item.item_name}</h2>
                <p className="text-xs text-slate-400">
                  Desk: {item.desk_location} • Recovered {new Date(item.recovered_at).toLocaleString()}
                </p>
              </div>
              <StatusBadge status="returned" />
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const ProfilePrivacyPage: React.FC = () => {
  const { user, refreshUser, logout } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [pref, setPref] = useState<'in_app' | 'email_only'>(user?.contact_preference || 'in_app');

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch('/users/me', {
        method: 'PATCH',
        body: JSON.stringify({ full_name: fullName, contact_preference: pref }),
      });
      await refreshUser();
      pushToast('Profile updated', 'success');
    } catch (err) {
      pushToast('Update failed', 'error', (err as Error).message);
    }
  };

  const handleDeleteRequest = async () => {
    if (!window.confirm('Request account deactivation and terminate active sessions?')) return;
    await apiFetch('/users/me/request-deletion', { method: 'POST' });
    await logout();
    pushToast('Deletion request recorded', 'info');
    navigate('/');
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <h1 className="text-2xl font-bold">Profile & Privacy Settings</h1>
      <GlassCard elevated>
        <form onSubmit={saveProfile} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Email</label>
            <input disabled value={user?.email || ''} className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/10 text-sm opacity-70" />
          </div>
          <div>
            <label htmlFor="prof-name" className="block text-xs font-semibold mb-1">Full Name</label>
            <input
              id="prof-name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm"
            />
          </div>
          <div>
            <label htmlFor="prof-pref" className="block text-xs font-semibold mb-1">Notification Channel</label>
            <select
              id="prof-pref"
              value={pref}
              onChange={(e) => setPref(e.target.value as 'in_app' | 'email_only')}
              className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm"
            >
              <option value="in_app">In-App Notifications</option>
              <option value="email_only">Email Notifications</option>
            </select>
          </div>
          <button type="submit" className="px-5 py-2.5 rounded-xl bg-cyan-400 text-slate-950 font-semibold text-sm">
            Save Changes
          </button>
        </form>
      </GlassCard>

      <GlassCard className="border-red-500/30 space-y-2">
        <h2 className="font-semibold text-red-300">Account Deletion Request</h2>
        <p className="text-xs text-slate-400">
          Deactivates your login and marks your account for privacy retention cleanup. Audit logs are retained in anonymized form for security compliance.
        </p>
        <button
          type="button"
          onClick={handleDeleteRequest}
          className="px-4 py-2 rounded-xl bg-red-500/20 hover:bg-red-500/30 border border-red-400/40 text-xs font-semibold text-red-200"
        >
          Request Account Deletion
        </button>
      </GlassCard>
    </div>
  );
};
