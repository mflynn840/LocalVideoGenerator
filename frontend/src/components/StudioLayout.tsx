import type { PropsWithChildren } from "react";

import type { SessionUser } from "../types";

interface StudioLayoutProps extends PropsWithChildren {
  user: SessionUser;
  videoCount: number;
  onLogout: () => void;
}

export function StudioLayout({ user, videoCount, onLogout, children }: StudioLayoutProps) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/" aria-label="Local Video home">
          <span className="brand-mark" aria-hidden="true">L</span>
          <span><strong>LOCAL</strong><small>VIDEO STUDIO</small></span>
        </a>
        <div className="sidebar-label">WORKSPACE</div>
        <a className="nav-item active" href="#create"><span className="nav-icon">✳</span> Create video</a>
        <a className="nav-item" href="#library"><span className="nav-icon">▤</span> Your library <span className="nav-count">{videoCount}</span></a>
        <div className="sidebar-spacer" />
        <div className="local-card">
          <span className="local-dot" />
          <div><strong>Private by design</strong><small>Generation stays on your machine</small></div>
        </div>
        <div className="profile">
          <div className="avatar">{user.display_name.slice(0, 1).toUpperCase()}</div>
          <div className="profile-name"><strong>{user.display_name} workspace</strong><small>Local account</small></div>
          <button className="icon-button" type="button" aria-label="Sign out" title="Sign out" onClick={onLogout}>↗</button>
        </div>
      </aside>
      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumbs">Studio <span>/</span> <strong>Create</strong></div>
          <div className="topbar-right">
            <span className="engine-indicator"><i /> LOCAL ENGINE</span>
            <a className="help-button" href="#about">How it works</a>
          </div>
        </header>
        {children}
      </main>
    </div>
  );
}
