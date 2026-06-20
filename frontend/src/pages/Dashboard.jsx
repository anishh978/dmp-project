import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import Sidebar from "@/components/Sidebar";
import {
  SectionalHighlights, PendingJobs, AssetsConsumption, JobProgressReport,
  Circulars, Formats, Notices, Uploads, UserManagement,
} from "@/components/Sections";

export default function Dashboard() {
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const [active, setActive] = useState("highlights");

  React.useEffect(() => {
    if (!loading && !user) navigate("/login", { replace: true });
  }, [loading, user, navigate]);

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-aurora">
        <div className="text-slate-400 font-mono-ui text-sm">Loading workspace…</div>
      </div>
    );
  }

  const section = {
    highlights: <SectionalHighlights />,
    pending: <PendingJobs />,
    assets: <AssetsConsumption />,
    progress: <JobProgressReport />,
    circulars: <Circulars />,
    formats: <Formats />,
    notices: <Notices />,
    uploads: <Uploads />,
    users: <UserManagement />,
  }[active];

  return (
    <div className="min-h-screen bg-[#080B14] bg-grid">
      <Sidebar active={active} onChange={setActive} />
      <main className="ml-0 md:ml-64 min-h-screen p-6 lg:p-10">
        <div className="max-w-7xl mx-auto" data-testid="dashboard-content">
          {section}
        </div>
      </main>
    </div>
  );
}
