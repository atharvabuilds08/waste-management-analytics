import React, { useState, useEffect } from 'react';
import { ShieldCheck, ArrowRight, Eye, EyeOff, KeyRound, Play, Mail, CheckCircle2, AlertCircle } from 'lucide-react';
import { apiRequest } from '../api';
import { DeploymentSummary, UserProfile, Workspace } from '../types';

interface AuthPageProps {
  deployment: DeploymentSummary | null;
  onAuthenticated: (user: UserProfile, workspace: Workspace) => void;
  onEnterDemo: () => void;
}

type Mode = 'signin' | 'signup' | 'forgot' | 'reset';

export const AuthPage: React.FC<AuthPageProps> = ({ deployment, onAuthenticated, onEnterDemo }) => {
  const [mode, setMode] = useState<Mode>('signin');
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [googleEnabled, setGoogleEnabled] = useState(false);

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [workspaceName, setWorkspaceName] = useState('');
  const [resetToken, setResetToken] = useState('');

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get('reset_token');
    if (token) {
      setResetToken(token);
      setMode('reset');
    }
    if (params.get('auth_error') === 'google_signin_failed') {
      setError('Google sign-in could not be completed. Please try again or use email and password.');
      window.history.replaceState({}, document.title, window.location.pathname);
    }
    apiRequest<{ enabled: boolean }>('/api/auth/google/config')
      .then((res) => setGoogleEnabled(res.enabled))
      .catch(() => setGoogleEnabled(false));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setLoading(true);
    try {
      if (mode === 'signin') {
        const res = await apiRequest<{ user: UserProfile; workspace: Workspace }>('/api/auth/login', {
          method: 'POST',
          body: JSON.stringify({ email, password }),
        });
        onAuthenticated(res.user, res.workspace);
      } else if (mode === 'signup') {
        const res = await apiRequest<{ user: UserProfile; workspace: Workspace }>('/api/auth/register', {
          method: 'POST',
          body: JSON.stringify({ name, email, password, workspace_name: workspaceName }),
        });
        onAuthenticated(res.user, res.workspace);
      } else if (mode === 'forgot') {
        const res = await apiRequest<{ message: string }>('/api/auth/forgot-password', {
          method: 'POST',
          body: JSON.stringify({ email }),
        });
        setNotice(res.message);
      } else if (mode === 'reset') {
        const res = await apiRequest<{ message: string }>('/api/auth/reset-password', {
          method: 'POST',
          body: JSON.stringify({ token: resetToken, new_password: password }),
        });
        setNotice(res.message);
        setPassword('');
        window.history.replaceState({}, document.title, window.location.pathname);
        setMode('signin');
      }
    } catch (err: any) {
      setError(err.message || 'Authentication failed. Please check your details and try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#050505] text-white flex flex-col justify-between px-4 py-8 sm:px-8">
      {/* Top minimal brand bar */}
      <header className="max-w-6xl w-full mx-auto flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-full bg-[#B9F54F] text-[#050505] flex items-center justify-center font-display font-bold text-lg">
            W
          </div>
          <span className="font-display font-bold uppercase tracking-[0.05em] text-xl sm:text-2xl">
            Waste Management Analytics
          </span>
        </div>
        <button
          type="button"
          onClick={onEnterDemo}
          className="h-11 px-5 rounded-full bg-[#1D1D1D] border border-[#2E2E2E] text-sm font-medium text-white hover:border-[#B9F54F] transition-colors inline-flex items-center gap-2"
        >
          <Play className="w-3.5 h-3.5 text-[#B9F54F]" />
          Explore demo
        </button>
      </header>

      {/* Main split dark landing card layout */}
      <main className="max-w-6xl w-full mx-auto my-8 grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        {/* Left purpose & visual preview panel */}
        <section className="lg:col-span-7 bg-[#1D1D1D] rounded-[32px] border border-[#2E2E2E]/70 p-8 sm:p-10 flex flex-col justify-between">
          <div>
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#262626] border border-[#2E2E2E] text-[11px] font-semibold uppercase tracking-wider text-[#B9F54F]">
              Decision Support Dashboard
            </span>
            <h1 className="font-display font-bold uppercase text-4xl sm:text-5xl lg:text-6xl leading-[0.98] tracking-[0.02em] mt-5">
              Organize records.
              <br />
              <span className="text-[#B9F54F]">See what matters.</span>
            </h1>
            <p className="text-[#8C8C8C] text-base mt-5 max-w-xl leading-relaxed">
              Your validated waste records, unit conversions, settings, and assistant history are saved privately inside your workspace across Residential, Market, Campus, and Park sites.
            </p>
          </div>

          {/* Flat decorative preview motif matching Section 8 tokens */}
          <div className="mt-8 grid grid-cols-3 gap-4">
            <div className="bg-[#050505]/70 border border-[#2E2E2E] rounded-[20px] p-4">
              <div className="text-[11px] uppercase tracking-wider text-[#8C8C8C]">Validation</div>
              <div className="font-display font-bold text-3xl text-[#B9F54F] mt-1">KG</div>
              <div className="text-[12px] text-[#8C8C8C] mt-1">No silent unit guessing</div>
            </div>
            <div className="bg-[#050505]/70 border border-[#2E2E2E] rounded-[20px] p-4">
              <div className="text-[11px] uppercase tracking-wider text-[#8C8C8C]">Segregation</div>
              <div className="font-display font-bold text-3xl text-white mt-1">DRY/WET</div>
              <div className="text-[12px] text-[#8C8C8C] mt-1">No double counting</div>
            </div>
            <div className="bg-[#050505]/70 border border-[#2E2E2E] rounded-[20px] p-4">
              <div className="text-[11px] uppercase tracking-wider text-[#8C8C8C]">Assistant</div>
              <div className="font-display font-bold text-3xl text-[#FF9B2F] mt-1">DATA</div>
              <div className="text-[12px] text-[#8C8C8C] mt-1">Grounded & read-only</div>
            </div>
          </div>

          {/* Trust & Privacy Card */}
          <div className="mt-8 pt-6 border-t border-[#2E2E2E] flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-[#B9F54F] shrink-0 mt-0.5" />
            <div className="text-[12px] text-[#8C8C8C] leading-relaxed">
              <span className="text-white font-semibold">Privacy &amp; storage:</span>{' '}
              {deployment ? (
                <>
                  Running in <strong className="text-white">{deployment.label}</strong> ({deployment.storage}).{' '}
                  Records are strictly scoped to your account, password hashes are salted, and you can export or permanently delete all data (including chat history) from Settings.
                </>
              ) : (
                'Records are strictly scoped to your account with salted password hashes. Export or permanently delete your data anytime from Settings.'
              )}
            </div>
          </div>
        </section>

        {/* Right sign-in / sign-up / recovery card */}
        <section className="lg:col-span-5 bg-[#1D1D1D] rounded-[32px] border border-[#2E2E2E]/70 p-7 sm:p-9 flex flex-col justify-between">
          <div>
            {/* Tab switcher for Sign in / Create account */}
            {(mode === 'signin' || mode === 'signup') && (
              <div className="grid grid-cols-2 p-1 rounded-full bg-[#050505] border border-[#2E2E2E] mb-7">
                <button
                  type="button"
                  onClick={() => {
                    setMode('signin');
                    setError(null);
                    setNotice(null);
                  }}
                  className={`h-11 rounded-full text-sm font-semibold transition-colors ${
                    mode === 'signin' ? 'bg-[#B9F54F] text-[#050505]' : 'text-[#8C8C8C] hover:text-white'
                  }`}
                >
                  Sign in
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode('signup');
                    setError(null);
                    setNotice(null);
                  }}
                  className={`h-11 rounded-full text-sm font-semibold transition-colors ${
                    mode === 'signup' ? 'bg-[#B9F54F] text-[#050505]' : 'text-[#8C8C8C] hover:text-white'
                  }`}
                >
                  Create account
                </button>
              </div>
            )}

            <h2 className="font-display font-bold uppercase text-3xl tracking-[0.03em] text-white">
              {mode === 'signin' && 'Welcome back'}
              {mode === 'signup' && 'Create workspace'}
              {mode === 'forgot' && 'Reset password'}
              {mode === 'reset' && 'Set new password'}
            </h2>
            <p className="text-[13px] text-[#8C8C8C] mt-1.5">
              {mode === 'signin' && 'Sign in to access your saved waste records and assistant history.'}
              {mode === 'signup' && 'Only the essentials needed to keep your workspace private.'}
              {mode === 'forgot' && 'Enter your email. We will issue a reset link without disclosing account status.'}
              {mode === 'reset' && 'Choose a strong password (minimum 8 characters with letters and a number).'}
            </p>

            {error && (
              <div className="mt-5 rounded-2xl bg-[#FF9B2F]/15 border border-[#FF9B2F]/50 p-3.5 flex items-start gap-2.5 text-[13px] text-[#FF9B2F]" role="alert">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}
            {notice && (
              <div className="mt-5 rounded-2xl bg-[#B9F54F]/12 border border-[#B9F54F]/40 p-3.5 flex items-start gap-2.5 text-[13px] text-[#B9F54F]" role="status">
                <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{notice}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              {mode === 'signup' && (
                <>
                  <div>
                    <label className="block text-[12px] text-[#8C8C8C] mb-1.5" htmlFor="auth-name">
                      Full name
                    </label>
                    <input
                      id="auth-name"
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="Jordan Patel"
                      className="w-full h-12 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm placeholder:text-[#8C8C8C]/60"
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] text-[#8C8C8C] mb-1.5" htmlFor="auth-ws">
                      Workspace / organization name
                    </label>
                    <input
                      id="auth-ws"
                      required
                      value={workspaceName}
                      onChange={(e) => setWorkspaceName(e.target.value)}
                      placeholder="City Waste Ops"
                      className="w-full h-12 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm placeholder:text-[#8C8C8C]/60"
                    />
                  </div>
                </>
              )}

              {mode !== 'reset' && (
                <div>
                  <label className="block text-[12px] text-[#8C8C8C] mb-1.5" htmlFor="auth-email">
                    Email address
                  </label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-[#8C8C8C] absolute left-4 top-4" />
                    <input
                      id="auth-email"
                      type="email"
                      required
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@organization.org"
                      className="w-full h-12 pl-11 pr-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm placeholder:text-[#8C8C8C]/60"
                    />
                  </div>
                </div>
              )}

              {mode === 'reset' && (
                <div>
                  <label className="block text-[12px] text-[#8C8C8C] mb-1.5" htmlFor="auth-token">
                    Reset token
                  </label>
                  <input
                    id="auth-token"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="w-full h-12 px-4 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm font-mono"
                  />
                </div>
              )}

              {mode !== 'forgot' && (
                <div>
                  <label className="block text-[12px] text-[#8C8C8C] mb-1.5" htmlFor="auth-password">
                    {mode === 'reset' ? 'New password' : 'Password'}
                  </label>
                  <div className="relative">
                    <KeyRound className="w-4 h-4 text-[#8C8C8C] absolute left-4 top-4" />
                    <input
                      id="auth-password"
                      type={showPw ? 'text' : 'password'}
                      required
                      minLength={mode === 'signin' ? 1 : 8}
                      autoComplete={mode === 'signin' ? 'current-password' : 'new-password'}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder={mode === 'signin' ? 'Enter password' : 'Min 8 chars, letter + number'}
                      className="w-full h-12 pl-11 pr-12 rounded-2xl bg-[#050505] border border-[#2E2E2E] text-white text-sm placeholder:text-[#8C8C8C]/60"
                    />
                    <button
                      type="button"
                      aria-label={showPw ? 'Hide password' : 'Show password'}
                      onClick={() => setShowPw((v) => !v)}
                      className="absolute right-2 top-1 w-10 h-10 rounded-full flex items-center justify-center text-[#8C8C8C] hover:text-white"
                    >
                      {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full h-12 mt-2 rounded-full bg-[#B9F54F] text-[#050505] font-display font-bold uppercase tracking-[0.06em] text-[15px] hover:opacity-90 disabled:opacity-50 transition-opacity inline-flex items-center justify-center gap-2"
              >
                {loading
                  ? 'Please wait...'
                  : mode === 'signin'
                  ? 'Sign in'
                  : mode === 'signup'
                  ? 'Create account & setup'
                  : mode === 'forgot'
                  ? 'Send reset link'
                  : 'Update password'}
                <ArrowRight className="w-4 h-4" />
              </button>
            </form>

            {googleEnabled && (mode === 'signin' || mode === 'signup') && (
              <div className="mt-5">
                <div className="flex items-center gap-3 text-[11px] uppercase tracking-wider text-[#8C8C8C]">
                  <span className="h-px flex-1 bg-[#2E2E2E]" />
                  or continue with
                  <span className="h-px flex-1 bg-[#2E2E2E]" />
                </div>
                <a
                  href="/api/auth/google/start"
                  className="mt-4 w-full h-12 rounded-full bg-white text-[#202124] font-semibold text-sm hover:bg-[#F1F3F4] transition-colors inline-flex items-center justify-center gap-3"
                >
                  <span aria-hidden="true" className="font-bold text-base">G</span>
                  Continue with Google
                </a>
              </div>
            )}

            {/* Secondary links */}
            <div className="mt-5 flex items-center justify-between text-[13px]">
              {mode === 'signin' ? (
                <button
                  type="button"
                  onClick={() => {
                    setMode('forgot');
                    setError(null);
                    setNotice(null);
                  }}
                  className="text-[#8C8C8C] hover:text-white underline underline-offset-4"
                >
                  Forgot password?
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setMode('signin');
                    setError(null);
                    setNotice(null);
                  }}
                  className="text-[#8C8C8C] hover:text-white underline underline-offset-4"
                >
                  Back to sign in
                </button>
              )}
            </div>
          </div>

          {/* Separate Demo Access Box */}
          <div className="mt-7 pt-6 border-t border-[#2E2E2E]">
            <div className="flex items-center justify-between gap-3">
              <div>
                <div className="text-[12px] font-semibold text-white uppercase tracking-wider">Just exploring?</div>
                <div className="text-[12px] text-[#8C8C8C] mt-0.5">
                  Try 6 months of synthetic data. No account required; saves nothing.
                </div>
              </div>
              <button
                type="button"
                onClick={onEnterDemo}
                className="shrink-0 h-11 px-4 rounded-full bg-[#262626] border border-[#2E2E2E] text-[13px] font-semibold text-[#FF9B2F] hover:bg-[#2E2E2E] transition-colors"
              >
                Demo mode
              </button>
            </div>
          </div>
        </section>
      </main>

      <footer className="max-w-6xl w-full mx-auto text-center text-[12px] text-[#8C8C8C]">
        Decision-support tool only — local service standards and human review remain necessary.
        {deployment?.mode === 'local' && ' · Password-reset links print to the server console in local mode.'}
      </footer>
    </div>
  );
};
