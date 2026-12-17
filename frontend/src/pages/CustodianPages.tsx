import React, { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { CheckCircle2, ClipboardCheck, Lock, PackageCheck, QrCode, ShieldAlert } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { useToast } from '../contexts/ToastContext';
import { AnalyticsOverview, CustodianClaimDetail, FoundReport, FraudAssessment, OwnershipClaim } from '../types/api';
import { EmptyState, ErrorState, GlassCard, SkeletonBlock, StatCard, StatusBadge } from '../components/GlassUI';

export const CustodianDashboardPage: React.FC = () => {
  const { data: analytics, isLoading } = useQuery({
    queryKey: ['custodian-analytics'],
    queryFn: () => apiFetch<AnalyticsOverview>('/analytics/overview'),
  });
  const { data: pendingClaims = [] } = useQuery({
    queryKey: ['custodian-pending-claims'],
    queryFn: () => apiFetch<OwnershipClaim[]>('/custodian/claims?status_filter=pending_review'),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;
  const s = analytics?.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Authorized Custodian Desk</h1>
          <p className="text-sm text-slate-400">Campus-scoped physical custody, Blind Proof Vault review, and secure handovers.</p>
        </div>
        <Link to="/custodian/handover" className="px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950 font-semibold text-sm">
          Verify Pickup Token
        </Link>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Found Inventory" value={s?.total_found_reports ?? 0} icon={<PackageCheck className="h-5 w-5" />} />
        <StatCard label="Pending Claims" value={s?.pending_claims ?? 0} icon={<ClipboardCheck className="h-5 w-5" />} />
        <StatCard label="Flagged Risk Claims" value={s?.flagged_claims ?? 0} icon={<ShieldAlert className="h-5 w-5" />} />
        <StatCard label="Returned Items" value={s?.recovered_items ?? 0} sublabel={`Rate: ${s?.recovery_rate_percent ?? 0}%`} icon={<CheckCircle2 className="h-5 w-5" />} />
      </div>

      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Pending Ownership Claims ({pendingClaims.length})</h2>
        {pendingClaims.length === 0 ? (
          <EmptyState title="No pending claims" description="All submitted ownership claims in your campus scope have been reviewed." />
        ) : (
          <div className="space-y-3">
            {pendingClaims.map((c) => (
              <GlassCard key={c.id} className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="font-semibold">{c.found_summary?.item_name}</h3>
                  <p className="text-xs text-slate-400">Desk: {c.found_summary?.desk_location}</p>
                </div>
                <div className="flex items-center gap-2.5">
                  {c.risk_level && <StatusBadge status={c.risk_level} />}
                  <Link
                    to={`/custodian/claims/${c.id}`}
                    className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-cyan-500/20 border border-cyan-400/35 text-cyan-200"
                  >
                    Inspect Blind Proof Vault
                  </Link>
                </div>
              </GlassCard>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export const CustodianInventoryPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const [statusFilter, setStatusFilter] = useState('');

  const { data: items = [], isLoading } = useQuery({
    queryKey: ['custodian-inventory', statusFilter],
    queryFn: () => apiFetch<FoundReport[]>(`/custodian/inventory${statusFilter ? `?custody_status=${statusFilter}` : ''}`),
  });

  const confirmMut = useMutation({
    mutationFn: (id: string) => apiFetch(`/custodian/found-items/${id}/confirm-custody`, { method: 'POST' }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['custodian-inventory'] });
      pushToast('Physical custody confirmed', 'success');
    },
    onError: (err) => pushToast('Error', 'error', (err as Error).message),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Found Item Inventory</h1>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-xl bg-slate-900 border border-white/15 text-xs"
        >
          <option value="">All Custody Statuses</option>
          <option value="reported">Reported</option>
          <option value="in_custodian_possession">In Custodian Possession</option>
          <option value="claim_under_review">Claim Under Review</option>
          <option value="reserved_for_approved_claimant">Reserved for Approved Claimant</option>
          <option value="returned">Returned</option>
        </select>
      </div>

      {items.length === 0 ? (
        <EmptyState title="No items in inventory" description="Found items within your campus scope will appear here." />
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {items.map((item) => (
            <GlassCard key={item.id} className="space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="font-semibold">{item.item_name}</h2>
                  <p className="text-xs text-slate-400">{item.zone_name} • {item.desk_location}</p>
                </div>
                <StatusBadge status={item.custody_status} />
              </div>
              <p className="text-xs text-slate-300">{item.public_description}</p>
              {['reported', 'awaiting_custody'].includes(item.custody_status) && (
                <button
                  type="button"
                  onClick={() => confirmMut.mutate(item.id)}
                  className="px-3.5 py-2 rounded-xl bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-400/35 text-xs font-semibold text-cyan-200"
                >
                  Confirm Physical Possession
                </button>
              )}
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const CustodianPendingClaimsPage: React.FC = () => {
  const { data: claims = [], isLoading } = useQuery({
    queryKey: ['custodian-all-claims'],
    queryFn: () => apiFetch<OwnershipClaim[]>('/custodian/claims'),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Ownership Claims Queue</h1>
      {claims.length === 0 ? (
        <EmptyState title="No claims recorded" description="Claims submitted for items in your campus will appear here." />
      ) : (
        <div className="space-y-3">
          {claims.map((c) => (
            <GlassCard key={c.id} className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold">{c.found_summary?.item_name}</h2>
                <p className="text-xs text-slate-400">
                  Submitted {new Date(c.created_at).toLocaleString()} • {c.found_summary?.desk_location}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={c.status} />
                {c.risk_level && <StatusBadge status={c.risk_level} />}
                <Link
                  to={`/custodian/claims/${c.id}`}
                  className="px-3.5 py-2 rounded-xl text-xs font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950"
                >
                  Review Evidence
                </Link>
              </div>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const PrivateEvidenceReviewPage: React.FC = () => {
  const { claimId } = useParams<{ claimId: string }>();
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const [reason, setReason] = useState('');
  const [promptMsg, setPromptMsg] = useState('');
  const [issuedCode, setIssuedCode] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['custodian-claim-detail', claimId],
    queryFn: () => apiFetch<CustodianClaimDetail>(`/custodian/claims/${claimId}`),
    enabled: Boolean(claimId),
  });

  const decideMut = useMutation({
    mutationFn: (decision: 'approved' | 'rejected' | 'additional_evidence_requested') =>
      apiFetch<{ status: string; handover?: { short_code: string } }>(`/custodian/claims/${claimId}/decision`, {
        method: 'POST',
        body: JSON.stringify({
          decision,
          reason: reason || `Custodian decision: ${decision}`,
          additional_info_prompt: promptMsg || undefined,
        }),
      }),
    onSuccess: (res) => {
      void qc.invalidateQueries({ queryKey: ['custodian-claim-detail', claimId] });
      void qc.invalidateQueries({ queryKey: ['custodian-all-claims'] });
      if (res.handover?.short_code) {
        setIssuedCode(res.handover.short_code);
      }
      pushToast(`Claim ${res.status}`, 'success');
    },
    onError: (err) => pushToast('Decision error', 'error', (err as Error).message),
  });

  if (isLoading) return <SkeletonBlock className="h-96 w-full" />;
  if (error || !data) return <ErrorState message={(error as Error)?.message || 'Claim unavailable'} onRetry={() => void refetch()} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-xs font-semibold text-violet-400 flex items-center gap-1.5">
            <Lock className="h-3.5 w-3.5" /> Blind Proof Vault — Authorized Custodian View
          </span>
          <h1 className="text-2xl font-bold mt-1">{data.found_item.item_name}</h1>
          <p className="text-xs text-slate-400">
            Claimant: {data.claimant_name} ({data.claimant_email})
          </p>
        </div>
        <StatusBadge status={data.claim.status} />
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <GlassCard elevated className="space-y-3 border-violet-400/35">
          <h2 className="font-semibold text-sm text-violet-300">Finder Concealed Evidence (Ground Truth)</h2>
          {Object.keys(data.hidden_found_evidence).length === 0 ? (
            <p className="text-xs text-slate-400">No concealed evidence recorded by finder.</p>
          ) : (
            <dl className="space-y-2 text-xs">
              {Object.entries(data.hidden_found_evidence).map(([k, v]) => (
                <div key={k} className="p-2.5 rounded-xl bg-white/5 border border-white/10">
                  <dt className="font-semibold capitalize text-slate-300">{k.replace(/_/g, ' ')}</dt>
                  <dd className="text-white mt-0.5">{v}</dd>
                </div>
              ))}
            </dl>
          )}
        </GlassCard>

        <GlassCard elevated className="space-y-3 border-cyan-400/35">
          <h2 className="font-semibold text-sm text-cyan-300">Claimant Private Answers</h2>
          {data.verification_attempts.map((att) => (
            <div key={att.attempt_number} className="p-3 rounded-xl bg-white/5 border border-white/10 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold">Attempt #{att.attempt_number}</span>
                {att.comparison_score_internal !== null && (
                  <span className="px-2 py-0.5 rounded-full bg-cyan-500/20 text-cyan-300 font-mono">
                    Support Score: {att.comparison_score_internal.toFixed(1)}%
                  </span>
                )}
              </div>
              {Object.entries(att.answers).map(([k, v]) => (
                <p key={k}><span className="text-slate-400">{k}:</span> {v}</p>
              ))}
              {att.comparison_notes_internal && (
                <p className="text-[11px] text-slate-400 italic">{att.comparison_notes_internal}</p>
              )}
            </div>
          ))}
        </GlassCard>
      </div>

      {data.fraud_assessment && (
        <GlassCard className="space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-amber-400" /> Claim Risk Guard Assessment
            </h2>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sm font-bold">{data.fraud_assessment.risk_score}/100</span>
              <StatusBadge status={data.fraud_assessment.risk_level} />
            </div>
          </div>
          <p className="text-xs text-slate-300">{data.fraud_assessment.explanation}</p>
          {data.fraud_assessment.triggered_rules_json.length > 0 && (
            <div className="grid sm:grid-cols-2 gap-2 pt-2">
              {data.fraud_assessment.triggered_rules_json.map((r) => (
                <div key={r.rule_code} className="p-2.5 rounded-xl bg-amber-500/10 border border-amber-400/25 text-xs">
                  <span className="font-mono font-bold text-amber-300">{r.rule_code} (+{r.weight})</span>
                  <p className="text-slate-300 mt-0.5">{r.detail}</p>
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      )}

      {issuedCode && (
        <GlassCard className="border-emerald-400/40 bg-emerald-500/10">
          <p className="text-sm font-semibold text-emerald-200">
            Claim Approved! Handover token issued (claimant can view QR in their pickup pass). Reference Short Code: <span className="font-mono">{issuedCode}</span>
          </p>
        </GlassCard>
      )}

      {['pending_review', 'additional_evidence_requested'].includes(data.claim.status) && (
        <GlassCard elevated className="space-y-3">
          <h2 className="font-semibold text-sm">Custodian Decision</h2>
          <textarea
            rows={2}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Mandatory audit reason for approving, rejecting, or requesting extra verification..."
            className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-sm"
          />
          <input
            value={promptMsg}
            onChange={(e) => setPromptMsg(e.target.value)}
            placeholder="Optional prompt if requesting additional evidence..."
            className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs"
          />
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              disabled={reason.trim().length < 5 || decideMut.isPending}
              onClick={() => decideMut.mutate('approved')}
              className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-xs disabled:opacity-50"
            >
              Approve Claim & Issue QR Pass
            </button>
            <button
              type="button"
              disabled={reason.trim().length < 5 || decideMut.isPending}
              onClick={() => decideMut.mutate('additional_evidence_requested')}
              className="px-4 py-2 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/40 text-amber-200 font-semibold text-xs disabled:opacity-50"
            >
              Request Additional Evidence
            </button>
            <button
              type="button"
              disabled={reason.trim().length < 5 || decideMut.isPending}
              onClick={() => decideMut.mutate('rejected')}
              className="px-4 py-2 rounded-xl bg-red-500/20 hover:bg-red-500/30 border border-red-400/40 text-red-200 font-semibold text-xs disabled:opacity-50"
            >
              Reject Claim
            </button>
          </div>
        </GlassCard>
      )}
    </div>
  );
};

export const FraudRiskReviewPage: React.FC = () => {
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['fraud-assessments'],
    queryFn: () => apiFetch<FraudAssessment[]>('/fraud-assessments'),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold">Claim Risk Guard — Fraud Assessments</h1>
      {rows.length === 0 ? (
        <EmptyState title="No assessments yet" description="Risk assessments appear automatically whenever ownership claims are submitted." />
      ) : (
        <div className="space-y-3">
          {rows.map((fa) => (
            <GlassCard key={fa.id} className="space-y-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-bold text-sm">Risk Score: {fa.risk_score}/100</span>
                  <StatusBadge status={fa.risk_level} />
                </div>
                <Link to={`/custodian/claims/${fa.claim_id}`} className="text-xs text-cyan-400 hover:underline">
                  Inspect Claim →
                </Link>
              </div>
              <p className="text-xs text-slate-300">{fa.explanation}</p>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const SecureHandoverPage: React.FC = () => {
  const { pushToast } = useToast();
  const [codeOrToken, setCodeOrToken] = useState('');
  const [notes, setNotes] = useState('');
  const [result, setResult] = useState<{ item_name: string; handed_over_at: string; audit_event_hash: string } | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrMsg(null);
    setResult(null);
    try {
      const res = await apiFetch<{ item_name: string; handed_over_at: string; audit_event_hash: string }>('/handover/verify', {
        method: 'POST',
        body: JSON.stringify({ code_or_token: codeOrToken, notes: notes || undefined }),
      });
      setResult(res);
      pushToast('Handover completed', 'success', `${res.item_name} marked returned.`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Verification failed';
      setErrMsg(msg);
      pushToast('Handover rejected', 'error', msg);
    }
  };

  return (
    <div className="max-w-xl mx-auto space-y-5">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <QrCode className="h-6 w-6 text-cyan-400" /> Secure Handover Verification
        </h1>
        <p className="text-sm text-slate-400">
          Enter the claimant&apos;s manual pickup code (FB-XXXX-XXXX) or paste scanned QR payload to complete atomic release.
        </p>
      </div>

      <GlassCard elevated>
        <form onSubmit={handleVerify} className="space-y-4">
          <div>
            <label htmlFor="handover-code" className="block text-xs font-semibold mb-1">Pickup Code or Scanned QR Payload</label>
            <input
              id="handover-code"
              required
              value={codeOrToken}
              onChange={(e) => setCodeOrToken(e.target.value)}
              placeholder="FB-XXXX-XXXX or FINDBACK:PICKUP:..."
              className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 font-mono text-sm"
            />
          </div>
          <div>
            <label htmlFor="handover-notes" className="block text-xs font-semibold mb-1">Desk Handover Notes (optional)</label>
            <input
              id="handover-notes"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Verified student ID card at desk"
              className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm"
            />
          </div>
          <button
            type="submit"
            className="w-full py-3 rounded-xl font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950"
          >
            Verify Token & Complete Release
          </button>
        </form>
      </GlassCard>

      {errMsg && <ErrorState message={errMsg} />}
      {result && (
        <GlassCard className="border-emerald-400/40 bg-emerald-500/10 space-y-1">
          <p className="font-semibold text-emerald-200">Item Released: {result.item_name}</p>
          <p className="text-xs text-emerald-300">Timestamp: {new Date(result.handed_over_at).toLocaleString()}</p>
          <p className="text-[11px] font-mono text-slate-300 break-all">Audit Hash: {result.audit_event_hash}</p>
        </GlassCard>
      )}
    </div>
  );
};

export const CustodianAuditHistoryPage: React.FC = () => {
  const { data: events = [], isLoading } = useQuery({
    queryKey: ['custodian-handover-history'],
    queryFn: () =>
      apiFetch<Array<{ id: string; event_type: string; success: boolean; reason: string; event_hash: string; created_at: string }>>(
        '/custodian/history'
      ),
  });

  if (isLoading) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Tamper-Evident Handover Audit Trail</h1>
      {events.length === 0 ? (
        <EmptyState title="No handover events yet" description="Issued, verified, and rejected handover events are recorded in a SHA-256 hash chain." />
      ) : (
        <div className="space-y-3">
          {events.map((ev) => (
            <GlassCard key={ev.id} className="space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">{ev.event_type}</span>
                <StatusBadge status={ev.success ? 'approved' : 'rejected'} />
              </div>
              <p className="text-xs text-slate-300">{ev.reason}</p>
              <p className="text-[10px] font-mono text-slate-400 break-all">
                SHA-256 Chain Hash: {ev.event_hash} • {new Date(ev.created_at).toLocaleString()}
              </p>
            </GlassCard>
          ))}
        </div>
      )}
    </div>
  );
};

export const AnalyticsPage: React.FC = () => {
  const [includeDemo, setIncludeDemo] = useState(true);
  const { data, isLoading, error } = useQuery({
    queryKey: ['analytics-overview', includeDemo],
    queryFn: () => apiFetch<AnalyticsOverview>(`/analytics/overview?include_demo=${includeDemo}`),
  });

  if (isLoading) return <SkeletonBlock className="h-80 w-full" />;
  if (error || !data) return <ErrorState message={(error as Error)?.message || 'Analytics unavailable'} />;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Real-Time Recovery Analytics</h1>
          <p className="text-xs text-slate-400">
            Computed directly from PostgreSQL/SQLAlchemy database aggregations. Production records: {s.production_lost_count} • Demo records: {s.demo_lost_count}
          </p>
        </div>
        <label className="inline-flex items-center gap-2 text-xs liquid-glass px-3 py-2 rounded-xl cursor-pointer">
          <input type="checkbox" checked={includeDemo} onChange={(e) => setIncludeDemo(e.target.checked)} />
          Include Synthetic Demo Records
        </label>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Recovery Rate" value={`${s.recovery_rate_percent}%`} sublabel={`Denominator: ${s.recovery_rate_denominator} found items`} />
        <StatCard label="Median Recovery Time" value={s.median_recovery_hours !== null ? `${s.median_recovery_hours}h` : 'Insufficient data'} />
        <StatCard label="Median Review Time" value={s.median_custodian_review_hours !== null ? `${s.median_custodian_review_hours}h` : 'Insufficient data'} />
        <StatCard label="Flagged Claims" value={s.flagged_claims} />
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <GlassCard>
          <h2 className="font-semibold text-sm mb-3">Reports by Category</h2>
          {data.category_breakdown.length === 0 ? (
            <p className="text-xs text-slate-400 py-10 text-center">Insufficient category data.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.category_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                  <XAxis dataKey="category" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderRadius: 12 }} />
                  <Bar dataKey="lost" fill="#8B5CF6" name="Lost" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="found" fill="#22D3EE" name="Found" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </GlassCard>

        <GlassCard>
          <h2 className="font-semibold text-sm mb-3">AI Match Score Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.match_score_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                <XAxis dataKey="band" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderRadius: 12 }} />
                <Bar dataKey="count" fill="#22C55E" name="Matches" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>
    </div>
  );
};
