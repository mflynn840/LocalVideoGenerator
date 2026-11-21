interface LoginScreenProps {
  error: string | null;
  onLogin: () => void;
}

export function LoginScreen({ error, onLogin }: LoginScreenProps) {
  return (
    <main className="login-overlay">
      <section className="login-card">
        <div className="brand-mark login-mark" aria-hidden="true">L</div>
        <div className="eyebrow">YOUR PRIVATE VIDEO STUDIO</div>
        <h1>Welcome to your<br /><span>creative space.</span></h1>
        <p>Sign in to your local guest workspace. No password, accounts stay on this machine.</p>
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="generate-button" type="button" onClick={onLogin}>
          Enter as guest <span className="button-arrow">→</span>
        </button>
        <small>Development-friendly guest access · Not intended for public hosting</small>
      </section>
    </main>
  );
}
