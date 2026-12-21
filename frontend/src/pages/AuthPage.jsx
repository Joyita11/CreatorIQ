import { ArrowRight, Check, Eye, EyeOff, LineChart, ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api";

const valuePoints = [
  "Creators keep ownership of their connected channels",
  "Agencies and marketing teams work with approved access",
  "Workspace roles keep collaboration organized",
];

export default function AuthPage({ mode }) {
  const isRegister = mode === "register";
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ full_name: "", email: location.state?.email || "", password: "", workspace_type: "creator" });
  const [registered, setRegistered] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (user) return <Navigate to="/dashboard" replace />;

  function updateField(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (isRegister) {
        await api.register(form);
        setRegistered(true);
      } else {
        await signIn({ email: form.email, password: form.password });
        navigate("/dashboard");
      }
    } catch (submitError) {
      setError(submitError.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function openWorkspace() {
    setError("");
    setSubmitting(true);
    try {
      await signIn({ email: form.email, password: form.password });
      navigate("/dashboard");
    } catch (submitError) {
      setError(submitError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-story">
        <Link className="brand auth-brand" to="/">
          <span className="brand-mark"><LineChart size={20} strokeWidth={2.5} /></span>
          <span>creator<span className="brand-iq">iq</span></span>
        </Link>
        <div className="story-content">
          <div className="story-kicker"><Sparkles size={15} /> YOUR CREATOR WORKSPACE</div>
          <h1>Make every<br />piece of content<br /><span>count.</span></h1>
          <p>Bring your content performance and audience insights into one calm, clear workspace.</p>
          <div className="story-checklist">
            {valuePoints.map((point) => <div key={point}><span><Check size={13} /></span>{point}</div>)}
          </div>
        </div>
        <div className="story-footnote"><ShieldCheck size={15} /> Secure sign-in · Built for creators</div>
        <div className="story-decoration story-decoration-one" />
        <div className="story-decoration story-decoration-two" />
      </section>

      <section className="auth-panel">
        <div className="auth-panel-top"><Link to="/">Home</Link><span>{isRegister ? "Already registered?" : "New to CreatorIQ?"}</span><Link to={isRegister ? "/login" : "/register"}>{isRegister ? "Sign in" : "Create an account"}</Link></div>
        <div className="auth-card">
          {registered ? <>
            <div className="auth-card-heading"><div className="auth-icon"><Check size={20} /></div><span className="eyebrow">ACCOUNT CREATED</span><h2>Your account is ready</h2><p>Sign in when you’re ready, or open your workspace now.</p></div>
            {error && <div className="form-error" role="alert">{error}</div>}
            <div className="auth-form"><Link className="primary-button auth-submit" to="/login" state={{ email: form.email, accountCreated: true }}>Go to sign in <ArrowRight size={17} /></Link><button className="secondary-button" type="button" onClick={openWorkspace} disabled={submitting}>{submitting ? "Opening…" : "Open workspace"}</button></div>
          </> : <>
          <div className="auth-card-heading">
            <div className="auth-icon"><LineChart size={20} /></div>
            <span className="eyebrow">{isRegister ? "GET STARTED" : "WELCOME BACK"}</span>
            <h2>{isRegister ? "Create your account" : "Sign in to CreatorIQ"}</h2>
            <p>{isRegister ? "Choose the kind of workspace you’re setting up. You can add or join other workspaces later." : "Pick up where your creator insights left off."}</p>
          </div>

          {!isRegister && location.state?.accountCreated && <div className="form-success" role="status"><Check size={16} /> Account created. You can now sign in.</div>}
          {error && <div className="form-error" role="alert">{error}</div>}
          <form className="auth-form" onSubmit={handleSubmit}>
            {isRegister && (
              <label className="field-label">Full name
                <input name="full_name" value={form.full_name} onChange={updateField} placeholder="Your name" autoComplete="name" required minLength={2} />
              </label>
            )}
            {isRegister && <label className="field-label">I’m setting up a
              <select name="workspace_type" value={form.workspace_type} onChange={updateField}>
                <option value="creator">Content creator workspace</option>
                <option value="agency">Influencer agency workspace</option>
                <option value="marketing">Marketing team workspace</option>
              </select>
              <span className="field-hint">Platform administrator accounts are assigned separately.</span>
            </label>}
            <label className="field-label">Email address
              <input name="email" type="email" value={form.email} onChange={updateField} placeholder="you@example.com" autoComplete="email" required />
            </label>
            <label className="field-label">Password
              <span className="password-wrap">
                <input name="password" type={showPassword ? "text" : "password"} value={form.password} onChange={updateField} placeholder={isRegister ? "At least 8 characters" : "Enter your password"} autoComplete={isRegister ? "new-password" : "current-password"} required minLength={isRegister ? 8 : undefined} />
                <button type="button" className="password-toggle" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"}>
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </span>
            </label>
            {!isRegister && <div className="form-meta"><span>Use your registered email</span><Link to="/forgot-password">Forgot password?</Link></div>}
            <button className="primary-button auth-submit" type="submit" disabled={submitting}>
              {submitting ? "Please wait…" : isRegister ? "Create account" : "Sign in"}
              {!submitting && <ArrowRight size={17} />}
            </button>
          </form>
          <div className="auth-legal">By continuing, you agree to our <span>Terms of Service</span> and <span>Privacy Policy</span>.</div>
          <div className="auth-mobile-switch">{isRegister ? "Already have an account?" : "New to CreatorIQ?"} <Link to={isRegister ? "/login" : "/register"}>{isRegister ? "Sign in" : "Create an account"}</Link></div>
          </>}
        </div>
        <div className="auth-copyright">© 2026 CreatorIQ. All rights reserved.</div>
      </section>
    </div>
  );
}
