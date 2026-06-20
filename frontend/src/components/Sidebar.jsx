import React, { useState } from "react";
import { LayoutGrid, Activity, Briefcase, Boxes, BarChart3, FileText, FolderOpen, Bell, Upload, Users, LogOut, UserCog, ScrollText } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { ROLES, api } from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";

const NAV = [
  { id: "highlights", label: "Sectional Highlights", icon: Activity },
  { id: "pending", label: "Pending Jobs", icon: Briefcase },
  { id: "assets", label: "Assets · Consumption", icon: Boxes },
  { id: "progress", label: "Job Progress Report", icon: BarChart3 },
  { id: "circulars", label: "Circulars", icon: FileText },
  { id: "formats", label: "Formats", icon: FolderOpen },
  { id: "notices", label: "Notice / Notification", icon: Bell },
  { id: "uploads", label: "Uploads", icon: Upload },
];

export default function Sidebar({ active, onChange }) {
  const { user, logout, checkAuth } = useAuth();
  const isAdmin = user?.role === "admin";
  const canAudit = ["admin", "hod"].includes(user?.role);
  const [profileOpen, setProfileOpen] = useState(false);
  const [nameInput, setNameInput] = useState(user?.name || "");

  const saveProfile = async () => {
    if (!nameInput.trim()) { toast.error("Name cannot be empty"); return; }
    try {
      await api.patch(`/users/${user.user_id}`, { name: nameInput.trim() });
      await checkAuth();
      toast.success("Profile updated");
      setProfileOpen(false);
    } catch { toast.error("Failed to update profile"); }
  };

  return (
    <aside className="fixed top-0 left-0 h-screen w-64 border-r border-white/10 bg-[#080B14]/90 backdrop-blur-2xl flex flex-col z-30">
      <div className="p-6 border-b border-white/5">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-md bg-gradient-to-br from-blue-500 to-cyan-400 flex items-center justify-center">
            <LayoutGrid className="w-4 h-4 text-slate-950" strokeWidth={2.5} />
          </div>
          <div>
            <div className="font-heading font-extrabold text-white text-lg leading-none tracking-tight">DMP</div>
            <div className="label-up text-[9px] mt-1">Dept · Mgmt · Portal</div>
          </div>
        </div>
      </div>

      <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-1">
        {NAV.map(({ id, label, icon: Icon }) => {
          const isActive = active === id;
          return (
            <button
              key={id}
              onClick={() => onChange(id)}
              data-testid={`nav-${id}`}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-md text-sm transition-all ${
                isActive
                  ? "bg-blue-500/15 text-white border border-blue-500/30"
                  : "text-slate-400 hover:text-white hover:bg-white/5 border border-transparent"
              }`}
            >
              <Icon className={`w-4 h-4 ${isActive ? "text-blue-400" : ""}`} />
              <span className="truncate text-left">{label}</span>
            </button>
          );
        })}
        {isAdmin && (
          <button
            onClick={() => onChange("users")}
            data-testid="nav-users"
            className={`mt-4 w-full flex items-center gap-3 px-3 py-2.5 rounded-md text-sm transition-all ${
              active === "users"
                ? "bg-blue-500/15 text-white border border-blue-500/30"
                : "text-slate-400 hover:text-white hover:bg-white/5 border border-transparent"
            }`}
          >
            <Users className={`w-4 h-4 ${active === "users" ? "text-blue-400" : ""}`} />
            <span className="truncate text-left">User Management</span>
          </button>
        )}
        {canAudit && (
          <button
            onClick={() => onChange("audit")}
            data-testid="nav-audit"
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-md text-sm transition-all ${
              active === "audit"
                ? "bg-blue-500/15 text-white border border-blue-500/30"
                : "text-slate-400 hover:text-white hover:bg-white/5 border border-transparent"
            }`}
          >
            <ScrollText className={`w-4 h-4 ${active === "audit" ? "text-blue-400" : ""}`} />
            <span className="truncate text-left">Audit Log</span>
          </button>
        )}
      </nav>

      {user && (
        <div className="p-4 border-t border-white/10">
          <div className="flex items-center gap-3 mb-3">
            <img
              src={user.picture || `https://api.dicebear.com/7.x/initials/svg?seed=${user.name}`}
              alt=""
              className="w-9 h-9 rounded-md border border-white/10"
            />
            <div className="flex-1 min-w-0">
              <div className="text-sm font-semibold text-white truncate">{user.name}</div>
              <div className={`inline-block text-[10px] px-1.5 py-0.5 rounded border ${ROLES[user.role]?.color || "text-slate-400"}`}>
                {ROLES[user.role]?.label || user.role}
              </div>
            </div>
          </div>
          <button
            onClick={() => { setNameInput(user.name); setProfileOpen(true); }}
            data-testid="edit-profile-btn"
            className="w-full mb-2 flex items-center justify-center gap-2 text-xs text-slate-400 hover:text-blue-400 transition py-2 border border-white/10 rounded-md hover:border-blue-500/30"
          >
            <UserCog className="w-3.5 h-3.5" /> Edit profile
          </button>
          <button
            onClick={logout}
            data-testid="logout-btn"
            className="w-full flex items-center justify-center gap-2 text-xs text-slate-400 hover:text-rose-400 transition py-2 border border-white/10 rounded-md hover:border-rose-500/30"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign out
          </button>
        </div>
      )}

      <Dialog open={profileOpen} onOpenChange={setProfileOpen}>
        <DialogContent className="bg-slate-900 border-white/10 text-white">
          <DialogHeader><DialogTitle className="font-heading">Edit profile</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <div className="flex items-center gap-3">
              <img src={user?.picture || `https://api.dicebear.com/7.x/initials/svg?seed=${nameInput || user?.name}`} alt="" className="w-12 h-12 rounded-md border border-white/10" />
              <div className="text-xs text-slate-400">Avatar auto-generated from your name initials.</div>
            </div>
            <div>
              <Label>Display Name</Label>
              <Input data-testid="profile-name-input" value={nameInput} onChange={(e) => setNameInput(e.target.value)} placeholder="Your name" />
            </div>
            <div>
              <Label>Email</Label>
              <Input value={user?.email || ""} disabled />
            </div>
          </div>
          <DialogFooter>
            <Button onClick={saveProfile} data-testid="save-profile-btn" className="bg-blue-600 hover:bg-blue-500">Save</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </aside>
  );
}

export { NAV };
