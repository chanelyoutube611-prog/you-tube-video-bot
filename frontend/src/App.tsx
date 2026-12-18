import { useCallback, useEffect, useState } from "react";
import { apiGet } from "./api";
import { PageId, STUDIO_PAGES } from "./navigation";
import {
  BacktestingPage,
  OpportunityRadarPage,
  OverviewPage,
  ReferenceAnalyzerPage,
  ResearchWorkspacePage,
} from "./pages/DiscoveryPages";
import {
  AgentsControlPage,
  AnalyticsPage,
  PublishingCenterPage,
  ResourceMonitorPage,
  SystemHealthPage,
} from "./pages/OperationsPages";
import {
  AssetLibraryPage,
  NarrationStudioPage,
  ScriptStudioPage,
  ShortsFactoryPage,
  ThumbnailStudioPage,
  VideoProductionPage,
} from "./pages/ProductionPages";
import { PromptStudioPage } from "./pages/PromptStudioPage";

/* eslint-disable @typescript-eslint/no-explicit-any */

export default function App() {
  const [activePage, setActivePage] = useState<PageId>("overview");
  const [activeProjectId, setActiveProjectId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ text: string; isErr: boolean } | null>(null);

  // Real database state across all 16 studio workspaces
  const [health, setHealth] = useState<any>(null);
  const [overview, setOverview] = useState<any>(null);
  const [doctor, setDoctor] = useState<any>(null);
  const [projects, setProjects] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [niches, setNiches] = useState<any[]>([]);
  const [topics, setTopics] = useState<any[]>([]);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [backtestRuns, setBacktestRuns] = useState<any[]>([]);
  const [sources, setSources] = useState<any[]>([]);
  const [claims, setClaims] = useState<any[]>([]);
  const [scripts, setScripts] = useState<any[]>([]);
  const [references, setReferences] = useState<any[]>([]);
  const [assets, setAssets] = useState<any[]>([]);
  const [voices, setVoices] = useState<any[]>([]);
  const [pronunciations, setPronunciations] = useState<any[]>([]);
  const [narrations, setNarrations] = useState<any[]>([]);
  const [timelines, setTimelines] = useState<any[]>([]);
  const [shorts, setShorts] = useState<any[]>([]);
  const [thumbnails, setThumbnails] = useState<any[]>([]);
  const [packages, setPackages] = useState<any[]>([]);
  const [oauthStatus, setOauthStatus] = useState<any>(null);
  const [analyticsSummary, setAnalyticsSummary] = useState<any>(null);
  const [analyticsSnapshots, setAnalyticsSnapshots] = useState<any[]>([]);
  const [agentRoles, setAgentRoles] = useState<any[]>([]);
  const [agentRuns, setAgentRuns] = useState<any[]>([]);
  const [resources, setResources] = useState<any>(null);
  const [syncRecords, setSyncRecords] = useState<any[]>([]);
  const [backups, setBackups] = useState<any[]>([]);

  const notify = useCallback((text: string, isErr = false) => {
    setBanner({ text, isErr });
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      const [
        h,
        ov,
        doc,
        projs,
        jbs,
        nchs,
        tpcs,
        ds,
        btRuns,
        srcs,
        clms,
        scrs,
        refs,
        asts,
        vcs,
        prons,
        nars,
        tls,
        shs,
        ths,
        pkgs,
        oa,
        anSum,
        anSnaps,
        roles,
        runs,
        res,
        syncs,
        bks,
      ] = await Promise.all([
        apiGet<any>("/health"),
        apiGet<any>("/overview"),
        apiGet<any>("/doctor"),
        apiGet<any[]>("/projects"),
        apiGet<any[]>("/jobs"),
        apiGet<any[]>("/niches"),
        apiGet<any[]>("/topics"),
        apiGet<any[]>("/backtests/datasets"),
        apiGet<any[]>("/backtests/runs"),
        apiGet<any[]>("/provenance/sources"),
        apiGet<any[]>("/provenance/claims"),
        apiGet<any[]>("/scripts"),
        apiGet<any[]>("/references"),
        apiGet<any[]>("/assets"),
        apiGet<any[]>("/narration/voices"),
        apiGet<any[]>("/narration/pronunciations"),
        apiGet<any[]>("/narration/tracks"),
        apiGet<any[]>("/timelines"),
        apiGet<any[]>("/shorts"),
        apiGet<any[]>("/thumbnails"),
        apiGet<any[]>("/publishing/packages"),
        apiGet<any>("/publishing/oauth-status"),
        apiGet<any>("/analytics/summary"),
        apiGet<any[]>("/analytics/snapshots"),
        apiGet<any[]>("/agents/roles"),
        apiGet<any[]>("/agents/runs"),
        apiGet<any>("/resources/status"),
        apiGet<any[]>("/cloud/sync"),
        apiGet<any[]>("/system/backups"),
      ]);

      setHealth(h);
      setOverview(ov);
      setDoctor(doc);
      setProjects(projs);
      if (projs.length > 0 && activeProjectId === null) {
        setActiveProjectId(projs[0].id);
      }
      setJobs(jbs);
      setNiches(nchs);
      setTopics(tpcs);
      setDatasets(ds);
      setBacktestRuns(btRuns);
      setSources(srcs);
      setClaims(clms);
      setScripts(scrs);
      setReferences(refs);
      setAssets(asts);
      setVoices(vcs);
      setPronunciations(prons);
      setNarrations(nars);
      setTimelines(tls);
      setShorts(shs);
      setThumbnails(ths);
      setPackages(pkgs);
      setOauthStatus(oa);
      setAnalyticsSummary(anSum);
      setAnalyticsSnapshots(anSnaps);
      setAgentRoles(roles);
      setAgentRuns(runs);
      setResources(res);
      setSyncRecords(syncs);
      setBackups(bks);
    } catch (err) {
      notify(
        err instanceof Error
          ? `Backend unreachable (${err.message}). Launch FastAPI on port 8000.`
          : "Backend unreachable.",
        true
      );
    } finally {
      setLoading(false);
    }
  }, [activeProjectId, notify]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  const currentPage = STUDIO_PAGES.find((p) => p.id === activePage) ?? STUDIO_PAGES[0];
  const groups = Array.from(new Set(STUDIO_PAGES.map((p) => p.group)));

  return (
    <div className="studio-shell">
      <aside className="sidebar" aria-label="Studio navigation">
        <div className="brand-box">
          <p className="brand-title">
            <span className="brand-dot" />
            AI VIDEO STUDIO
          </p>
          <p className="brand-sub">Local-First YouTube Production Suite</p>
        </div>

        {groups.map((grp) => (
          <div key={grp}>
            <div className="nav-group-label">{grp}</div>
            {STUDIO_PAGES.filter((p) => p.group === grp).map((page) => (
              <button
                type="button"
                key={page.id}
                className={`nav-btn ${activePage === page.id ? "active" : ""}`}
                onClick={() => setActivePage(page.id)}
              >
                <span className="nav-num">{String(page.number).padStart(2, "0")}</span>
                <span>{page.title}</span>
              </button>
            ))}
          </div>
        ))}
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="page-heading">
            <h1>{currentPage.title}</h1>
            <p>{currentPage.subtitle}</p>
          </div>
          <div className="topbar-controls">
            {projects.length > 0 && (
              <select
                value={activeProjectId ?? ""}
                onChange={(e) => setActiveProjectId(Number(e.target.value))}
                aria-label="Active studio project"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    Project #{p.id}: {p.name}
                  </option>
                ))}
              </select>
            )}
            <button type="button" className="secondary" onClick={() => void refreshAll()}>
              Refresh Data
            </button>
            <div className="badges">
              <span className={`badge ${health ? "ok" : "err"}`}>
                {health ? "API Online" : "API Offline"}
              </span>
              <span className="badge ok">€0 Extra Spend</span>
              <span className="badge cyan">Human Gate</span>
            </div>
          </div>
        </header>

        <main className="content-wrap">
          {banner && (
            <div className={`alert ${banner.isErr ? "err" : "ok"}`}>
              {banner.text}
            </div>
          )}

          {loading ? (
            <div className="card">
              <p className="muted">Loading live SQLite studio telemetry...</p>
            </div>
          ) : (
            <>
              {activePage === "overview" && (
                <OverviewPage
                  overview={overview}
                  projects={projects}
                  activeProjectId={activeProjectId}
                  onSelectProject={setActiveProjectId}
                  onNavigate={setActivePage}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "radar" && (
                <OpportunityRadarPage
                  niches={niches}
                  topics={topics}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "backtesting" && (
                <BacktestingPage
                  datasets={datasets}
                  runs={backtestRuns}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "research" && (
                <ResearchWorkspacePage
                  sources={sources}
                  claims={claims}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "scripts" && (
                <ScriptStudioPage
                  scripts={scripts}
                  topics={topics}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "references" && (
                <ReferenceAnalyzerPage
                  references={references}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "prompt-studio" && (
                <PromptStudioPage
                  activeProjectId={activeProjectId}
                  notify={notify}
                  onRefreshStudio={refreshAll}
                />
              )}
              {activePage === "assets" && (
                <AssetLibraryPage
                  assets={assets}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "narration" && (
                <NarrationStudioPage
                  voices={voices}
                  pronunciations={pronunciations}
                  narrations={narrations}
                  scripts={scripts}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "production" && (
                <VideoProductionPage
                  timelines={timelines}
                  scripts={scripts}
                  narrations={narrations}
                  assets={assets}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "shorts" && (
                <ShortsFactoryPage
                  shorts={shorts}
                  timelines={timelines}
                  scripts={scripts}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "thumbnails" && (
                <ThumbnailStudioPage
                  thumbnails={thumbnails}
                  assets={assets}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "publishing" && (
                <PublishingCenterPage
                  packages={packages}
                  oauthStatus={oauthStatus}
                  projects={projects}
                  timelines={timelines}
                  thumbnails={thumbnails}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "analytics" && (
                <AnalyticsPage
                  summary={analyticsSummary}
                  snapshots={analyticsSnapshots}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "agents" && (
                <AgentsControlPage
                  roles={agentRoles}
                  runs={agentRuns}
                  activeProjectId={activeProjectId}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "resources" && (
                <ResourceMonitorPage
                  resources={resources}
                  syncRecords={syncRecords}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
              {activePage === "system" && (
                <SystemHealthPage
                  doctor={doctor}
                  health={health}
                  jobs={jobs}
                  backups={backups}
                  onRefresh={refreshAll}
                  notify={notify}
                />
              )}
            </>
          )}
        </main>
      </div>
    </div>
  );
}
