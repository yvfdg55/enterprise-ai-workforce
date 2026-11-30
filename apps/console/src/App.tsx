import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import {
  collectionItems,
  createLiveAgent,
  endpointCatalog,
  loadConsoleApi,
  pauseLiveAgent,
  submitDemoApprovalDecision,
  probeApiEndpoint,
  type ApiResult,
  type DataMode,
  type EntityCollection,
  type EntityRecord,
  type IntegrationState,
} from './api';
import { translate, type Locale, type MessageKey } from './i18n';

type ApiSnapshot = Awaited<ReturnType<typeof loadConsoleApi>>;
type ModuleId =
  | 'overview' | 'companies' | 'departments' | 'agents' | 'tasks' | 'workflows' | 'approvals'
  | 'policies' | 'integrations' | 'knowledge' | 'models' | 'evaluations' | 'analytics' | 'budgets'
  | 'audit' | 'security' | 'platform' | 'runtime' | 'api' | 'settings';

const modules: Array<{ id: ModuleId; key: MessageKey; group: 'workspace' | 'governance' | 'system' }> = [
  { id: 'overview', key: 'overview', group: 'workspace' },
  { id: 'companies', key: 'companies', group: 'workspace' },
  { id: 'departments', key: 'departments', group: 'workspace' },
  { id: 'agents', key: 'agents', group: 'workspace' },
  { id: 'tasks', key: 'tasks', group: 'workspace' },
  { id: 'workflows', key: 'workflows', group: 'workspace' },
  { id: 'approvals', key: 'approvals', group: 'workspace' },
  { id: 'policies', key: 'policies', group: 'governance' },
  { id: 'integrations', key: 'integrations', group: 'governance' },
  { id: 'knowledge', key: 'knowledge', group: 'governance' },
  { id: 'models', key: 'models', group: 'governance' },
  { id: 'evaluations', key: 'evaluations', group: 'governance' },
  { id: 'analytics', key: 'analytics', group: 'governance' },
  { id: 'budgets', key: 'budgets', group: 'governance' },
  { id: 'audit', key: 'audit', group: 'governance' },
  { id: 'security', key: 'security', group: 'system' },
  { id: 'platform', key: 'platform', group: 'system' },
  { id: 'runtime', key: 'runtime', group: 'system' },
  { id: 'api', key: 'apiHub', group: 'system' },
  { id: 'settings', key: 'settings', group: 'system' },
];

const endpointKeys: Record<string, MessageKey> = {
  health: 'healthEndpoint', dashboard: 'dashboardEndpoint', companies: 'companiesEndpoint',
  agents: 'agentsEndpoint', tasks: 'tasksEndpoint', approvals: 'approvalsEndpoint', audit: 'auditEndpoint',
};
const moduleEndpoint: Partial<Record<ModuleId, keyof ApiSnapshot>> = {
  companies: 'companies', agents: 'agents', tasks: 'tasks', approvals: 'approvals', audit: 'audit',
};
const descriptions: Partial<Record<ModuleId, MessageKey>> = {
  departments: 'departmentsDesc', workflows: 'workflowsDesc', policies: 'policiesDesc',
  knowledge: 'knowledgeDesc', models: 'modelsDesc', evaluations: 'evaluationsDesc',
  analytics: 'analyticsDesc', budgets: 'budgetsDesc', security: 'securityDesc', platform: 'platformDesc',
  runtime: 'runtimeDesc', api: 'apiHubDesc', settings: 'settingsDesc',
};

const iconPaths: Record<ModuleId, string> = {
  overview: 'M3 3h8v8H3z M13 3h8v5h-8z M13 10h8v11h-8z M3 13h8v8H3z',
  companies: 'M3 21h18 M5 21V5l7-3v19 M19 21V9l-7-4 M8 8v.01 M8 12v.01 M8 16v.01 M15 12v.01 M15 16v.01',
  departments: 'M12 3v5 M5 21v-5h14v5 M4 8h16v8H4z M7 11h.01 M12 11h.01 M17 11h.01',
  agents: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0 M18 8h3 M19.5 6.5v3',
  tasks: 'M8 6h13 M8 12h13 M8 18h13 M3 6h.01 M3 12h.01 M3 18h.01',
  workflows: 'M4 4h6v6H4z M14 14h6v6h-6z M10 7h5a3 3 0 0 1 3 3v4 M7 10v5a2 2 0 0 0 2 2h5',
  approvals: 'M12 3 20 6v6c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6z M8 12l2.5 2.5L16 9',
  policies: 'M6 3h12v18l-6-3-6 3z M9 8h6 M9 12h6',
  integrations: 'M8 8h3V5a3 3 0 0 1 6 0v3h2v8h-2v3a3 3 0 0 1-6 0v-3H8z M4 10v4 M21 10v4',
  knowledge: 'M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21z M4 5.5V21 M8 7h8 M8 11h8',
  models: 'M12 3 20 7.5v9L12 21l-8-4.5v-9z M12 12l8-4.5 M12 12 4 7.5 M12 12v9',
  evaluations: 'M4 19V5 M4 19h17 M8 15l3-4 3 2 5-7',
  analytics: 'M4 19V9h4v10 M10 19V4h4v15 M16 19v-7h4v7',
  budgets: 'M12 3v18 M17 7.5c0-1.5-2-2.5-5-2.5S7 6 7 8s2 3 5 4 5 2 5 4-2 3-5 3-5-1-5-3',
  audit: 'M8 4h11v17H5V7z M8 3v4H4 M9 11h6 M9 15h6',
  security: 'M12 3 20 6v6c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6z M9 12h6 M12 9v6',
  platform: 'M3 21h18 M5 18V7l7-4 7 4v11 M9 18v-5h6v5',
  runtime: 'M8 4 3 12l5 8 M16 4l5 8-5 8 M14 3l-4 18',
  api: 'M4 5h16v14H4z M8 9h8 M8 13h5 M8 17h3',
  settings: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-1.8 3.1-.2-.1a1.7 1.7 0 0 0-1.8.2l-.2.1h-3.6l-.1-.2a1.7 1.7 0 0 0-1.6-1.1h-.2l-3.1-1.8.1-.2a1.7 1.7 0 0 0-.2-1.8L7 15V9l.2-.1a1.7 1.7 0 0 0 .2-1.8l-.1-.2 3.1-1.8.2.1a1.7 1.7 0 0 0 1.8-.2l.2-.1h3.6l.1.2a1.7 1.7 0 0 0 1.6 1.1h.2l3.1 1.8-.1.2a1.7 1.7 0 0 0 .2 1.8l.1.2v3z',
};

function Icon({ id, size = 18 }: { id: ModuleId; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={iconPaths[id]} /></svg>;
}

function translateStatus(locale: Locale, status: IntegrationState | string): string {
  const key: MessageKey = status === 'ready' ? 'ready'
    : status === 'degraded' ? 'degraded'
      : status === 'unavailable' ? 'unavailable' : 'notConfigured';
  return translate(locale, key);
}

function endpointErrorText(locale: Locale, result: ApiResult<unknown> | undefined): string {
  if (!result?.value) return translate(locale, result?.error === 'offline' ? 'offline' : 'failed');
  return translate(locale, 'fetched');
}

function getCollection(snapshot: ApiSnapshot, key: keyof ApiSnapshot): EntityRecord[] {
  const result = snapshot[key] as ApiResult<EntityCollection>;
  return result.value ? collectionItems(result.value.data) : [];
}

function safeId(record: EntityRecord, index: number): string {
  const id = record.id;
  return typeof id === 'string' || typeof id === 'number' ? String(id) : `record-${index}`;
}

function recordTitle(record: EntityRecord, fallback: string): string {
  const title = record.title ?? record.name;
  return typeof title === 'string' && title.trim() ? title : fallback;
}

function valueText(value: unknown): string | null {
  if (typeof value === 'string' || typeof value === 'number') return String(value);
  return null;
}

function StatusDot({ state }: { state: 'ok' | 'warn' | 'bad' }) {
  return <span aria-hidden="true" className={`status-dot ${state}`} />;
}

function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{children}</section>;
}

export function App({ onSignOut, signedInAs }: { onSignOut?: () => void; signedInAs?: string } = {}) {
  const [locale, setLocale] = useState<Locale>(() => localStorage.getItem('eaw-locale') === 'en' ? 'en' : 'ar');
  const [theme, setTheme] = useState<'dark' | 'light'>(() => localStorage.getItem('eaw-theme') === 'light' ? 'light' : 'dark');
  const [active, setActive] = useState<ModuleId>('overview');
  const [snapshot, setSnapshot] = useState<ApiSnapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [decisionMessage, setDecisionMessage] = useState<MessageKey | null>(null);
  const [busyApproval, setBusyApproval] = useState<string | null>(null);
  const [controlMessage, setControlMessage] = useState<MessageKey | null>(null);
  const t = useCallback((key: MessageKey) => translate(locale, key), [locale]);

  const refresh = useCallback(async () => {
    setLoading(true);
    const next = await loadConsoleApi();
    setSnapshot(next);
    setLoading(false);
    setDecisionMessage(null);
    setControlMessage(null);
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === 'ar' ? 'rtl' : 'ltr';
    localStorage.setItem('eaw-locale', locale);
  }, [locale]);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('eaw-theme', theme);
  }, [theme]);

  const health = snapshot?.health.value ?? null;
  const mode: DataMode | null = health?.mode ?? null;
  const online = !!health;
  const demo = mode === 'demo';
  const hasEndpointFailure = !!snapshot && Object.values(snapshot).some((item) => !item.value);
  const source = health?.source;
  const healthIntegrations = health?.integrations ?? {};
  const apiResult = snapshot?.[moduleEndpoint[active] ?? 'dashboard'] as ApiResult<unknown> | undefined;
  const normalizedIntegrations = useMemo(() => Object.entries(healthIntegrations).map(([name, item]) => {
    const status = item?.status;
    const normalized: IntegrationState = status === 'ready' || status === 'degraded' || status === 'unavailable'
      ? status : 'not_configured';
    return { name, status: normalized, reason: item?.reason };
  }), [healthIntegrations]);

  const toggleLocale = () => setLocale((current) => current === 'ar' ? 'en' : 'ar');
  const toggleTheme = () => setTheme((current) => current === 'dark' ? 'light' : 'dark');
  const goToModule = (id: ModuleId) => { setActive(id); setMobileOpen(false); setDecisionMessage(null); };

  const decide = async (id: string | number, decision: 'approve' | 'reject') => {
    const key = String(id);
    setBusyApproval(key);
    const success = await submitDemoApprovalDecision(id, decision);
    setDecisionMessage(success ? 'decisionSaved' : 'decisionFailed');
    setBusyApproval(null);
    if (success) await refresh();
  };

  const createAgent = async () => {
    const name = window.prompt(t('agentNamePrompt'))?.trim();
    if (!name) return;
    const role = window.prompt(t('agentRolePrompt'), 'operator')?.trim();
    if (!role || !window.confirm(t('confirmCreateAgent'))) return;
    setControlMessage('controlBusy');
    const success = await createLiveAgent({ name, role });
    setControlMessage(success ? 'controlSaved' : 'controlFailed');
    if (success) await refresh();
  };

  const pauseAgent = async (id: string | number) => {
    if (!window.confirm(t('confirmPauseAgent'))) return;
    setControlMessage('controlBusy');
    const success = await pauseLiveAgent(id);
    setControlMessage(success ? 'controlSaved' : 'controlFailed');
    if (success) await refresh();
  };

  const groups: Array<{ id: 'workspace' | 'governance' | 'system'; label: MessageKey }> = [
    { id: 'workspace', label: 'navGroupWorkspace' },
    { id: 'governance', label: 'navGroupGovernance' },
    { id: 'system', label: 'navGroupSystem' },
  ];

  return (
    <div className="app-frame" data-theme={theme}>
      {mobileOpen && <button className="scrim" aria-label={t('menuClose')} onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`} aria-label={t('commandCenter')}>
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true"><span /><span /><span /></div>
          <div className="brand-text"><strong>{t('appName')}</strong><span>{t('commandCenter')}</span></div>
          <button className="icon-button mobile-close" onClick={() => setMobileOpen(false)} aria-label={t('menuClose')}>×</button>
        </div>
        <div className="nav-scroll">
          {groups.map((group) => (
            <div className="nav-group" key={group.id}>
              <div className="nav-group-title">{t(group.label)}</div>
              {modules.filter((item) => item.group === group.id).map((item) => (
                <button key={item.id} className={`nav-item ${active === item.id ? 'active' : ''}`} onClick={() => goToModule(item.id)} aria-current={active === item.id ? 'page' : undefined}>
                  <Icon id={item.id} /><span>{t(item.key)}</span>{active === item.id && <span className="nav-active-rail" aria-hidden="true" />}
                </button>
              ))}
            </div>
          ))}
        </div>
        <div className="sidebar-foot">
          <div className="sidebar-connection"><StatusDot state={!online ? 'bad' : hasEndpointFailure ? 'warn' : 'ok'} />
            <span>{online ? (hasEndpointFailure ? t('degraded') : t('online')) : t('offline')}</span>
          </div>
          <div className="sidebar-advisory">{t('advisory')}</div>
        </div>
      </aside>

      <main className="main-shell">
        <header className="topbar">
          <div className="topbar-start">
            <button className="icon-button mobile-menu" onClick={() => setMobileOpen(true)} aria-label={t('menuOpen')}><span className="hamburger" /></button>
            <div className="breadcrumbs"><span>{t('appName')}</span><span className="crumb-separator">/</span><strong>{t(modules.find((item) => item.id === active)?.key ?? 'overview')}</strong></div>
          </div>
          <div className="topbar-actions">
            <div className={`connect-pill ${online ? (hasEndpointFailure ? 'warn' : 'good') : 'bad'}`}><StatusDot state={!online ? 'bad' : hasEndpointFailure ? 'warn' : 'ok'} />
              <span>{online ? (hasEndpointFailure ? t('degraded') : t('online')) : t('offline')}</span>
            </div>
            {online && <span className={`mode-pill ${demo ? 'demo' : 'live'}`}>{demo ? t('demoMode') : t('liveMode')}</span>}
            <button className="icon-button refresh-button" onClick={() => void refresh()} aria-label={t('refresh')} title={t('refresh')} disabled={loading}><RefreshIcon /></button>
            {onSignOut && <button className="session-button" onClick={onSignOut} title={signedInAs}>{locale === 'ar' ? 'تسجيل الخروج' : 'Sign out'}</button>}
            <button className="utility-button" onClick={toggleTheme} aria-label={`${t('theme')}: ${theme === 'dark' ? t('themeDark') : t('themeLight')}`} title={theme === 'dark' ? t('themeLight') : t('themeDark')}><ThemeIcon light={theme === 'dark'} /><span className="utility-label">{theme === 'dark' ? t('themeLight') : t('themeDark')}</span></button>
            <button className="language-button" onClick={toggleLocale} aria-label={`${t('language')}: ${locale === 'ar' ? t('switchToEnglish') : t('switchToArabic')}`}>{locale === 'ar' ? 'EN' : 'عربي'}</button>
          </div>
        </header>

        <div className="page-wrap">
          {!online ? (
            <div className="offline-state" role="status">
              <div className="offline-symbol"><SignalIcon /></div>
              <div className="eyebrow">{t('appName')} <span>•</span> {t('offline')}</div>
              <h1>{t('offlineTitle')}</h1>
              <p>{t('offlineText')}</p>
              <button className="primary-button" onClick={() => void refresh()} disabled={loading}><RefreshIcon />{t('retry')}</button>
              {loading && <span className="loading-inline">{t('loading')}</span>}
            </div>
          ) : (
            <>
              <div className="page-heading">
                <div className="heading-copy">
                  <div className="eyebrow"><span className="eyebrow-mark" />{t('commandCenter')}{demo && <span className="inline-demo-label">{t('simulated')}</span>}</div>
                  <h1>{active === 'overview' ? t('dashboardTitle') : t(modules.find((item) => item.id === active)?.key ?? 'overview')}</h1>
                  <p>{active === 'overview' ? t('dashboardSubtitle') : descriptions[active] ? t(descriptions[active]!) : t('modulePlaceholder')}</p>
                </div>
                <div className="header-meta">
                  {demo && <div className="demo-tag"><span className="pulse-dot" />{t('demoMode')}</div>}
                  {demo && <div className="source-line"><span>{t('orgDemo')}</span></div>}
                  {source && <div className="source-line"><span>{t('source')}</span><strong>{source.name}</strong></div>}
                  {source?.id && <div className="source-line"><span>{t('sourceId')}</span><strong>{source.id}</strong></div>}
                </div>
              </div>

              {demo && <div className="notice-banner demo-banner"><div className="notice-icon">i</div><span>{t('demoNotice')}</span></div>}
              {hasEndpointFailure && <div className="notice-banner warning-banner"><div className="notice-icon">!</div><div><strong>{t('partialTitle')}</strong><span>{t('partialText')}</span></div></div>}
              {decisionMessage && <div className={`notice-banner ${decisionMessage === 'decisionSaved' ? 'success-banner' : 'warning-banner'}`} role="status"><div className="notice-icon">{decisionMessage === 'decisionSaved' ? '✓' : '!'}</div><span>{t(decisionMessage)}</span></div>}
              {controlMessage && <div className={`notice-banner ${controlMessage === 'controlSaved' ? 'success-banner' : 'warning-banner'}`} role="status"><div className="notice-icon">{controlMessage === 'controlSaved' ? '✓' : '!'}</div><span>{t(controlMessage)}</span></div>}

              {active === 'overview' ? (
                <DashboardView snapshot={snapshot!} locale={locale} t={t} integrations={normalizedIntegrations} />
              ) : active === 'integrations' ? (
                <IntegrationsView integrations={normalizedIntegrations} demo={demo} locale={locale} t={t} />
              ) : moduleEndpoint[active] && active !== 'approvals' ? (
                <RecordsView id={active} items={getCollection(snapshot!, moduleEndpoint[active]!)} result={apiResult} demo={demo} onCreateAgent={createAgent} onPauseAgent={pauseAgent} t={t} />
              ) : active === 'approvals' ? (
                <ApprovalsView
                  items={getCollection(snapshot!, 'approvals')}
                  result={snapshot!.approvals}
                  demo={demo && snapshot!.approvals.value?.mode === 'demo'}
                  decision={decide}
                  busyId={busyApproval}
                  t={t}
                />
              ) : active === 'api' ? (
                <ApiHubView locale={locale} t={t} />
              ) : active === 'policies' ? (
                <IntegrationsView integrations={normalizedIntegrations.filter((item) => item.name.toLowerCase().includes('polic'))} demo={demo} locale={locale} t={t} />
              ) : (
                <PlaceholderView id={active} integrations={normalizedIntegrations} demo={demo} t={t} />
              )}
              <footer className="page-footer"><span>{t('advisory')}</span><span>{source?.checkedAt ? `${t('checkedAt')}: ${source.checkedAt}` : ''}</span></footer>
            </>
          )}
        </div>
      </main>
    </div>
  );
}

function DashboardView({ snapshot, locale, t, integrations }: { snapshot: ApiSnapshot; locale: Locale; t: (key: MessageKey) => string; integrations: Array<{ name: string; status: IntegrationState; reason?: string }> }) {
  const data = snapshot.dashboard.value?.data;
  const metrics = data?.metrics ?? [];
  const activity = data?.activity ?? [];
  const notices = data?.notices ?? [];
  const endpointEntries = Object.entries(snapshot) as Array<[keyof ApiSnapshot, ApiResult<unknown>]>;
  return (
    <div className="dashboard-content">
      <div className="section-heading"><div><h2>{t('systemStatus')}</h2><p>{t('requestStatus')}</p></div><span className="section-count">07</span></div>
      <div className="endpoint-strip">
        {endpointEntries.map(([key, result]) => <div className="endpoint-chip" key={key}><StatusDot state={result.value ? 'ok' : result.error === 'offline' ? 'bad' : 'warn'} /><span>{t(endpointKeys[key] ?? 'requestStatus')}</span><b>{endpointErrorText(locale, result)}</b></div>)}
      </div>
      <div className="section-heading metrics-heading"><div><h2>{t('metrics')}</h2><p>{t('dataSummary')}</p></div><span className="live-source-indicator"><span />{t('source')}</span></div>
      {metrics.length ? <div className="metric-grid">{metrics.map((metric) => <Card className="metric-card" key={metric.key}><div className="metric-top"><span className="metric-label">{metric.label ?? metric.key}</span><span className="metric-icon"><MetricIcon /></span></div><div className="metric-value">{typeof metric.value === 'number' ? new Intl.NumberFormat(locale === 'ar' ? 'ar' : 'en').format(metric.value) : metric.value}<small>{metric.unit}</small></div>{metric.change && <div className={`metric-change ${metric.direction ?? 'flat'}`}>{metric.change}</div>}</Card>)}</div> : <Card className="empty-inline"><MetricIcon /><span>{t('noRecords')}</span></Card>}
      <div className="lower-grid">
        <Card className="activity-card">
          <div className="card-heading"><div><span className="card-kicker">{t('dataSummary')}</span><h2>{t('activity')}</h2></div><span className="read-only-label">{t('readonly')}</span></div>
          {activity.length ? <div className="activity-list">{activity.slice(0, 6).map((item, index) => <ActivityRow key={String(item.id ?? item.key ?? index)} record={item} />)}</div> : <div className="empty-state compact"><div className="empty-icon"><ListIcon /></div><p>{t('noRecords')}</p></div>}
        </Card>
        <Card className="integration-card">
          <div className="card-heading"><div><span className="card-kicker">{t('systemStatus')}</span><h2>{t('integrationStatus')}</h2></div><span className="count-badge">{integrations.length.toString().padStart(2, '0')}</span></div>
          {integrations.length ? <div className="mini-integration-list">{integrations.slice(0, 5).map((item) => <div className="mini-integration" key={item.name}><div className="service-monogram">{item.name.slice(0, 1).toUpperCase()}</div><div className="mini-integration-name"><strong>{item.name}</strong><span>{item.reason ?? t('source')}</span></div><span className={`status-label ${item.status}`}>{translateStatus(locale, item.status)}</span></div>)}</div> : <div className="empty-state compact"><div className="empty-icon"><PlugIcon /></div><p>{snapshot.health.value?.mode === 'demo' ? t('noRecords') : t('notConfigured')}</p></div>}
        </Card>
      </div>
      {!!notices.length && <Card className="notices-card"><div className="card-heading"><h2>{t('notices')}</h2><span className="status-label degraded">{notices.length}</span></div><div className="notice-list">{notices.slice(0, 5).map((notice, index) => <ActivityRow key={String(notice.id ?? index)} record={notice} />)}</div></Card>}
    </div>
  );
}

function ActivityRow({ record, index = 0 }: { record: Record<string, unknown>; index?: number }) {
  const label = valueText(record.title) ?? valueText(record.name) ?? valueText(record.event) ?? valueText(record.action) ?? valueText(record.message) ?? '—';
  const detail = valueText(record.status) ?? valueText(record.created_at) ?? valueText(record.timestamp) ?? '';
  return <div className="activity-row"><span className={`activity-marker tone-${index % 4}`} /><div className="activity-copy"><strong>{label}</strong>{detail && <span>{detail}</span>}</div><span className="activity-time">{valueText(record.time) ?? ''}</span></div>;
}

function IntegrationsView({ integrations, demo, locale, t }: { integrations: Array<{ name: string; status: IntegrationState; reason?: string }>; demo: boolean; locale: Locale; t: (key: MessageKey) => string }) {
  return <div className="module-content">
    <div className="module-toolbar"><div><span className="read-only-label">{t('readonly')}</span><p>{demo ? t('demoNotice') : t('liveNotReady')}</p></div><div className="toolbar-action-wrap"><button className="secondary-button" disabled title={t('disabledExplanation')}><PlugIcon />{t('configureProvider')}</button><span className="button-hint">{t('disabledExplanation')}</span></div></div>
    {integrations.length ? <div className="integration-grid">{integrations.map((item) => <Card className="integration-tile" key={item.name}><div className="integration-tile-top"><div className="service-monogram large">{item.name.slice(0, 1).toUpperCase()}</div><span className={`status-label ${item.status}`}>{translateStatus(locale, item.status)}</span></div><h2>{item.name}</h2><p>{item.reason ?? t('source')}</p><div className="integration-tile-footer"><span>{t('status')}</span><strong>{translateStatus(locale, item.status)}</strong></div></Card>)}</div> : <EmptyPanel text={demo ? t('noRecords') : t('notConfigured')} />}
  </div>;
}

function RecordsView({ id, items, result, demo, onCreateAgent, onPauseAgent, t }: { id: ModuleId; items: EntityRecord[]; result: ApiResult<unknown> | undefined; demo: boolean; onCreateAgent: () => void; onPauseAgent: (id: string | number) => void; t: (key: MessageKey) => string }) {
  const actionKey: Partial<Record<ModuleId, MessageKey>> = { companies: 'createCompany', agents: 'createAgent', tasks: 'createTask' };
  const titleKey: Partial<Record<ModuleId, MessageKey>> = { companies: 'companiesTitle', agents: 'agentsTitle', tasks: 'tasksTitle', audit: 'auditTitle' };
  const available = !!result?.value;
  return <div className="module-content">
    <div className="module-toolbar"><div><span className="read-only-label">{available ? t('available') : t('endpointUnavailable')}</span><p>{available ? t('readonly') : result?.error === 'offline' ? t('unavailable') : t('notConfigured')}</p></div>
      {actionKey[id] && (id === 'agents' && !demo ? <div className="toolbar-action-wrap"><button className="secondary-button" onClick={onCreateAgent}><PlusIcon />{t(actionKey[id]!)}</button><span className="button-hint">{t('liveControlGuardrail')}</span></div> : <div className="toolbar-action-wrap"><button className="secondary-button" disabled title={t('disabledExplanation')}><PlusIcon />{t(actionKey[id]!)}</button><span className="button-hint">{t('disabledExplanation')}</span></div>)}
    </div>
    <Card className="records-card"><div className="card-heading"><div><span className="card-kicker">{t('dataSummary')}</span><h2>{t(titleKey[id] ?? (modules.find((item) => item.id === id)?.key ?? 'overview'))}</h2></div><span className="count-badge">{available ? items.length.toString().padStart(2, '0') : '—'}</span></div>
      {!available ? <EmptyPanel text={t('endpointUnavailable')} /> : items.length ? <div className="records-list">{items.map((record, index) => <RecordRow key={safeId(record, index)} record={record} index={index} t={t} canPause={id === 'agents' && !demo} onPause={onPauseAgent} />)}</div> : <div className="empty-state"><div className="empty-icon"><ListIcon /></div><p>{t('noRecords')}</p></div>}
    </Card>
  </div>;
}

function RecordRow({ record, index, t, canPause = false, onPause }: { record: EntityRecord; index: number; t: (key: MessageKey) => string; canPause?: boolean; onPause?: (id: string | number) => void }) {
  const id = record.id;
  const status = valueText(record.status);
  const safeTimestamp = valueText(record.updated_at) ?? valueText(record.created_at) ?? valueText(record.timestamp);
  return <article className="record-row"><div className={`record-index index-${index % 4}`}>{String(index + 1).padStart(2, '0')}</div><div className="record-primary"><strong>{recordTitle(record, `${t('request')} ${index + 1}`)}</strong><span>{typeof id === 'string' || typeof id === 'number' ? `${t('key')}: ${id}` : t('readonly')}</span></div><div className="record-meta">{status && <span className="record-status"><StatusDot state={status.toLowerCase().includes('error') || status.toLowerCase().includes('failed') ? 'bad' : 'ok'} />{status}</span>}{safeTimestamp && <span>{safeTimestamp}</span>}{canPause && (typeof id === 'string' || typeof id === 'number') && status?.toLowerCase() !== 'paused' && <button className="secondary-button" onClick={() => onPause?.(id)}>{t('pauseAgent')}</button>}</div></article>;
}

function ApprovalsView({ items, result, demo, decision, busyId, t }: { items: EntityRecord[]; result: ApiResult<EntityCollection>; demo: boolean; decision: (id: string | number, choice: 'approve' | 'reject') => void; busyId: string | null; t: (key: MessageKey) => string }) {
  return <div className="module-content">
    <div className="module-toolbar"><div><span className={`read-only-label ${demo ? 'simulated-label' : ''}`}>{demo ? t('simulationOnly') : t('readonly')}</span><p>{demo ? t('demoApprovalNote') : t('disabledLiveApproval')}</p></div></div>
    <Card className="records-card"><div className="card-heading"><div><span className="card-kicker">{t('approvalItems')}</span><h2>{t('approvalsTitle')}</h2></div><span className="count-badge">{result.value ? items.length.toString().padStart(2, '0') : '—'}</span></div>
      {!result.value ? <EmptyPanel text={t('endpointUnavailable')} /> : items.length ? <div className="approval-list">{items.map((record, index) => {
        const id = typeof record.id === 'string' || typeof record.id === 'number' ? record.id : null;
        const itemKey = id === null ? `approval-${index}` : String(id);
        const status = valueText(record.status)?.toLowerCase();
        const canSimulate = demo && id !== null && !!status && (status.includes('pending') || status.includes('review'));
        return <article className="approval-row" key={itemKey}><div className="record-index index-amber"><ApprovalIcon /></div><div className="approval-copy"><strong>{recordTitle(record, `${t('request')} ${index + 1}`)}</strong><span>{valueText(record.status) ?? t('pending')}{id !== null ? ` · ${t('key')}: ${id}` : ''}</span></div>
          {canSimulate ? <div className="approval-actions"><button className="approve-button" disabled={busyId === itemKey} onClick={() => decision(id, 'approve')}><CheckIcon />{t('approveSimulation')}</button><button className="reject-button" disabled={busyId === itemKey} onClick={() => decision(id, 'reject')}><CloseIcon />{t('rejectSimulation')}</button></div> : <div className="approval-actions"><button className="secondary-button" disabled title={t(demo ? 'decisionUnavailable' : 'disabledLiveApproval')}>{t('unavailableFeature')}</button></div>}
        </article>;
      })}</div> : <div className="empty-state"><div className="empty-icon"><ApprovalIcon /></div><p>{t('noRecords')}</p></div>}
    </Card>
  </div>;
}

function PlaceholderView({ id, integrations, demo, t }: { id: ModuleId; integrations: Array<{ name: string; status: IntegrationState; reason?: string }>; demo: boolean; t: (key: MessageKey) => string }) {
  const description = descriptions[id];
  const related = integrations.filter((item) => item.name.toLowerCase().includes(id));
  return <div className="module-content placeholder-layout">
    <Card className="placeholder-card"><div className="placeholder-art"><Icon id={id} size={26} /></div><div className="placeholder-copy"><span className="read-only-label">{demo ? t('simulated') : t('unavailableFeature')}</span><h2>{t(modules.find((item) => item.id === id)?.key ?? 'overview')}</h2><p>{description ? t(description) : t('noModuleApi')}</p><div className="placeholder-note"><StatusDot state={demo ? 'warn' : 'bad'} /><span>{demo ? t('modulePlaceholder') : t('liveNotReady')}</span></div></div></Card>
    {related.length > 0 && <div className="integration-grid">{related.map((item) => <Card className="integration-tile" key={item.name}><div className="integration-tile-top"><div className="service-monogram large">{item.name.slice(0, 1).toUpperCase()}</div><span className={`status-label ${item.status}`}>{item.status}</span></div><h2>{item.name}</h2><p>{item.reason ?? t('source')}</p></Card>)}</div>}
    <div className="toolbar-action-wrap placeholder-action"><button className="secondary-button" disabled title={t('disabledExplanation')}><LockIcon />{t('executeAction')}</button><span className="button-hint">{t('disabledExplanation')}</span></div>
  </div>;
}

function ApiHubView({ locale, t }: { locale: Locale; t: (key: MessageKey) => string }) {
  const [selected, setSelected] = useState(endpointCatalog[0]?.path ?? '/api/v1/health');
  const [result, setResult] = useState<{ status: number; body: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const endpoint = endpointCatalog.find((item) => item.path === selected) ?? endpointCatalog[0];
  const curl = `curl -i -H 'Accept: application/json' '${window.location.origin}${selected}'`;
  const runProbe = async () => {
    setBusy(true);
    setResult(await probeApiEndpoint(selected));
    setBusy(false);
  };
  const copy = async () => {
    if (navigator.clipboard) await navigator.clipboard.writeText(curl);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1400);
  };
  return <div className="module-content api-hub-layout">
    <div className="api-hero card"><div><span className="eyebrow"><span className="eyebrow-mark" />{t('apiHub')}</span><h2>{t('endpointCatalog')}</h2><p>{t('apiHubDesc')}</p></div><span className="read-only-label">{t('safeRead')}</span></div>
    <div className="notice-banner warning-banner"><div className="notice-icon">!</div><span>{t('apiGuardrail')}</span></div>
    <div className="api-grid">
      <Card className="api-list-card"><div className="card-heading"><h2>{t('endpointCatalog')}</h2><span className="count-badge">{endpointCatalog.length.toString().padStart(2, '0')}</span></div><div className="api-endpoint-list">{endpointCatalog.map((item) => <button key={item.path} className={`api-endpoint ${selected === item.path ? 'active' : ''}`} onClick={() => { setSelected(item.path); setResult(null); }}><span className="method-badge">{item.method}</span><span><strong>{item.key}</strong><small>{item.path}</small></span><span className="scope-badge">{item.scope === 'public' ? t('publicScope') : t('tenantScope')}</span></button>)}</div></Card>
      <Card className="api-inspector-card"><div className="card-heading"><div><span className="card-kicker">{endpoint?.method}</span><h2>{endpoint?.path}</h2></div><button className="secondary-button" onClick={() => void copy()}>{copied ? t('copied') : t('copyCurl')}</button></div><div className="api-inspector-meta"><span className="status-label ready">{t('safeRead')}</span><span className="status-label">{endpoint?.scope === 'public' ? t('publicScope') : t('tenantScope')}</span></div><button className="primary-button api-probe-button" onClick={() => void runProbe()} disabled={busy}>{busy ? t('loading') : t('probeEndpoint')}</button><div className="response-label">{t('responsePreview')}</div><pre className="api-response">{result ? `HTTP ${result.status}\n\n${result.body || '(empty response)'}` : `${locale === 'ar' ? 'اختر فحصًا لعرض الاستجابة.' : 'Run a probe to inspect the response.'}\n\n${curl}`}</pre></Card>
    </div>
  </div>;
}

function EmptyPanel({ text }: { text: string }) {
  return <div className="empty-state"><div className="empty-icon"><SignalIcon /></div><p>{text}</p></div>;
}

function RefreshIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.6 9a7 7 0 0 1 11.6-2L20 12M4 12l2.8 5a7 7 0 0 0 11.6-2"/></svg>; }
function ThemeIcon({ light }: { light: boolean }) { return light ? <svg aria-hidden="true" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></svg> : <svg aria-hidden="true" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M20.8 13A8.5 8.5 0 0 1 11 3.2 8.5 8.5 0 1 0 20.8 13z"/></svg>; }
function SignalIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"><path d="M2 8a15 15 0 0 1 20 0M5 11a10.5 10.5 0 0 1 14 0m-11 3a6 6 0 0 1 8 0m-4 4h.01"/><path d="m4 20 16-16"/></svg>; }
function MetricIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d="M4 19V5M4 19h16M8 15l3-4 3 2 5-7"/></svg>; }
function ListIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"><path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/></svg>; }
function PlugIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M8 8V4m8 4V4M5 8h14v5a7 7 0 0 1-14 0zM12 20v-3"/></svg>; }
function PlusIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M12 5v14M5 12h14"/></svg>; }
function ApprovalIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3 20 6v6c0 5-3.5 8-8 10-4.5-2-8-5-8-10V6zM8 12l2.5 2.5L16 9"/></svg>; }
function CheckIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m5 12 4 4L19 6"/></svg>; }
function CloseIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg>; }
function LockIcon() { return <svg aria-hidden="true" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 1 1 8 0v3"/></svg>; }
