import React, { Suspense, lazy, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  CheckCircle2,
  EyeOff,
  HelpCircle,
  Lock,
  QrCode,
  Search,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { apiFetch, ApiError } from '../lib/api';
import { GlassCard, SkeletonBlock } from '../components/GlassUI';

const Hero3DScene = lazy(() => import('../components/Hero3DScene'));

export const LandingPage: React.FC = () => {
  const { user } = useAuth();
  return (
    <div className="space-y-12 pb-12">
      <section className="grid lg:grid-cols-2 gap-8 items-center pt-4">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="space-y-5"
        >
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-cyan-500/15 border border-cyan-400/35 text-cyan-300">
            <Sparkles className="h-3.5 w-3.5" /> Adaptics 2026 • Privacy-Preserving Recovery
          </span>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-tight">
            Find what you lost.{' '}
            <span className="text-transparent bg-clip-text bg-gradient-to-r from-cyan-400 to-violet-400">
              Prove what you own.
            </span>{' '}
            Protect what is private.
          </h1>
          <p className="text-base text-slate-600 dark:text-slate-300 max-w-xl leading-relaxed">
            FindBack AI separates intelligent item discovery from human-verified ownership proof.
            Concealed distinguishing features stay sealed inside an encrypted Blind Proof Vault—never leaked in search results.
          </p>
          <div className="flex flex-wrap gap-3 pt-1">
            <Link
              to={user ? '/report-lost' : '/register'}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950 shadow-glow hover:opacity-95 transition"
            >
              {user ? 'Report Lost Item' : 'Start Free Recovery'} <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to={user ? '/dashboard' : '/login'}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl font-semibold liquid-glass hover:border-cyan-400/40 transition"
            >
              {user ? 'Open Dashboard' : 'Demo & Sign In'}
            </Link>
          </div>
        </motion.div>

        <Suspense fallback={<SkeletonBlock className="h-80 w-full rounded-3xl" />}>
          <Hero3DScene />
        </Suspense>
      </section>

      <section className="grid md:grid-cols-3 gap-5">
        <GlassCard elevated>
          <Search className="h-6 w-6 text-cyan-400 mb-3" />
          <h2 className="text-lg font-bold">Stage 1: Explainable Match Lens</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300 mt-1.5">
            Real TF-IDF cosine similarity, perceptual image hashing, HSV colour histograms, campus zone adjacency, and temporal scoring—with every signal weight explained.
          </p>
        </GlassCard>
        <GlassCard elevated>
          <Lock className="h-6 w-6 text-violet-400 mb-3" />
          <h2 className="text-lg font-bold">Stage 2: Blind Proof Vault</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300 mt-1.5">
            Finder-recorded distinguishing traits are encrypted at rest and hidden from claimants. A high AI score never authorizes release without custodian verification.
          </p>
        </GlassCard>
        <GlassCard elevated>
          <QrCode className="h-6 w-6 text-emerald-400 mb-3" />
          <h2 className="text-lg font-bold">One-Time Secure Return</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300 mt-1.5">
            Approved claims receive a single-use, expiring QR pickup pass backed by HMAC digests, campus-scoped custodian validation, and a hash-chained audit trail.
          </p>
        </GlassCard>
      </section>
    </div>
  );
};

export const HowItWorksPage: React.FC = () => {
  const steps = [
    { step: '01', title: 'Report Public-Safe Attributes', desc: 'Lost or found items capture category, colour, brand, approximate zone, and sanitized photos (EXIF stripped).' },
    { step: '02', title: 'Seal Concealed Proof', desc: 'Finders optionally record hidden traits (stickers, serial suffix, internal items) encrypted in the Blind Proof Vault.' },
    { step: '03', title: 'Inspect AI Match Lens', desc: 'Our multi-signal engine ranks candidates 0–100 with transparent weights and redistributes missing signals.' },
    { step: '04', title: 'Submit Private Ownership Claim', desc: 'Claimants answer non-leaking verification prompts; Claim Risk Guard checks deterministic anti-fraud rules.' },
    { step: '05', title: 'Custodian Review & Secure Handover', desc: 'Authorized campus custodians compare encrypted evidence, approve one claim, and verify the single-use QR pass.' },
  ];
  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <h1 className="text-3xl font-bold">How Dual-Stage Recovery Works</h1>
      <div className="space-y-4">
        {steps.map((s) => (
          <GlassCard key={s.step} className="flex items-start gap-4">
            <span className="px-3 py-1.5 rounded-xl bg-cyan-500/20 border border-cyan-400/35 text-cyan-300 font-mono font-bold text-sm">
              {s.step}
            </span>
            <div>
              <h2 className="text-lg font-semibold">{s.title}</h2>
              <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">{s.desc}</p>
            </div>
          </GlassCard>
        ))}
      </div>
    </div>
  );
};

export const PrivacySecurityPage: React.FC = () => (
  <div className="space-y-6 max-w-4xl mx-auto">
    <h1 className="text-3xl font-bold">Privacy & Security Architecture</h1>
    <div className="grid sm:grid-cols-2 gap-5">
      <GlassCard>
        <EyeOff className="h-6 w-6 text-cyan-400 mb-2" />
        <h2 className="font-semibold text-lg">Zero Hidden-Evidence Leakage</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">
          Private identifying details are encrypted using Fernet (AES-128-CBC + HMAC-SHA256) and never serialized in public APIs, search payloads, or frontend bundles.
        </p>
      </GlassCard>
      <GlassCard>
        <ShieldCheck className="h-6 w-6 text-emerald-400 mb-2" />
        <h2 className="font-semibold text-lg">OWASP-Aligned Defense in Depth</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">
          Argon2id password hashing, HttpOnly session cookies, CSRF double-submit verification, EXIF stripping, decompression bomb protection, and campus-scoped RBAC.
        </p>
      </GlassCard>
      <GlassCard className="sm:col-span-2">
        <h2 className="font-semibold text-lg">Ethical AI & Data Minimization</h2>
        <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">
          We never collect Aadhaar numbers or protected personal attributes. Fraud heuristics rely strictly on deterministic behavioral signals (rate bursts, duplicate digests, competing claims) and serve solely as decision support for human custodians.
        </p>
      </GlassCard>
    </div>
  </div>
);

export const FaqPage: React.FC = () => {
  const faqs = [
    { q: 'Does a 90% AI match score automatically grant me the item?', a: 'No. Stage 1 AI matching only discovers candidates. Ownership requires Stage 2 private evidence verification and approval by an authorized campus custodian.' },
    { q: 'Can another student see the hidden stickers or serial details I entered?', a: 'Never. Concealed evidence is encrypted and decrypted only for authorized custodians assigned to that campus.' },
    { q: 'What happens if I lose my phone or cannot scan the QR code at pickup?', a: 'Every approved pickup pass also displays an 8-character manual pickup code (FB-XXXX-XXXX) that the custodian can verify.' },
    { q: 'Does FindBack AI support Tamil descriptions?', a: 'Yes. Text normalization preserves Tamil Unicode script alongside English, supporting TF-IDF and fuzzy matching within matching scripts.' },
  ];
  return (
    <div className="space-y-5 max-w-3xl mx-auto">
      <div className="flex items-center gap-2.5">
        <HelpCircle className="h-7 w-7 text-cyan-400" />
        <h1 className="text-3xl font-bold">Help & Frequently Asked Questions</h1>
      </div>
      {faqs.map((item, idx) => (
        <GlassCard key={idx}>
          <h2 className="font-semibold text-base">{item.q}</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300 mt-1.5">{item.a}</p>
        </GlassCard>
      ))}
    </div>
  );
};

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showReset, setShowReset] = useState(false);
  const [resetEmail, setResetEmail] = useState('');
  const [resetMsg, setResetMsg] = useState<string | null>(null);

  const { data: demoInfo } = useQuery({
    queryKey: ['demo-info'],
    queryFn: () =>
      apiFetch<{
        demo_enabled: boolean;
        demo_accounts?: Array<{ role: string; email: string }>;
        demo_password_hint?: string;
      }>('/demo/info'),
  });

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof loginSchema>>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: z.infer<typeof loginSchema>) => {
    setServerError(null);
    try {
      const me = await login(values.email, values.password);
      pushToast(`Welcome back, ${me.full_name}`, 'success');
      if (me.roles.includes('admin')) navigate('/admin/dashboard');
      else if (me.roles.includes('custodian')) navigate('/custodian/dashboard');
      else navigate('/dashboard');
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : 'Unable to sign in');
    }
  };

  const handleSeedDemo = async () => {
    try {
      await apiFetch('/demo/seed', { method: 'POST' });
      pushToast('Demo environment ready', 'success', 'Synthetic campus reports and matching cases are ready.');
    } catch (err) {
      pushToast('Demo seed failed', 'error', err instanceof Error ? err.message : 'Error');
    }
  };

  const handleForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<{ message: string; delivery_mode: string }>('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify({ email: resetEmail }),
      });
      setResetMsg(`${res.message} (Mode: ${res.delivery_mode})`);
    } catch (err) {
      setResetMsg(err instanceof Error ? err.message : 'Reset request failed');
    }
  };

  return (
    <div className="max-w-4xl mx-auto grid md:grid-cols-5 gap-6 py-4">
      <GlassCard elevated className="md:col-span-3">
        <h1 className="text-2xl font-bold mb-1">Sign In to FindBack AI</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mb-5">
          Access your lost & found workspace, claims, or custodian desk.
        </p>

        {serverError && (
          <div role="alert" className="mb-4 p-3 rounded-xl bg-red-500/15 border border-red-400/40 text-xs text-red-200">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label htmlFor="login-email" className="block text-xs font-semibold mb-1">Email</label>
            <input
              id="login-email"
              type="email"
              {...register('email')}
              className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 focus:border-cyan-400 outline-none text-sm"
              placeholder="you@eec.edu.in"
            />
            {errors.email && <p className="text-xs text-red-400 mt-1">{errors.email.message}</p>}
          </div>

          <div>
            <label htmlFor="login-password" className="block text-xs font-semibold mb-1">Password</label>
            <input
              id="login-password"
              type="password"
              {...register('password')}
              className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 focus:border-cyan-400 outline-none text-sm"
              placeholder="••••••••"
            />
            {errors.password && <p className="text-xs text-red-400 mt-1">{errors.password.message}</p>}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-2.5 rounded-xl font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950 hover:opacity-95 disabled:opacity-60 transition"
          >
            {isSubmitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
          <button type="button" onClick={() => setShowReset((v) => !v)} className="hover:text-cyan-400">
            Forgot password?
          </button>
          <Link to="/register" className="text-cyan-400 hover:underline">
            Create an account
          </Link>
        </div>

        {showReset && (
          <form onSubmit={handleForgotPassword} className="mt-4 pt-4 border-t border-white/10 space-y-2.5">
            <p className="text-xs font-semibold">Request Password Reset</p>
            <div className="flex gap-2">
              <input
                type="email"
                required
                value={resetEmail}
                onChange={(e) => setResetEmail(e.target.value)}
                placeholder="Account email"
                className="flex-1 px-3 py-2 rounded-xl bg-white/5 border border-white/15 text-xs"
              />
              <button type="submit" className="px-3 py-2 rounded-xl bg-cyan-500/20 border border-cyan-400/35 text-xs font-semibold">
                Send
              </button>
            </div>
            {resetMsg && <p className="text-xs text-cyan-300">{resetMsg}</p>}
          </form>
        )}
      </GlassCard>

      <GlassCard className="md:col-span-2 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-sm">Demonstration Sandbox</h2>
          <CheckCircle2 className="h-4 w-4 text-amber-400" />
        </div>
        {demoInfo?.demo_enabled ? (
          <>
            <p className="text-xs text-slate-400">
              Synthetic campus accounts for hackathon evaluation. Click any role to autofill credentials:
            </p>
            <div className="space-y-1.5">
              {demoInfo.demo_accounts?.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setValue('email', acc.email);
                    setValue('password', demoInfo.demo_password_hint || '');
                  }}
                  className="w-full text-left px-3 py-2 rounded-xl bg-white/5 hover:bg-cyan-500/15 border border-white/10 hover:border-cyan-400/35 text-xs transition"
                >
                  <span className="font-semibold block">{acc.role}</span>
                  <span className="text-slate-400">{acc.email}</span>
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={handleSeedDemo}
              className="w-full py-2 rounded-xl text-xs font-semibold bg-amber-500/20 hover:bg-amber-500/30 border border-amber-400/35 text-amber-200 transition"
            >
              Initialize / Verify Demo Dataset
            </button>
          </>
        ) : (
          <p className="text-xs text-slate-400">Demo mode is disabled in this environment.</p>
        )}
      </GlassCard>
    </div>
  );
};

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name is required'),
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  contact_preference: z.enum(['in_app', 'email_only']),
});

export const RegisterPage: React.FC = () => {
  const { register: registerUser } = useAuth();
  const { pushToast } = useToast();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(registerSchema),
    defaultValues: { contact_preference: 'in_app' },
  });

  const onSubmit = async (values: z.infer<typeof registerSchema>) => {
    setServerError(null);
    try {
      await registerUser(values);
      pushToast('Account created', 'success', 'Welcome to FindBack AI.');
      navigate('/dashboard');
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : 'Registration failed');
    }
  };

  return (
    <div className="max-w-md mx-auto py-4">
      <GlassCard elevated>
        <h1 className="text-2xl font-bold mb-1">Create Campus Account</h1>
        <p className="text-xs text-slate-400 mb-5">
          Standard user accounts are created here. Custodian privileges require administrator assignment.
        </p>

        {serverError && (
          <div role="alert" className="mb-4 p-3 rounded-xl bg-red-500/15 border border-red-400/40 text-xs text-red-200">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label htmlFor="reg-name" className="block text-xs font-semibold mb-1">Full Name</label>
            <input
              id="reg-name"
              {...register('full_name')}
              className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 focus:border-cyan-400 outline-none text-sm"
            />
            {errors.full_name && <p className="text-xs text-red-400 mt-1">{errors.full_name.message}</p>}
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-xs font-semibold mb-1">Email</label>
            <input
              id="reg-email"
              type="email"
              {...register('email')}
              className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 focus:border-cyan-400 outline-none text-sm"
            />
            {errors.email && <p className="text-xs text-red-400 mt-1">{errors.email.message}</p>}
          </div>

          <div>
            <label htmlFor="reg-pw" className="block text-xs font-semibold mb-1">Password (min 8 chars)</label>
            <input
              id="reg-pw"
              type="password"
              {...register('password')}
              className="w-full px-3.5 py-2.5 rounded-xl bg-white/5 border border-white/15 focus:border-cyan-400 outline-none text-sm"
            />
            {errors.password && <p className="text-xs text-red-400 mt-1">{errors.password.message}</p>}
          </div>

          <div>
            <label htmlFor="reg-pref" className="block text-xs font-semibold mb-1">Notification Preference</label>
            <select
              id="reg-pref"
              {...register('contact_preference')}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900 border border-white/15 text-sm"
            >
              <option value="in_app">In-App Notifications</option>
              <option value="email_only">Email Notifications</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-2.5 rounded-xl font-semibold bg-gradient-to-r from-cyan-400 to-violet-500 text-slate-950 hover:opacity-95 disabled:opacity-60 transition"
          >
            {isSubmitting ? 'Creating account...' : 'Register'}
          </button>
        </form>

        <p className="mt-4 text-center text-xs text-slate-400">
          Already registered? <Link to="/login" className="text-cyan-400 hover:underline">Sign in</Link>
        </p>
      </GlassCard>
    </div>
  );
};
