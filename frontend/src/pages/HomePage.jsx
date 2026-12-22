import { ArrowRight, BarChart3, Hash, Layers3, LineChart, UsersRound } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import "./HomePage.css";

const features = [
  { icon: BarChart3, title: "Content analytics", description: "Review the performance of synced posts and videos across connected channels." },
  { icon: Hash, title: "Hashtag insights", description: "Explore tags used in your content and compare their observed performance by platform." },
  { icon: UsersRound, title: "Shared workspaces", description: "Bring creators, agencies, and marketing teams together around approved data." },
];

function HomeIllustration() {
  return (
    <div className="home-illustration" aria-hidden="true">
      <div className="home-illustration-top"><span><LineChart size={19} /> Content overview</span><Layers3 size={17} /></div>
      <svg className="home-chart" viewBox="0 0 360 170" preserveAspectRatio="none">
        <defs><linearGradient id="home-chart-fill" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#796ce0" stopOpacity=".28" /><stop offset="1" stopColor="#796ce0" stopOpacity=".02" /></linearGradient></defs>
        {[30, 70, 110, 150].map((y) => <path key={y} d={`M0 ${y} H360`} stroke="#e5e3f2" strokeDasharray="4 5" />)}
        <path d="M0 140 C24 140 32 114 54 118 S86 135 106 102 S134 100 154 95 S179 112 201 79 S226 88 248 61 S278 75 300 43 S333 49 360 20 L360 170 L0 170 Z" fill="url(#home-chart-fill)" />
        <path d="M0 140 C24 140 32 114 54 118 S86 135 106 102 S134 100 154 95 S179 112 201 79 S226 88 248 61 S278 75 300 43 S333 49 360 20" fill="none" stroke="#6558d3" strokeWidth="3" strokeLinecap="round" />
      </svg>
      <div className="home-illustration-tags"><span><Hash size={14} /> Hashtags</span><span><UsersRound size={14} /> Audience</span></div>
    </div>
  );
}

export default function HomePage() {
  const { user } = useAuth();
  const workspacePath = user?.role === "admin" ? "/admin/users" : "/dashboard";
  return (
    <main className="public-home">
      <header className="home-header">
        <Link className="brand home-brand" to="/"><span className="brand-mark"><LineChart size={20} strokeWidth={2.5} /></span><span>creator<span className="brand-iq">iq</span></span></Link>
        <nav aria-label="Account navigation">{user ? <Link className="primary-button" to={workspacePath}>Open workspace <ArrowRight size={16} /></Link> : <><Link className="home-signin" to="/login">Sign in</Link><Link className="primary-button" to="/register">Create account <ArrowRight size={16} /></Link></>}</nav>
      </header>
      <section className="home-hero">
        <div className="home-hero-copy"><span className="eyebrow">CREATOR ANALYTICS WORKSPACE</span><h1>Understand your content performance.</h1><p>CreatorIQ brings channel insights, audience trends, and collaboration tools into one workspace.</p><div className="home-actions"><Link className="primary-button" to={user ? workspacePath : "/register"}>{user ? "Open workspace" : "Get started"} <ArrowRight size={16} /></Link>{!user && <Link className="secondary-button" to="/login">Sign in</Link>}</div></div>
        <HomeIllustration />
      </section>
      <section className="home-features" aria-label="CreatorIQ features">{features.map(({ icon: Icon, title, description }) => <article key={title}><span className="home-feature-icon"><Icon size={20} /></span><h2>{title}</h2><p>{description}</p></article>)}</section>
      <footer className="home-footer"><span>© {new Date().getFullYear()} CreatorIQ</span><nav aria-label="Legal pages"><Link to="/privacy">Privacy Policy</Link><Link to="/terms">Terms of Service</Link></nav></footer>
    </main>
  );
}
