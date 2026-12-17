import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, ClipboardCheck, FileSearch, Lock, PlusCircle, Sparkles, Upload } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { useToast } from '../contexts/ToastContext';
import { AnalyticsOverview, CampusItem, FoundReport, LostReport, MatchItem } from '../types/api';
import { EmptyState, ErrorState, GlassCard, SkeletonBlock, StatCard, StatusBadge } from '../components/GlassUI';

export const CATEGORIES = [
  { value: 'mobile_phones', label: 'Mobile Phones' },
  { value: 'laptops', label: 'Laptops' },
  { value: 'wallets', label: 'Wallets' },
  { value: 'bags', label: 'Bags' },
  { value: 'keys', label: 'Keys' },
  { value: 'books', label: 'Books' },
  { value: 'electronics', label: 'Electronics' },
  { value: 'accessories', label: 'Accessories' },
  { value: 'identity_documents', label: 'Identity Documents' },
  { value: 'other_items', label: 'Other Items' },
];

export const PersonalDashboardPage: React.FC = () => {
  const { data: analytics, isLoading, error, refetch } = useQuery({
    queryKey: ['personal-analytics'],
    queryFn: () => apiFetch<AnalyticsOverview>('/analytics/overview'),
  });
  const { data: matches = [] } = useQuery({
    queryKey: ['dashboard-matches'],
    queryFn: () => apiFetch<MatchItem[]>('/matches?limit=5'),
  });

  if (isLoading) return <div className="space-y-4"><SkeletonBlock /><SkeletonBlock className="h-48 w-full" /></div>;
  if (error) return <ErrorState message={(error as Error).message} onRetry={() => void refetch()} />;

  const s = analytics?.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Personal Recovery Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Live status across your lost reports, AI match candidates, and ownership claims.
          </p>
        </div>
        <div className="flex gap-2.5">
          <Link
            to="/report-lost"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950"
          >
            <PlusCircle className="h-4 w-4" /> Report Lost
          </Link>
          <Link
            to="/report-found"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-semibold liquid-glass hover:border-cyan-400/40"
          >
            Report Found
          </Link>
        </div>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Active Lost Reports" value={s?.active_lost_reports ?? 0} icon={<FileSearch className="h-5 w-5" />} />
        <StatCard label="Top Match Candidates" value={matches.length} icon={<Sparkles className="h-5 w-5" />} />
        <StatCard label="Pending Claims" value={s?.pending_claims ?? 0} icon={<ClipboardCheck className="h-5 w-5" />} />
        <StatCard label="Approved Claims" value={s?.approved_claims ?? 0} icon={<Lock className="h-5 w-5" />} />
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent Candidate Matches</h2>
          <Link to="/matches" className="text-xs text-cyan-400 hover:underline">View all matches</Link>
        </div>
        {matches.length === 0 ? (
          <EmptyState
            title="No candidate matches yet"
            description="Submit a lost item report or wait for new found item submissions to trigger automatic AI matching."
            action={<Link to="/report-lost" className="px-4 py-2 rounded-xl bg-cyan-500 text-slate-950 text-xs font-semibold">Create Lost Report</Link>}
          />
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {matches.slice(0, 4).map((m) => (
              <GlassCard key={m.id} className="flex flex-col justify-between gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold text-base">{m.found_summary?.item_name || 'Found Item'}</p>
                    <p className="text-xs text-slate-400 mt-0.5">
                      For lost: {m.lost_summary?.item_name} • {m.found_summary?.zone_name}
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="text-lg font-bold text-cyan-400">{m.overall_score.toFixed(1)}%</span>
                    <div className="mt-1"><StatusBadge status={m.band} /></div>
                  </div>
                </div>
                <p className="text-xs text-slate-300 line-clamp-2">{m.explanation_text}</p>
                <div className="flex justify-end">
                  <Link to={`/matches/${m.id}`} className="text-xs font-semibold text-cyan-400 hover:underline">
                    Inspect AI Match Lens →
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

const lostSchema = z.object({
  campus_id: z.string().min(1, 'Campus is required'),
  zone_id: z.string().min(1, 'Zone is required'),
  category: z.string().min(1),
  item_name: z.string().min(2, 'Item name required'),
  public_description: z.string().min(10, 'Provide at least 10 characters of public-safe description'),
  colour: z.string().min(2, 'Colour is required'),
  brand: z.string().optional(),
  approx_lost_at: z.string().min(1, 'Approximate date/time required'),
  contact_preference: z.enum(['in_app', 'email_only']),
  private_identifying_details: z.string().optional(),
  consent_given: z.boolean().refine((v) => v === true, 'Consent is required'),
});

export const ReportLostItemPage: React.FC = () => {
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [imageFile, setImageFile] = useState<File | null>(null);

  const { data: campuses = [] } = useQuery({
    queryKey: ['campuses'],
    queryFn: () => apiFetch<CampusItem[]>('/campuses'),
  });

  const {
    register,
    watch,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof lostSchema>>({
    resolver: zodResolver(lostSchema),
    defaultValues: {
      category: 'bags',
      contact_preference: 'in_app',
      approx_lost_at: new Date().toISOString().slice(0, 16),
      consent_given: true,
    },
  });

  const selectedCampusId = watch('campus_id') || campuses[0]?.id || '';
  const selectedCampus = campuses.find((c) => c.id === selectedCampusId) || campuses[0];

  const onSubmit = async (vals: z.infer<typeof lostSchema>) => {
    try {
      const payload = {
        ...vals,
        campus_id: vals.campus_id || selectedCampus?.id,
        approx_lost_at: new Date(vals.approx_lost_at).toISOString(),
      };
      const created = await apiFetch<LostReport>('/lost-reports', {
        method: 'POST',
        body: JSON.stringify(payload),
      });

      if (imageFile) {
        const fd = new FormData();
        fd.append('file', imageFile);
        await apiFetch(`/lost-reports/${created.id}/image`, { method: 'POST', body: fd });
      }
      await qc.invalidateQueries({ queryKey: ['my-lost-reports'] });
      pushToast('Lost item reported', 'success', 'AI matching has evaluated available found items.');
      navigate(`/matches?lost_report_id=${created.id}`);
    } catch (err) {
      pushToast('Failed to submit report', 'error', err instanceof Error ? err.message : 'Error');
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Report a Lost Item</h1>
        <p className="text-sm text-slate-400">
          Public fields help AI matching discover candidates. Never enter Aadhaar, phone numbers, or secret ownership proof in public descriptions.
        </p>
      </div>

      <GlassCard className="border-amber-400/30 bg-amber-500/10 flex items-start gap-3">
        <AlertCircle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
        <p className="text-xs text-amber-200">
          Privacy Notice: Keep hidden stickers, serial suffixes, or secret pouch contents out of the public description so thieves cannot copy them.
        </p>
      </GlassCard>

      <GlassCard elevated>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="lost-campus" className="block text-xs font-semibold mb-1">Campus / Venue</label>
              <select
                id="lost-campus"
                {...register('campus_id')}
                defaultValue={selectedCampus?.id || ''}
                className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm"
              >
                <option value="">Select campus</option>
                {campuses.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
              {errors.campus_id && <p className="text-xs text-red-400 mt-1">{errors.campus_id.message}</p>}
            </div>

            <div>
              <label htmlFor="lost-zone" className="block text-xs font-semibold mb-1">Approximate Location Zone</label>
              <select
                id="lost-zone"
                {...register('zone_id')}
                className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm"
              >
                <option value="">Select zone</option>
                {selectedCampus?.zones.map((z) => (
                  <option key={z.id} value={z.id}>{z.name}</option>
                ))}
              </select>
              {errors.zone_id && <p className="text-xs text-red-400 mt-1">{errors.zone_id.message}</p>}
            </div>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="lost-cat" className="block text-xs font-semibold mb-1">Category</label>
              <select id="lost-cat" {...register('category')} className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm">
                {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="lost-colour" className="block text-xs font-semibold mb-1">Primary Colour</label>
              <input id="lost-colour" {...register('colour')} placeholder="e.g., Black" className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
              {errors.colour && <p className="text-xs text-red-400 mt-1">{errors.colour.message}</p>}
            </div>
            <div>
              <label htmlFor="lost-brand" className="block text-xs font-semibold mb-1">Brand (optional)</label>
              <input id="lost-brand" {...register('brand')} placeholder="e.g., Wildcraft" className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="lost-name" className="block text-xs font-semibold mb-1">Item Name</label>
              <input id="lost-name" {...register('item_name')} placeholder="e.g., Black Laptop Backpack" className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
              {errors.item_name && <p className="text-xs text-red-400 mt-1">{errors.item_name.message}</p>}
            </div>
            <div>
              <label htmlFor="lost-time" className="block text-xs font-semibold mb-1">Approximate Lost Date & Time</label>
              <input id="lost-time" type="datetime-local" {...register('approx_lost_at')} className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm" />
            </div>
          </div>

          <div>
            <label htmlFor="lost-desc" className="block text-xs font-semibold mb-1">Public-Safe Description (English / தமிழ்)</label>
            <textarea
              id="lost-desc"
              rows={3}
              {...register('public_description')}
              placeholder="Describe general appearance without revealing private proof..."
              className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm"
            />
            {errors.public_description && <p className="text-xs text-red-400 mt-1">{errors.public_description.message}</p>}
          </div>

          <div>
            <label htmlFor="lost-priv" className="block text-xs font-semibold mb-1">
              Optional Private Identifying Notes (Encrypted — Never Public)
            </label>
            <textarea
              id="lost-priv"
              rows={2}
              {...register('private_identifying_details')}
              placeholder="Encrypted notes for your own reference / custodian verification..."
              className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-violet-400/30 text-sm"
            />
          </div>

          <div>
            <label htmlFor="lost-img" className="block text-xs font-semibold mb-1">Optional Sanitized Photo (JPEG/PNG/WEBP, EXIF stripped)</label>
            <div className="flex items-center gap-3">
              <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 cursor-pointer text-xs font-medium">
                <Upload className="h-4 w-4 text-cyan-400" />
                <span>{imageFile ? imageFile.name : 'Choose Image'}</span>
                <input
                  id="lost-img"
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  className="sr-only"
                  onChange={(e) => setImageFile(e.target.files?.[0] || null)}
                />
              </label>
            </div>
          </div>

          <label className="flex items-start gap-2.5 text-xs text-slate-300">
            <input type="checkbox" {...register('consent_given')} className="mt-0.5 rounded" />
            <span>I consent to FindBack AI processing this report for privacy-preserving item matching and custody recovery.</span>
          </label>
          {errors.consent_given && <p className="text-xs text-red-400">{errors.consent_given.message}</p>}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-3 rounded-xl font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950 hover:opacity-95 disabled:opacity-60"
          >
            {isSubmitting ? 'Submitting & Running AI Match...' : 'Submit Lost Report'}
          </button>
        </form>
      </GlassCard>
    </div>
  );
};

const foundSchema = z.object({
  campus_id: z.string().min(1, 'Campus is required'),
  zone_id: z.string().min(1, 'Zone is required'),
  category: z.string().min(1),
  item_name: z.string().min(2, 'Item name is required'),
  public_description: z.string().min(10, 'Provide at least 10 characters'),
  colour: z.string().min(2, 'Colour is required'),
  brand: z.string().optional(),
  approx_found_at: z.string().min(1),
  desk_location: z.string().min(2),
  unique_characteristic: z.string().optional(),
  internal_feature: z.string().optional(),
  visible_marking: z.string().optional(),
});

export const ReportFoundItemPage: React.FC = () => {
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [imageFile, setImageFile] = useState<File | null>(null);

  const { data: campuses = [] } = useQuery({
    queryKey: ['campuses'],
    queryFn: () => apiFetch<CampusItem[]>('/campuses'),
  });

  const {
    register,
    watch,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof foundSchema>>({
    resolver: zodResolver(foundSchema),
    defaultValues: {
      category: 'bags',
      approx_found_at: new Date().toISOString().slice(0, 16),
      desk_location: 'Main Security Desk',
    },
  });

  const selectedCampusId = watch('campus_id') || campuses[0]?.id || '';
  const selectedCampus = campuses.find((c) => c.id === selectedCampusId) || campuses[0];

  const onSubmit = async (vals: z.infer<typeof foundSchema>) => {
    try {
      const privateDetails: Record<string, string> = {};
      if (vals.unique_characteristic?.trim()) privateDetails.unique_characteristic = vals.unique_characteristic.trim();
      if (vals.internal_feature?.trim()) privateDetails.internal_feature = vals.internal_feature.trim();
      if (vals.visible_marking?.trim()) privateDetails.visible_marking = vals.visible_marking.trim();

      const created = await apiFetch<FoundReport>('/found-reports', {
        method: 'POST',
        body: JSON.stringify({
          campus_id: vals.campus_id || selectedCampus?.id,
          zone_id: vals.zone_id,
          category: vals.category,
          item_name: vals.item_name,
          public_description: vals.public_description,
          colour: vals.colour,
          brand: vals.brand,
          approx_found_at: new Date(vals.approx_found_at).toISOString(),
          desk_location: vals.desk_location,
          private_distinguishing_details: privateDetails,
        }),
      });

      if (imageFile) {
        const fd = new FormData();
        fd.append('file', imageFile);
        await apiFetch(`/found-reports/${created.id}/image`, { method: 'POST', body: fd });
      }
      pushToast('Found item logged', 'success', 'Blind Proof Vault details encrypted and matching evaluated.');
      navigate('/my-reports');
    } catch (err) {
      pushToast('Failed to submit found item', 'error', err instanceof Error ? err.message : 'Error');
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Report a Found Item</h1>
        <p className="text-sm text-slate-400">
          Separate public-safe item traits from concealed ownership proof stored in the Blind Proof Vault.
        </p>
      </div>

      <GlassCard elevated>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="found-campus" className="block text-xs font-semibold mb-1">Campus / Venue</label>
              <select id="found-campus" {...register('campus_id')} className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm">
                <option value="">Select campus</option>
                {campuses.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="found-zone" className="block text-xs font-semibold mb-1">Found Zone</label>
              <select id="found-zone" {...register('zone_id')} className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm">
                <option value="">Select zone</option>
                {selectedCampus?.zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
              </select>
              {errors.zone_id && <p className="text-xs text-red-400 mt-1">{errors.zone_id.message}</p>}
            </div>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="found-cat" className="block text-xs font-semibold mb-1">Category</label>
              <select id="found-cat" {...register('category')} className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm">
                {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="found-colour" className="block text-xs font-semibold mb-1">Colour</label>
              <input id="found-colour" {...register('colour')} placeholder="Black" className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
            </div>
            <div>
              <label htmlFor="found-brand" className="block text-xs font-semibold mb-1">Brand (optional)</label>
              <input id="found-brand" {...register('brand')} placeholder="Wildcraft" className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
            </div>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="found-name" className="block text-xs font-semibold mb-1">Item Name</label>
              <input id="found-name" {...register('item_name')} placeholder="Black Laptop Backpack" className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
            </div>
            <div>
              <label htmlFor="found-time" className="block text-xs font-semibold mb-1">Found Date & Time</label>
              <input id="found-time" type="datetime-local" {...register('approx_found_at')} className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm" />
            </div>
            <div>
              <label htmlFor="found-desk" className="block text-xs font-semibold mb-1">Custody Security Desk</label>
              <input id="found-desk" {...register('desk_location')} className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
            </div>
          </div>

          <div>
            <label htmlFor="found-desc" className="block text-xs font-semibold mb-1">Public-Safe Description (NO secret details)</label>
            <textarea id="found-desc" rows={2} {...register('public_description')} className="w-full px-3 py-2.5 rounded-xl bg-white/5 border border-white/15 text-sm" />
            {errors.public_description && <p className="text-xs text-red-400 mt-1">{errors.public_description.message}</p>}
          </div>

          <div className="p-4 rounded-2xl bg-violet-500/10 border border-violet-400/30 space-y-3">
            <div className="flex items-center gap-2 text-violet-300 text-xs font-semibold">
              <Lock className="h-4 w-4" /> Blind Proof Vault — Concealed Distinguishing Characteristics (Custodian-Only)
            </div>
            <input {...register('unique_characteristic')} placeholder="Hidden sticker, keychain, or engraving..." className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs" />
            <input {...register('internal_feature')} placeholder="Interior pocket contents or distinct lining..." className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs" />
            <input {...register('visible_marking')} placeholder="Small scratch, repair, or partial serial suffix..." className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs" />
          </div>

          <div>
            <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/10 hover:bg-white/15 border border-white/15 cursor-pointer text-xs font-medium">
              <Upload className="h-4 w-4 text-cyan-400" />
              <span>{imageFile ? imageFile.name : 'Upload Public-Safe Photo (optional)'}</span>
              <input type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" onChange={(e) => setImageFile(e.target.files?.[0] || null)} />
            </label>
          </div>

          <button type="submit" disabled={isSubmitting} className="w-full py-3 rounded-xl font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950">
            {isSubmitting ? 'Encrypting & Logging...' : 'Submit Found Report'}
          </button>
        </form>
      </GlassCard>
    </div>
  );
};

export const MyReportsPage: React.FC = () => {
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const { data: lostReports = [], isLoading: loadingLost } = useQuery({
    queryKey: ['my-lost-reports'],
    queryFn: () => apiFetch<LostReport[]>('/lost-reports?mine_only=true'),
  });
  const { data: foundReports = [], isLoading: loadingFound } = useQuery({
    queryKey: ['my-found-reports'],
    queryFn: () => apiFetch<FoundReport[]>('/found-reports?mine_only=true'),
  });

  const withdrawMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/lost-reports/${id}`, { method: 'PATCH', body: JSON.stringify({ status: 'withdrawn' }) }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['my-lost-reports'] });
      pushToast('Report withdrawn', 'info');
    },
  });

  if (loadingLost || loadingFound) return <SkeletonBlock className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">My Lost & Found Reports</h1>

      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Lost Reports ({lostReports.length})</h2>
        {lostReports.length === 0 ? (
          <EmptyState title="No lost reports" description="You have not filed any lost item reports." />
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {lostReports.map((r) => (
              <GlassCard key={r.id} className="space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold">{r.item_name}</h3>
                    <p className="text-xs text-slate-400">{r.campus_name} • {r.zone_name}</p>
                  </div>
                  <StatusBadge status={r.status} />
                </div>
                <p className="text-xs text-slate-300">{r.public_description}</p>
                {r.image_url && <img src={r.image_url} alt={r.item_name} className="h-28 w-28 object-cover rounded-xl border border-white/15" />}
                <div className="flex items-center justify-between pt-2 border-t border-white/10">
                  <Link to={`/matches?lost_report_id=${r.id}`} className="text-xs font-semibold text-cyan-400 hover:underline">
                    View Potential Matches →
                  </Link>
                  {r.status !== 'withdrawn' && r.status !== 'recovered' && (
                    <button
                      type="button"
                      onClick={() => withdrawMut.mutate(r.id)}
                      className="text-xs text-slate-400 hover:text-red-400"
                    >
                      Withdraw
                    </button>
                  )}
                </div>
              </GlassCard>
            ))}
          </div>
        )}
      </div>

      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Found Reports Submitted by You ({foundReports.length})</h2>
        {foundReports.length === 0 ? (
          <EmptyState title="No found reports" description="Items you report finding on campus will appear here." />
        ) : (
          <div className="grid md:grid-cols-2 gap-4">
            {foundReports.map((r) => (
              <GlassCard key={r.id} className="space-y-2">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-semibold">{r.item_name}</h3>
                    <p className="text-xs text-slate-400">{r.desk_location} • {r.zone_name}</p>
                  </div>
                  <StatusBadge status={r.custody_status} />
                </div>
                <p className="text-xs text-slate-300">{r.public_description}</p>
              </GlassCard>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
