import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { LayoutGrid, ShieldCheck, Briefcase, User, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, ROLES } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { toast } from "sonner";

const demoOptions = [
  { role: "admin", icon: ShieldCheck, blurb: "Full access · manage users, jobs, notices" },
  { role: "hod", icon: Briefcase, blurb: "Assign tasks · monitor team progress" },
  { role: "executive", icon: User, blurb: "Executive workspace · my tasks" },
  { role: "non_executive", icon: User, blurb: "Non-executive · ground operations" },
];

export default function Login() {
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const [showRegister, setShowRegister] = useState(false);
  const [emailInput, setEmailInput] = useState("");
  const [submitting, setSubmitting] = useState(null);

  // REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH
  const handleGoogleLogin = () => {
    if (showRegister) {
      // Validate email format before sending
      const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!re.test(emailInput.trim())) {
        toast.error("Please enter a valid email to register");
        return;
      }
    }
    const redirectUrl = window.location.origin + "/dashboard";
    window.location.href = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
  };

  const handleDemo = async (role) => {
    try {
      setSubmitting(role);
      const { data } = await api.post("/auth/demo-login", { role });
      setUser(data);
      toast.success(`Signed in as ${ROLES[role].label}`);
      navigate("/dashboard");
    } catch (e) {
      toast.error("Demo login failed");
    } finally {
      setSubmitting(null);
    }
  };

  return (
    <div className="min-h-screen bg-aurora bg-grid relative overflow-hidden">
      {/* Top bar with DMP logo */}
      <header className="absolute top-0 inset-x-0 z-20 flex items-center justify-between px-8 py-6">
        <div className="flex items-center gap-3" data-testid="dmp-logo">
          <div className="w-10 h-10 rounded-md bg-gradient-to-br from-blue-500 to-cyan-400 flex items-center justify-center shadow-lg shadow-blue-500/20">
            <LayoutGrid className="w-5 h-5 text-slate-950" strokeWidth={2.5} />
          </div>
          <div className="leading-none">
            <div className="font-heading font-extrabold text-white text-xl tracking-tight">DMP</div>
            <div className="label-up mt-1 text-[10px]">Department Management Portal</div>
          </div>
        </div>
        <div className="hidden md:flex items-center gap-2 text-xs text-slate-400 font-mono-ui">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" /> SECURE · v1.0
        </div>
      </header>

      <main className="min-h-screen flex items-center justify-center px-4 py-24">
        <div className="w-full max-w-5xl grid lg:grid-cols-5 gap-8 fade-up">
          {/* Left: brand panel */}
          <section className="lg:col-span-2 flex flex-col justify-center">
            <div className="label-up text-blue-400">Internal Access</div>
            <h1 className="font-heading font-extrabold text-white text-4xl sm:text-5xl mt-3 tracking-tight leading-[1.05]">
              The control room for your <span className="text-blue-400">department.</span>
            </h1>
            <p className="text-slate-400 mt-5 max-w-md leading-relaxed">
              Track jobs, manage assets, publish circulars and monitor team progress — all from a single, role-aware command center.
            </p>
            <div className="mt-8 grid grid-cols-2 gap-3 max-w-md">
              {["Sectional Highlights", "Pending Jobs", "Asset Consumption", "Job Progress", "Circulars", "Notices"].map((t) => (
                <div key={t} className="text-xs text-slate-500 font-mono-ui flex items-center gap-2">
                  <span className="w-1 h-1 rounded-full bg-blue-400" /> {t}
                </div>
              ))}
            </div>
          </section>

          {/* Right: glass auth card */}
          <section className="lg:col-span-3">
            <div className="glass glass-hover rounded-2xl p-8 sm:p-10">
              <div className="label-up text-slate-400">{showRegister ? "Create Account" : "Sign In"}</div>
              <h2 className="font-heading font-bold text-white text-2xl sm:text-3xl mt-2">
                {showRegister ? "Register with your work email" : "Welcome back"}
              </h2>
              <p className="text-sm text-slate-400 mt-2">
                {showRegister ? "Only valid emails will be allowed. We use Google to verify identity." : "Continue with Google or use a demo account to explore."}
              </p>

              {showRegister && (
                <div className="mt-6">
                  <label className="label-up text-slate-400">Email</label>
                  <input
                    type="email"
                    value={emailInput}
                    onChange={(e) => setEmailInput(e.target.value)}
                    placeholder="you@department.gov.in"
                    className="mt-2 w-full bg-[#080B14]/70 border border-white/10 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 text-white placeholder:text-slate-500 rounded-md p-3 outline-none transition"
                    data-testid="register-email-input"
                  />
                  <p className="text-xs text-slate-500 mt-2">After Continue, Google will verify this email.</p>
                </div>
              )}

              <Button
                onClick={handleGoogleLogin}
                data-testid="login-google-btn"
                className="mt-6 w-full bg-white text-slate-950 hover:bg-slate-100 h-12 rounded-md font-semibold flex items-center justify-center gap-3 transition-transform active:scale-[0.98]"
              >
                <svg width="20" height="20" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.1c-.22-.66-.35-1.36-.35-2.1s.13-1.44.35-2.1V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.83z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84C6.71 7.31 9.14 5.38 12 5.38z"/></svg>
                Continue with Google
              </Button>

              <div className="flex items-center gap-4 my-6">
                <div className="h-px flex-1 bg-white/10" />
                <span className="text-xs text-slate-500 tracking-wider">OR TRY A DEMO ROLE</span>
                <div className="h-px flex-1 bg-white/10" />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {demoOptions.map(({ role, icon: Icon, blurb }) => (
                  <button
                    key={role}
                    onClick={() => handleDemo(role)}
                    disabled={submitting === role}
                    data-testid={`demo-login-${role}`}
                    className="text-left p-4 rounded-lg border border-white/10 bg-slate-900/40 hover:border-blue-500/40 hover:bg-slate-900/60 transition-all group disabled:opacity-50"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Icon className="w-4 h-4 text-blue-400" />
                        <span className="font-heading font-semibold text-white text-sm">{ROLES[role].label}</span>
                      </div>
                      <ArrowRight className="w-4 h-4 text-slate-500 group-hover:text-blue-400 group-hover:translate-x-0.5 transition" />
                    </div>
                    <p className="text-xs text-slate-400 mt-2 leading-relaxed">{blurb}</p>
                  </button>
                ))}
              </div>

              <button
                onClick={() => setShowRegister((s) => !s)}
                data-testid="toggle-register-btn"
                className="mt-7 w-full text-sm text-slate-400 hover:text-white transition-colors"
              >
                {showRegister ? "Already have an account? Sign in" : "Don't have an account? "}
                {!showRegister && <span className="text-blue-400 font-semibold underline-offset-4 hover:underline">Register</span>}
              </button>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
