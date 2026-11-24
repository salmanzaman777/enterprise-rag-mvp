import { useState } from "react";
import { api } from "../api";

export default function AuthCard({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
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
    <div className="max-w-md mx-auto mt-10 bg-white rounded-xl shadow-sm border border-slate-200 p-6">
      <h2 className="text-xl font-bold text-slate-800 mb-1">
        {mode === "login" ? "Sign In" : "Create Account"}
      </h2>
      <p className="text-sm text-slate-500 mb-5">
        JWT-isolated document workspace (Argon2 hashed credentials).
      </p>

      <div className="flex gap-2 mb-4 bg-slate-100 p-1 rounded-lg">
        <button
          type="button"
          onClick={() => setMode("login")}
          className={`flex-1 py-1.5 text-sm font-medium rounded-md ${
            mode === "login" ? "bg-white shadow text-slate-900" : "text-slate-600"
          }`}
        >
          Login
        </button>
        <button
          type="button"
          onClick={() => setMode("signup")}
          className={`flex-1 py-1.5 text-sm font-medium rounded-md ${
            mode === "signup" ? "bg-white shadow text-slate-900" : "text-slate-600"
          }`}
        >
          Sign Up
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Email</label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="salman@novacloud.io"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Password {mode === "signup" && <span className="text-slate-400">(min 8 chars)</span>}
          </label>
          <input
            type="password"
            required
            minLength={mode === "signup" ? 8 : 1}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {error && (
          <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm disabled:opacity-50"
        >
          {loading ? "Authenticating..." : mode === "login" ? "Sign In" : "Create Free Account"}
        </button>
      </form>
    </div>
  );
}
