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
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  const emailReady = email.trim().length > 0;
  const passReady = password.length >= (mode === "signup" ? 8 : 1);
  const authStage = !emailReady ? "email" : !passReady ? "password" : "submit";

  return (
    <div className="max-w-md mx-auto mt-8 sm:mt-12 dl-card dl-enter border-t-[3px] border-t-[#86BC25] p-6 sm:p-8">
      <p className="dl-label text-[#26890D] mb-1.5">
        Private Workspace Access
      </p>
      <h2 className="text-2xl font-bold text-black">
        {mode === "login" ? "Sign in to Sam's. Knowledge Hub" : "Create your workspace account"}
      </h2>
      <p className="text-xs text-[#53565A] mt-1 mb-6">
        Your uploaded files and questions stay strictly private to your account.
      </p>

      <div className="grid grid-cols-2 border-b border-[#d0d0ce] mb-6">
        {[
          { id: "login", label: "Sign In" },
          { id: "signup", label: "Create Account" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            data-active={mode === tab.id}
            onClick={() => { setMode(tab.id); setError(""); }}
            className={`dl-nav-tab dl-btn-state border border-transparent rounded-none py-2.5 text-xs font-bold ${
              mode === tab.id
                ? "text-black"
                : "text-[#53565A]"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block dl-label text-[#222222] mb-1.5">
            Email Address *
          </label>
          <div className={`dl-ring rounded-sm ${authStage === "email" ? "dl-ring-active" : ""}`}>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@company.com"
              className="w-full px-3.5 py-2.5 text-sm dl-input"
            />
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="dl-label text-[#222222]">
              Password * {mode === "signup" && <span className="normal-case font-normal text-[#53565A]">(at least 8 characters)</span>}
            </label>
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              className="dl-btn-state dl-ring text-xs font-semibold px-2 py-0.5 border border-transparent rounded-none text-[#007CB0]"
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>
          <div className={`dl-ring rounded-sm ${authStage === "password" ? "dl-ring-active" : ""}`}>
            <input
              type={showPassword ? "text" : "password"}
              required
              minLength={mode === "signup" ? 8 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-3.5 py-2.5 text-sm dl-input"
            />
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-sm dl-tag-red text-xs font-semibold">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className={`w-full py-2.5 text-sm dl-btn-ask dl-btn-state dl-ring rounded-none ${authStage === "submit" ? "dl-ring-active" : ""}`}
        >
          {loading
            ? mode === "login"
              ? "Signing in..."
              : "Creating account..."
            : mode === "login"
            ? "Sign In"
            : "Create Account"}
        </button>
      </form>
    </div>
  );
}
