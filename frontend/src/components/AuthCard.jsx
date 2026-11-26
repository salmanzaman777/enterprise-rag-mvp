import { useState } from "react";
import { api } from "../api";

export default function AuthCard({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const fn = mode === "signup" ? api.signup : api.login;
      const data = await fn(email, password);
      onAuthenticated(data);
    } catch (err) {
      setError(`HTTP ${err.status || 400}: ${err.message}`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-md mx-auto mt-8 sm:mt-12 glass-panel rounded-2xl p-6 sm:p-7">
      <div className="mb-5">
        <span className="inline-block text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-400/25 mb-2">
          Multi-Tenant JWT Workspace
        </span>
        <h2 className="text-xl font-semibold text-white">
          {mode === "login" ? "Welcome back" : "Create workspace account"}
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Argon2id credentials with isolated Neon Postgres & Qdrant vector partitions.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-1.5 mb-5 p-1 rounded-xl glass-subtle">
        {[
          { id: "login", label: "Sign In" },
          { id: "signup", label: "Create Account" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => { setMode(tab.id); setError(""); }}
            className={`py-2 text-xs font-semibold rounded-lg transition ${
              mode === tab.id
                ? "bg-gradient-to-r from-cyan-500/25 to-indigo-500/25 text-white border border-cyan-400/30 shadow"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="salman@novacloud.io"
            className="w-full px-3.5 py-2.5 rounded-xl text-sm glass-input"
          />
        </div>

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="text-xs font-medium text-slate-300">
              Password {mode === "signup" && <span className="text-slate-500">(min 8 chars)</span>}
            </label>
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              className="text-[11px] text-cyan-300 hover:text-cyan-200"
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>
          <input
            type={showPassword ? "text" : "password"}
            required
            minLength={mode === "signup" ? 8 : 1}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="w-full px-3.5 py-2.5 rounded-xl text-sm glass-input"
          />
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 to-indigo-500 hover:from-cyan-400 hover:to-indigo-400 text-slate-950 font-semibold text-sm shadow-lg shadow-cyan-500/20 disabled:opacity-50 transition"
        >
          {loading ? "Authenticating..." : mode === "login" ? "Sign In to Console" : "Create Free Account"}
        </button>
      </form>
    </div>
  );
}
