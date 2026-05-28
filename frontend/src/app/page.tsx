"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/authStore";
import { Warehouse } from "lucide-react";

export default function Home() {
  const router = useRouter();
  const { hydrate, hydrated, token } = useAuthStore();

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  useEffect(() => {
    if (!hydrated) return;
    if (token) router.replace("/dashboard");
    else router.replace("/login");
  }, [hydrated, token, router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-brand-50 via-white to-accent-50">
      <div className="text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-brand-600 mb-4 animate-pulse">
          <Warehouse className="w-8 h-8 text-white" />
        </div>
        <p className="text-slate-600">Loading...</p>
      </div>
    </div>
  );
}
