"use client";

import { useEffect, useState, useCallback } from "react";
import AppShell from "@/components/AppShell";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/authStore";
import { formatINR, timeAgo, severityClass } from "@/lib/utils";
import toast from "react-hot-toast";
import {
  Sparkles, AlertTriangle, TrendingDown, Loader2, RefreshCcw,
  ShieldAlert, Brain, FileWarning, Lightbulb,
} from "lucide-react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from "recharts";
import clsx from "clsx";

interface DailySummary {
  headline?: string;
  overview?: string;
  key_metrics?: Array<{ label: string; value: string | number }>;
  alerts?: string[];
  recommendations?: string[];
}

interface ProblematicSku {
  sku_id: string;
  product_name: string;
  category?: string;
  total_discrepancies: number;
  critical_count: number;
  total_variance: number;
  total_value_impact: number;
}

interface ShrinkageRisk {
  overall_risk: string;
  warehouses: Array<{
    warehouse_id: string;
    warehouse_name: string;
    risk_level: string;
    risk_score: number;
    reason: string;
  }>;
  summary: string;
}

interface Alert {
  id: number;
  sku_id: string;
  product_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  severity: string;
  variance: number;
  value_impact: number;
  notes?: string;
  created_at: string;
  discrepancy_type: string;
}

function riskColor(level: string) {
  return {
    high: "#dc2626",
    medium: "#f59e0b",
    low: "#10b981",
  }[level] || "#64748b";
}

function riskBadge(level: string) {
  return {
    high: "bg-rose-100 text-rose-700 border-rose-200",
    medium: "bg-amber-100 text-amber-700 border-amber-200",
    low: "bg-emerald-100 text-emerald-700 border-emerald-200",
  }[level] || "bg-slate-100 text-slate-700 border-slate-200";
}

export default function AnalyticsPage() {
  const { token, hydrated } = useAuthStore();
  const [summary, setSummary] = useState<DailySummary | null>(null);
  const [problematicSkus, setProblematicSkus] = useState<ProblematicSku[]>([]);
  const [shrinkage, setShrinkage] = useState<ShrinkageRisk | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loading, setLoading] = useState({
    summary: true,
    skus: true,
    shrinkage: true,
    alerts: true,
  });

  const loadAll = useCallback(async () => {
    setLoading({ summary: true, skus: true, shrinkage: true, alerts: true });

    // Run all four in parallel and update each as it returns
    api
      .get("/api/insights/daily-summary")
      .then((r) => setSummary(r.data))
      .catch(() => toast.error("Daily summary failed"))
      .finally(() => setLoading((l) => ({ ...l, summary: false })));

    api
      .get("/api/insights/problematic-skus")
      .then((r) => setProblematicSkus(r.data?.skus || []))
      .catch(() => toast.error("SKU analysis failed"))
      .finally(() => setLoading((l) => ({ ...l, skus: false })));

    api
      .get("/api/insights/shrinkage-risk")
      .then((r) => setShrinkage(r.data))
      .catch(() => toast.error("Shrinkage analysis failed"))
      .finally(() => setLoading((l) => ({ ...l, shrinkage: false })));

    api
      .get("/api/insights/alerts")
      .then((r) => setAlerts(r.data?.alerts || []))
      .catch(() => toast.error("Alerts failed"))
      .finally(() => setLoading((l) => ({ ...l, alerts: false })));
  }, []);

  useEffect(() => {
    if (!hydrated || !token) return;
    loadAll();
  }, [hydrated, token, loadAll]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
              <Brain className="w-6 h-6 text-brand-600" />
              AI-Powered Analytics
            </h1>
            <p className="text-sm text-slate-500">
              Daily summaries, shrinkage forecasts, and problematic-SKU intelligence.
            </p>
          </div>
          <button onClick={loadAll} className="btn-secondary flex items-center gap-2">
            <RefreshCcw className="w-4 h-4" /> Refresh insights
          </button>
        </div>

        {/* Daily Summary */}
        <section className="card bg-gradient-to-br from-brand-50 to-white border-brand-100 p-3">
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-5 h-5 text-brand-600" />
            <h2 className="font-semibold text-slate-900">Today&apos;s AI Audit Summary</h2>
          </div>
          {loading.summary ? (
            <div className="flex items-center gap-2 text-slate-500 py-4">
              <Loader2 className="w-4 h-4 animate-spin" /> Generating summary…
            </div>
          ) : summary ? (
            <div className="space-y-4">
              {summary.headline && (
                <h3 className="text-lg font-semibold text-slate-900">{summary.headline}</h3>
              )}
              {summary.overview && (
                <p className="text-sm text-slate-700 leading-relaxed">{summary.overview}</p>
              )}

              {summary.key_metrics && summary.key_metrics.length > 0 && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  {summary.key_metrics.map((m, i) => (
                    <div key={i} className="bg-white rounded-lg border border-slate-200 p-3">
                      <div className="text-xs text-slate-500">{m.label}</div>
                      <div className="text-lg font-semibold text-slate-900 mt-0.5">
                        {m.value}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {summary.alerts && summary.alerts.length > 0 && (
                <div className="bg-rose-50 border border-rose-100 rounded-lg p-3">
                  <div className="flex items-center gap-2 text-sm font-medium text-rose-700 mb-2">
                    <AlertTriangle className="w-4 h-4" /> Alerts
                  </div>
                  <ul className="space-y-1">
                    {summary.alerts.map((a, i) => (
                      <li key={i} className="text-sm text-rose-800">• {a}</li>
                    ))}
                  </ul>
                </div>
              )}

              {summary.recommendations && summary.recommendations.length > 0 && (
                <div className="bg-emerald-50 border border-emerald-100 rounded-lg p-3">
                  <div className="flex items-center gap-2 text-sm font-medium text-emerald-700 mb-2">
                    <Lightbulb className="w-4 h-4" /> Recommended Actions
                  </div>
                  <ul className="space-y-1">
                    {summary.recommendations.map((r, i) => (
                      <li key={i} className="text-sm text-emerald-800">• {r}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-slate-500">No summary available.</p>
          )}
        </section>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Shrinkage Risk */}
          <section className="card p-3">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <TrendingDown className="w-5 h-5 text-rose-600" />
                <h2 className="font-semibold text-slate-900">Shrinkage Risk Forecast</h2>
              </div>
              {shrinkage && (
                <span
                  className={clsx(
                    "text-xs px-2 py-1 rounded-full border font-medium",
                    riskBadge(shrinkage.overall_risk),
                  )}
                >
                  Overall: {shrinkage.overall_risk}
                </span>
              )}
            </div>
            {loading.shrinkage ? (
              <div className="flex items-center gap-2 text-slate-500 py-8 justify-center">
                <Loader2 className="w-4 h-4 animate-spin" /> Predicting risk…
              </div>
            ) : shrinkage && shrinkage.warehouses.length > 0 ? (
              <>
                <p className="text-sm text-slate-600 mb-4">{shrinkage.summary}</p>
                <div className="space-y-3">
                  {shrinkage.warehouses.map((w) => (
                    <div
                      key={w.warehouse_id}
                      className="border border-slate-200 rounded-lg p-3 hover:bg-slate-50 transition"
                    >
                      <div className="flex items-start justify-between mb-2">
                        <div>
                          <div className="font-medium text-slate-900 text-sm">
                            {w.warehouse_name}
                          </div>
                          <div className="text-xs text-slate-500">{w.reason}</div>
                        </div>
                        <span
                          className={clsx(
                            "text-xs px-2 py-0.5 rounded-full border font-medium",
                            riskBadge(w.risk_level),
                          )}
                        >
                          {w.risk_level}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className="h-full rounded-full transition-all"
                            style={{
                              width: `${Math.min(w.risk_score, 100)}%`,
                              backgroundColor: riskColor(w.risk_level),
                            }}
                          />
                        </div>
                        <span className="text-xs font-mono text-slate-600 w-12 text-right">
                          {w.risk_score}/100
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <p className="text-sm text-slate-500 text-center py-8">No risk data.</p>
            )}
          </section>

          {/* Active Alerts */}
          <section className="card p-3">
            <div className="flex items-center gap-2 mb-4">
              <ShieldAlert className="w-5 h-5 text-amber-600" />
              <h2 className="font-semibold text-slate-900">Active High-Priority Alerts</h2>
              <span className="ml-auto text-xs text-slate-500">{alerts.length} open</span>
            </div>
            {loading.alerts ? (
              <div className="flex items-center gap-2 text-slate-500 py-8 justify-center">
                <Loader2 className="w-4 h-4 animate-spin" /> Loading alerts…
              </div>
            ) : alerts.length === 0 ? (
              <p className="text-sm text-emerald-700 text-center py-8 bg-emerald-50 rounded-lg">
                ✓ No high-priority alerts. All systems healthy.
              </p>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                {alerts.map((a) => (
                  <div
                    key={a.id}
                    className="border border-slate-200 rounded-lg p-3 hover:bg-slate-50 transition"
                  >
                    <div className="flex items-start justify-between mb-1">
                      <div className="flex-1">
                        <div className="font-mono text-xs text-slate-700">{a.sku_id}</div>
                        <div className="text-sm text-slate-900 truncate">
                          {a.product_name || "Unknown product"}
                        </div>
                      </div>
                      <span
                        className={clsx(
                          "text-xs px-2 py-0.5 rounded-full border font-medium",
                          severityClass(a.severity),
                        )}
                      >
                        {a.severity}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-2 text-xs text-slate-500">
                      <span>📦 {a.warehouse_name || a.warehouse_id}</span>
                      <span>
                        Variance:{" "}
                        <span
                          className={
                            a.variance < 0 ? "text-rose-600 font-medium" : "text-amber-600 font-medium"
                          }
                        >
                          {a.variance > 0 ? "+" : ""}
                          {a.variance}
                        </span>
                      </span>
                      {a.value_impact > 0 && (
                        <span className="text-slate-700 font-medium">
                          {formatINR(a.value_impact)}
                        </span>
                      )}
                      <span className="ml-auto text-slate-400">{timeAgo(a.created_at)}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        {/* Problematic SKUs */}
        <section className="card p-3">
          <div className="flex items-center gap-2 mb-4">
            <FileWarning className="w-5 h-5 text-orange-600" />
            <h2 className="font-semibold text-slate-900">Most Problematic SKUs</h2>
            <span className="ml-auto text-xs text-slate-500">
              Repeat discrepancy offenders
            </span>
          </div>
          {loading.skus ? (
            <div className="flex items-center gap-2 text-slate-500 py-8 justify-center">
              <Loader2 className="w-4 h-4 animate-spin" /> Analyzing patterns…
            </div>
          ) : problematicSkus.length === 0 ? (
            <p className="text-sm text-slate-500 text-center py-8">
              No recurring problematic SKUs identified.
            </p>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              {/* Chart */}
              <div className="lg:col-span-1 h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={problematicSkus.slice(0, 8).map((s) => ({
                      name: s.sku_id,
                      discrepancies: s.total_discrepancies,
                    }))}
                    layout="vertical"
                    margin={{ top: 5, right: 10, left: 5, bottom: 5 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis
                      dataKey="name"
                      type="category"
                      tick={{ fontSize: 10 }}
                      width={75}
                    />
                    <Tooltip />
                    <Bar dataKey="discrepancies" fill="#3b82f6" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* Table */}
              <div className="lg:col-span-2 overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 border-b border-slate-200">
                    <tr>
                      <th className="text-left px-3 py-2 font-medium text-slate-600">SKU</th>
                      <th className="text-left px-3 py-2 font-medium text-slate-600">Product</th>
                      <th className="text-right px-3 py-2 font-medium text-slate-600">
                        Incidents
                      </th>
                      <th className="text-right px-3 py-2 font-medium text-slate-600">
                        Critical
                      </th>
                      <th className="text-right px-3 py-2 font-medium text-slate-600">
                        Value lost
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {problematicSkus.slice(0, 10).map((s) => (
                      <tr key={s.sku_id} className="border-b border-slate-100 hover:bg-slate-50">
                        <td className="px-3 py-2 font-mono text-xs text-slate-700">
                          {s.sku_id}
                        </td>
                        <td className="px-3 py-2 text-slate-700 truncate max-w-xs">
                          <div>{s.product_name}</div>
                          {s.category && (
                            <div className="text-xs text-slate-400">{s.category}</div>
                          )}
                        </td>
                        <td className="px-3 py-2 text-right font-medium text-slate-900">
                          {s.total_discrepancies}
                        </td>
                        <td className="px-3 py-2 text-right">
                          {s.critical_count > 0 ? (
                            <span className="text-rose-600 font-medium">{s.critical_count}</span>
                          ) : (
                            <span className="text-slate-400">0</span>
                          )}
                        </td>
                        <td className="px-3 py-2 text-right text-slate-700">
                          {s.total_value_impact > 0
                            ? formatINR(s.total_value_impact)
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
}
