"use client";
import { useEffect, useState, useCallback } from "react";
import AppShell from "@/components/AppShell";
import { api } from "@/lib/api";
import { formatINR, formatNumber, timeAgo } from "@/lib/utils";
import { Search, Filter, RefreshCw, Edit, X, AlertCircle, Loader2 } from "lucide-react";
import toast from "react-hot-toast";

interface Item {
  id: number;
  sku_id: string;
  product_name: string;
  category: string;
  warehouse_id: string;
  warehouse_name: string;
  rack_location: string;
  system_quantity: number;
  physical_quantity: number;
  discrepancy: number;
  last_updated: string;
  unit_price: number;
}

export default function InventoryPage() {
  const [items, setItems] = useState<Item[]>([]);
  const [warehouses, setWarehouses] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [warehouseFilter, setWarehouseFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [discFilter, setDiscFilter] = useState<string>("");
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [editing, setEditing] = useState<Item | null>(null);
  const PAGE_SIZE = 25;

  const fetchItems = useCallback(async () => {
    setLoading(true);
    try {
      const params: any = { limit: PAGE_SIZE, offset: page * PAGE_SIZE };
      if (search) params.search = search;
      if (warehouseFilter) params.warehouse_id = warehouseFilter;
      if (categoryFilter) params.category = categoryFilter;
      if (discFilter === "yes") params.has_discrepancy = true;
      if (discFilter === "no") params.has_discrepancy = false;
      const { data } = await api.get("/api/inventory/", { params });
      setItems(data.items);
      setTotal(data.total);
    } catch {
      toast.error("Failed to load inventory");
    } finally {
      setLoading(false);
    }
  }, [search, warehouseFilter, categoryFilter, discFilter, page]);

  useEffect(() => {
    Promise.all([
      api.get("/api/inventory/warehouses"),
      api.get("/api/inventory/categories"),
    ]).then(([w, c]) => {
      setWarehouses(w.data.warehouses);
      setCategories(c.data.categories);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    fetchItems();
  }, [fetchItems]);

  const handleResetFilters = () => {
    setSearch(""); setWarehouseFilter(""); setCategoryFilter(""); setDiscFilter(""); setPage(0);
  };

  return (
    <AppShell>
      <div className="space-y-5">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Inventory</h1>
            <p className="text-sm text-slate-500 mt-0.5">
              {formatNumber(total)} items across {warehouses.length} warehouses
            </p>
          </div>
          <button onClick={fetchItems} className="btn-secondary flex items-center gap-2 text-sm">
            <RefreshCw size={14} /> Refresh
          </button>
        </div>

        {/* Filters */}
        <div className="card p-4">
          <div className="grid md:grid-cols-5 gap-3">
            <div className="md:col-span-2 relative">
              <input
                className="input pl-9"
                placeholder="Search SKU or product name..."
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(0); }}
              />
            </div>
            <select className="input" value={warehouseFilter} onChange={(e) => { setWarehouseFilter(e.target.value); setPage(0); }}>
              <option value="">All warehouses</option>
              {warehouses.map((w) => <option key={w.warehouse_id} value={w.warehouse_id}>{w.warehouse_name}</option>)}
            </select>
            <select className="input" value={categoryFilter} onChange={(e) => { setCategoryFilter(e.target.value); setPage(0); }}>
              <option value="">All categories</option>
              {categories.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <select className="input" value={discFilter} onChange={(e) => { setDiscFilter(e.target.value); setPage(0); }}>
              <option value="">All items</option>
              <option value="yes">With discrepancy</option>
              <option value="no">No discrepancy</option>
            </select>
          </div>
          {(search || warehouseFilter || categoryFilter || discFilter) && (
            <button onClick={handleResetFilters} className="mt-3 text-xs text-brand-600 hover:text-brand-700">
              Clear filters
            </button>
          )}
        </div>

        {/* Table */}
        <div className="card overflow-hidden">
          {loading ? (
            <div className="flex items-center justify-center py-20">
              <Loader2 className="w-6 h-6 animate-spin text-brand-600" />
            </div>
          ) : items.length === 0 ? (
            <div className="text-center py-20 text-slate-500">
              <AlertCircle className="w-10 h-10 mx-auto mb-2 text-slate-300" />
              <p>No inventory items found</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 border-b border-slate-200">
                  <tr className="text-left">
                    <th className="px-4 py-3 font-semibold text-slate-600">SKU</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Product</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Warehouse</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Rack</th>
                    <th className="px-4 py-3 font-semibold text-slate-600 text-right">System</th>
                    <th className="px-4 py-3 font-semibold text-slate-600 text-right">Physical</th>
                    <th className="px-4 py-3 font-semibold text-slate-600 text-right">Variance</th>
                    <th className="px-4 py-3 font-semibold text-slate-600">Last Updated</th>
                    <th className="px-4 py-3 font-semibold text-slate-600 text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((it) => (
                    <tr key={it.id} className="border-b border-slate-100 hover:bg-slate-50 transition-colors">
                      <td className="px-4 py-3 font-mono text-xs text-slate-700">{it.sku_id}</td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{it.product_name || "—"}</div>
                        <div className="text-xs text-slate-500">{it.category}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-700">{it.warehouse_name}</td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-600">{it.rack_location}</td>
                      <td className="px-4 py-3 text-right font-medium">{formatNumber(it.system_quantity)}</td>
                      <td className="px-4 py-3 text-right font-medium">{formatNumber(it.physical_quantity)}</td>
                      <td className="px-4 py-3 text-right">
                        {it.discrepancy === 0 ? (
                          <span className="text-slate-400">—</span>
                        ) : (
                          <span className={`badge ${it.discrepancy < 0 ? "badge-critical" : "badge-medium"}`}>
                            {it.discrepancy > 0 ? "+" : ""}{it.discrepancy}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500">{timeAgo(it.last_updated)}</td>
                      <td className="px-4 py-3 text-right">
                        <button onClick={() => setEditing(it)} className="text-brand-600 hover:text-brand-700 p-1">
                          <Edit size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination */}
          {total > PAGE_SIZE && (
            <div className="flex items-center justify-between px-4 py-3 border-t border-slate-200 bg-slate-50">
              <p className="text-sm text-slate-600">
                Page {page + 1} of {Math.ceil(total / PAGE_SIZE)} · {formatNumber(total)} items
              </p>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  disabled={page === 0}
                  className="btn-secondary text-sm disabled:opacity-50"
                >
                  Previous
                </button>
                <button
                  onClick={() => setPage((p) => p + 1)}
                  disabled={(page + 1) * PAGE_SIZE >= total}
                  className="btn-secondary text-sm disabled:opacity-50"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {editing && <EditModal item={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); fetchItems(); }} />}
    </AppShell>
  );
}

function EditModal({ item, onClose, onSaved }: { item: Item; onClose: () => void; onSaved: () => void }) {
  const [physQty, setPhysQty] = useState(item.physical_quantity);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    try {
      const { data } = await api.put(`/api/inventory/${item.id}`, {
        physical_quantity: physQty,
        notes,
      });
      if (data.discrepancy !== 0) {
        toast.success(`Saved. Discrepancy logged: ${data.discrepancy > 0 ? "+" : ""}${data.discrepancy}`);
      } else {
        toast.success("Saved");
      }
      onSaved();
    } catch {
      toast.error("Failed to save");
    } finally {
      setSaving(false);
    }
  };

  const variance = physQty - item.system_quantity;

  return (
    <div className="fixed inset-0 bg-black/30 z-50 flex items-center justify-center p-4 animate-fade-in">
      <div className="bg-white rounded-xl shadow-xl max-w-lg w-full">
        <div className="flex items-center justify-between p-5 border-b border-slate-200">
          <h3 className="font-semibold text-slate-900">Update Physical Count</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600"><X size={18} /></button>
        </div>
        <div className="p-5 space-y-4">
          <div>
            <p className="text-sm text-slate-500">SKU</p>
            <p className="font-mono text-sm font-medium">{item.sku_id} · {item.product_name}</p>
            <p className="text-xs text-slate-500">{item.warehouse_name} · {item.rack_location}</p>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">System Quantity</label>
              <input className="input bg-slate-50" value={item.system_quantity} disabled />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Physical Quantity</label>
              <input
                type="number"
                className="input"
                value={physQty}
                onChange={(e) => setPhysQty(parseInt(e.target.value) || 0)}
                min={0}
              />
            </div>
          </div>
          <div className={`p-3 rounded-lg ${variance === 0 ? "bg-slate-50" : variance < 0 ? "bg-red-50" : "bg-amber-50"}`}>
            <p className="text-xs font-semibold text-slate-600">Computed Variance</p>
            <p className={`text-lg font-bold ${variance === 0 ? "text-slate-700" : variance < 0 ? "text-red-700" : "text-amber-700"}`}>
              {variance === 0 ? "No discrepancy" : `${variance > 0 ? "+" : ""}${variance} units`}
            </p>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Notes (optional)</label>
            <textarea
              className="input min-h-[60px]"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Audit notes..."
            />
          </div>
        </div>
        <div className="flex gap-2 p-5 border-t border-slate-200 justify-end">
          <button onClick={onClose} className="btn-secondary text-sm">Cancel</button>
          <button onClick={handleSave} disabled={saving} className="btn-primary text-sm">
            {saving ? "Saving..." : "Save Update"}
          </button>
        </div>
      </div>
    </div>
  );
}
