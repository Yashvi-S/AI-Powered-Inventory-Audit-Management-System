"use client";

import { useEffect, useState, useCallback } from "react";
import AppShell from "@/components/AppShell";
import { api } from "@/lib/api";
import { useAuthStore } from "@/lib/authStore";
import { timeAgo, severityClass, formatINR } from "@/lib/utils";
import toast from "react-hot-toast";
import {
  ClipboardList, Play, Pause, CheckCircle2, Plus, X,
  AlertTriangle, FileText, Loader2, Search, RefreshCcw, ShieldAlert,
} from "lucide-react";
import clsx from "clsx";

interface Audit {
  audit_id: number;
  warehouse_id: string;
  warehouse_name?: string;
  auditor_name?: string;
  status: string;
  progress_pct: number;
  start_time?: string;
  end_time?: string;
  total_items: number;
  items_audited: number;
  discrepancies_found: number;
  notes?: string;
}

interface Warehouse {
  warehouse_id: string;
  warehouse_name: string;
  city: string;
}

interface Discrepancy {
  id: number;
  sku_id: string;
  product_name?: string;
  warehouse_id: string;
  warehouse_name?: string;
  discrepancy_type: string;
  severity: string;
  system_qty: number;
  physical_qty: number;
  variance: number;
  value_impact?: number;
  notes?: string;
  evidence_url?: string;
  resolved: number;
  created_at: string;
  audit_id?: number;
}

function statusBadge(status: string) {
  const map: Record<string, string> = {
    in_progress: "bg-blue-100 text-blue-700 border-blue-200",
    paused: "bg-amber-100 text-amber-700 border-amber-200",
    completed: "bg-emerald-100 text-emerald-700 border-emerald-200",
    pending: "bg-slate-100 text-slate-700 border-slate-200",
  };
  return map[status] || "bg-slate-100 text-slate-700 border-slate-200";
}

export default function AuditsPage() {
  const { token, hydrated } = useAuthStore();
  const [audits, setAudits] = useState<Audit[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [discrepancies, setDiscrepancies] = useState<Discrepancy[]>([]);
  const [activeTab, setActiveTab] = useState<"audits" | "discrepancies">("audits");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [showDiscrepancy, setShowDiscrepancy] = useState<Audit | null>(null);
  const [showRecord, setShowRecord] = useState<Audit | null>(null);

  const fetchAudits = useCallback(async () => {
    setLoading(true);
    try {
      const url = statusFilter ? `/api/audits/?status=${statusFilter}` : "/api/audits/";
      const r = await api.get(url);
      setAudits(r.data.audits || []);
    } catch (e: any) {
      toast.error("Failed to load audits");
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  const fetchWarehouses = useCallback(async () => {
    try {
      const r = await api.get("/api/inventory/warehouses");
      setWarehouses(r.data.warehouses || []);
    } catch {
      // silent
    }
  }, []);

  const fetchDiscrepancies = useCallback(async () => {
    try {
      const r = await api.get("/api/audits/discrepancies/list?resolved=false&limit=100");
      setDiscrepancies(r.data.discrepancies || []);
    } catch {
      toast.error("Failed to load discrepancies");
    }
  }, []);

  useEffect(() => {
    if (!hydrated || !token) return;
    setLoading(true);
    Promise.all([fetchAudits(), fetchWarehouses(), fetchDiscrepancies()]).finally(() =>
      setLoading(false),
    );
  }, [hydrated, token, fetchAudits, fetchWarehouses, fetchDiscrepancies]);

  const updateAudit = async (audit_id: number, payload: any) => {
    try {
      await api.patch(`/api/audits/${audit_id}`, payload);
      toast.success("Audit updated");
      fetchAudits();
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Update failed");
    }
  };

  const resolveDiscrepancy = async (id: number) => {
    try {
      await api.patch(`/api/audits/discrepancies/${id}/resolve`);
      toast.success("Discrepancy resolved");
      fetchDiscrepancies();
    } catch {
      toast.error("Failed to resolve");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Audit Operations</h1>
            <p className="text-sm text-slate-500">
              Manage audit cycles, log discrepancies, track progress across warehouses.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => {
                fetchAudits();
                fetchDiscrepancies();
              }}
              className="btn-secondary flex items-center gap-1"
            >
              <RefreshCcw className="w-4 h-4" />
              Refresh
            </button>
            <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-1">
              <Plus className="w-4 h-4" />
              Start New Audit
            </button>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 border-b border-slate-200">
          <button
            onClick={() => setActiveTab("audits")}
            className={clsx(
              "px-4 py-2 text-sm font-medium border-b-2 -mb-px transition",
              activeTab === "audits"
                ? "border-brand-600 text-brand-700"
                : "border-transparent text-slate-500 hover:text-slate-700",
            )}
          >
            <ClipboardList className="w-4 h-4 inline mr-2" />
            Audits ({audits.length})
          </button>
          <button
            onClick={() => setActiveTab("discrepancies")}
            className={clsx(
              "px-4 py-2 text-sm font-medium border-b-2 -mb-px transition",
              activeTab === "discrepancies"
                ? "border-brand-600 text-brand-700"
                : "border-transparent text-slate-500 hover:text-slate-700",
            )}
          >
            <AlertTriangle className="w-4 h-4 inline mr-2" />
            Open Discrepancies ({discrepancies.length})
          </button>
        </div>

        {loading && (
          <div className="card flex items-center justify-center py-12">
            <Loader2 className="w-6 h-6 animate-spin text-brand-600" />
            <span className="ml-3 text-slate-500">Loading…</span>
          </div>
        )}

        {!loading && activeTab === "audits" && (
          <>
            {/* Filters */}
            <div className="card flex items-center gap-3 p-2">
              <span className="text-sm text-slate-500">Filter by status:</span>
              {["", "in_progress", "paused", "completed"].map((s) => (
                <button
                  key={s || "all"}
                  onClick={() => setStatusFilter(s)}
                  className={clsx(
                    "px-3 py-1 rounded-full text-xs font-medium border transition",
                    statusFilter === s
                      ? "bg-brand-600 text-white border-brand-600"
                      : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50",
                  )}
                >
                  {s ? s.replace("_", " ") : "All"}
                </button>
              ))}
            </div>

            {audits.length === 0 ? (
              <div className="card text-center py-12">
                <ClipboardList className="w-12 h-12 mx-auto text-slate-300 mb-3" />
                <p className="text-slate-500">No audits found.</p>
                <button onClick={() => setShowCreate(true)} className="btn-primary mt-4 mx-auto">
                  <Plus className="w-4 h-4" /> Start First Audit
                </button>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {audits.map((a) => (
                  <div key={a.audit_id} className="card hover:shadow-md transition p-3">
                    <div className="flex items-start justify-between mb-3">
                      <div>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="font-semibold text-slate-900">
                            Audit #{a.audit_id}
                          </span>
                          <span
                            className={clsx(
                              "px-2 py-0.5 rounded-full text-xs font-medium border",
                              statusBadge(a.status),
                            )}
                          >
                            {a.status.replace("_", " ")}
                          </span>
                        </div>
                        <p className="text-sm text-slate-600">
                          {a.warehouse_name || a.warehouse_id}
                        </p>
                        <p className="text-xs text-slate-400 mt-0.5">
                          Auditor: {a.auditor_name || "Unassigned"}
                          {a.start_time && ` · Started ${timeAgo(a.start_time)}`}
                        </p>
                      </div>
                    </div>

                    {/* Progress bar */}
                    <div className="mb-3">
                      <div className="flex justify-between text-xs text-slate-500 mb-1">
                        <span>Progress</span>
                        <span>{a.progress_pct.toFixed(0)}% · {a.items_audited}/{a.total_items} items</span>
                      </div>
                      <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className={clsx(
                            "h-full rounded-full transition-all",
                            a.status === "completed" ? "bg-emerald-500" : "bg-brand-500",
                          )}
                          style={{ width: `${Math.min(a.progress_pct, 100)}%` }}
                        />
                      </div>
                    </div>

                    {/* Stats */}
                    <div className="grid grid-cols-2 gap-2 mb-4 text-sm">
                      <div className="bg-slate-50 rounded-lg p-2">
                        <div className="text-xs text-slate-500">Items audited</div>
                        <div className="font-semibold text-slate-900">{a.items_audited}</div>
                      </div>
                      <div className="bg-slate-50 rounded-lg p-2">
                        <div className="text-xs text-slate-500">Discrepancies</div>
                        <div
                          className={clsx(
                            "font-semibold",
                            a.discrepancies_found > 0 ? "text-rose-600" : "text-slate-900",
                          )}
                        >
                          {a.discrepancies_found}
                        </div>
                      </div>
                    </div>

                    {a.notes && (
                      <div className="text-xs text-slate-500 bg-amber-50 border border-amber-100 rounded-lg p-2 mb-3">
                        <FileText className="w-3 h-3 inline mr-1" />
                        {a.notes}
                      </div>
                    )}

                    {/* Actions */}
                    <div className="flex flex-wrap gap-2">
                      {a.status === "in_progress" && (
                        <>
                          <button
                            onClick={() => updateAudit(a.audit_id, { status: "paused" })}
                            className="btn-secondary text-xs flex inline gap-2 items-center"
                          >
                            <Pause className="w-3.5 h-3.5" /> Pause
                          </button>
                          <button
                            onClick={() =>
                              updateAudit(a.audit_id, {
                                status: "completed",
                                progress_pct: 100,
                              })
                            }
                            className="btn-success text-xs flex inline gap-2 items-center"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" /> Complete
                          </button>
                        </>
                      )}
                      {a.status === "paused" && (
                        <button
                          onClick={() => updateAudit(a.audit_id, { status: "in_progress" })}
                          className="btn-primary text-xs flex inline gap-2 items-center"
                        >
                          <Play className="w-3.5 h-3.5" /> Resume
                        </button>
                      )}
                      {a.status !== "completed" && (
                        <button
                          onClick={() => setShowRecord(a)}
                          className="btn-primary text-xs flex inline gap-2 items-center"
                        >
                          <Plus className="w-3.5 h-3.5" /> Add Record
                        </button>
                      )}
                      {a.status !== "completed" && (
                        <button
                          onClick={() => setShowDiscrepancy(a)}
                          className="btn-secondary text-xs flex inline gap-2 items-center"
                        >
                          <AlertTriangle className="w-3.5 h-3.5" /> Log discrepancy
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {!loading && activeTab === "discrepancies" && (
          <div className="card overflow-hidden p-0">
            {discrepancies.length === 0 ? (
              <div className="text-center py-12">
                <ShieldAlert className="w-12 h-12 mx-auto text-emerald-300 mb-3" />
                <p className="text-slate-500">No open discrepancies. All clear!</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 border-b border-slate-200">
                    <tr>
                      <th className="text-left px-4 py-3 font-medium text-slate-600">SKU</th>
                      <th className="text-left px-4 py-3 font-medium text-slate-600">
                        Warehouse
                      </th>
                      <th className="text-left px-4 py-3 font-medium text-slate-600">Type</th>
                      <th className="text-left px-4 py-3 font-medium text-slate-600">
                        Severity
                      </th>
                      <th className="text-right px-4 py-3 font-medium text-slate-600">
                        Variance
                      </th>
                      <th className="text-right px-4 py-3 font-medium text-slate-600">
                        Value impact
                      </th>
                      <th className="text-left px-4 py-3 font-medium text-slate-600">When</th>
                      <th className="text-right px-4 py-3 font-medium text-slate-600">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {discrepancies.map((d) => (
                      <tr
                        key={d.id}
                        className="border-b border-slate-100 hover:bg-slate-50"
                      >
                        <td className="px-4 py-3">
                          <div className="font-mono text-xs text-slate-700">{d.sku_id}</div>
                          <div className="text-xs text-slate-500 truncate max-w-xs">
                            {d.product_name}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-700">
                          {d.warehouse_name || d.warehouse_id}
                        </td>
                        <td className="px-4 py-3">
                          <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                            {d.discrepancy_type.replace(/_/g, " ")}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={clsx(
                              "px-2 py-0.5 rounded-full text-xs font-medium border",
                              severityClass(d.severity),
                            )}
                          >
                            {d.severity}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right font-mono text-xs">
                          <span className={d.variance < 0 ? "text-rose-600" : "text-amber-600"}>
                            {d.variance > 0 ? "+" : ""}
                            {d.variance}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right text-slate-700">
                          {d.value_impact ? formatINR(d.value_impact) : "—"}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {timeAgo(d.created_at)}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            onClick={() => resolveDiscrepancy(d.id)}
                            className="text-xs text-emerald-600 hover:text-emerald-700 font-medium"
                          >
                            Mark resolved
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
      
      {showRecord && (
        <AddAuditRecordModal
          audit={showRecord}
          onClose={() => setShowRecord(null)}
          onAdded={() => {
            setShowRecord(null);
            fetchAudits();
            fetchDiscrepancies();
          }}
        />
      )}

      {showCreate && (
        <CreateAuditModal
          warehouses={warehouses}
          onClose={() => setShowCreate(false)}
          onCreated={() => {
            setShowCreate(false);
            fetchAudits();
          }}
        />
      )}

      {showDiscrepancy && (
        <LogDiscrepancyModal
          audit={showDiscrepancy}
          onClose={() => setShowDiscrepancy(null)}
          onLogged={() => {
            setShowDiscrepancy(null);
            fetchAudits();
            fetchDiscrepancies();
          }}
        />
      )}
    </AppShell>
  );
}

/* ------------- Create Audit Modal ------------- */
function CreateAuditModal({
  warehouses,
  onClose,
  onCreated,
}: {
  warehouses: Warehouse[];
  onClose: () => void;
  onCreated: () => void;
}) {
  const { user } = useAuthStore();
  const [warehouseId, setWarehouseId] = useState(warehouses[0]?.warehouse_id || "");
  const [auditorName, setAuditorName] = useState(user?.full_name || user?.username || "");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const submit = async () => {
    if (!warehouseId) {
      toast.error("Pick a warehouse");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/api/audits/", {
        warehouse_id: warehouseId,
        auditor_name: auditorName,
        notes,
      });
      toast.success("Audit started");
      onCreated();
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Failed to start audit");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-slate-900">Start new audit</h2>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600">
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Warehouse</label>
            <select
              value={warehouseId}
              onChange={(e) => setWarehouseId(e.target.value)}
              className="input"
            >
              {warehouses.map((w) => (
                <option key={w.warehouse_id} value={w.warehouse_id}>
                  {w.warehouse_name} — {w.city}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Auditor name</label>
            <input
              value={auditorName}
              onChange={(e) => setAuditorName(e.target.value)}
              className="input"
              placeholder="e.g. Priya Sharma"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Notes (optional)</label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="input min-h-[80px]"
              placeholder="Initial observations, scope, etc."
            />
          </div>
        </div>
        <div className="flex justify-end gap-2 mt-6">
          <button onClick={onClose} className="btn-secondary">Cancel</button>
          <button onClick={submit} disabled={submitting} className="btn-primary flex items-center gap-1">
            {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            Start Audit
          </button>
        </div>
      </div>
    </div>
  );
}

/* ------------- Log Discrepancy Modal ------------- */
function LogDiscrepancyModal({
  audit,
  onClose,
  onLogged,
}: {
  audit: Audit;
  onClose: () => void;
  onLogged: () => void;
}) {
  const [skuId, setSkuId] = useState("");
  const [discrepancyType, setDiscrepancyType] = useState("missing");
  const [severity, setSeverity] = useState("medium");
  const [systemQty, setSystemQty] = useState<number>(0);
  const [physicalQty, setPhysicalQty] = useState<number>(0);
  const [notes, setNotes] = useState("");
  const [evidenceUrl, setEvidenceUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const variance = physicalQty - systemQty;

  const submit = async () => {
    if (!skuId.trim()) {
      toast.error("Enter SKU ID");
      return;
    }
    setSubmitting(true);
    try {
      await api.post(`/api/audits/${audit.audit_id}/discrepancy`, {
        audit_id: audit.audit_id,
        sku_id: skuId.trim(),
        warehouse_id: audit.warehouse_id,
        discrepancy_type: discrepancyType,
        severity,
        system_qty: Number(systemQty),
        physical_qty: Number(physicalQty),
        notes,
        evidence_url: evidenceUrl,
      });
      toast.success("Discrepancy logged");
      onLogged();
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Failed to log");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Log discrepancy</h2>
            <p className="text-xs text-slate-500">
              For audit #{audit.audit_id} — {audit.warehouse_name || audit.warehouse_id}
            </p>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600">
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="space-y-3">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">SKU ID</label>
            <div className="relative">
              <input
                value={skuId}
                onChange={(e) => setSkuId(e.target.value)}
                className="input pl-9"
                placeholder="e.g. SKU-00042"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Type</label>
              <select
                value={discrepancyType}
                onChange={(e) => setDiscrepancyType(e.target.value)}
                className="input"
              >
                <option value="missing">Missing</option>
                <option value="damaged">Damaged</option>
                <option value="wrong_rack">Wrong rack placement</option>
                <option value="duplicate_scan">Duplicate scan</option>
                <option value="unrecorded_movement">Unrecorded movement</option>
                <option value="excess">Excess stock</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Severity</label>
              <select
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
                className="input"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="critical">Critical</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">System qty</label>
              <input
                type="number"
                value={systemQty}
                onChange={(e) => setSystemQty(Number(e.target.value))}
                className="input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Physical qty</label>
              <input
                type="number"
                value={physicalQty}
                onChange={(e) => setPhysicalQty(Number(e.target.value))}
                className="input"
              />
            </div>
          </div>
          <div
            className={clsx(
              "rounded-lg p-2 text-sm text-center",
              variance === 0
                ? "bg-slate-50 text-slate-500"
                : variance < 0
                ? "bg-rose-50 text-rose-700"
                : "bg-amber-50 text-amber-700",
            )}
          >
            Variance: <strong>{variance > 0 ? "+" : ""}{variance}</strong>{" "}
            {variance === 0 ? "(no discrepancy)" : variance < 0 ? "(short)" : "(over)"}
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">
              Evidence URL (optional)
            </label>
            <input
              value={evidenceUrl}
              onChange={(e) => setEvidenceUrl(e.target.value)}
              className="input"
              placeholder="https://example.com/photo.jpg"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Notes</label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="input min-h-[60px]"
              placeholder="Additional context..."
            />
          </div>
        </div>
        <div className="flex justify-end gap-2 mt-6">
          <button onClick={onClose} className="btn-secondary">Cancel</button>
          <button onClick={submit} disabled={submitting} className="btn-primary flex inline gap-2 items-center">
            {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : <AlertTriangle className="w-4 h-4" />}
            Log Discrepancy
          </button>
        </div>
      </div>
    </div>
  );
}

/* ------------- Add Audit Record Modal ------------- */
function AddAuditRecordModal({
  audit,
  onClose,
  onAdded,
}: {
  audit: Audit;
  onClose: () => void;
  onAdded: () => void;
}) {
  const [skuId, setSkuId] = useState("");
  const [rackLocation, setRackLocation] = useState("");
  const [systemQty, setSystemQty] = useState<number>(0);
  const [physicalQty, setPhysicalQty] = useState<number>(0);
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [lastResult, setLastResult] = useState<{
    status: string;
    variance: number;
    progress_pct: number;
    discrepancy_created: boolean;
  } | null>(null);

  const variance = physicalQty - systemQty;

  const submit = async () => {
    if (!skuId.trim()) {
      toast.error("Enter a SKU ID");
      return;
    }
    setSubmitting(true);
    try {
      const r = await api.post(`/api/audits/${audit.audit_id}/record`, {
        sku_id: skuId.trim(),
        rack_location: rackLocation,
        system_qty: Number(systemQty),
        physical_qty: Number(physicalQty),
        notes,
      });
      const result = r.data;
      setLastResult(result);
      toast.success(
        result.discrepancy_created
          ? `Record saved — discrepancy logged (${result.variance > 0 ? "+" : ""}${result.variance})`
          : "Record saved — no discrepancy"
      );
      // Reset for next scan
      setSkuId("");
      setRackLocation("");
      setSystemQty(0);
      setPhysicalQty(0);
      setNotes("");
      onAdded();
    } catch (e: any) {
      toast.error(e?.response?.data?.detail || "Failed to add record");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Add Audit Record</h2>
            <p className="text-xs text-slate-500">
              Audit #{audit.audit_id} — {audit.warehouse_name || audit.warehouse_id} ·{" "}
              {audit.items_audited}/{audit.total_items} items scanned
            </p>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600">
            <X className="w-5 h-5" />
          </button>
        </div>

        {lastResult && (
          <div
            className={clsx(
              "rounded-lg p-3 mb-4 text-sm flex items-center gap-2",
              lastResult.discrepancy_created
                ? "bg-rose-50 text-rose-700 border border-rose-200"
                : "bg-emerald-50 text-emerald-700 border border-emerald-200"
            )}
          >
            {lastResult.discrepancy_created ? (
              <AlertTriangle className="w-4 h-4 shrink-0" />
            ) : (
              <CheckCircle2 className="w-4 h-4 shrink-0" />
            )}
            <span>
              Last scan:{" "}
              <strong>{lastResult.discrepancy_created ? "Discrepancy logged" : "All good"}</strong>{" "}
              · Audit progress: {lastResult.progress_pct.toFixed(1)}%
            </span>
          </div>
        )}

        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">SKU ID *</label>
              <div className="relative">
                <input
                  value={skuId}
                  onChange={(e) => setSkuId(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && submit()}
                  className="input pl-9"
                  placeholder="e.g. SKU-00042"
                  autoFocus
                />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Rack location</label>
              <input
                value={rackLocation}
                onChange={(e) => setRackLocation(e.target.value)}
                className="input"
                placeholder="e.g. A-12-3"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">System qty</label>
              <input
                type="number"
                min={0}
                value={systemQty}
                onChange={(e) => setSystemQty(Number(e.target.value))}
                className="input"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Physical qty</label>
              <input
                type="number"
                min={0}
                value={physicalQty}
                onChange={(e) => setPhysicalQty(Number(e.target.value))}
                className="input"
              />
            </div>
          </div>

          <div
            className={clsx(
              "rounded-lg p-2 text-sm text-center font-medium",
              variance === 0
                ? "bg-emerald-50 text-emerald-700"
                : variance < 0
                ? "bg-rose-50 text-rose-700"
                : "bg-amber-50 text-amber-700"
            )}
          >
            Variance: {variance > 0 ? "+" : ""}{variance}{" "}
            {variance === 0 ? "✓ No discrepancy" : variance < 0 ? "⚠ Short" : "⚠ Over"}
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Notes (optional)</label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="input min-h-[60px]"
              placeholder="Observations, damage, location notes..."
            />
          </div>
        </div>

        <div className="flex justify-between items-center mt-6">
          <p className="text-xs text-slate-400">Press Enter in SKU field to save quickly</p>
          <div className="flex gap-2">
            <button onClick={onClose} className="btn-secondary">Cancel</button>
            <button onClick={submit} disabled={submitting} className="btn-primary flex inline gap-2 items-center">
              {submitting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Plus className="w-4 h-4" />
              )}
              Save Record
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
