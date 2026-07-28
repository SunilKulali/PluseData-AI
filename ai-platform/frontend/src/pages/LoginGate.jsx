import { useEffect, useState } from "react";
import { Loader2, MapPin, User, Mail, ShieldCheck } from "lucide-react";
import { requestLocation, saveVisitorSession } from "../utils/session";

const emailRegex = /^[^\s@]+@gmail\.com$/i;

export default function LoginGate({ onEnter }) {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [location, setLocation] = useState({ latitude: null, longitude: null, error: null, loading: true });

  useEffect(() => {
    let active = true;

    requestLocation().then((result) => {
      if (!active) return;
      setLocation({
        latitude: result.latitude,
        longitude: result.longitude,
        error: result.error,
        loading: false,
      });
    });

    return () => {
      active = false;
    };
  }, []);

  const handleSubmit = async (event) => {
    event.preventDefault();
    const trimmedName = username.trim();
    const trimmedEmail = email.trim().toLowerCase();

    if (!trimmedName) {
      setError("Please enter your name.");
      return;
    }

    if (trimmedName.length < 2) {
      setError("Username must be at least 2 characters.");
      return;
    }

    if (!trimmedEmail) {
      setError("Please enter your Gmail address.");
      return;
    }

    if (!emailRegex.test(trimmedEmail)) {
      setError("Only Gmail addresses are allowed. Use an address ending in @gmail.com.");
      return;
    }

    setError("");
    setSubmitting(true);

    let coords = location;
    if (coords.loading || (coords.latitude == null && !coords.error)) {
      coords = await requestLocation();
      setLocation({ ...coords, loading: false });
    }

    const session = {
      email: trimmedEmail,
      username: trimmedName,
      latitude: coords.latitude,
      longitude: coords.longitude,
    };

    saveVisitorSession(session);

    try {
      await onEnter(session);
    } finally {
      setSubmitting(false);
    }
  };

  const locationLabel = location.loading
    ? "Detecting your location…"
    : location.latitude != null
      ? `Location captured (${location.latitude.toFixed(4)}, ${location.longitude.toFixed(4)})`
      : "Location unavailable — you can still continue";

  return (
    <div className="min-h-screen flex items-center justify-center bg-[radial-gradient(ellipse_90%_70%_at_15%_8%,rgba(139,92,246,0.32),transparent_55%),radial-gradient(ellipse_70%_55%_at_85%_15%,rgba(6,182,212,0.28),transparent_50%),linear-gradient(165deg,#070b14_0%,#0c1224_35%,#0a1628_100%)] text-white px-4 py-10">
      <div className="max-w-md w-full rounded-[32px] border border-violet-500/20 bg-[#060912]/90 p-10 shadow-[0_30px_80px_rgba(0,0,0,0.45)] backdrop-blur-xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="flex h-14 w-14 items-center justify-center rounded-3xl bg-gradient-to-br from-cyan-400/20 via-violet-500/20 to-fuchsia-500/20 ring-1 ring-violet-400/30">
            <ShieldCheck className="h-7 w-7 text-cyan-300" />
          </div>
          <div>
            <p className="text-sm uppercase tracking-[0.35em] bg-gradient-to-r from-cyan-300 to-violet-300 bg-clip-text text-transparent">
              DataIntel AI
            </p>
            <h1 className="mt-1 text-3xl font-semibold text-white">Sign in to continue</h1>
          </div>
        </div>

        <p className="text-sm text-white/70 mb-6">
          Enter your name and Gmail to access the platform. Location is requested automatically so the owner is notified when someone uses the app.
        </p>

        <div
          className={`mb-6 flex items-start gap-3 rounded-2xl border px-4 py-3 text-sm ${
            location.latitude != null
              ? "border-emerald-400/25 bg-emerald-500/10 text-emerald-100"
              : location.loading
                ? "border-cyan-400/20 bg-cyan-500/10 text-cyan-100"
                : "border-amber-400/20 bg-amber-500/10 text-amber-100"
          }`}
        >
          {location.loading ? (
            <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin" />
          ) : (
            <MapPin className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <span>{locationLabel}</span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="mb-2 flex items-center gap-2 text-sm font-medium text-white/70">
              <User className="h-4 w-4 text-violet-300" />
              Username
            </label>
            <input
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Your name"
              autoComplete="name"
              className="input-base w-full bg-white/[0.05] border-white/10 text-white placeholder-white/40"
            />
          </div>

          <div>
            <label className="mb-2 flex items-center gap-2 text-sm font-medium text-white/70">
              <Mail className="h-4 w-4 text-cyan-300" />
              Gmail address
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@gmail.com"
              autoComplete="email"
              className="input-base w-full bg-white/[0.05] border-white/10 text-white placeholder-white/40"
            />
          </div>

          {error && (
            <p className="text-sm text-amber-300 bg-amber-500/10 border border-amber-400/20 rounded-xl px-4 py-3">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="btn-primary w-full text-center py-3 font-semibold disabled:opacity-60 disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Entering portal…
              </>
            ) : (
              "Enter Portal"
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
