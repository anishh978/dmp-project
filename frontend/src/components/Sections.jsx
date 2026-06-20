import React, { useEffect, useState, useCallback, useMemo } from "react";
import { api, fileToBase64, downloadBase64, ROLES } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend, CartesianGrid } from "recharts";
import { Plus, Download, Trash2, FileText, Bell, AlertTriangle, CheckCircle2, Clock, TrendingUp, Briefcase, Users as UsersIcon, Package, Search } from "lucide-react";
import { toast } from "sonner";

const COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#06b6d4"];

const Card = ({ children, className = "", ...rest }) => (
  <div className={`glass glass-hover rounded-xl p-6 ${className}`} {...rest}>{children}</div>
);

// ============== SHARED: Pagination + ExportButtons ==============
function Pagination({ page, pageSize, total, onChange, testIdPrefix = "list" }) {
  const totalPages = Math.max(1, Math.ceil((total || 0) / pageSize));
  if (total <= pageSize) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);
  return (
    <div className="flex items-center justify-between px-6 py-3 border-t border-white/5 bg-white/[0.02]" data-testid={`${testIdPrefix}-pagination`}>
      <div className="text-xs text-slate-400 font-mono-ui">
        Showing <span className="text-white">{from}-{to}</span> of <span className="text-white">{total}</span>
      </div>
      <div className="flex items-center gap-2">
        <button
          onClick={() => onChange(page - 1)} disabled={page <= 1}
          data-testid={`${testIdPrefix}-prev`}
          className="px-3 py-1.5 text-xs rounded border border-white/10 text-slate-300 hover:border-blue-500/40 hover:text-white disabled:opacity-40 disabled:cursor-not-allowed transition"
        >← Prev</button>
        <span className="text-xs text-slate-500 font-mono-ui">{page} / {totalPages}</span>
        <button
          onClick={() => onChange(page + 1)} disabled={page >= totalPages}
          data-testid={`${testIdPrefix}-next`}
          className="px-3 py-1.5 text-xs rounded border border-white/10 text-slate-300 hover:border-blue-500/40 hover:text-white disabled:opacity-40 disabled:cursor-not-allowed transition"
        >Next →</button>
      </div>
    </div>
  );
}

function ExportButtons({ resource, testIdPrefix }) {
  const filenameBase = {
    jobs: "dmp_job_progress",
    assets: "dmp_assets_consumption",
  }[resource] || `dmp_${resource}`;
  const exportFile = async (format) => {
    try {
      const res = await api.get(`/exports/${resource}`, { params: { format }, responseType: "blob" });
      const blob = new Blob([res.data], { type: format === "csv" ? "text/csv" : "application/pdf" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${filenameBase}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      toast.success(`Exported ${format.toUpperCase()}`);
    } catch {
      toast.error("Export failed");
    }
  };
  return (
    <div className="flex items-center gap-2">
      <Button variant="outline" size="sm" onClick={() => exportFile("csv")}
        data-testid={`${testIdPrefix}-export-csv`}
        className="border-white/10 hover:border-emerald-500/40 hover:text-emerald-300">
        <Download className="w-3.5 h-3.5 mr-1.5" />CSV
      </Button>
      <Button variant="outline" size="sm" onClick={() => exportFile("pdf")}
        data-testid={`${testIdPrefix}-export-pdf`}
        className="border-white/10 hover:border-rose-500/40 hover:text-rose-300">
        <Download className="w-3.5 h-3.5 mr-1.5" />PDF
      </Button>
    </div>
  );
}

const StatCard = ({ label, value, icon: Icon, accent = "blue", trend }) => (
  <Card data-testid={`stat-${label.toLowerCase().replace(/\s+/g, "-")}`}>
    <div className="flex items-start justify-between">
      <div>
        <div className="label-up text-slate-400">{label}</div>
        <div className="font-heading font-extrabold text-white text-3xl mt-3">{value}</div>
        {trend && <div className="text-xs text-emerald-400 mt-1 flex items-center gap-1"><TrendingUp className="w-3 h-3" />{trend}</div>}
      </div>
      <div className={`w-10 h-10 rounded-md flex items-center justify-center bg-${accent}-500/10 border border-${accent}-500/20`}>
        <Icon className={`w-5 h-5 text-${accent}-400`} />
      </div>
    </div>
  </Card>
);

// ============== SECTIONAL HIGHLIGHTS ==============
export function SectionalHighlights() {
  const [h, setH] = useState(null);
  useEffect(() => {
    let mounted = true;
    api.get("/highlights")
      .then(({ data }) => { if (mounted) setH(data); })
      .catch((e) => console.error("highlights fetch failed", e));
    return () => { mounted = false; };
  }, []);

  const data = useMemo(() => ([
    { name: "Pending", value: h?.pending ?? 0, fill: "#f59e0b" },
    { name: "In Progress", value: h?.in_progress ?? 0, fill: "#3b82f6" },
    { name: "Completed", value: h?.completed ?? 0, fill: "#10b981" },
  ]), [h]);

  if (!h) return <div className="text-slate-500">Loading…</div>;

  return (
    <div className="space-y-6 fade-up">
      <div>
        <div className="label-up text-blue-400">Overview</div>
        <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">Sectional Highlights</h1>
        <p className="text-slate-400 text-sm mt-2">Department-wide pulse — jobs, team and operations at a glance.</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard label="Total Jobs" value={h.total_jobs} icon={Briefcase} accent="blue" />
        <StatCard label="Pending" value={h.pending} icon={Clock} accent="amber" />
        <StatCard label="Completed" value={h.completed} icon={CheckCircle2} accent="emerald" trend={`${h.completion_rate}% rate`} />
        <StatCard label="Employees" value={h.employees} icon={UsersIcon} accent="cyan" />
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <Card>
          <div className="label-up text-slate-400 mb-4">Job Status Distribution</div>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
              <XAxis dataKey="name" stroke="#64748b" fontSize={12} />
              <YAxis stroke="#64748b" fontSize={12} />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8 }} />
              <Bar dataKey="value" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card>
          <div className="label-up text-slate-400 mb-4">Completion Ratio</div>
          <ResponsiveContainer width="100%" height={260}>
            <PieChart>
              <Pie data={data} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={60} outerRadius={95} paddingAngle={3}>
                {data.map((d) => <Cell key={d.name} fill={d.fill} />)}
              </Pie>
              <Legend />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8 }} />
            </PieChart>
          </ResponsiveContainer>
        </Card>
      </div>
    </div>
  );
}

// ============== PENDING JOBS ==============
export function PendingJobs() {
  const { user } = useAuth();
  const [jobs, setJobs] = useState([]);
  const [users, setUsers] = useState([]);
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const pageSize = 50;
  const canAssign = ["admin", "hod"].includes(user?.role);
  const [form, setForm] = useState({ title: "", description: "", assigned_to: "", priority: "medium", due_date: "" });

  // Debounce search input
  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(t);
  }, [search]);

  // Reset to page 1 whenever the (debounced) search changes
  useEffect(() => { setPage(1); }, [debouncedSearch]);

  // Single fetcher reacts to any of: page change, debounced search change
  const load = useCallback(async () => {
    try {
      const [j, u] = await Promise.all([
        api.get("/jobs", { params: { q: debouncedSearch || undefined, page, page_size: pageSize } }),
        api.get("/users"),
      ]);
      setJobs(j.data.items || []);
      setTotal(j.data.total || 0);
      setUsers(u.data);
    } catch (e) {
      console.error("jobs fetch failed", e);
    }
  }, [debouncedSearch, page]);

  useEffect(() => { load(); }, [load]);

  const goPage = (p) => setPage(p);
  const userName = (id) => users.find((u) => u.user_id === id)?.name || "—";

  const submit = async () => {
    if (!form.title || !form.assigned_to) { toast.error("Title and assignee required"); return; }
    try {
      await api.post("/jobs", form);
      toast.success("Job created");
      setOpen(false);
      setForm({ title: "", description: "", assigned_to: "", priority: "medium", due_date: "" });
      load();
    } catch (e) { toast.error(e.response?.data?.detail || "Failed"); }
  };

  const updateProgress = async (job_id, progress) => {
    await api.patch(`/jobs/${job_id}`, { progress: parseInt(progress) });
    load();
  };

  const remove = async (job_id) => {
    await api.delete(`/jobs/${job_id}`);
    toast.success("Job removed");
    load();
  };

  return (
    <div className="space-y-6 fade-up">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="label-up text-blue-400">Workflow</div>
          <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">Pending Jobs</h1>
          <p className="text-slate-400 text-sm mt-2">{canAssign ? "All active jobs in the department." : "Jobs assigned to you."}</p>
        </div>
        {canAssign && (
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button className="bg-blue-600 hover:bg-blue-500" data-testid="new-job-btn"><Plus className="w-4 h-4 mr-2" />Assign Job</Button>
            </DialogTrigger>
            <DialogContent className="bg-slate-900 border-white/10 text-white">
              <DialogHeader><DialogTitle className="font-heading">Assign New Job</DialogTitle></DialogHeader>
              <div className="space-y-3">
                <div><Label>Title</Label><Input data-testid="job-title-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
                <div><Label>Description</Label><Textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
                <div>
                  <Label>Assign to</Label>
                  <Select value={form.assigned_to} onValueChange={(v) => setForm({ ...form, assigned_to: v })}>
                    <SelectTrigger data-testid="job-assignee-select"><SelectValue placeholder="Select employee" /></SelectTrigger>
                    <SelectContent>{users.filter((u) => ["executive", "non_executive", "hod"].includes(u.role)).map((u) => <SelectItem key={u.user_id} value={u.user_id}>{u.name} · {ROLES[u.role]?.label}</SelectItem>)}</SelectContent>
                  </Select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label>Priority</Label>
                    <Select value={form.priority} onValueChange={(v) => setForm({ ...form, priority: v })}>
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="low">Low</SelectItem>
                        <SelectItem value="medium">Medium</SelectItem>
                        <SelectItem value="high">High</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div><Label>Due Date</Label><Input type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></div>
                </div>
              </div>
              <DialogFooter><Button onClick={submit} className="bg-blue-600 hover:bg-blue-500" data-testid="submit-job-btn">Create</Button></DialogFooter>
            </DialogContent>
          </Dialog>
        )}
      </div>

      <Card className="p-4">
        <div className="flex items-center gap-3">
          <Search className="w-4 h-4 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search jobs by title, description or assignee…"
            data-testid="jobs-search-input"
            className="flex-1 bg-transparent text-sm text-white placeholder:text-slate-500 outline-none"
          />
          {search && (
            <button onClick={() => setSearch("")} className="text-xs text-slate-500 hover:text-white" data-testid="jobs-search-clear">Clear</button>
          )}
        </div>
      </Card>

      <Card className="p-0 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left label-up text-slate-400 border-b border-white/10">
                <th className="px-6 py-4">Job</th>
                <th className="px-4 py-4">Assignee</th>
                <th className="px-4 py-4">Priority</th>
                <th className="px-4 py-4">Status</th>
                <th className="px-4 py-4 w-64">Progress</th>
                {canAssign && <th className="px-4 py-4">Actions</th>}
              </tr>
            </thead>
            <tbody>
              {jobs.length === 0 && (
                <tr><td colSpan={6} className="text-center text-slate-500 py-10">{search ? "No jobs match your search" : "No jobs yet"}</td></tr>
              )}
              {jobs.map((j) => (
                <tr key={j.job_id} className="border-b border-white/5 hover:bg-white/[0.02]" data-testid={`job-row-${j.job_id}`}>
                  <td className="px-6 py-4">
                    <div className="font-semibold text-white">{j.title}</div>
                    <div className="text-xs text-slate-500 truncate max-w-xs">{j.description}</div>
                  </td>
                  <td className="px-4 py-4 text-slate-300">{userName(j.assigned_to)}</td>
                  <td className="px-4 py-4">
                    <Badge variant="outline" className={
                      j.priority === "high" ? "border-rose-500/30 text-rose-400" :
                      j.priority === "medium" ? "border-amber-500/30 text-amber-400" :
                      "border-slate-500/30 text-slate-400"
                    }>{j.priority}</Badge>
                  </td>
                  <td className="px-4 py-4">
                    <Badge variant="outline" className={
                      j.status === "completed" ? "border-emerald-500/30 text-emerald-400" :
                      j.status === "in_progress" ? "border-blue-500/30 text-blue-400" :
                      "border-amber-500/30 text-amber-400"
                    }>{j.status.replace("_", " ")}</Badge>
                  </td>
                  <td className="px-4 py-4">
                    <div className="flex items-center gap-3">
                      <Progress value={j.progress} className="h-2 bg-white/5 flex-1" />
                      <input
                        type="number" min={0} max={100} value={j.progress}
                        onChange={(e) => updateProgress(j.job_id, e.target.value)}
                        disabled={!(canAssign || j.assigned_to === user?.user_id)}
                        data-testid={`job-progress-input-${j.job_id}`}
                        className="w-16 bg-[#080B14]/70 border border-white/10 text-white text-xs rounded px-2 py-1"
                      />
                      <span className="text-xs text-slate-400 w-8">%</span>
                    </div>
                  </td>
                  {canAssign && (
                    <td className="px-4 py-4">
                      <button onClick={() => remove(j.job_id)} data-testid={`delete-job-${j.job_id}`} className="text-slate-500 hover:text-rose-400 transition"><Trash2 className="w-4 h-4" /></button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pagination page={page} pageSize={pageSize} total={total} onChange={goPage} testIdPrefix="jobs" />
      </Card>
    </div>
  );
}

// ============== ASSETS CONSUMPTION ==============
export function AssetsConsumption() {
  const { user } = useAuth();
  const [assets, setAssets] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", category: "General", total_quantity: 0, consumed: 0, unit: "units" });
  const canEdit = ["admin", "hod"].includes(user?.role);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/assets");
      setAssets(data);
    } catch (e) {
      console.error("assets fetch failed", e);
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const submit = async () => {
    if (!form.name) { toast.error("Name required"); return; }
    try {
      await api.post("/assets", { ...form, total_quantity: Number(form.total_quantity), consumed: Number(form.consumed) });
      toast.success("Asset added"); setOpen(false);
      setForm({ name: "", category: "General", total_quantity: 0, consumed: 0, unit: "units" });
      load();
    } catch (e) { toast.error(e.response?.data?.detail || "Failed"); }
  };

  const chartData = useMemo(() => assets.map((a) => ({
    name: a.name.length > 14 ? a.name.slice(0, 14) + "…" : a.name,
    Consumed: a.consumed,
    Remaining: Math.max(a.total_quantity - a.consumed, 0),
  })), [assets]);

  return (
    <div className="space-y-6 fade-up">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="label-up text-blue-400">Inventory</div>
          <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">Assets · Consumption Pattern</h1>
          <p className="text-slate-400 text-sm mt-2">Track stock, depletion rate and re-order signals.</p>
        </div>
        <div className="flex items-center gap-3 flex-wrap">
          <ExportButtons resource="assets" testIdPrefix="assets" />
          {canEdit && (
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild><Button className="bg-blue-600 hover:bg-blue-500" data-testid="new-asset-btn"><Plus className="w-4 h-4 mr-2" />Add Asset</Button></DialogTrigger>
              <DialogContent className="bg-slate-900 border-white/10 text-white">
                <DialogHeader><DialogTitle>New Asset</DialogTitle></DialogHeader>
                <div className="space-y-3">
                  <div><Label>Name</Label><Input data-testid="asset-name-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
                  <div className="grid grid-cols-2 gap-3">
                    <div><Label>Category</Label><Input value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></div>
                    <div><Label>Unit</Label><Input value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} /></div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div><Label>Total Quantity</Label><Input type="number" value={form.total_quantity} onChange={(e) => setForm({ ...form, total_quantity: e.target.value })} /></div>
                    <div><Label>Consumed</Label><Input type="number" value={form.consumed} onChange={(e) => setForm({ ...form, consumed: e.target.value })} /></div>
                  </div>
                </div>
                <DialogFooter><Button onClick={submit} className="bg-blue-600 hover:bg-blue-500" data-testid="submit-asset-btn">Save</Button></DialogFooter>
              </DialogContent>
            </Dialog>
          )}
        </div>
      </div>

      <Card>
        <div className="label-up text-slate-400 mb-4">Consumption vs Remaining</div>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="name" stroke="#64748b" fontSize={11} />
            <YAxis stroke="#64748b" fontSize={11} />
            <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8 }} />
            <Legend />
            <Bar dataKey="Consumed" stackId="a" fill="#ef4444" radius={[0, 0, 0, 0]} />
            <Bar dataKey="Remaining" stackId="a" fill="#10b981" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {assets.map((a) => {
          const pct = a.total_quantity ? Math.round((a.consumed / a.total_quantity) * 100) : 0;
          const critical = pct >= 80;
          return (
            <Card key={a.asset_id} data-testid={`asset-card-${a.asset_id}`}>
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-heading font-bold text-white">{a.name}</div>
                  <div className="text-xs text-slate-500 mt-1">{a.category}</div>
                </div>
                <Package className={`w-5 h-5 ${critical ? "text-rose-400" : "text-blue-400"}`} />
              </div>
              <div className="mt-4">
                <div className="flex justify-between text-xs text-slate-400 mb-1">
                  <span>{a.consumed} / {a.total_quantity} {a.unit}</span>
                  <span className={critical ? "text-rose-400 font-semibold" : "text-slate-400"}>{pct}%</span>
                </div>
                <Progress value={pct} className="h-2 bg-white/5" />
              </div>
              {critical && <div className="mt-3 text-xs text-rose-400 flex items-center gap-1"><AlertTriangle className="w-3 h-3" />Stock critical</div>}
            </Card>
          );
        })}
      </div>
    </div>
  );
}

// ============== JOB PROGRESS REPORT ==============
const PROGRESS_BUCKETS = [0, 25, 50, 75, 100];
export function JobProgressReport() {
  const [jobs, setJobs] = useState([]);
  const [users, setUsers] = useState([]);
  useEffect(() => {
    let mounted = true;
    Promise.all([api.get("/jobs", { params: { page: 1, page_size: 200 } }), api.get("/users")])
      .then(([j, u]) => { if (mounted) { setJobs(j.data.items || []); setUsers(u.data); } })
      .catch((e) => console.error("progress fetch failed", e));
    return () => { mounted = false; };
  }, []);
  const userName = (id) => users.find((u) => u.user_id === id)?.name || "—";

  const distribution = useMemo(() => PROGRESS_BUCKETS.slice(0, -1).map((b, i) => ({
    bucket: `${b}-${PROGRESS_BUCKETS[i + 1]}%`,
    count: jobs.filter((j) => j.progress >= b && j.progress < (i === PROGRESS_BUCKETS.length - 2 ? PROGRESS_BUCKETS[i + 1] + 1 : PROGRESS_BUCKETS[i + 1])).length,
  })), [jobs]);

  return (
    <div className="space-y-6 fade-up">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="label-up text-blue-400">Reports</div>
          <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">Job Progress Report</h1>
          <p className="text-slate-400 text-sm mt-2">Percentage view & progress distribution across all jobs.</p>
        </div>
        <ExportButtons resource="jobs" testIdPrefix="jobs" />
      </div>

      <Card>
        <div className="label-up text-slate-400 mb-4">Progress Distribution</div>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={distribution}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
            <XAxis dataKey="bucket" stroke="#64748b" fontSize={12} />
            <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
            <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 8 }} />
            <Bar dataKey="count" fill="#3b82f6" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <Card>
        <div className="label-up text-slate-400 mb-4">Per-Job Progress</div>
        <div className="space-y-4">
          {jobs.length === 0 && <div className="text-slate-500 text-sm">No jobs.</div>}
          {jobs.map((j) => (
            <div key={j.job_id} className="border-b border-white/5 pb-3 last:border-0" data-testid={`progress-row-${j.job_id}`}>
              <div className="flex justify-between items-center text-sm">
                <div>
                  <div className="text-white font-semibold">{j.title}</div>
                  <div className="text-xs text-slate-500">{userName(j.assigned_to)}</div>
                </div>
                <div className="font-mono-ui text-blue-400 font-semibold">{j.progress}%</div>
              </div>
              <Progress value={j.progress} className="h-2 mt-2 bg-white/5" />
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

// ============== DOCS (Circulars / Formats / Uploads) ==============
function DocsSection({ kind, title, subtitle, accent = "blue" }) {
  const { user } = useAuth();
  const [docs, setDocs] = useState([]);
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const pageSize = 50;
  const [form, setForm] = useState({ title: "", description: "", file: null });
  const restricted = ["circular", "format"].includes(kind);
  const canPost = restricted ? ["admin", "hod"].includes(user?.role) : true;

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => { setPage(1); }, [debouncedSearch, kind]);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/docs", { params: { kind, q: debouncedSearch || undefined, page, page_size: pageSize } });
      setDocs(data.items || []);
      setTotal(data.total || 0);
    } catch (e) {
      console.error("docs fetch failed", e);
    }
  }, [kind, debouncedSearch, page]);

  useEffect(() => { load(); }, [load]);
  const goPage = (p) => setPage(p);

  const submit = async () => {
    if (!form.title || !form.file) { toast.error("Title and file required"); return; }
    try {
      const b64 = await fileToBase64(form.file);
      await api.post("/docs", {
        kind, title: form.title, description: form.description,
        file_base64: b64, file_name: form.file.name, file_type: form.file.type || "application/octet-stream",
      });
      toast.success("Uploaded");
      setOpen(false); setForm({ title: "", description: "", file: null }); load();
    } catch (e) { toast.error(e.response?.data?.detail || "Upload failed"); }
  };

  const download = async (id) => {
    const { data } = await api.get(`/docs/${id}/download`);
    downloadBase64(data.file_base64, data.file_name, data.file_type);
  };

  const remove = async (id) => { await api.delete(`/docs/${id}`); toast.success("Removed"); load(); };

  return (
    <div className="space-y-6 fade-up">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className={`label-up text-${accent}-400`}>Documents</div>
          <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">{title}</h1>
          <p className="text-slate-400 text-sm mt-2">{subtitle}</p>
        </div>
        {canPost && (
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild><Button className="bg-blue-600 hover:bg-blue-500" data-testid={`new-${kind}-btn`}><Plus className="w-4 h-4 mr-2" />Upload</Button></DialogTrigger>
            <DialogContent className="bg-slate-900 border-white/10 text-white">
              <DialogHeader><DialogTitle>Upload {title}</DialogTitle></DialogHeader>
              <div className="space-y-3">
                <div><Label>Title</Label><Input data-testid={`${kind}-title-input`} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
                <div><Label>Description</Label><Textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
                <div><Label>File</Label><Input type="file" data-testid={`${kind}-file-input`} onChange={(e) => setForm({ ...form, file: e.target.files?.[0] || null })} /></div>
              </div>
              <DialogFooter><Button onClick={submit} className="bg-blue-600 hover:bg-blue-500" data-testid={`submit-${kind}-btn`}>Upload</Button></DialogFooter>
            </DialogContent>
          </Dialog>
        )}
      </div>

      <Card className="p-4">
        <div className="flex items-center gap-3">
          <Search className="w-4 h-4 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={`Search ${title.toLowerCase()} by title or file name…`}
            data-testid={`${kind}-search-input`}
            className="flex-1 bg-transparent text-sm text-white placeholder:text-slate-500 outline-none"
          />
          {search && (
            <button onClick={() => setSearch("")} className="text-xs text-slate-500 hover:text-white" data-testid={`${kind}-search-clear`}>Clear</button>
          )}
        </div>
      </Card>

      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {docs.length === 0 && (
          <Card className="col-span-full text-center text-slate-500 py-12">{search ? "No documents match your search." : "No documents yet."}</Card>
        )}
        {docs.map((d) => (
          <Card key={d.doc_id} data-testid={`doc-card-${d.doc_id}`}>
            <div className="flex items-start gap-3">
              <div className={`w-10 h-10 rounded-md bg-${accent}-500/10 border border-${accent}-500/20 flex items-center justify-center`}>
                <FileText className={`w-5 h-5 text-${accent}-400`} />
              </div>
              <div className="flex-1 min-w-0">
                <div className="font-heading font-bold text-white truncate">{d.title}</div>
                <div className="text-xs text-slate-500 mt-0.5">{d.file_name}</div>
                {d.description && <div className="text-xs text-slate-400 mt-2 line-clamp-2">{d.description}</div>}
                <div className="text-[10px] text-slate-600 mt-3 font-mono-ui">By {d.uploaded_by_name} · {new Date(d.created_at).toLocaleDateString()}</div>
              </div>
            </div>
            <div className="mt-4 flex items-center gap-2">
              <Button size="sm" variant="outline" onClick={() => download(d.doc_id)} data-testid={`download-${d.doc_id}`} className="border-white/10 hover:border-blue-500/30"><Download className="w-3.5 h-3.5 mr-1.5" />Download</Button>
              {(user?.role === "admin" || user?.user_id === d.uploaded_by) && (
                <button onClick={() => remove(d.doc_id)} data-testid={`delete-doc-${d.doc_id}`} className="text-slate-500 hover:text-rose-400"><Trash2 className="w-4 h-4" /></button>
              )}
            </div>
          </Card>
        ))}
      </div>
      {total > pageSize && (
        <Card className="p-0">
          <Pagination page={page} pageSize={pageSize} total={total} onChange={goPage} testIdPrefix={`${kind}`} />
        </Card>
      )}
    </div>
  );
}

export const Circulars = () => <DocsSection kind="circular" title="Circulars" subtitle="Official department circulars and announcements." accent="blue" />;
export const Formats = () => <DocsSection kind="format" title="Formats" subtitle="Standardized templates and forms for departmental use." accent="emerald" />;
export const Uploads = () => <DocsSection kind="upload" title="Uploads" subtitle="General workspace — every user can upload supporting documents." accent="amber" />;

// ============== NOTICES ==============
export function Notices() {
  const { user } = useAuth();
  const [notices, setNotices] = useState([]);
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const pageSize = 50;
  const [form, setForm] = useState({ title: "", message: "", priority: "medium" });
  const canPost = ["admin", "hod"].includes(user?.role);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => { setPage(1); }, [debouncedSearch]);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/notices", { params: { q: debouncedSearch || undefined, page, page_size: pageSize } });
      setNotices(data.items || []);
      setTotal(data.total || 0);
    } catch (e) {
      console.error("notices fetch failed", e);
    }
  }, [debouncedSearch, page]);

  useEffect(() => { load(); }, [load]);
  const goPage = (p) => setPage(p);

  const submit = async () => {
    if (!form.title || !form.message) { toast.error("Title & message required"); return; }
    try {
      await api.post("/notices", form);
      toast.success("Notice posted"); setOpen(false);
      setForm({ title: "", message: "", priority: "medium" }); load();
    } catch (e) { toast.error("Failed"); }
  };

  return (
    <div className="space-y-6 fade-up">
      <div className="flex items-end justify-between flex-wrap gap-4">
        <div>
          <div className="label-up text-blue-400">Broadcast</div>
          <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">Notice / Notification</h1>
          <p className="text-slate-400 text-sm mt-2">Department-wide alerts, advisories and updates.</p>
        </div>
        {canPost && (
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild><Button className="bg-blue-600 hover:bg-blue-500" data-testid="new-notice-btn"><Plus className="w-4 h-4 mr-2" />Post Notice</Button></DialogTrigger>
            <DialogContent className="bg-slate-900 border-white/10 text-white">
              <DialogHeader><DialogTitle>New Notice</DialogTitle></DialogHeader>
              <div className="space-y-3">
                <div><Label>Title</Label><Input data-testid="notice-title-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
                <div><Label>Message</Label><Textarea data-testid="notice-message-input" value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} /></div>
                <div>
                  <Label>Priority</Label>
                  <Select value={form.priority} onValueChange={(v) => setForm({ ...form, priority: v })}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="low">Low</SelectItem>
                      <SelectItem value="medium">Medium</SelectItem>
                      <SelectItem value="high">High</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <DialogFooter><Button onClick={submit} className="bg-blue-600 hover:bg-blue-500" data-testid="submit-notice-btn">Post</Button></DialogFooter>
            </DialogContent>
          </Dialog>
        )}
      </div>

      <Card className="p-4">
        <div className="flex items-center gap-3">
          <Search className="w-4 h-4 text-slate-500" />
          <input
            type="text" value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="Search notices by title or message…"
            data-testid="notices-search-input"
            className="flex-1 bg-transparent text-sm text-white placeholder:text-slate-500 outline-none"
          />
          {search && (<button onClick={() => setSearch("")} className="text-xs text-slate-500 hover:text-white" data-testid="notices-search-clear">Clear</button>)}
        </div>
      </Card>

      <div className="space-y-3">
        {notices.length === 0 && <Card className="text-center text-slate-500 py-12">{search ? "No notices match your search." : "No notices yet."}</Card>}
        {notices.map((n) => (
          <Card key={n.notice_id} data-testid={`notice-${n.notice_id}`} className={`border-l-4 ${
            n.priority === "high" ? "border-l-rose-500" :
            n.priority === "medium" ? "border-l-amber-500" : "border-l-blue-500"
          }`}>
            <div className="flex items-start gap-4">
              <Bell className={`w-5 h-5 mt-1 ${
                n.priority === "high" ? "text-rose-400" :
                n.priority === "medium" ? "text-amber-400" : "text-blue-400"
              }`} />
              <div className="flex-1">
                <div className="flex items-center gap-3 flex-wrap">
                  <h3 className="font-heading font-bold text-white text-lg">{n.title}</h3>
                  <Badge variant="outline" className={
                    n.priority === "high" ? "border-rose-500/30 text-rose-400" :
                    n.priority === "medium" ? "border-amber-500/30 text-amber-400" :
                    "border-blue-500/30 text-blue-400"
                  }>{n.priority}</Badge>
                </div>
                <p className="text-slate-300 text-sm mt-2 leading-relaxed">{n.message}</p>
                <div className="text-xs text-slate-500 mt-3 font-mono-ui">{n.created_by_name} · {new Date(n.created_at).toLocaleString()}</div>
              </div>
            </div>
          </Card>
        ))}
      </div>
      {total > pageSize && (
        <Card className="p-0">
          <Pagination page={page} pageSize={pageSize} total={total} onChange={goPage} testIdPrefix="notices" />
        </Card>
      )}
    </div>
  );
}

// ============== USER MGMT (Admin) ==============
export function UserManagement() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState([]);
  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/users");
      setUsers(data);
    } catch (e) {
      console.error("users fetch failed", e);
    }
  }, []);
  useEffect(() => { load(); }, [load]);
  const changeRole = async (user_id, role) => {
    try { await api.patch(`/users/${user_id}`, { role }); toast.success("Role updated"); load(); }
    catch { toast.error("Failed"); }
  };

  if (me?.role !== "admin") return <Card className="text-center text-slate-500 py-12">Admin access only.</Card>;

  return (
    <div className="space-y-6 fade-up">
      <div>
        <div className="label-up text-blue-400">Access Control</div>
        <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">User Management</h1>
        <p className="text-slate-400 text-sm mt-2">Admin view — edit roles and manage profiles of everyone.</p>
      </div>

      <Card className="p-0 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left label-up text-slate-400 border-b border-white/10">
              <th className="px-6 py-4">User</th>
              <th className="px-4 py-4">Email</th>
              <th className="px-4 py-4">Role</th>
              <th className="px-4 py-4">Change Role</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.user_id} className="border-b border-white/5 hover:bg-white/[0.02]" data-testid={`user-row-${u.user_id}`}>
                <td className="px-6 py-4 flex items-center gap-3">
                  <img src={u.picture || `https://api.dicebear.com/7.x/initials/svg?seed=${u.name}`} alt="" className="w-8 h-8 rounded-md border border-white/10" />
                  <div className="text-white font-semibold">{u.name}</div>
                </td>
                <td className="px-4 py-4 text-slate-400 font-mono-ui text-xs">{u.email}</td>
                <td className="px-4 py-4">
                  <Badge variant="outline" className={ROLES[u.role]?.color}>{ROLES[u.role]?.label || u.role}</Badge>
                </td>
                <td className="px-4 py-4">
                  <Select value={u.role} onValueChange={(v) => changeRole(u.user_id, v)}>
                    <SelectTrigger className="w-44" data-testid={`role-select-${u.user_id}`}><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="admin">Admin</SelectItem>
                      <SelectItem value="hod">HOD / Account</SelectItem>
                      <SelectItem value="executive">Executive</SelectItem>
                      <SelectItem value="non_executive">Non-Executive</SelectItem>
                    </SelectContent>
                  </Select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

// ============== AUDIT LOG (Admin + HOD) ==============
export function AuditLog() {
  const { user: me } = useAuth();
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [resource, setResource] = useState("");
  const pageSize = 50;

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => { setPage(1); }, [debouncedSearch, resource]);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/audit", {
        params: { q: debouncedSearch || undefined, resource: resource || undefined, page, page_size: pageSize },
      });
      setItems(data.items || []);
      setTotal(data.total || 0);
    } catch (e) {
      console.error("audit fetch failed", e);
    }
  }, [debouncedSearch, resource, page]);

  useEffect(() => { load(); }, [load]);
  const goPage = (p) => setPage(p);
  const changeResource = (r) => setResource(r);

  if (!["admin", "hod"].includes(me?.role)) {
    return <Card className="text-center text-slate-500 py-12">Admin / HOD access only.</Card>;
  }

  const actionColor = (a) => ({
    create: "border-emerald-500/30 text-emerald-400",
    update: "border-blue-500/30 text-blue-400",
    delete: "border-rose-500/30 text-rose-400",
  })[a] || "border-slate-500/30 text-slate-400";

  return (
    <div className="space-y-6 fade-up">
      <div>
        <div className="label-up text-blue-400">Compliance</div>
        <h1 className="font-heading font-extrabold text-white text-3xl sm:text-4xl mt-2 tracking-tight">Audit Log</h1>
        <p className="text-slate-400 text-sm mt-2">Who did what — last {total} actions across the portal.</p>
      </div>

      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex-1 flex items-center gap-3 min-w-[240px]">
            <Search className="w-4 h-4 text-slate-500" />
            <input
              type="text" value={search} onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by actor, action, summary…"
              data-testid="audit-search-input"
              className="flex-1 bg-transparent text-sm text-white placeholder:text-slate-500 outline-none"
            />
          </div>
          <Select value={resource || "all"} onValueChange={(v) => changeResource(v === "all" ? "" : v)}>
            <SelectTrigger className="w-48" data-testid="audit-resource-filter"><SelectValue placeholder="All resources" /></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All resources</SelectItem>
              <SelectItem value="job">Jobs</SelectItem>
              <SelectItem value="notice">Notices</SelectItem>
              <SelectItem value="asset">Assets</SelectItem>
              <SelectItem value="doc">Docs</SelectItem>
              <SelectItem value="user">Users</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </Card>

      <Card className="p-0 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left label-up text-slate-400 border-b border-white/10">
                <th className="px-6 py-4 w-44">When</th>
                <th className="px-4 py-4">Actor</th>
                <th className="px-4 py-4 w-24">Action</th>
                <th className="px-4 py-4 w-24">Resource</th>
                <th className="px-4 py-4">Summary</th>
                <th className="px-4 py-4 w-40">Resource ID</th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 && (
                <tr><td colSpan={6} className="text-center text-slate-500 py-10">No audit entries yet.</td></tr>
              )}
              {items.map((a) => (
                <tr key={a.audit_id} className="border-b border-white/5 hover:bg-white/[0.02]" data-testid={`audit-row-${a.audit_id}`}>
                  <td className="px-6 py-3 text-xs text-slate-400 font-mono-ui">{new Date(a.created_at).toLocaleString()}</td>
                  <td className="px-4 py-3">
                    <div className="text-white">{a.actor_name}</div>
                    <div className="text-[10px] text-slate-500">{ROLES[a.actor_role]?.label || a.actor_role}</div>
                  </td>
                  <td className="px-4 py-3"><Badge variant="outline" className={actionColor(a.action)}>{a.action}</Badge></td>
                  <td className="px-4 py-3 text-slate-300">{a.resource}</td>
                  <td className="px-4 py-3 text-slate-300">{a.summary || <span className="text-slate-600 italic">—</span>}</td>
                  <td className="px-4 py-3 text-xs text-slate-500 font-mono-ui truncate max-w-[160px]">{a.resource_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pagination page={page} pageSize={pageSize} total={total} onChange={goPage} testIdPrefix="audit" />
      </Card>
    </div>
  );
}

