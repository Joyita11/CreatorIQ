import { ArrowLeft, LineChart } from "lucide-react";
import { Link } from "react-router-dom";
import "./LegalPage.css";

const policies = {
  privacy: {
    title: "Privacy Policy",
    intro: "This policy describes the information CreatorIQ processes when you create an account, connect a social channel, or use a shared workspace.",
    sections: [
      {
        title: "Information CreatorIQ processes",
        paragraphs: [
          "Account information includes your name, email address, password hash, workspace type, and workspace membership. CreatorIQ does not store your account password as readable text.",
          "When you connect YouTube, Instagram, Facebook Pages, or LinkedIn, CreatorIQ receives the account and channel details, content information, and analytics that you authorize the platform to provide. The exact data depends on the platform, the permissions you grant, and the information that platform makes available.",
          "CreatorIQ also stores information you add to the product, such as revenue records, collaboration proposals, report schedules, notifications, and workspace access settings. The browser stores your sign-in session and workspace preferences so the app can work.",
        ],
      },
      {
        title: "How Google data is used",
        paragraphs: [
          "For YouTube, CreatorIQ requests permission to view your account and read YouTube Analytics reports. It uses this information to sync your channel, videos, performance metrics, and available audience reports into your CreatorIQ workspace.",
          "CreatorIQ uses Google user data only to provide the features you request. It does not sell Google user data, use it for advertising, or use it to train generalized AI or machine-learning models. Google data is not shared with another workspace unless you explicitly grant that workspace access through CreatorIQ.",
        ],
      },
      {
        title: "How information is used and shared",
        paragraphs: [
          "CreatorIQ uses information to authenticate accounts, operate dashboards, sync connected channels, create reports, manage collaborations, and enforce workspace permissions.",
          "A creator workspace owner can explicitly share selected analytics or revenue information with an agency or marketing workspace. Sync access is a separate permission. Platform administrators manage user accounts but do not receive blanket access to creator tokens or analytics.",
          "CreatorIQ uses hosting and database providers to run the website and API. Connected social platforms process authorization and provide data under their own terms and privacy policies. CreatorIQ does not sell personal information or OAuth tokens.",
        ],
      },
      {
        title: "Security and retention",
        paragraphs: [
          "Passwords are stored as one-way hashes. Provider access and refresh tokens are encrypted before storage in the application database. The browser receives channel labels and sync status, not provider tokens.",
          "Disconnecting a social account deletes its associated synchronized records from CreatorIQ. YouTube analytics are removed after 30 days without a successful sync. Generated report files are retained for up to 90 days, and in-app notifications for up to 180 days.",
        ],
      },
      {
        title: "Your choices and requests",
        paragraphs: [
          "You can disconnect a connected channel from CreatorIQ and revoke CreatorIQ’s access from the relevant social platform. You can review or revoke workspace sharing through the workspace access controls.",
          "To ask about, correct, or request deletion of your CreatorIQ account information, email the contact below from the address associated with your account. Account deletion is handled by the platform administrator.",
        ],
      },
      {
        title: "Contact and policy updates",
        paragraphs: [
          "For privacy questions or requests, contact mukherjeejoyita11@gmail.com. CreatorIQ may update this policy when its features or data practices change. The current version and its effective date are shown here.",
        ],
      },
    ],
  },
  terms: {
    title: "Terms of Service",
    intro: "These terms apply when you create a CreatorIQ account or use its analytics and collaboration features.",
    sections: [
      {
        title: "Your account",
        paragraphs: [
          "Provide accurate account information and keep your sign-in credentials secure. You are responsible for activity performed through your account and for promptly contacting CreatorIQ if you believe your account has been used without permission.",
          "Choose a workspace type that accurately describes your organization. Platform administrator access is assigned separately and is not available through ordinary registration.",
        ],
      },
      {
        title: "Connected platforms and content",
        paragraphs: [
          "Connect only social accounts that you own or are authorized to manage. You are responsible for complying with the terms and permissions of YouTube, Meta, LinkedIn, and any other platform you connect.",
          "You retain your rights to content and data you provide. CreatorIQ receives only the access needed for the features and permissions you authorize. You can disconnect an account in CreatorIQ; doing so removes its associated synchronized records from the app.",
        ],
      },
      {
        title: "Workspace sharing and activity",
        paragraphs: [
          "Creators control whether an agency or marketing workspace can view their analytics or revenue. Sync access is separate. Do not use CreatorIQ to access another workspace’s information without its permission.",
          "You are responsible for information you enter into revenue records, collaboration proposals, and reports, and for checking that it is appropriate to share with workspace members.",
        ],
      },
      {
        title: "Availability and third-party data",
        paragraphs: [
          "CreatorIQ depends on third-party APIs. Platform permissions, returned metrics, and API availability can change, and some analytics may be delayed or unavailable. CreatorIQ does not guarantee that every metric will be present or that the service will always be available.",
          "Analytics and reports are informational and should be checked against the source platform when accuracy is important. CreatorIQ does not guarantee campaign, audience, or revenue outcomes.",
        ],
      },
      {
        title: "Acceptable use and account removal",
        paragraphs: [
          "Do not attempt to access data without permission, interfere with the service, misuse connected platform credentials, or use CreatorIQ unlawfully. CreatorIQ may restrict or remove accounts that violate these terms or put users or the service at risk.",
          "To request removal of your account, contact mukherjeejoyita11@gmail.com from the email address associated with the account. Account deletion is performed by a platform administrator.",
        ],
      },
      {
        title: "Changes and contact",
        paragraphs: [
          "These terms may be updated when the service changes. The current version and effective date are shown here. Questions about these terms can be sent to mukherjeejoyita11@gmail.com.",
        ],
      },
    ],
  },
};

export default function LegalPage({ type = "privacy" }) {
  const policy = policies[type] || policies.privacy;

  return (
    <main className="legal-page">
      <header className="legal-header">
        <Link className="brand legal-brand" to="/">
          <span className="brand-mark"><LineChart size={20} strokeWidth={2.5} /></span>
          <span>creator<span className="brand-iq">iq</span></span>
        </Link>
        <Link className="legal-home-link" to="/"><ArrowLeft size={15} /> Back to CreatorIQ</Link>
      </header>

      <article className="legal-document">
        <span className="legal-eyebrow">CREATORIQ · {type === "terms" ? "SERVICE TERMS" : "PRIVACY"}</span>
        <h1>{policy.title}</h1>
        <p className="legal-effective">Effective date: December 22, 2026</p>
        <p className="legal-intro">{policy.intro}</p>
        {policy.sections.map((section) => (
          <section key={section.title}>
            <h2>{section.title}</h2>
            {section.paragraphs.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
          </section>
        ))}
        <div className="legal-contact"><strong>Contact</strong><a href="mailto:mukherjeejoyita11@gmail.com">mukherjeejoyita11@gmail.com</a></div>
      </article>

      <footer className="legal-footer">
        <span>© {new Date().getFullYear()} CreatorIQ</span>
        <nav aria-label="Legal pages"><Link to="/privacy">Privacy Policy</Link><Link to="/terms">Terms of Service</Link></nav>
      </footer>
    </main>
  );
}
