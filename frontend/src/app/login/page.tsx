"use client";
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/authStore";
import { api } from "@/lib/api";
import toast from "react-hot-toast";
import { Warehouse, LogIn, Eye, EyeOff } from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const { login, hydrate, hydrated, token } = useAuthStore();
  const [username, setUsername] = useState("dev@example.ai");
  const [password, setPassword] = useState("developer123");
  const [showPwd, setShowPwd] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  useEffect(() => {
    if (hydrated && token) router.replace("/dashboard");
  }, [hydrated, token, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/api/auth/login", { username, password });
      login(data.access_token, data.user);
      toast.success(`Welcome back, ${data.user.full_name || data.user.username}!`);
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-gradient-to-br from-brand-50 via-white to-accent-50">
      {/* Left side - branding */}
      <div className="hidden lg:flex flex-col justify-center w-1/2 px-16 bg-gradient-to-br from-brand-700 to-brand-900 text-white">
        <div className="flex items-center gap-3 mb-8">
          <div className="w-12 h-12 bg-white/10 rounded-xl flex items-center justify-center backdrop-blur">
            <Warehouse className="w-7 h-7" />
          </div>
          <h1 className="text-2xl font-bold">Inventory Audit System</h1>
        </div>
        <h2 className="text-4xl font-bold mb-6 leading-tight">
          AI-powered warehouse audits<br />for modern logistics
        </h2>
        <p className="text-brand-100 text-lg mb-10 max-w-md">
          Streamline inventory audits across distribution centers with natural-language queries, 
          real-time discrepancy tracking, and AI-generated insights.
        </p>
        <div className="space-y-4">
          {[
            "Natural language inventory queries",
            "Real-time audit progress tracking",
            "AI-driven discrepancy alerts",
            "Multi-warehouse visibility",
          ].map((feat) => (
            <div key={feat} className="flex items-center gap-3">
              <div className="w-2 h-2 rounded-full bg-accent-500" />
              <span className="text-brand-50">{feat}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Right side - form */}
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-md">
          <div className="lg:hidden flex items-center gap-3 mb-8">
            <div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center">
              <Warehouse className="w-6 h-6 text-white" />
            </div>
            <h1 className="text-xl font-bold text-slate-900">Inventory Audit System</h1>
          </div>

          <h2 className="text-3xl font-bold text-slate-900 mb-2">Sign in</h2>
          <p className="text-slate-600 mb-8">Access your warehouse audit dashboard</p>

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                Username or Email
              </label>
              <input
                type="text"
                className="input"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="dev@example.ai"
                required
                autoComplete="username"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">Password</label>
              <div className="relative">
                <input
                  type={showPwd ? "text" : "password"}
                  className="input pr-10"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((s) => !s)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                >
                  {showPwd ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2 py-3">
              {loading ? (
                <>
                  <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  Signing in...
                </>
              ) : (
                <>
                  <LogIn size={18} /> Sign in
                </>
              )}
            </button>
          </form>

          <div className="mt-8 p-4 bg-slate-50 rounded-lg border border-slate-200">
            <p className="text-xs font-semibold text-slate-700 mb-2">DEMO CREDENTIALS</p>
            <div className="space-y-1.5 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-500">Admin:</span>
                <span className="font-mono text-slate-800">dev@example.ai / developer123</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Auditor:</span>
                <span className="font-mono text-slate-800">auditor / auditor123</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Manager:</span>
                <span className="font-mono text-slate-800">manager / manager123</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
