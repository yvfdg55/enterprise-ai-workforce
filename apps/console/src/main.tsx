import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { UserManager, WebStorageStateStore, type User } from 'oidc-client-ts';
import { App } from './App';
import { setAccessTokenProvider } from './api';
import './styles.css';

const authority = import.meta.env.VITE_OIDC_AUTHORITY?.trim() ?? '';
const clientId = import.meta.env.VITE_OIDC_CLIENT_ID?.trim() ?? '';
const liveMode = import.meta.env.VITE_EAW_MODE === 'live';
const oidcConfigured = Boolean(authority && clientId);
const oidcRequired = liveMode || oidcConfigured;
let authenticationInitialization: Promise<User | null> | null = null;

const manager = oidcConfigured
  ? new UserManager({
      authority,
      client_id: clientId,
      redirect_uri: import.meta.env.VITE_OIDC_REDIRECT_URI || `${window.location.origin}/auth/callback`,
      post_logout_redirect_uri: import.meta.env.VITE_OIDC_POST_LOGOUT_REDIRECT_URI || `${window.location.origin}/auth/logout-callback`,
      response_type: 'code',
      scope: import.meta.env.VITE_OIDC_SCOPE || 'openid profile email',
      automaticSilentRenew: true,
      loadUserInfo: false,
      userStore: new WebStorageStateStore({ store: window.sessionStorage }),
      stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
    })
  : null;

type AuthState = 'loading' | 'signed-out' | 'signed-in' | 'error' | 'missing-config';

function AuthBoundary() {
  const [state, setState] = useState<AuthState>(oidcRequired ? 'loading' : 'signed-in');
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    if (!oidcRequired) {
      setAccessTokenProvider(null);
      return;
    }
    if (!manager) {
      setState('missing-config');
      return;
    }

    let active = true;
    const syncUser = (next: User | null) => {
      if (!active) return;
      setUser(next);
      setState(next && !next.expired ? 'signed-in' : 'signed-out');
    };
    const loaded = (next: User) => syncUser(next);
    const unloaded = () => syncUser(null);
    const expired = () => {
      void manager.signinSilent().catch(() => manager.signinRedirect());
    };
    manager.events.addUserLoaded(loaded);
    manager.events.addUserUnloaded(unloaded);
    manager.events.addAccessTokenExpired(expired);
    setAccessTokenProvider(async () => {
      const current = await manager.getUser();
      return current && !current.expired ? current.access_token : null;
    });

    authenticationInitialization ??= (async () => {
      const path = window.location.pathname;
      if (path === '/auth/callback') {
        await manager.signinRedirectCallback();
        window.history.replaceState({}, document.title, '/');
      } else if (path === '/auth/logout-callback') {
        await manager.signoutRedirectCallback().catch(() => undefined);
        window.history.replaceState({}, document.title, '/');
      }
      return manager.getUser();
    })();
    void authenticationInitialization.then(syncUser).catch(() => {
      if (active) setState('error');
    });

    return () => {
      active = false;
      manager.events.removeUserLoaded(loaded);
      manager.events.removeUserUnloaded(unloaded);
      manager.events.removeAccessTokenExpired(expired);
      setAccessTokenProvider(null);
    };
  }, []);

  if (!oidcRequired) return <App />;
  if (state === 'loading') return <AuthScreen status="loading" onLogin={undefined} />;
  if (state === 'missing-config') return <AuthScreen status="missing-config" onLogin={undefined} />;
  if (state === 'error') return <AuthScreen status="error" onLogin={() => void manager?.signinRedirect()} />;
  if (state !== 'signed-in' || !user) {
    return <AuthScreen status="signed-out" onLogin={() => void manager?.signinRedirect()} />;
  }

  const displayName = typeof user.profile.preferred_username === 'string'
    ? user.profile.preferred_username
    : typeof user.profile.name === 'string' ? user.profile.name : undefined;
  return <App onSignOut={() => void manager?.signoutRedirect()} signedInAs={displayName} />;
}

function AuthScreen({ status, onLogin }: { status: Exclude<AuthState, 'signed-in'>; onLogin?: () => void }) {
  const isArabic = (localStorage.getItem('eaw-locale') ?? 'ar') !== 'en';
  const content = {
    loading: isArabic ? ['جارٍ التحقق من جلسة الدخول…', 'يرجى الانتظار'] : ['Checking your sign-in session…', 'Please wait'],
    'missing-config': isArabic ? ['إعداد تسجيل الدخول غير مكتمل', 'وضع Live يتطلب إعداد موفر OIDC قبل عرض بيانات التطبيق.'] : ['Sign-in is not configured', 'Live mode requires an OIDC provider before application data can be shown.'],
    error: isArabic ? ['تعذر إكمال تسجيل الدخول', 'أعد المحاولة. لم يتم عرض بيانات التطبيق.'] : ['Sign-in could not be completed', 'Try again. Application data has not been shown.'],
    'signed-out': isArabic ? ['تسجيل الدخول إلى EAW Console', 'سجّل الدخول عبر موفر الهوية المعتمد في بيئة Staging.'] : ['Sign in to EAW Console', 'Continue through the approved Staging identity provider.'],
  }[status];

  return (
    <main className="auth-screen" dir={isArabic ? 'rtl' : 'ltr'}>
      <section className="auth-card" aria-live="polite">
        <div className="auth-mark" aria-hidden="true"><span /><span /><span /></div>
        <p className="auth-eyebrow">EAW Console</p>
        <h1>{content[0]}</h1>
        <p className="auth-description">{content[1]}</p>
        {status === 'signed-out' && onLogin && <button className="auth-button" onClick={onLogin}>{isArabic ? 'المتابعة عبر Keycloak' : 'Continue with Keycloak'}</button>}
        {status === 'error' && onLogin && <button className="auth-button" onClick={onLogin}>{isArabic ? 'إعادة المحاولة' : 'Try again'}</button>}
        {status === 'loading' && <div className="auth-spinner" role="status" aria-label={isArabic ? 'جارٍ التحميل' : 'Loading'} />}
        {status === 'missing-config' && <p className="auth-note">{isArabic ? 'يظل الوصول مغلقًا حتى يكتمل إعداد OIDC.' : 'Access remains closed until OIDC is configured.'}</p>}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <AuthBoundary />
  </React.StrictMode>,
);
