"use client";
import { useEffect, useState, useCallback } from "react";
import AppShell from "@/components/AppShell";
import { api, WS_BASE } from "@/lib/api";
import { useAuthStore } from "@/lib/authStore";
import { formatINR, formatNumber, timeAgo, severityClass } from "@/lib/utils";
import {
  Package, Warehouse, ClipboardList, AlertTriangle,
  TrendingUp, Activity, Sparkles, Loader2, ChevronRight, IndianRupee,
} from "lucide-react";
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend, Area, AreaChart,
} from "recharts";
import toast from "react-hot-toast";

interface Metrics {
  total_skus: number;
  total_warehouses: number;
  active_audits: number;
  discrepancy_count: number;
  audit_completion_pct: number;
  high_risk_alerts: number;
  total_inventory_value: number;
  critical_discrepancies: number;
}

const SEVERITY_COLORS = { critical: "#ef4444", medium: "#f59e0b", low: "#3b82f6" };
const WAREHOUSE_COLORS = ["#2563eb", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899", "#06b6d4"];

export default function DashboardPage() {
  const { token } = useAuthStore();
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [trend, setTrend] = useState<any[]>([]);
  const [variance, setVariance] = useState<any[]>([]);
  const [auditStatus, setAuditStatus] = useState<any[]>([]);
  const [problemSkus, setProblemSkus] = useState<any[]>([]);
  const [categoryDist, setCategoryDist] = useState<any[]>([]);
  const [activity, setActivity] = useState<any[]>([]);
  const [dailySummary, setDailySummary] = useState<any>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadAll = useCallback(async () => {
    try {
      const [m, t, v, a, p, c, ac] = await Promise.all([
        api.get("/api/dashboard/metrics"),
        api.get("/api/dashboard/charts/discrepancy-trend"),
        api.get("/api/dashboard/charts/warehouse-variance"),
        api.get("/api/dashboard/charts/audit-progress"),
        api.get("/api/dashboard/charts/problematic-skus"),
        api.get("/api/dashboard/charts/category-distribution"),
        api.get("/api/dashboard/activity-feed?limit=10"),
      ]);
      setMetrics(m.data);
      setTrend(t.data.trend);
      setVariance(v.data.warehouses);
      setAuditStatus(a.data.audit_status);
      setProblemSkus(p.data.problematic_skus);
      setCategoryDist(c.data.categories);
      setActivity(ac.data.activity);
    } catch (e: any) {
      toast.error("Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  const loadDailySummary = useCallback(async () => {
    setSummaryLoading(true);
    try {
      const { data } = await api.get("/api/insights/daily-summary");
      setDailySummary(data);
    } catch (e) {
      toast.error("Could not generate AI summary");
    } finally {
      setSummaryLoading(false);
    }
  }, []);

  // WebSocket connection for real-time activity
  useEffect(() => {
    if (!token) return;
    const sessionId = "dashboard_" + Math.random().toString(36).slice(2);
    const ws = new WebSocket(`${WS_BASE}/ws/${sessionId}?token=${token}`);

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (["inventory_update", "audit_started", "audit_update", "discrepancy_logged"].includes(msg.type)) {
          setActivity((prev) => [
            {
              event_type: msg.type,
              description: `Live: ${msg.type.replace(/_/g, " ")}`,
              severity: msg.data?.severity || "info",
              timestamp: new Date().toISOString(),
              warehouse_id: msg.data?.warehouse_id || "—",
            },
            ...prev,
          ].slice(0, 15));
          // refresh metrics softly
          api.get("/api/dashboard/metrics").then((r) => setMetrics(r.data)).catch(() => {});
        }
      } catch {}
    };

    return () => ws.close();
  }, [token]);

  useEffect(() => {
    loadAll();
    loadDailySummary();
  }, [loadAll, loadDailySummary]);

  if (loading) {
    return (
      <AppShell>
        <div className="flex items-center justify-center min-h-[60vh]">
          <Loader2 className="w-8 h-8 animate-spin text-brand-600" />
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Operations Dashboard</h1>
            <p className="text-sm text-slate-500 mt-0.5">Real-time visibility across all distribution centers</p>
          </div>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Total SKUs" value={formatNumber(metrics?.total_skus)} icon={Package} color="brand" />
          <KpiCard label="Warehouses" value={formatNumber(metrics?.total_warehouses)} icon={Warehouse} color="accent" />
          <KpiCard label="Active Audits" value={formatNumber(metrics?.active_audits)} icon={ClipboardList} color="amber" />
          <KpiCard label="Open Discrepancies" value={formatNumber(metrics?.discrepancy_count)} icon={AlertTriangle} color="red" />
          <KpiCard label="Audit Completion" value={`${metrics?.audit_completion_pct ?? 0}%`} icon={TrendingUp} color="brand" />
          <KpiCard label="Critical Alerts" value={formatNumber(metrics?.critical_discrepancies)} icon={AlertTriangle} color="red" />
          <KpiCard label="High-Risk Items" value={formatNumber(metrics?.high_risk_alerts)} icon={Activity} color="amber" />
          <KpiCard label="Inventory Value" value={formatINR(metrics?.total_inventory_value)} icon={IndianRupee} color="accent" />
        </div>

        {/* AI Daily Summary */}
        <div className="card p-6 bg-gradient-to-br from-brand-50 to-white border-brand-200">
          <div className="flex items-start justify-between mb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-brand-600" />
              <h2 className="font-semibold text-slate-900">AI Daily Audit Summary</h2>
            </div>
            <button onClick={loadDailySummary} disabled={summaryLoading} className="text-xs text-brand-600 hover:text-brand-700 disabled:opacity-50">
              {summaryLoading ? "Generating..." : "Regenerate"}
            </button>
          </div>
          {summaryLoading && !dailySummary ? (
            <div className="flex items-center gap-2 text-slate-500 text-sm">
              <Loader2 className="w-4 h-4 animate-spin" /> Generating AI insights...
            </div>
          ) : dailySummary ? (
            <div className="space-y-3 animate-fade-in">
              <h3 className="font-bold text-slate-900">{dailySummary.headline}</h3>
              <p className="text-sm text-slate-700">{dailySummary.overview}</p>
              {dailySummary.key_metrics?.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-slate-600 mb-1">KEY METRICS</p>
                  <ul className="space-y-1">
                    {dailySummary.key_metrics.map((m, i) => (
                      <li key={i} className="text-sm text-slate-700 flex gap-2">
                        <span className="text-brand-500">•</span>{m.value} {m.label}
                      </li>
                    ))}

                    {/* {dailySummary.key_metrics.map((k: string, i: number) => (
                      <li key={i} className="text-sm text-slate-700 flex gap-2">
                        <span className="text-brand-500">•</span>{k}
                      </li>
                    ))} */}
                  </ul>
                </div>
              )}
              {dailySummary.alerts?.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-red-600 mb-1">ALERTS</p>
                  <ul className="space-y-1">
                    {dailySummary.alerts.map((a: string, i: number) => (
                      <li key={i} className="text-sm text-slate-700 flex gap-2">
                        <AlertTriangle className="w-3.5 h-3.5 text-red-500 flex-shrink-0 mt-0.5" />{a}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {dailySummary.recommendations?.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-accent-700 mb-1">RECOMMENDATIONS</p>
                  <ul className="space-y-1">
                    {dailySummary.recommendations.map((r: string, i: number) => (
                      <li key={i} className="text-sm text-slate-700 flex gap-2">
                        <ChevronRight className="w-3.5 h-3.5 text-accent-600 flex-shrink-0 mt-0.5" />{r}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-slate-500">No summary available</p>
          )}
        </div>

        {/* Charts Row 1 */}
        <div className="grid lg:grid-cols-2 gap-6">
          <div className="card p-5">
            <h3 className="font-semibold text-slate-900 mb-1">Discrepancy Trends (30 days)</h3>
            <p className="text-xs text-slate-500 mb-4">New discrepancies logged each day by severity</p>
            {trend.length === 0 ? (
              <EmptyChart text="No trend data" />
            ) : (
              <ResponsiveContainer width="100%" height={240}>
                <AreaChart data={trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="day" tick={{ fontSize: 11 }} stroke="#64748b" />
                  <YAxis tick={{ fontSize: 11 }} stroke="#64748b" />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Area type="monotone" dataKey="critical" stackId="1" stroke="#ef4444" fill="#fecaca" />
                  <Area type="monotone" dataKey="medium" stackId="1" stroke="#f59e0b" fill="#fde68a" />
                  <Area type="monotone" dataKey="low" stackId="1" stroke="#3b82f6" fill="#bfdbfe" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>

          <div className="card p-5">
            <h3 className="font-semibold text-slate-900 mb-1">Warehouse Variance</h3>
            <p className="text-xs text-slate-500 mb-4">Total absolute unit variance per warehouse</p>
            {variance.length === 0 ? (
              <EmptyChart text="No variance data" />
            ) : (
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={variance}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="warehouse_name" tick={{ fontSize: 10 }} stroke="#64748b" angle={-15} textAnchor="end" height={60} />
                  <YAxis tick={{ fontSize: 11 }} stroke="#64748b" />
                  <Tooltip />
                  <Bar dataKey="total_variance" fill="#2563eb" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        {/* Charts Row 2 */}
        <div className="grid lg:grid-cols-3 gap-6">
          <div className="card p-5">
            <h3 className="font-semibold text-slate-900 mb-1">Audit Status</h3>
            <p className="text-xs text-slate-500 mb-4">Current audit progress mix</p>
            {auditStatus.length === 0 ? (
              <EmptyChart text="No audit data" />
            ) : (
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie
                    data={auditStatus}
                    dataKey="count"
                    nameKey="status"
                    cx="50%"
                    cy="50%"
                    outerRadius={70}
                    label={(e) => `${e.status} (${e.count})`}
                    labelLine={false}
                    style={{ fontSize: 11 }}
                  >
                    {auditStatus.map((_, i) => (
                      <Cell key={i} fill={WAREHOUSE_COLORS[i % WAREHOUSE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>

          <div className="card p-5 lg:col-span-2">
            <h3 className="font-semibold text-slate-900 mb-1">Top Problematic SKUs</h3>
            <p className="text-xs text-slate-500 mb-4">Most frequent discrepancies</p>
            <div className="space-y-2 max-h-[220px] overflow-y-auto">
              {problemSkus.length === 0 ? (
                <div className="text-sm text-slate-500 text-center py-8">No problem SKUs detected</div>
              ) : (
                problemSkus.map((s: any) => (
                  <div key={s.sku_id} className="flex items-center justify-between p-2.5 bg-slate-50 rounded-lg hover:bg-slate-100 transition-colors">
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-slate-900 truncate">{s.product_name || s.sku_id}</p>
                      <p className="text-xs text-slate-500">
                        <span className="font-mono">{s.sku_id}</span> · {s.category}
                      </p>
                    </div>
                    <div className="text-right ml-3">
                      <p className="text-sm font-semibold text-red-600">{s.occurrence_count}x</p>
                      <p className="text-xs text-slate-500">{formatINR(s.total_value_impact)}</p>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Activity feed + categories */}
        <div className="grid lg:grid-cols-3 gap-6">
          <div className="card p-5 lg:col-span-2">
            <h3 className="font-semibold text-slate-900 mb-1">Category Distribution</h3>
            <p className="text-xs text-slate-500 mb-4">Inventory units by category</p>
            {categoryDist.length === 0 ? (
              <EmptyChart text="No category data" />
            ) : (
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={categoryDist.slice(0, 10)} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 11 }} stroke="#64748b" />
                  <YAxis dataKey="category" type="category" tick={{ fontSize: 10 }} stroke="#64748b" width={140} />
                  <Tooltip />
                  <Bar dataKey="total_units" fill="#10b981" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>

          <div className="card p-5">
            <h3 className="font-semibold text-slate-900 mb-1 flex items-center gap-2">
              Activity Feed
              <span className="w-2 h-2 bg-accent-500 rounded-full animate-pulse" />
            </h3>
            <p className="text-xs text-slate-500 mb-4">Real-time warehouse events</p>
            <div className="space-y-2 max-h-[250px] overflow-y-auto">
              {activity.length === 0 ? (
                <p className="text-sm text-slate-500 text-center py-6">No recent activity</p>
              ) : (
                activity.map((a: any, i: number) => (
                  <div key={i} className="flex gap-2.5 p-2 hover:bg-slate-50 rounded-lg animate-fade-in">
                    <span className={`w-2 h-2 rounded-full mt-1.5 flex-shrink-0 ${
                      a.severity === "critical" ? "bg-red-500" :
                      a.severity === "warning" ? "bg-amber-500" : "bg-blue-500"
                    }`} />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm text-slate-700 truncate">{a.description}</p>
                      <p className="text-xs text-slate-500">{timeAgo(a.timestamp)}</p>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}

function KpiCard({ label, value, icon: Icon, color }: any) {
  const colorMap: any = {
    brand: "bg-brand-50 text-brand-600",
    accent: "bg-accent-50 text-accent-600",
    amber: "bg-amber-50 text-amber-600",
    red: "bg-red-50 text-red-600",
  };
  return (
    <div className="card p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{value}</p>
        </div>
        <div className={`p-2 rounded-lg ${colorMap[color]}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </div>
  );
}

function EmptyChart({ text }: { text: string }) {
  return (
    <div className="flex items-center justify-center h-[240px] text-sm text-slate-400">
      {text}
    </div>
  );
}
