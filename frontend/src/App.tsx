import { useState } from "react";

import { LoginScreen } from "./components/LoginScreen";
import { PromptComposer } from "./components/PromptComposer";
import { StudioLayout } from "./components/StudioLayout";
import { Toast } from "./components/Toast";
import { VideoCard } from "./components/VideoCard";
import { VideoLibrary } from "./components/VideoLibrary";
import { useModels } from "./hooks/useModels";
import { useSession } from "./hooks/useSession";
import { useToast } from "./hooks/useToast";
import { useVideoLibrary } from "./hooks/useVideoLibrary";

function App() {
  const session = useSession();
  const { models, error: modelsError } = useModels(Boolean(session.user));
  const library = useVideoLibrary(Boolean(session.user));
  const toast = useToast();
  const [generating, setGenerating] = useState(false);
  const activeVideos = library.videos.filter((video) => ["queued", "processing", "cancelling"].includes(video.status)).slice(0, 3);
  const queuedCount = library.videos.filter((video) => video.status === "queued").length;

  const login = async () => {
    try {
      await session.login();
    } catch (error) {
      toast.show(error instanceof Error ? error.message : "Could not sign in.");
    }
  };
  const logout = async () => {
    try {
      await session.logout();
    } catch (error) {
      toast.show(error instanceof Error ? error.message : "Could not sign out.");
    }
  };
  const generate = async (request: Parameters<typeof library.create>[0]) => {
    setGenerating(true);
    try {
      await library.create(request);
      toast.show("Your video is in the queue.");
    } finally {
      setGenerating(false);
    }
  };
  const retry = async (id: string) => {
    try {
      await library.retry(id);
      toast.show("Generation queued again.");
    } catch (error) {
      toast.show(error instanceof Error ? error.message : "Could not retry this video.");
    }
  };
  const cancel = async (id: string) => {
    try {
      await library.cancel(id);
      toast.show("Render cancellation requested.");
    } catch (error) {
      toast.show(error instanceof Error ? error.message : "Could not cancel this render.");
    }
  };
  const remove = async (id: string) => {
    try {
      await library.remove(id);
      toast.show("Video removed from your library.");
    } catch (error) {
      toast.show(error instanceof Error ? error.message : "Could not remove this video.");
    }
  };

  if (session.loading) return <div className="app-loading" role="status">Opening your local studio…</div>;
  if (!session.user) return <><LoginScreen error={session.error} onLogin={login} /><Toast message={toast.message} onDismiss={toast.dismiss} /></>;

  return (
    <StudioLayout user={session.user} videoCount={library.videos.length} onLogout={logout}>
      <div className="workspace">
        <div className="intro">
          <div className="eyebrow"><span className="sparkle">✳</span> YOUR IDEAS, IN MOTION</div>
          <h1>Make a little <span>movie magic.</span></h1>
          <p>Describe a scene. Choose your model. Your next favorite video is a prompt away.</p>
        </div>
        {(modelsError || library.error) && <div className="form-error app-error" role="alert">{modelsError || library.error}</div>}
        <div className="studio-grid">
          <div id="create"><PromptComposer models={models} busy={generating} onSubmit={generate} /></div>
          <aside className="side-column">
            <section className="preview-panel panel">
              <div className="section-heading preview-heading">
                <div><span className="step-tag">02</span><h2>Your canvas</h2></div>
                <span className="muted-count">{library.videos.length} {library.videos.length === 1 ? "VIDEO" : "VIDEOS"}</span>
              </div>
              {activeVideos.length ? (
                <div className="video-list">
                  {queuedCount > 0 && <p className="model-hint">{queuedCount} render{queuedCount === 1 ? "" : "s"} queued; this GPU processes them one at a time.</p>}
                  {activeVideos.map((video) => <VideoCard key={video.id} compact video={video} models={models} onRetry={retry} onCancel={cancel} onRemove={remove} />)}
                </div>
              ) : (
                <div className="empty-canvas">
                  <div className="empty-art">
                    <div className="orbit orbit-one" /><div className="orbit orbit-two" />
                    <div className="art-core"><span>✳</span></div>
                    <span className="art-star star-one">✦</span><span className="art-star star-two">✧</span>
                  </div>
                  <strong>A blank canvas, full of possibility.</strong>
                  <p>Your finished videos will show up in the library, ready to watch and save.</p>
                </div>
              )}
            </section>
            <section className="model-note panel" id="about">
              <div className="note-icon">✳</div>
              <div><strong>Made for local creativity</strong><p>Open weights, no cloud rendering, no per-video fees. Your prompts and videos stay on this machine.</p></div>
            </section>
            <div className="footnote">GPU RENDERS RUN ONE AT A TIME <span>·</span> QUEUE MULTIPLE JOBS FROM THE FORM</div>
          </aside>
        </div>
        <VideoLibrary videos={library.videos} models={models} onRetry={retry} onCancel={cancel} onRemove={remove} />
        <footer className="footer"><span>LOCAL VIDEO STUDIO</span><span>Open source · Runs on your hardware</span></footer>
      </div>
      <Toast message={toast.message} onDismiss={toast.dismiss} />
    </StudioLayout>
  );
}

export default App;
