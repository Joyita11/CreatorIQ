import { useState } from "react";
import { ArrowLeft, ArrowRight, Check, KeyRound, Mail } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";

export default function PasswordResetPage({ mode }) {
  const isReset = mode === "reset";
  const [searchParams] = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [deliveryHint, setDeliveryHint] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setError("");
    if (isReset && password !== confirmPassword) {
      setError("The passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      if (isReset) {
        await api.resetPassword(searchParams.get("token") || "", password);
        setSuccess(true);
      } else {
        const response = await api.forgotPassword(email);
        setDeliveryHint(response.delivery_hint || "");
        setSuccess(true);
      }
    } catch (problem) { setError(problem.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="password-page">
      <div className="password-card">
        <Link className="brand password-brand" to="/login"><span className="brand-mark"><KeyRound size={18} /></span><span>creator<span className="brand-iq">iq</span></span></Link>
        <div className="password-card-icon">{isReset ? <KeyRound size={19} /> : <Mail size={19} />}</div>
        <span className="eyebrow">ACCOUNT ACCESS</span>
        <h1>{isReset ? "Choose a new password" : "Reset your password"}</h1>
        <p>{isReset ? "Create a new password to get back into your CreatorIQ workspace." : "Enter the email address linked to your account. We’ll send a secure reset link if it matches an active account."}</p>

        {error && <div className="form-error" role="alert">{error}</div>}
        {success ? <div className="password-success" role="status"><span><Check size={16} /></span><div><strong>{isReset ? "Password updated" : "Check your inbox"}</strong><p>{isReset ? "You can sign in with your new password." : "If an active account matches that email, reset instructions have been sent."}</p>{deliveryHint && <small>{deliveryHint}</small>}</div></div> : <form className="password-reset-form" onSubmit={submit}>
          {!isReset ? <label className="field-label">Email address<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label> : <>
            <label className="field-label">New password<input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
            <label className="field-label">Confirm new password<input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} required /></label>
          </>}
          <button className="primary-button auth-submit" type="submit" disabled={busy}>{busy ? "Please wait…" : isReset ? "Set new password" : "Send reset link"}<ArrowRight size={16} /></button>
        </form>}
        <Link className="password-back-link" to="/login"><ArrowLeft size={15} />Back to sign in</Link>
      </div>
    </div>
  );
}
