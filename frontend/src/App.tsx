import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  BriefcaseBusiness,
  ChevronRight,
  CircleUserRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Search,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
  Users,
  X,
} from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.trim().replace(/\/+$/, "");
const configuredApiOrigin = configuredApiBase
  ? (/^https?:\/\//i.test(configuredApiBase) ? configuredApiBase : `https://${configuredApiBase}`)
  : `http://${window.location.hostname}:8000`;
const API = configuredApiOrigin.endsWith("/api") ? configuredApiOrigin : `${configuredApiOrigin}/api`;
let csrfToken = "";
const SkillConstellation = lazy(() => import("./three/SkillConstellation"));

type Session = {
  user: { id: string; name: string; email: string; role: "student" | "recruiter" | "tpo" | "admin"; college_id?: string };
};

type CookiePreferences = {
  essential: boolean;
  functional: boolean;
  analytics: boolean;
  marketing: boolean;
  policy_version: string;
  updated_at: string | null;
};

type AdminDepartment = { id: string; name: string; code: string };
type AdminCollege = {
  id: string;
  name: string;
  code: string;
  departments: number;
  department_list: AdminDepartment[];
  users: number;
};
type AdminEnrollment = {
  id: string;
  name: string;
  email: string;
  college_id: string | null;
  college_name: string;
  requested_at: string;
};
type AdminAuditLog = {
  id: string;
  action: string;
  details: string;
  college_id: string | null;
  user_id: string | null;
  created_at: string;
};
type AdminInvitation = {
  id: string;
  name: string;
  email: string;
  college_id: string;
  college_name: string;
  role: "tpo";
  status: "pending" | "accepted" | "revoked" | "expired";
  expires_at: string;
  created_at: string;
};
type AdminAccount = {
  id: string;
  name: string;
  email: string;
  role: "student" | "recruiter" | "tpo" | "admin";
  college_id: string | null;
  college_name: string | null;
  is_active: boolean;
  status: "active" | "pending_approval" | "disabled";
  created_at: string;
};
type AdminAccountPage = {
  items: AdminAccount[];
  total: number;
  limit: number;
  offset: number;
};

async function api(path: string, options: RequestInit = {}) {
  const response = await fetch(`${API}${path}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken || document.cookie
        .split("; ")
        .find((row) => row.startsWith("edubridge_csrf="))
        ?.split("=")[1] || "",
      ...options.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(body.detail || "Request failed");
  }
  const result = await response.json();
  if ((path === "/auth/login" || path === "/auth/me") && typeof result.csrf_token === "string") {
    csrfToken = result.csrf_token;
  } else if (path === "/auth/logout") {
    csrfToken = "";
  }
  return result;
}

async function downloadCsv(path: string, filename: string) {
  const response = await fetch(`${API}${path}`, { credentials: "include" });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Unable to download report" }));
    throw new Error(body.detail || "Unable to download report");
  }
  const objectUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
}

function formatDate(value: string) {
  return new Date(value).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

function formatTime(value: string) {
  return new Date(value).toLocaleTimeString("en-IN", {
    hour: "numeric",
    minute: "2-digit",
  });
}

function formatDateTime(value: string) {
  return new Date(value).toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function matchesSearch(values: unknown[], query: string) {
  const term = query.trim().toLowerCase();
  return !term || values.some((value) => String(value ?? "").toLowerCase().includes(term));
}

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [booting, setBooting] = useState(true);
  const [invitationToken, setInvitationToken] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get("invite") || "");
  const [dark, setDark] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const [cookiePreferences, setCookiePreferences] = useState<CookiePreferences | null>(null);
  const [preferencesLoaded, setPreferencesLoaded] = useState(false);
  const [cookieSettingsOpen, setCookieSettingsOpen] = useState(false);
  const [cookieNotice, setCookieNotice] = useState("");

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
  }, [dark]);

  useEffect(() => {
    api("/auth/me")
      .then((user) => setSession({ user }))
      .catch(() => setSession(null))
      .finally(() => setBooting(false));
  }, []);

  useEffect(() => {
    if (!session) {
      setCookiePreferences(null);
      setPreferencesLoaded(false);
      return;
    }
    api("/consent/preferences")
      .then(setCookiePreferences)
      .catch((error) => setCookieNotice(error.message))
      .finally(() => setPreferencesLoaded(true));
  }, [session]);

  async function saveCookiePreferences(preferences: Pick<CookiePreferences, "functional" | "analytics" | "marketing">) {
    try {
      const saved = await api("/consent/preferences", {
        method: "PUT",
        body: JSON.stringify(preferences),
      });
      setCookiePreferences(saved);
      setCookieSettingsOpen(false);
      setCookieNotice("Your privacy preferences were saved.");
    } catch (error) {
      setCookieNotice(error instanceof Error ? error.message : "Unable to save cookie preferences");
    }
  }

  async function logout() {
    await api("/auth/logout", { method: "POST" }).catch(() => undefined);
    setSession(null);
  }

  if (booting) {
    return <main className="login-page"><section className="login-panel"><p>Loading EduBridge AI...</p></section></main>;
  }

  if (invitationToken) {
    return <StaffInvitationAccept token={invitationToken} onComplete={() => {
      void logout();
      window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}`);
      setInvitationToken("");
    }} />;
  }

  if (!session) {
    return <Login onLogin={(next) => {
      setSession(next);
    }} dark={dark} setDark={setDark} />;
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="brand"><span className="brand-mark"><Sparkles size={18} /></span><span>EDUBRIDGE <b>AI</b></span></div>
        <button className="close-sidebar" onClick={() => setSidebarOpen(false)}><X size={18} /></button>
        <Sidebar role={session.user.role} onNavigate={() => setSidebarOpen(false)} />
        <div className="sidebar-footer">
          <div className="avatar">{session.user.name.charAt(0)}</div>
          <div><strong>{session.user.name}</strong><span>{session.user.role === "tpo" ? "T&P Officer" : session.user.role}</span></div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <button className="icon-button menu-button" onClick={() => setSidebarOpen(true)}><Menu size={20} /></button>
          <div className="search"><Search size={17} /><input aria-label="Search visible records" value={searchTerm} onChange={(event) => setSearchTerm(event.target.value)} placeholder="Search visible records..." /></div>
          <div className="top-actions">
            <button className="icon-button" onClick={() => setDark((value) => !value)} aria-label="Toggle theme">{dark ? <Sun size={18} /> : <Moon size={18} />}</button>
            <button className="icon-button" onClick={() => setCookieSettingsOpen(true)} aria-label="Privacy and cookie preferences"><ShieldCheck size={18} /></button>
            <button className="icon-button" aria-label="Signed-in profile" aria-expanded={profileMenuOpen} onClick={() => setProfileMenuOpen((value) => !value)}><CircleUserRound size={19} /></button>
            <button className="icon-button logout" onClick={logout} aria-label="Log out"><LogOut size={18} /></button>
            {profileMenuOpen && <div className="profile-popover"><strong>{session.user.name}</strong><span>{session.user.email}</span><small>{session.user.role === "tpo" ? "T&P Officer" : session.user.role}</small><button onClick={() => { setCookieSettingsOpen(true); setProfileMenuOpen(false); }}>Privacy preferences</button></div>}
          </div>
        </header>
        <section className="content">
          {session.user.role === "student" && <StudentDashboard session={session} searchTerm={searchTerm} />}
          {session.user.role === "recruiter" && <RecruiterDashboard session={session} searchTerm={searchTerm} />}
          {session.user.role === "tpo" && <TPODashboard session={session} searchTerm={searchTerm} />}
          {session.user.role === "admin" && <AdminDashboard session={session} searchTerm={searchTerm} />}
        </section>
      </main>
      {cookieNotice && <div className="cookie-notice" role="status">{cookieNotice}<button className="icon-button" onClick={() => setCookieNotice("")} aria-label="Dismiss message"><X size={15} /></button></div>}
      {preferencesLoaded && cookiePreferences?.updated_at === null && (
        <aside className="cookie-banner" aria-label="Cookie preferences">
          <div><strong>Your privacy, your choice</strong><p>Essential cookies keep your session secure. Optional cookies stay off unless you choose otherwise.</p></div>
          <div className="cookie-actions">
            <button className="secondary-button" onClick={() => setCookieSettingsOpen(true)}>Customize</button>
            <button className="secondary-button" onClick={() => saveCookiePreferences({ functional: false, analytics: false, marketing: false })}>Reject optional</button>
            <button className="primary-button compact" onClick={() => saveCookiePreferences({ functional: true, analytics: true, marketing: true })}>Accept all</button>
          </div>
        </aside>
      )}
      {cookieSettingsOpen && (
        <CookieSettings
          preferences={cookiePreferences}
          onClose={() => setCookieSettingsOpen(false)}
          onSave={saveCookiePreferences}
        />
      )}
    </div>
  );
}

function CookieSettings({
  preferences,
  onClose,
  onSave,
}: {
  preferences: CookiePreferences | null;
  onClose: () => void;
  onSave: (values: Pick<CookiePreferences, "functional" | "analytics" | "marketing">) => void;
}) {
  const [functional, setFunctional] = useState(preferences?.functional || false);
  const [analytics, setAnalytics] = useState(preferences?.analytics || false);
  const [marketing, setMarketing] = useState(preferences?.marketing || false);

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose();
    }}>
      <section className="cookie-dialog" role="dialog" aria-modal="true" aria-labelledby="cookie-title">
        <div className="panel-header"><div><h2 id="cookie-title">Cookie preferences</h2><p>Choose which optional cookies EduBridge AI may use.</p></div><button className="icon-button" onClick={onClose} aria-label="Close preferences"><X size={16} /></button></div>
        <div className="cookie-category"><div><strong>Essential</strong><p>Authentication and security. Always active.</p></div><span className="status verified">Always on</span></div>
        <label className="cookie-category"><span><strong>Functional</strong><p>Remember non-sensitive settings such as theme.</p></span><input type="checkbox" checked={functional} onChange={(event) => setFunctional(event.target.checked)} /></label>
        <label className="cookie-category"><span><strong>Analytics</strong><p>Help us measure product use and performance.</p></span><input type="checkbox" checked={analytics} onChange={(event) => setAnalytics(event.target.checked)} /></label>
        <label className="cookie-category"><span><strong>Marketing</strong><p>Campaign attribution. No advertising trackers are enabled by default.</p></span><input type="checkbox" checked={marketing} onChange={(event) => setMarketing(event.target.checked)} /></label>
        <div className="cookie-dialog-actions">
          <button className="secondary-button" onClick={() => onSave({ functional: false, analytics: false, marketing: false })}>Reject optional</button>
          <button className="primary-button" onClick={() => onSave({ functional, analytics, marketing })}>Save preferences</button>
        </div>
      </section>
    </div>
  );
}

function Login({ onLogin, dark, setDark }: { onLogin: (session: Session) => void; dark: boolean; setDark: (value: boolean) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [collegeCode, setCollegeCode] = useState("");
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setNotice("");
    try {
      if (registering) {
        const result = await api("/auth/register", {
          method: "POST",
          body: JSON.stringify({ name, email, password, college_code: collegeCode }),
        });
        setNotice(result.status === "pending_institution_approval"
          ? "Request received. Your institution must approve the account before you can sign in."
          : "Account request submitted.");
        setRegistering(false);
      } else {
        const result = await api("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
        onLogin(result);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-page">
      <button className="theme-float icon-button" onClick={() => setDark(!dark)}>{dark ? <Sun size={18} /> : <Moon size={18} />}</button>
      <section className="login-hero">
        <div className="brand login-brand"><span className="brand-mark"><Sparkles size={20} /></span><span>EDUBRIDGE <b>AI</b></span></div>
        <div className="hero-copy">
          <p className="eyebrow">Evidence-powered placements</p>
          <h1>Prove your skills.<br /><span>Unlock your career.</span></h1>
          <p>One intelligent platform connecting verified student evidence, recruiter opportunities and accountable placement decisions.</p>
        </div>
      </section>
      <section className="login-panel">
        <form className="login-form" onSubmit={submit}>
          <p className="eyebrow">{registering ? "Student enrollment request" : "Institutional access"}</p>
          <h2>{registering ? "Request access" : "Welcome back"}</h2>
          {registering && <label>Full name<input value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" minLength={2} maxLength={200} required /></label>}
          <label>Email address<input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required /></label>
          {registering && <label>College code<input value={collegeCode} onChange={(event) => setCollegeCode(event.target.value.toUpperCase())} maxLength={20} required /></label>}
          <label>Password<input value={password} onChange={(event) => setPassword(event.target.value)} type="password" minLength={registering ? 12 : undefined} required /></label>
          {error && <p className="error">{error}</p>}
          {notice && <p className="notice">{notice}</p>}
          <button className="primary-button" disabled={loading}>{loading ? "Please wait..." : registering ? "Request student access" : "Sign in"}<ChevronRight size={17} /></button>
          <button type="button" className="link-button" onClick={() => { setRegistering((value) => !value); setError(""); setNotice(""); }}>{registering ? "Back to sign in" : "Request student access"}</button>
        </form>
      </section>
    </main>
  );
}

function StaffInvitationAccept({ token, onComplete }: { token: string; onComplete: () => void }) {
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [acceptedEmail, setAcceptedEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function acceptInvitation(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (password !== confirmation) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const result = await api("/auth/invitations/accept", {
        method: "POST",
        body: JSON.stringify({ token, password }),
      });
      setAcceptedEmail(result.email);
      setPassword("");
      setConfirmation("");
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to accept invitation");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-hero">
        <div className="brand"><span className="brand-mark"><Sparkles size={18} /></span><span>EDUBRIDGE <b>AI</b></span></div>
        <div className="hero-copy"><p className="eyebrow">Secure staff access</p><h1>Join your institution.</h1><p>Set a private password to activate your T&amp;P officer account.</p></div>
      </section>
      <section className="login-panel">
        <div className="login-form">
          <p className="eyebrow">Staff invitation</p>
          <h2>{acceptedEmail ? "Account activated" : "Set your password"}</h2>
          {acceptedEmail ? <>
            <p className="invitation-success">Your T&amp;P officer account for <strong>{acceptedEmail}</strong> is ready. Sign in to continue.</p>
            <button className="primary-button" onClick={onComplete}>Continue to sign in</button>
          </> : <form onSubmit={acceptInvitation}>
            <label>New password<input required type="password" minLength={14} maxLength={128} autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
            <label>Confirm password<input required type="password" minLength={14} maxLength={128} autoComplete="new-password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} /></label>
            <p className="invitation-help">Use at least 14 characters. This invitation is single-use and expires after 72 hours.</p>
            {error && <p className="error" role="alert">{error}</p>}
            <button className="primary-button" type="submit" disabled={submitting}>{submitting ? "Activating..." : "Activate T&P account"}</button>
          </form>}
        </div>
      </section>
    </main>
  );
}

function Sidebar({ role, onNavigate }: { role: string; onNavigate: () => void }) {
  const [active, setActive] = useState("Overview");
  const sections: Record<string, Array<{ label: string; target: string }>> = {
    student: [
      { label: "Overview", target: "student-overview" },
      { label: "My Skills", target: "student-skills" },
      { label: "Learning Path", target: "student-learning" },
      { label: "Opportunities", target: "student-opportunities" },
      { label: "Applications", target: "student-applications" },
    ],
    recruiter: [
      { label: "Overview", target: "recruiter-overview" },
      { label: "Jobs", target: "recruiter-metrics" },
      { label: "Candidates", target: "recruiter-candidates" },
      { label: "Interviews", target: "recruiter-interviews" },
    ],
    tpo: [
      { label: "Overview", target: "tpo-overview" },
      { label: "Placement Analytics", target: "tpo-analytics" },
      { label: "Shortlists", target: "tpo-shortlists" },
      { label: "Evidence Review", target: "tpo-evidence-review" },
      { label: "Enrollments", target: "tpo-enrollments" },
    ],
    admin: [
      { label: "Overview", target: "admin-overview" },
      { label: "Colleges", target: "admin-colleges" },
      { label: "Accounts", target: "admin-users" },
      { label: "Staff access", target: "admin-invitations" },
      { label: "Enrollments", target: "admin-enrollments" },
      { label: "Audit Logs", target: "admin-audit-logs" },
    ],
  };
  return (
    <nav>
      {sections[role].map(({ label, target }, index) => (
        <button className={active === label ? "active" : ""} key={label} onClick={() => {
          setActive(label);
          document.getElementById(target)?.scrollIntoView({ behavior: "smooth", block: "start" });
          onNavigate();
        }}>
          {index === 0 ? <LayoutDashboard size={18} /> : index === 1 ? <Target size={18} /> : index === 2 ? <Users size={18} /> : <BriefcaseBusiness size={18} />}
          {label}
        </button>
      ))}
    </nav>
  );
}

function PageHeader({ eyebrow, title, action, id }: { eyebrow: string; title: string; action?: React.ReactNode; id?: string }) {
  return (
    <div className="page-header" id={id}>
      <div><p className="eyebrow">{eyebrow}</p><h1>{title}</h1></div>
      {action}
    </div>
  );
}

function Metric({ label, value, detail, accent = "blue" }: { label: string; value: string | number; detail: string; accent?: string }) {
  return (
    <article className={`metric-card ${accent}`}>
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </article>
  );
}

function StudentDashboard({ session, searchTerm }: { session: Session; searchTerm: string }) {
  const [currentTime, setCurrentTime] = useState(() => new Date());
  const [profile, setProfile] = useState<any>(null);
  const [skills, setSkills] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [applications, setApplications] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [evidence, setEvidence] = useState<any[]>([]);
  const [gap, setGap] = useState<any>(null);
  const [learningPath, setLearningPath] = useState<any>(null);
  const [learningTaskBusy, setLearningTaskBusy] = useState(false);
  const [showSkillForm, setShowSkillForm] = useState(false);
  const [skillName, setSkillName] = useState("");
  const [skillLevel, setSkillLevel] = useState("1");
  const [skillSaving, setSkillSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [showProjectForm, setShowProjectForm] = useState(false);
  const [showEvidenceForm, setShowEvidenceForm] = useState(false);
  const [projectTitle, setProjectTitle] = useState("");
  const [projectDescription, setProjectDescription] = useState("");
  const [repositoryUrl, setRepositoryUrl] = useState("");
  const [evidenceSkill, setEvidenceSkill] = useState("");
  const [evidenceTitle, setEvidenceTitle] = useState("");
  const [evidenceUrl, setEvidenceUrl] = useState("");
  const [evidenceType, setEvidenceType] = useState("project");
  const [evidenceProject, setEvidenceProject] = useState("");
  const [aptitudeAttempt, setAptitudeAttempt] = useState<any>(null);
  const [assessmentAttempts, setAssessmentAttempts] = useState<any[]>([]);
  const [assessmentResult, setAssessmentResult] = useState<any>(null);
  const [assessmentAnswers, setAssessmentAnswers] = useState<Record<string, number>>({});
  const [assessmentBusy, setAssessmentBusy] = useState(false);

  useEffect(() => {
    const timer = window.setInterval(() => setCurrentTime(new Date()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    Promise.all([
      api("/students/profile"),
      api("/students/skills"),
      api("/jobs"),
      api("/jobs/my-applications"),
      api("/students/projects"),
      api("/students/evidence"),
      api("/assessments/attempts"),
      api("/students/learning-path"),
    ]).then(([profileResult, skillResult, jobResult, applicationResult, projectResult, evidenceResult, attemptResult, learningResult]) => {
      setProfile(profileResult);
      setSkills(skillResult);
      setJobs(jobResult);
      setApplications(applicationResult);
      setProjects(projectResult);
      setEvidence(evidenceResult);
      setAssessmentAttempts(attemptResult);
      setLearningPath(learningResult);
      return api("/ai/skill-gap", {
        method: "POST",
        body: JSON.stringify({ target_role: profileResult.target_role || "Data Analyst" }),
      });
    }).then(setGap).catch((error) => setNotice(error.message));
  }, [session]);

  async function generatePath() {
    try {
      const result = await api("/ai/learning-path", {
        method: "POST",
        body: JSON.stringify({ target_role: profile?.target_role || "Data Analyst" }),
      });
      setLearningPath(await api("/students/learning-path"));
      setNotice(`Learning path generated for ${result.target_role}`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to generate path");
    }
  }

  async function updateLearningTask(module: string, task: string, completed: boolean) {
    if (!learningPath?.id) return;
    setLearningTaskBusy(true);
    try {
      setLearningPath(await api("/students/learning-path/tasks", {
        method: "PUT",
        body: JSON.stringify({
          path_id: learningPath.id,
          module,
          task,
          completed,
        }),
      }));
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to update learning progress");
    } finally {
      setLearningTaskBusy(false);
    }
  }

  async function addSkill(event: React.FormEvent) {
    event.preventDefault();
    setSkillSaving(true);
    try {
      const result = await api("/students/skills", {
        method: "POST",
        body: JSON.stringify({ name: skillName, level: Number(skillLevel) }),
      });
      setSkills(await api("/students/skills"));
      setSkillName("");
      setShowSkillForm(false);
      setNotice(result.created
        ? `${result.name} added as a claimed skill. Link evidence and request officer review to verify it.`
        : `${result.name} is already in your skill profile with status ${result.status}.`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to add skill");
    } finally {
      setSkillSaving(false);
    }
  }

  async function apply(jobId: string) {
    try {
      const result = await api(`/jobs/${jobId}/apply`, { method: "POST" });
      setApplications(await api("/jobs/my-applications"));
      setNotice(`Application submitted — status: ${result.status}`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to apply");
    }
  }

  async function createProject(event: React.FormEvent) {
    event.preventDefault();
    try {
      await api("/students/projects", {
        method: "POST",
        body: JSON.stringify({
          title: projectTitle,
          description: projectDescription,
          repository_url: repositoryUrl || null,
        }),
      });
      setProjects(await api("/students/projects"));
      setProjectTitle("");
      setProjectDescription("");
      setRepositoryUrl("");
      setShowProjectForm(false);
      setNotice("Project added to your portfolio.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to add project");
    }
  }

  async function addEvidence(event: React.FormEvent) {
    event.preventDefault();
    try {
      await api("/students/skills", {
        method: "POST",
        body: JSON.stringify({ name: evidenceSkill, level: 1 }),
      });
      await api("/students/evidence", {
        method: "POST",
        body: JSON.stringify({
          skill_name: evidenceSkill,
          evidence_type: evidenceType,
          title: evidenceTitle,
          evidence_url: evidenceUrl || null,
          project_id: evidenceProject || null,
        }),
      });
      const [nextSkills, nextEvidence] = await Promise.all([
        api("/students/skills"),
        api("/students/evidence"),
      ]);
      setSkills(nextSkills);
      setEvidence(nextEvidence);
      setEvidenceTitle("");
      setEvidenceUrl("");
      setEvidenceProject("");
      setShowEvidenceForm(false);
      setNotice("Evidence submitted for T&P review. It is not marked verified automatically.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to submit evidence");
    }
  }

  async function startAptitude() {
    setAssessmentBusy(true);
    setAssessmentResult(null);
    setAssessmentAnswers({});
    try {
      setAptitudeAttempt(await api("/assessments/aptitude/start", { method: "POST" }));
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to start assessment");
    } finally {
      setAssessmentBusy(false);
    }
  }

  async function submitAptitude(event: React.FormEvent) {
    event.preventDefault();
    if (!aptitudeAttempt) return;
    setAssessmentBusy(true);
    try {
      const result = await api(`/assessments/attempts/${aptitudeAttempt.attempt_id}/submit`, {
        method: "POST",
        body: JSON.stringify({ answers: assessmentAnswers }),
      });
      setAssessmentResult(result);
      setAptitudeAttempt(null);
      setAssessmentAttempts(await api("/assessments/attempts"));
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to submit assessment");
    } finally {
      setAssessmentBusy(false);
    }
  }

  const hour = currentTime.getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";

  return (
    <>
      <PageHeader id="student-overview" eyebrow="Student workspace" title={`${greeting}, ${profile?.name?.split(" ")[0] || "Student"}`} action={<div className="portfolio-actions"><button className="secondary-button" onClick={startAptitude} disabled={assessmentBusy || Boolean(aptitudeAttempt)}>Aptitude practice</button><button className="primary-button compact" onClick={generatePath}><Sparkles size={16} />Generate learning path</button></div>} />
      {notice && <div className="notice">{notice}<button onClick={() => setNotice("")}><X size={14} /></button></div>}
      {assessmentResult && <div className="notice">Aptitude result: {assessmentResult.score}/{assessmentResult.total_questions} ({assessmentResult.percentage}%). This practice score is advisory.</div>}
      <div className="metrics-grid">
        <Metric label="Placement readiness" value={profile?.readiness_score == null ? "—" : `${profile.readiness_score}%`} detail="Advisory score" accent="violet" />
        <Metric label="Verified skills" value={skills.filter((skill) => skill.status === "Verified").length} detail="Human-approved evidence" accent="green" />
        <Metric label="Skill gaps" value={gap?.missing_skills?.length ?? "—"} detail={`For ${profile?.target_role || "Data Analyst"}`} accent="orange" />
        <Metric label="Open opportunities" value={jobs.length} detail="Across your college" accent="blue" />
      </div>
      <div className="dashboard-grid">
        <article className="panel skill-panel" id="student-skills">
          <PanelHeader title="Evidence profile" subtitle="Skill verification status" action={<button className="secondary-button" onClick={() => setShowSkillForm((visible) => !visible)}>{showSkillForm ? "Cancel" : "Add skill"}</button>} />
          {showSkillForm && <form className="skill-claim-form" onSubmit={addSkill}>
            <label>Skill name<input value={skillName} onChange={(event) => setSkillName(event.target.value)} maxLength={100} placeholder="e.g. TypeScript" required /></label>
            <label>Level<select value={skillLevel} onChange={(event) => setSkillLevel(event.target.value)}>{[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{level} / 5</option>)}</select></label>
            <button className="primary-button" disabled={skillSaving}>{skillSaving ? "Saving..." : "Save claimed skill"}</button>
          </form>}
          <div className="skill-list">
            {skills.filter((skill) => matchesSearch([skill.name, skill.category, skill.status], searchTerm)).slice(0, 7).map((skill) => (
              <div className="skill-row" key={skill.name}>
                <div className="skill-icon">{skill.name.charAt(0)}</div>
                <div><strong>{skill.name}</strong><span>Level {skill.level} · {skill.category}</span></div>
                <span className={`status ${skill.status.toLowerCase().replace("-", "")}`}>{skill.status}</span>
              </div>
            ))}
          </div>
        </article>
        <article className="panel learning-path-panel" id="student-learning">
          <PanelHeader title="Personal learning path" subtitle={learningPath?.target_role || profile?.target_role || "Choose a target role"} action={<span className="status observed">{learningPath?.progress || 0}% complete</span>} />
          {learningPath?.roadmap?.length ? <div className="learning-missions">{learningPath.roadmap.filter((mission: any) => matchesSearch([mission.module, ...mission.tasks, mission.project], searchTerm)).map((mission: any) => <article className="mission-card" key={mission.module}><span className="status evidencelinked">{mission.estimated_hours} hours</span><h3>{mission.module}</h3><ul className="learning-task-list">{mission.tasks.map((task: string) => {
            const completed = learningPath.completed_tasks?.some((item: any) => item.module === mission.module && item.task === task) ?? false;
            return <li key={task}><label className={completed ? "completed" : ""}><input type="checkbox" checked={completed} disabled={learningTaskBusy} onChange={(event) => updateLearningTask(mission.module, task, event.currentTarget.checked)} /><span>{task}</span></label></li>;
          })}</ul><p>Project: {mission.project}</p><small>Assessment: {mission.assessment}</small></article>)}</div> : <div className="learning-empty-state"><span className="learning-empty-mark"><Sparkles size={18} /></span><div><strong>Build your next-step roadmap</strong><p>Turn your verified skills into focused learning missions and projects.</p></div><button className="secondary-button" onClick={generatePath}><Sparkles size={15} />Generate my path</button></div>}
        </article>
        <article className="panel skill-intelligence-panel">
          <PanelHeader title="Skill intelligence" subtitle="Explore your skills and evidence" />
          <Suspense fallback={<div className="skill-constellation-fallback" role="status">Loading 3D skill map...</div>}>
            <SkillConstellation skills={skills} />
          </Suspense>
        </article>
      </div>
      {aptitudeAttempt && <form className="panel assessment-panel" onSubmit={submitAptitude}>
        <PanelHeader title="Aptitude practice" subtitle={`30 questions · Submit before ${formatTime(aptitudeAttempt.expires_at)}`} />
        <div className="assessment-questions">{aptitudeAttempt.questions.map((question: any, index: number) => <fieldset className="assessment-question" key={question.id}>
          <legend>{index + 1}. {question.prompt}</legend>
          <small>{question.category} · {question.topic}</small>
          <div className="assessment-options">{question.choices.map((choice: string, choiceIndex: number) => <label key={`${question.id}-${choiceIndex}`}><input type="radio" name={question.id} checked={assessmentAnswers[question.id] === choiceIndex} onChange={() => setAssessmentAnswers((values) => ({ ...values, [question.id]: choiceIndex }))} /><span>{choice}</span></label>)}</div>
        </fieldset>)}</div>
        <div className="assessment-submit"><span>{Object.keys(assessmentAnswers).length} of {aptitudeAttempt.questions.length} answered</span><button className="primary-button" disabled={assessmentBusy}>{assessmentBusy ? "Submitting..." : "Submit assessment"}</button></div>
      </form>}
      <article className="panel assessment-history"><PanelHeader title="Assessment history" subtitle="Your submitted aptitude practice attempts" />
        {assessmentAttempts.length ? <div className="review-list">{assessmentAttempts.map((attempt) => <div className="review-row" key={attempt.id}><div><strong>{attempt.type} practice</strong><span>{formatDate(attempt.started_at)}</span></div><span className="status observed">{attempt.score == null ? "In progress" : `${attempt.score}/${attempt.total_questions}`}</span></div>)}</div> : <p className="empty-state">Complete an assessment to see your results here.</p>}
      </article>
      <article className="panel opportunities" id="student-opportunities">
        <PanelHeader title="Recommended opportunities" subtitle="Matched from demonstrated and academic evidence" />
        <div className="job-list">
          {jobs.filter((job) => matchesSearch([job.title, job.company, job.location, ...job.required_skills], searchTerm)).slice(0, 5).map((job) => (
            <div className="job-row" key={job.id}>
              <div className="company-mark">{job.company.charAt(0)}</div>
              <div className="job-title"><strong>{job.title}</strong><span>{job.company} · {job.location}</span></div>
              <div className="skill-tags">{job.required_skills.slice(0, 3).map((skill: string) => <span key={skill}>{skill}</span>)}</div>
              <strong className="package">₹{job.package_lpa} LPA</strong>
              <button className="secondary-button" onClick={() => apply(job.id)}>Apply</button>
            </div>
          ))}
        </div>
      </article>
      <article className="panel application-panel" id="student-applications">
        <PanelHeader title="My applications" subtitle="Status of submitted applications" />
        {applications.some((application) => matchesSearch([application.job_title, application.company, application.status], searchTerm)) ? <div className="review-list">{applications.filter((application) => matchesSearch([application.job_title, application.company, application.status], searchTerm)).map((application) => (
          <div className="review-row" key={application.id}>
            <div><strong>{application.job_title}</strong><span>{application.company} · Applied {formatDate(application.applied_at)}</span></div>
            <span className={`status ${application.status === "Shortlisted" ? "verified" : application.status === "Rejected" ? "claimed" : "observed"}`}>{application.status}</span>
          </div>
        ))}</div> : <p className="empty-state">Your submitted applications will appear here.</p>}
      </article>
      <div className="portfolio-heading">
        <div><p className="eyebrow">Proof of skills</p><h2>Projects & evidence</h2></div>
        <div className="portfolio-actions">
          <button className="secondary-button" onClick={() => setShowEvidenceForm((value) => !value)}>Link evidence</button>
          <button className="primary-button compact" onClick={() => setShowProjectForm((value) => !value)}>Add project</button>
        </div>
      </div>
      {(showProjectForm || showEvidenceForm) && <div className="dashboard-grid">
        {showProjectForm && <form className="panel portfolio-form" onSubmit={createProject}>
          <h3>New project</h3>
          <label>Project title<input value={projectTitle} onChange={(event) => setProjectTitle(event.target.value)} maxLength={200} required /></label>
          <label>Description<textarea value={projectDescription} onChange={(event) => setProjectDescription(event.target.value)} maxLength={5000} rows={3} /></label>
          <label>Public repository URL<input type="url" value={repositoryUrl} onChange={(event) => setRepositoryUrl(event.target.value)} placeholder="https://" /></label>
          <button className="primary-button">Save project</button>
        </form>}
        {showEvidenceForm && <form className="panel portfolio-form" onSubmit={addEvidence}>
          <h3>Link skill evidence</h3>
          <label>Skill<input value={evidenceSkill} onChange={(event) => setEvidenceSkill(event.target.value)} list="student-skill-options" maxLength={100} required /><datalist id="student-skill-options">{skills.map((skill) => <option key={skill.name} value={skill.name} />)}</datalist></label>
          <label>Evidence title<input value={evidenceTitle} onChange={(event) => setEvidenceTitle(event.target.value)} maxLength={200} required /></label>
          <label>Evidence type<select value={evidenceType} onChange={(event) => setEvidenceType(event.target.value)}><option value="project">Project</option><option value="certificate">Certificate</option><option value="assessment">Assessment</option><option value="competition">Competition</option><option value="mentor_attestation">Mentor attestation</option><option value="other">Other</option></select></label>
          <label>Evidence URL<input type="url" value={evidenceUrl} onChange={(event) => setEvidenceUrl(event.target.value)} placeholder="https://" /></label>
          {projects.length > 0 && <label>Related project<select value={evidenceProject} onChange={(event) => setEvidenceProject(event.target.value)}><option value="">None</option>{projects.map((project) => <option key={project.id} value={project.id}>{project.title}</option>)}</select></label>}
          <button className="primary-button">Submit for review</button>
        </form>}
      </div>}
      <div className="dashboard-grid">
        <article className="panel"><PanelHeader title="Project portfolio" subtitle={`${projects.length} projects`} />        {projects.filter((project) => matchesSearch([project.title, project.description], searchTerm)).length ? <div className="review-list">{projects.filter((project) => matchesSearch([project.title, project.description], searchTerm)).map((project) => <div className="review-row" key={project.id}><div><strong>{project.title}</strong><span>{project.description || "No description"}{project.repository_url && <> · <a href={project.repository_url} target="_blank" rel="noreferrer">Repository</a></>}</span></div></div>)}</div> : <p className="empty-state">Add projects to connect skills with real work.</p>}</article>
        <article className="panel"><PanelHeader title="Evidence review" subtitle="Claims stay unverified until an officer reviews them" />{evidence.filter((item) => matchesSearch([item.title, item.skill, item.type, item.status], searchTerm)).length ? <div className="review-list">{evidence.filter((item) => matchesSearch([item.title, item.skill, item.type, item.status], searchTerm)).map((item) => <div className="review-row" key={item.id}><div><strong>{item.title} · {item.skill}</strong><span>{item.type} · {item.verification_reason || "Awaiting review"}</span></div><span className={`status ${item.status === "Verified" ? "verified" : item.status === "Rejected" ? "claimed" : "evidencelinked"}`}>{item.status}</span></div>)}</div> : <p className="empty-state">Add evidence to support your claimed skills.</p>}</article>
      </div>
    </>
  );
}

function RecruiterDashboard({ session, searchTerm }: { session: Session; searchTerm: string }) {
  const [jobs, setJobs] = useState<any[]>([]);
  const [companies, setCompanies] = useState<any[]>([]);
  const [candidates, setCandidates] = useState<any[]>([]);
  const [interviews, setInterviews] = useState<any[]>([]);
  const [selectedJob, setSelectedJob] = useState("");
  const [notice, setNotice] = useState("");
  const [showJobForm, setShowJobForm] = useState(false);
  const [companyId, setCompanyId] = useState("");
  const [jobTitle, setJobTitle] = useState("");
  const [jobLocation, setJobLocation] = useState("Remote");
  const [jobDescription, setJobDescription] = useState("");
  const [packageLpa, setPackageLpa] = useState("0");
  const [minimumCgpa, setMinimumCgpa] = useState("0");
  const [requiredSkills, setRequiredSkills] = useState("");
  const [scheduleApplication, setScheduleApplication] = useState("");
  const [interviewAt, setInterviewAt] = useState("");
  const [meetingLink, setMeetingLink] = useState("");

  useEffect(() => {
    Promise.all([api("/jobs"), api("/companies"), api("/placement/interviews")]).then(([jobResult, companyResult, interviewResult]) => {
      setJobs(jobResult);
      setCompanies(companyResult);
      setInterviews(interviewResult);
      if (jobResult[0]) setSelectedJob(jobResult[0].id);
      if (companyResult[0]) setCompanyId(companyResult[0].id);
    }).catch((error) => setNotice(error.message));
  }, [session]);

  useEffect(() => {
    if (!selectedJob) return;
    api(`/jobs/${selectedJob}/candidates`).then(setCandidates).catch((error) => setNotice(error.message));
  }, [selectedJob, session]);

  async function createJob(event: React.FormEvent) {
    event.preventDefault();
    try {
      const created = await api("/jobs", {
        method: "POST",
        body: JSON.stringify({
          company_id: companyId,
          title: jobTitle,
          location: jobLocation,
          description: jobDescription,
          package_lpa: Number(packageLpa),
          minimum_cgpa: Number(minimumCgpa),
          required_skills: requiredSkills.split(",").map((skill) => skill.trim()).filter(Boolean),
        }),
      });
      const nextJobs = await api("/jobs");
      setJobs(nextJobs);
      setSelectedJob(created.id);
      setShowJobForm(false);
      setJobTitle("");
      setJobDescription("");
      setNotice("Opportunity posted and is available to eligible students in your institution.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to post opportunity");
    }
  }

  async function scheduleInterview(event: React.FormEvent) {
    event.preventDefault();
    try {
      await api("/placement/interviews", {
        method: "POST",
        body: JSON.stringify({
          application_id: scheduleApplication,
          scheduled_at: new Date(interviewAt).toISOString(),
          mode: "Online",
          meeting_link: meetingLink || null,
        }),
      });
      setInterviews(await api("/placement/interviews"));
      setScheduleApplication("");
      setInterviewAt("");
      setMeetingLink("");
      setNotice("Interview scheduled for the approved candidate.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to schedule interview");
    }
  }

  return (
    <>
      <PageHeader id="recruiter-overview" eyebrow="Recruiter workspace" title="Talent pipeline" action={<button className="primary-button compact" onClick={() => setShowJobForm((value) => !value)}><BriefcaseBusiness size={16} />Post opportunity</button>} />
      {notice && <div className="notice">{notice}</div>}
      {showJobForm && <form className="panel job-form" id="recruiter-job-form" onSubmit={createJob}>
        <h2>New opportunity</h2>
        <div className="job-form-grid">
          <label>Company<select value={companyId} onChange={(event) => setCompanyId(event.target.value)} required>{companies.map((company) => <option key={company.id} value={company.id}>{company.name}</option>)}</select></label>
          <label>Job title<input value={jobTitle} onChange={(event) => setJobTitle(event.target.value)} maxLength={200} required /></label>
          <label>Location<input value={jobLocation} onChange={(event) => setJobLocation(event.target.value)} maxLength={200} required /></label>
          <label>Package (LPA)<input type="number" min="0" max="1000" step="0.1" value={packageLpa} onChange={(event) => setPackageLpa(event.target.value)} /></label>
          <label>Minimum CGPA<input type="number" min="0" max="10" step="0.1" value={minimumCgpa} onChange={(event) => setMinimumCgpa(event.target.value)} /></label>
          <label>Required skills, comma separated<input value={requiredSkills} onChange={(event) => setRequiredSkills(event.target.value)} placeholder="Python, SQL, Communication" /></label>
        </div>
        <label>Description<textarea value={jobDescription} onChange={(event) => setJobDescription(event.target.value)} maxLength={10000} rows={3} /></label>
        <div className="portfolio-actions"><button type="button" className="secondary-button" onClick={() => setShowJobForm(false)}>Cancel</button><button className="primary-button" disabled={!companies.length}>Publish job</button></div>
      </form>}
      <div className="metrics-grid" id="recruiter-metrics">
        <Metric label="Active jobs" value={jobs.length} detail="Open opportunities" accent="blue" />
        <Metric label="Candidate matches" value={candidates.length} detail="For selected role" accent="violet" />
        <Metric label="Eligible candidates" value={candidates.filter((row) => row.eligible).length} detail="Academic criteria met" accent="green" />
        <Metric label="Top match" value={candidates[0] ? `${candidates[0].match_percentage}%` : "—"} detail="Highest explainable score" accent="orange" />
      </div>
      <article className="panel" id="recruiter-candidates">
        <PanelHeader title="Matched candidates" subtitle="Evidence and eligibility details" action={
          <select value={selectedJob} onChange={(event) => setSelectedJob(event.target.value)} aria-label="Select job">
            {jobs.map((job) => <option value={job.id} key={job.id}>{job.title}</option>)}
          </select>
        } />
        <div className="table-wrap">
          <table><thead><tr><th>Candidate</th><th>CGPA</th><th>Match</th><th>Matched skills</th><th>Eligibility</th><th>Action</th></tr></thead>
            <tbody>{candidates.filter((candidate) => matchesSearch([candidate.name, candidate.application_status, ...candidate.matched_skills], searchTerm)).slice(0, 10).map((candidate) => (
              <tr key={candidate.id}><td><strong>{candidate.name}</strong></td><td>{candidate.cgpa}</td><td><b className="match-score">{candidate.match_percentage}%</b></td><td><div className="skill-tags">{candidate.matched_skills.slice(0, 3).map((skill: string) => <span key={skill}>{skill}</span>)}</div></td><td><span className={`status ${candidate.eligible ? "verified" : "claimed"}`}>{candidate.eligible ? "Eligible" : "Review"}</span></td><td>{candidate.application_status === "Shortlisted" && <button className="secondary-button" onClick={() => setScheduleApplication(candidate.application_id)}>Schedule</button>}</td></tr>
            ))}</tbody>
          </table>
        </div>
      </article>
      {scheduleApplication && <form className="panel job-form" onSubmit={scheduleInterview}>
        <h2>Schedule an interview</h2>
        <div className="job-form-grid"><label>Interview date and time (your local time)<input type="datetime-local" value={interviewAt} onChange={(event) => setInterviewAt(event.target.value)} required /></label><label>Meeting link (optional)<input type="url" value={meetingLink} onChange={(event) => setMeetingLink(event.target.value)} placeholder="https://" /></label></div>
        <div className="portfolio-actions"><button type="button" className="secondary-button" onClick={() => setScheduleApplication("")}>Cancel</button><button className="primary-button">Schedule interview</button></div>
      </form>}
      <article className="panel" id="recruiter-interviews"><PanelHeader title="Interviews" subtitle="Scheduled conversations with shortlisted candidates" />
        {interviews.filter((interview) => matchesSearch([interview.student_name, interview.job_title, interview.status], searchTerm)).length ? <div className="review-list">{interviews.filter((interview) => matchesSearch([interview.student_name, interview.job_title, interview.status], searchTerm)).map((interview) => <div className="review-row" key={interview.id}><div><strong>{interview.student_name} · {interview.job_title}</strong><span>{formatDateTime(interview.scheduled_at)} · {interview.mode}</span></div><span className="status observed">{interview.status}</span></div>)}</div> : <p className="empty-state">No interviews scheduled yet.</p>}
      </article>
    </>
  );
}

function TPODashboard({ session, searchTerm }: { session: Session; searchTerm: string }) {
  const [analytics, setAnalytics] = useState<any>(null);
  const [jobs, setJobs] = useState<any[]>([]);
  const [shortlists, setShortlists] = useState<any[]>([]);
  const [evidenceQueue, setEvidenceQueue] = useState<any[]>([]);
  const [enrollments, setEnrollments] = useState<any[]>([]);
  const [approvingEnrollmentId, setApprovingEnrollmentId] = useState("");
  const [verificationReasons, setVerificationReasons] = useState<Record<string, string>>({});
  const [shortlistReasons, setShortlistReasons] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");

  useEffect(() => {
    Promise.all([
      api("/placement/analytics"),
      api("/jobs"),
      api("/placement/shortlists"),
      api("/students/evidence/review"),
      api("/admin/enrollments"),
    ]).then(([analyticsResult, jobsResult, shortlistResult, evidenceResult, enrollmentResult]) => {
      setAnalytics(analyticsResult);
      setJobs(jobsResult);
      setShortlists(shortlistResult);
      setEvidenceQueue(evidenceResult);
      setEnrollments(enrollmentResult);
    }).catch((error) => setNotice(error.message));
  }, [session]);

  async function approveEnrollment(enrollmentId: string) {
    setApprovingEnrollmentId(enrollmentId);
    try {
      await api(`/admin/enrollments/${enrollmentId}/approve`, { method: "POST" });
      setEnrollments((items) => items.filter((item) => item.id !== enrollmentId));
      setNotice("Student enrollment approved.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to approve enrollment");
    } finally {
      setApprovingEnrollmentId("");
    }
  }

  async function downloadPlacementReport() {
    try {
      await downloadCsv("/reports/placements", "placement-report.csv");
      setNotice("Placement report downloaded.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to download report");
    }
  }

  async function recommend() {
    try {
      await api("/placement/shortlists", {
        method: "POST",
        body: JSON.stringify({ job_id: jobs[0]?.id }),
      });
      setShortlists(await api("/placement/shortlists"));
      setNotice("Explainable shortlist recommendation created for T&P review.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to create shortlist");
    }
  }

  async function decide(shortlistId: string, decision: "Approved" | "Rejected") {
    const reason = shortlistReasons[shortlistId]?.trim();
    if (!reason || reason.length < 3) {
      setNotice("Enter a reason before recording a shortlist decision.");
      return;
    }
    try {
      await api("/placement/approvals", {
        method: "POST",
        body: JSON.stringify({ shortlist_id: shortlistId, decision, reason }),
      });
      setShortlists(await api("/placement/shortlists"));
      setNotice(`Candidate decision recorded: ${decision.toLowerCase()}.`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to update candidate decision");
    }
  }

  async function reviewEvidence(evidenceId: string, decision: "Verified" | "Rejected") {
    const reason = verificationReasons[evidenceId]?.trim();
    if (!reason || reason.length < 3) {
      setNotice("Enter a review reason before recording an evidence decision.");
      return;
    }
    try {
      await api(`/students/evidence/${evidenceId}/verification`, {
        method: "POST",
        body: JSON.stringify({ decision, reason }),
      });
      setEvidenceQueue(await api("/students/evidence/review"));
      setNotice(`Evidence decision recorded: ${decision.toLowerCase()}.`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to review evidence");
    }
  }

  const chartData = useMemo(() => [
    { name: "Applications", value: analytics?.applications || 0 },
    { name: "Shortlisted", value: analytics?.shortlisted || 0 },
    { name: "Students", value: analytics?.students || 0 },
  ], [analytics]);

  return (
    <>
      <PageHeader id="tpo-overview" eyebrow="T&P officer workspace" title="Placement command center" action={<div className="portfolio-actions"><button className="secondary-button" onClick={downloadPlacementReport}>Download report</button><button className="primary-button compact" onClick={recommend} disabled={!jobs[0]}><Sparkles size={16} />Create shortlist</button></div>} />
      {notice && <div className="notice">{notice}</div>}
      <div className="metrics-grid">
        <Metric label="Placement rate" value={`${analytics?.placement_rate ?? 0}%`} detail={`${analytics?.offers ?? 0} offers recorded`} accent="violet" />
        <Metric label="Verified skill coverage" value={`${analytics?.verified_skill_coverage ?? 0}%`} detail="Based on recorded skill claims" accent="green" />
        <Metric label="Gap closure" value={analytics?.skill_gap_closure_rate == null ? "—" : `${analytics.skill_gap_closure_rate}%`} detail="No learning progress recorded yet" accent="blue" />
        <Metric label="Recruiter engagement" value={analytics?.recruiter_engagement_score == null ? "—" : `${analytics.recruiter_engagement_score}%`} detail="Metric unavailable" accent="orange" />
      </div>
      <EnrollmentReview id="tpo-enrollments" enrollments={enrollments} searchTerm={searchTerm} onApprove={approveEnrollment} approvingId={approvingEnrollmentId} />
      <div className="dashboard-grid">
        <article className="panel" id="tpo-analytics"><PanelHeader title="Placement funnel" subtitle="Workflow volume" /><div className="chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={chartData} margin={{ top: 10, right: 4, left: -24, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" axisLine={false} tickLine={false} /><YAxis axisLine={false} tickLine={false} /><Tooltip /><Bar dataKey="value" fill="var(--accent)" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div></article>
        <article className="panel" id="tpo-shortlists"><PanelHeader title="Review queue" subtitle="Recommendations require human approval" /><div className="review-list">{shortlists.filter((item) => matchesSearch([item.student_name, item.job_title, item.approval_status], searchTerm)).slice(0, 5).map((item) => <div className="review-row" key={item.id}><div><strong>{item.student_name}</strong><span>{item.job_title} · {item.approval_status}</span></div>{item.approval_status === "Pending" ? <div className="review-actions"><input aria-label={`Decision reason for ${item.student_name}`} placeholder="Reason required" value={shortlistReasons[item.id] || ""} onChange={(event) => setShortlistReasons((value) => ({ ...value, [item.id]: event.target.value }))} maxLength={1000} /><button className="secondary-button" onClick={() => decide(item.id, "Rejected")}>Reject</button><button className="primary-button compact" onClick={() => decide(item.id, "Approved")}>Approve</button></div> : <span className={`status ${item.approval_status === "Approved" ? "verified" : "claimed"}`}>{item.approval_status}</span>}</div>)}{shortlists.length === 0 && <p className="empty-state">No shortlist recommendations awaiting review.</p>}</div></article>
      </div>
      <article className="panel evidence-review-panel" id="tpo-evidence-review">
        <PanelHeader title="Skill evidence verification" subtitle="Review evidence before skills become verified" />
        {evidenceQueue.filter((item) => matchesSearch([item.student_name, item.skill, item.title, item.type], searchTerm)).length ? <div className="evidence-review-list">{evidenceQueue.filter((item) => matchesSearch([item.student_name, item.skill, item.title, item.type], searchTerm)).map((item) => <div className="evidence-review-row" key={item.id}>
          <div className="evidence-review-copy"><strong>{item.student_name} · {item.skill}</strong><span>{item.title} · {item.type}{item.url && <> · <a href={item.url} target="_blank" rel="noreferrer">Open evidence</a></>}</span></div>
          <input aria-label={`Review reason for ${item.title}`} placeholder="Reason required" value={verificationReasons[item.id] || ""} onChange={(event) => setVerificationReasons((value) => ({ ...value, [item.id]: event.target.value }))} maxLength={1000} />
          <div className="review-actions"><button className="secondary-button" onClick={() => reviewEvidence(item.id, "Rejected")}>Reject</button><button className="primary-button compact" onClick={() => reviewEvidence(item.id, "Verified")}>Verify</button></div>
        </div>)}</div> : <p className="empty-state">No student evidence is waiting for review.</p>}
      </article>
    </>
  );
}

function AdminDashboard({ session, searchTerm }: { session: Session; searchTerm: string }) {
  const [colleges, setColleges] = useState<AdminCollege[]>([]);
  const [logs, setLogs] = useState<AdminAuditLog[]>([]);
  const [enrollments, setEnrollments] = useState<AdminEnrollment[]>([]);
  const [invitations, setInvitations] = useState<AdminInvitation[]>([]);
  const [accountPage, setAccountPage] = useState<AdminAccountPage>({ items: [], total: 0, limit: 50, offset: 0 });
  const [accountRoleFilter, setAccountRoleFilter] = useState("all");
  const [accountsLoading, setAccountsLoading] = useState(true);
  const [accountsError, setAccountsError] = useState("");
  const [approvingEnrollmentId, setApprovingEnrollmentId] = useState("");
  const [notice, setNotice] = useState("");
  const [loadError, setLoadError] = useState("");
  const [loading, setLoading] = useState(true);
  const [showCollegeForm, setShowCollegeForm] = useState(false);
  const [collegeName, setCollegeName] = useState("");
  const [collegeCode, setCollegeCode] = useState("");
  const [creatingCollege, setCreatingCollege] = useState(false);
  const [departmentDrafts, setDepartmentDrafts] = useState<Record<string, { name: string; code: string }>>({});
  const [creatingDepartmentId, setCreatingDepartmentId] = useState("");
  const [showInvitationForm, setShowInvitationForm] = useState(false);
  const [invitationDraft, setInvitationDraft] = useState({ name: "", email: "", college_id: "" });
  const [creatingInvitation, setCreatingInvitation] = useState(false);
  const [createdInvitationLink, setCreatedInvitationLink] = useState("");
  const [revokingInvitationId, setRevokingInvitationId] = useState("");

  async function loadAdminData() {
    setLoading(true);
    setLoadError("");
    try {
      const [collegeResult, logResult, enrollmentResult, invitationResult] = await Promise.all([
        api("/admin/colleges"),
        api("/admin/audit-logs"),
        api("/admin/enrollments"),
        api("/admin/invitations"),
      ]);
      if (collegeResult.some((college: AdminCollege) => !Array.isArray(college.department_list))) {
        throw new Error("The admin API is outdated. Restart the backend and retry.");
      }
      setColleges(collegeResult);
      setLogs(logResult);
      setEnrollments(enrollmentResult);
      setInvitations(invitationResult);
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : "Unable to load administrator workspace");
    } finally {
      setLoading(false);
    }
  }

  async function loadAccounts(offset: number) {
    setAccountsLoading(true);
    setAccountsError("");
    const params = new URLSearchParams({ limit: "50", offset: String(offset) });
    if (searchTerm.trim()) params.set("search", searchTerm.trim());
    if (accountRoleFilter !== "all") params.set("role", accountRoleFilter);
    try {
      setAccountPage(await api(`/admin/users?${params.toString()}`));
    } catch (error) {
      setAccountsError(error instanceof Error ? error.message : "Unable to load platform accounts");
    } finally {
      setAccountsLoading(false);
    }
  }

  useEffect(() => {
    void loadAdminData();
  }, [session.user.id]);

  useEffect(() => {
    const timer = window.setTimeout(() => void loadAccounts(0), 250);
    return () => window.clearTimeout(timer);
  }, [session.user.id, searchTerm, accountRoleFilter]);

  async function refreshAuditLog() {
    try {
      setLogs(await api("/admin/audit-logs"));
    } catch (error) {
      setNotice(`Changes were saved, but the audit log could not be refreshed: ${error instanceof Error ? error.message : "request failed"}`);
    }
  }

  async function approveEnrollment(enrollmentId: string) {
    setApprovingEnrollmentId(enrollmentId);
    setNotice("");
    try {
      await api(`/admin/enrollments/${enrollmentId}/approve`, { method: "POST" });
      setEnrollments((items) => items.filter((item) => item.id !== enrollmentId));
      setNotice("Student enrollment approved.");
      void loadAccounts(accountPage.offset);
      await refreshAuditLog();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to approve enrollment");
    } finally {
      setApprovingEnrollmentId("");
    }
  }

  async function createCollege(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingCollege(true);
    setNotice("");
    try {
      const created = await api("/admin/colleges", {
        method: "POST",
        body: JSON.stringify({ name: collegeName.trim(), code: collegeCode.trim().toUpperCase() }),
      });
      setColleges((items) => [{
        ...created,
        departments: 0,
        department_list: [],
        users: 0,
      }, ...items]);
      setCollegeName("");
      setCollegeCode("");
      setShowCollegeForm(false);
      setNotice("Institution created.");
      await refreshAuditLog();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to create institution");
    } finally {
      setCreatingCollege(false);
    }
  }

  async function createDepartment(event: React.FormEvent<HTMLFormElement>, collegeId: string) {
    event.preventDefault();
    const draft = departmentDrafts[collegeId] || { name: "", code: "" };
    setCreatingDepartmentId(collegeId);
    setNotice("");
    try {
      const created = await api(`/admin/colleges/${collegeId}/departments`, {
        method: "POST",
        body: JSON.stringify({ name: draft.name.trim(), code: draft.code.trim().toUpperCase() }),
      });
      setColleges((items) => items.map((college) => {
        if (college.id !== collegeId) return college;
        const departmentList = [...college.department_list, created]
          .sort((left, right) => left.name.localeCompare(right.name));
        return { ...college, departments: departmentList.length, department_list: departmentList };
      }));
      setDepartmentDrafts((items) => ({ ...items, [collegeId]: { name: "", code: "" } }));
      setNotice("Department added.");
      await refreshAuditLog();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to create department");
    } finally {
      setCreatingDepartmentId("");
    }
  }

  async function createStaffInvitation(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreatingInvitation(true);
    setNotice("");
    try {
      const created = await api("/admin/invitations", {
        method: "POST",
        body: JSON.stringify(invitationDraft),
      });
      const { acceptance_path: acceptancePath, ...invitation } = created;
      setInvitations((items) => [invitation, ...items]);
      setCreatedInvitationLink(new URL(acceptancePath, window.location.origin).toString());
      setInvitationDraft({ name: "", email: "", college_id: "" });
      setShowInvitationForm(false);
      setNotice("Staff invitation created. Share its link through an approved channel; no email was sent.");
      await refreshAuditLog();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to create staff invitation");
    } finally {
      setCreatingInvitation(false);
    }
  }

  async function copyInvitationLink() {
    try {
      await navigator.clipboard.writeText(createdInvitationLink);
      setNotice("Invitation link copied. Share it only with the intended staff member.");
    } catch {
      setNotice("Clipboard access was unavailable. Select and copy the invitation link manually.");
    }
  }

  async function revokeStaffInvitation(invitationId: string, email: string) {
    if (!window.confirm(`Revoke the invitation for ${email}? The link will stop working immediately.`)) return;
    setRevokingInvitationId(invitationId);
    setNotice("");
    try {
      await api(`/admin/invitations/${invitationId}/revoke`, { method: "POST" });
      setInvitations((items) => items.map((invitation) => invitation.id === invitationId
        ? { ...invitation, status: "revoked" }
        : invitation));
      setNotice("Staff invitation revoked.");
      await refreshAuditLog();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to revoke invitation");
    } finally {
      setRevokingInvitationId("");
    }
  }

  async function downloadPlacementReport() {
    try {
      await downloadCsv("/reports/placements", "placement-report.csv");
      setNotice("Placement report downloaded.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Unable to download report");
    }
  }

  const visibleColleges = colleges.filter((college) => matchesSearch([
    college.name,
    college.code,
    ...college.department_list.flatMap((department) => [department.name, department.code]),
  ], searchTerm));
  const totalUsers = colleges.reduce((sum, college) => sum + college.users, 0);
  const totalDepartments = colleges.reduce((sum, college) => sum + college.departments, 0);
  const pendingInvitations = invitations.filter((invitation) => invitation.status === "pending").length;

  return (
    <>
      <PageHeader
        id="admin-overview"
        eyebrow="Platform administration"
        title="Institution management"
        action={<div className="admin-header-actions">
          <button className="secondary-button" onClick={() => { void loadAdminData(); void loadAccounts(accountPage.offset); }} disabled={loading || accountsLoading}>Refresh data</button>
          <button className="secondary-button" onClick={downloadPlacementReport}>Download placement report</button>
        </div>}
      />
      {notice && <div className="notice" role="status">{notice}</div>}
      {loadError && <div className="notice notice-error" role="alert">
        <span>{loadError}</span>
        <button className="secondary-button compact" onClick={() => void loadAdminData()} disabled={loading}>Retry</button>
      </div>}
      <div className="metrics-grid">
        <Metric label="Institutions" value={colleges.length} detail="Registered tenant organizations" accent="blue" />
        <Metric label="Institution users" value={totalUsers} detail="Accounts scoped to registered institutions" accent="violet" />
        <Metric label="Departments" value={totalDepartments} detail="Academic units configured" accent="green" />
        <Metric label="Pending access" value={enrollments.length + pendingInvitations} detail={`${enrollments.length} student · ${pendingInvitations} staff`} accent="orange" />
      </div>
      {!loading && colleges.length === 0 && <section className="panel admin-onboarding">
        <PanelHeader title="Set up your institution" subtitle="Start with the real organization; no sample records are created." />
        <div className="admin-onboarding-body">
          <ol className="admin-setup-steps">
            <li><span>01</span><div><strong>Register the institution</strong><p>Create its name and unique access code.</p></div></li>
            <li><span>02</span><div><strong>Add academic departments</strong><p>Organize enrollment requests under the right unit.</p></div></li>
            <li><span>03</span><div><strong>Invite staff and review access</strong><p>Share secure officer invitations and approve student requests.</p></div></li>
          </ol>
          <button className="primary-button" onClick={() => setShowCollegeForm(true)}>Create your first institution</button>
        </div>
      </section>}
      <article className="panel admin-institutions" id="admin-colleges">
        <PanelHeader
          title="Institutions and departments"
          subtitle="Manage tenant organizations, access codes, and academic structure"
          action={<button className="secondary-button" onClick={() => setShowCollegeForm((value) => !value)}>{showCollegeForm ? "Cancel" : "Add institution"}</button>}
        />
          {showCollegeForm && <form className="job-form" onSubmit={createCollege}>
            <div className="job-form-grid">
              <label>Institution name<input required minLength={2} maxLength={200} value={collegeName} onChange={(event) => setCollegeName(event.target.value)} /></label>
              <label>Institution code<input required minLength={2} maxLength={20} pattern="[A-Za-z0-9_-]+" value={collegeCode} onChange={(event) => setCollegeCode(event.target.value)} /></label>
            </div>
            <div className="portfolio-actions"><button className="primary-button compact" type="submit" disabled={creatingCollege}>{creatingCollege ? "Creating..." : "Create institution"}</button></div>
          </form>}
        {loading && colleges.length === 0 ? <p className="empty-state" role="status">Loading institution data…</p> :
          visibleColleges.length ? <div className="admin-institution-list">{visibleColleges.map((college) => {
            const draft = departmentDrafts[college.id] || { name: "", code: "" };
            return <section className="admin-institution-card" key={college.id}>
              <div className="admin-institution-summary">
                <div className="company-mark">{college.code.charAt(0)}</div>
                <div className="admin-institution-name"><strong>{college.name}</strong><span>Access code: <b>{college.code}</b></span></div>
                <div className="admin-institution-metrics"><span><strong>{college.users}</strong> users</span><span><strong>{college.departments}</strong> departments</span></div>
              </div>
              <details className="admin-department-management">
                <summary>Manage departments <span>{college.departments} configured</span></summary>
                <form className="admin-department-form" onSubmit={(event) => createDepartment(event, college.id)}>
                  <label>Department name<input required minLength={2} maxLength={200} value={draft.name} onChange={(event) => setDepartmentDrafts((items) => ({ ...items, [college.id]: { ...draft, name: event.target.value } }))} /></label>
                  <label>Department code<input required minLength={2} maxLength={20} pattern="[A-Za-z0-9_-]+" value={draft.code} onChange={(event) => setDepartmentDrafts((items) => ({ ...items, [college.id]: { ...draft, code: event.target.value } }))} /></label>
                  <button className="primary-button compact" type="submit" disabled={creatingDepartmentId === college.id}>{creatingDepartmentId === college.id ? "Adding..." : "Add department"}</button>
                </form>
                {college.department_list.length ? <div className="admin-department-list">{college.department_list.map((department) => <span className="admin-department-tag" key={department.id}><strong>{department.name}</strong><small>{department.code}</small></span>)}</div> :
                  <p className="empty-state">No departments yet. Add the first academic unit above.</p>}
              </details>
            </section>;
          })}</div> :
            <p className="empty-state">{colleges.length ? "No institutions match your search." : "Create an institution to begin onboarding real students."}</p>}
      </article>
      <article className="panel admin-accounts" id="admin-users">
        <PanelHeader
          title="Platform accounts"
          subtitle="Search and review account roles, institution membership, and access status"
          action={<select aria-label="Filter accounts by role" value={accountRoleFilter} onChange={(event) => setAccountRoleFilter(event.target.value)}>
            <option value="all">All roles</option>
            <option value="student">Students</option>
            <option value="tpo">T&amp;P officers</option>
            <option value="recruiter">Recruiters</option>
            <option value="admin">Administrators</option>
          </select>}
        />
        {accountsError && <p className="notice notice-error" role="alert">{accountsError}</p>}
        {accountsLoading && accountPage.items.length === 0 ? <p className="empty-state" role="status">Loading accounts…</p> :
          accountPage.items.length ? <>
            <div className="admin-account-list">{accountPage.items.map((account) => <div className="admin-account-row" key={account.id}>
              <div className="admin-account-person"><strong>{account.name}</strong><span>{account.email} · {account.college_name || "Platform-wide account"}</span></div>
              <span className="admin-account-role">{account.role === "tpo" ? "T&P officer" : account.role}</span>
              <span className={`admin-account-status ${account.status}`}>{account.status === "pending_approval" ? "Pending approval" : account.status === "disabled" ? "Disabled" : "Active"}</span>
              <small>Joined {formatDate(account.created_at)}</small>
            </div>)}</div>
            <footer className="admin-account-pagination">
              <span>Showing {accountPage.offset + 1}–{Math.min(accountPage.offset + accountPage.items.length, accountPage.total)} of {accountPage.total}</span>
              <div>
                <button className="secondary-button compact" disabled={accountsLoading || accountPage.offset === 0} onClick={() => void loadAccounts(Math.max(0, accountPage.offset - accountPage.limit))}>Previous</button>
                <button className="secondary-button compact" disabled={accountsLoading || accountPage.offset + accountPage.items.length >= accountPage.total} onClick={() => void loadAccounts(accountPage.offset + accountPage.limit)}>Next</button>
              </div>
            </footer>
          </> : <p className="empty-state">{accountsLoading ? "Loading accounts…" : searchTerm.trim() ? "No accounts match your search." : "No platform accounts found for this filter."}</p>}
      </article>
      <article className="panel admin-invitations" id="admin-invitations">
        <PanelHeader
          title="Staff access"
          subtitle="Invite institution T&P officers with expiring, single-use setup links"
          action={<button className="secondary-button" onClick={() => setShowInvitationForm((value) => !value)} disabled={colleges.length === 0}>{showInvitationForm ? "Cancel" : "Invite staff"}</button>}
        />
        <p className="admin-invitation-guidance">Invitations are not emailed. Copy the generated link and share it using your institution’s approved channel. Links expire after 72 hours.</p>
        {showInvitationForm && <form className="admin-invitation-form" onSubmit={createStaffInvitation}>
          <label>Staff member name<input required minLength={2} maxLength={200} value={invitationDraft.name} onChange={(event) => setInvitationDraft((draft) => ({ ...draft, name: event.target.value }))} /></label>
          <label>Institution email<input required type="email" autoComplete="email" value={invitationDraft.email} onChange={(event) => setInvitationDraft((draft) => ({ ...draft, email: event.target.value }))} /></label>
          <label>Institution<select required value={invitationDraft.college_id} onChange={(event) => setInvitationDraft((draft) => ({ ...draft, college_id: event.target.value }))}>
            <option value="">Select an institution</option>
            {colleges.map((college) => <option value={college.id} key={college.id}>{college.name}</option>)}
          </select></label>
          <button className="primary-button compact" type="submit" disabled={creatingInvitation}>{creatingInvitation ? "Creating link..." : "Create secure invitation"}</button>
        </form>}
        {createdInvitationLink && <div className="admin-invitation-link" role="status">
          <div><strong>New invitation link</strong><span>Copy it now; the link is shown only when created.</span></div>
          <input aria-label="New staff invitation link" readOnly value={createdInvitationLink} onFocus={(event) => event.currentTarget.select()} />
          <button className="secondary-button compact" onClick={() => void copyInvitationLink()}>Copy link</button>
        </div>}
        {invitations.filter((invitation) => matchesSearch([invitation.name, invitation.email, invitation.college_name, invitation.status], searchTerm)).length ? <div className="admin-invitation-list">
          {invitations.filter((invitation) => matchesSearch([invitation.name, invitation.email, invitation.college_name, invitation.status], searchTerm)).map((invitation) => <div className="admin-invitation-row" key={invitation.id}>
            <div className="admin-invitation-person"><strong>{invitation.name}</strong><span>{invitation.email} · {invitation.college_name} · T&amp;P officer</span></div>
            <div className="admin-invitation-meta"><span className={`admin-invitation-status ${invitation.status}`}>{invitation.status}</span><small>{invitation.status === "pending" ? `Expires ${formatDateTime(invitation.expires_at)}` : `Created ${formatDateTime(invitation.created_at)}`}</small></div>
            {invitation.status === "pending" && <button className="secondary-button compact" disabled={revokingInvitationId === invitation.id} onClick={() => void revokeStaffInvitation(invitation.id, invitation.email)}>{revokingInvitationId === invitation.id ? "Revoking..." : "Revoke"}</button>}
          </div>)}
        </div> : <p className="empty-state">{invitations.length ? "No invitations match your search." : "No staff invitations yet. Invite a T&P officer to delegate institution operations."}</p>}
      </article>
      <div className="dashboard-grid admin-workflows">
        <EnrollmentReview id="admin-enrollments" enrollments={enrollments} searchTerm={searchTerm} onApprove={approveEnrollment} approvingId={approvingEnrollmentId} />
        <article className="panel" id="admin-audit-logs">
          <PanelHeader title="Audit activity" subtitle="Recent administrative changes and governance events" />
          {logs.filter((log) => matchesSearch([log.action, log.details, log.created_at], searchTerm)).length ? <div className="admin-audit-list">
            {logs.filter((log) => matchesSearch([log.action, log.details, log.created_at], searchTerm)).slice(0, 10).map((log) => <div className="admin-audit-row" key={log.id}>
              <div><strong>{log.action.replace(/_/g, " ")}</strong><span>{log.details || "System event"}</span></div>
              <small>{formatDate(log.created_at)} · {formatTime(log.created_at)}</small>
            </div>)}
          </div> : <p className="empty-state">{logs.length ? "No audit events match your search." : "Administrative activity will appear here."}</p>}
        </article>
      </div>
    </>
  );
}

function EnrollmentReview({ id, enrollments, searchTerm, onApprove, approvingId }: {
  id: string;
  enrollments: AdminEnrollment[];
  searchTerm: string;
  onApprove: (id: string) => void;
  approvingId: string;
}) {
  const visibleEnrollments = enrollments.filter((item) => matchesSearch([item.name, item.email, item.college_name], searchTerm));
  return (
    <article className="panel" id={id}>
      <PanelHeader title="Student enrollment requests" subtitle="Approve pending accounts before students can sign in" />
      {visibleEnrollments.length ? <div className="review-list">{visibleEnrollments.map((item) => <div className="review-row" key={item.id}>
        <div><strong>{item.name}</strong><span>{item.email} · {item.college_name} · Requested {formatDate(item.requested_at)}</span></div>
        <button className="primary-button compact" disabled={approvingId === item.id} onClick={() => onApprove(item.id)}>{approvingId === item.id ? "Approving..." : "Approve"}</button>
      </div>)}</div> : <p className="empty-state">{enrollments.length ? "No requests match your search." : "No pending student enrollment requests."}</p>}
    </article>
  );
}

function PanelHeader({ title, subtitle, action }: { title: string; subtitle: string; action?: React.ReactNode }) {
  return (
    <header className="panel-header"><div><h2>{title}</h2><p>{subtitle}</p></div>{action}</header>
  );
}
