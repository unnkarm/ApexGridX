import { useState, useEffect, useRef, useCallback } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  AreaChart,
  Area,
  RadarChart,
  Radar,
  PolarGrid,
  PolarAngleAxis,
} from "recharts";
import { apiFetch, getToken, setToken, getWsBase } from "./api";

/* ═══════════════════════════════════════════════════════════════════════════
   DESIGN SYSTEM — Flat Aerospace / Motorsport Aesthetic (No Glow Effects)
   Typography: D-DIN / Barlow + IBM Plex Mono
═══════════════════════════════════════════════════════════════════════════ */
const FONT_DISPLAY = "'D-DIN Condensed', 'D-DIN', 'Barlow', sans-serif";
const FONT_BODY = "'D-DIN', 'Barlow', -apple-system, BlinkMacSystemFont, sans-serif";
const FONT_MONO = "'IBM Plex Mono', monospace";

const T = {
  bg: "#000000",
  surface: "#0a0a0d",
  card: "#111116",
  cardHover: "#181820",
  border: "#22222b",
  borderBright: "#383847",
  red: "#e10600",
  redDim: "#260808",
  green: "#00e676",
  greenDim: "#092417",
  teal: "#00bcd4",
  gold: "#ffc107",
  silver: "#90a4ae",
  text: "#f4f4f6",
  muted: "rgba(244,244,246,0.58)",
};

const TEAM_COLORS = {
  "Red Bull": "#3671C6",
  "Oracle Red Bull Racing": "#3671C6",
  McLaren: "#FF8000",
  Ferrari: "#E8002D",
  Mercedes: "#27F4D2",
  Williams: "#37BEDD",
  "Aston Martin": "#358C75",
  Alpine: "#FF87BC",
  "Alpine F1 Team": "#FF87BC",
  "Haas F1 Team": "#B6BABD",
  Haas: "#B6BABD",
  "RB F1 Team": "#5E8BFF",
  Audi: "#C8102E",
  "Cadillac F1 Team": "#90A4AE",
};

const AVATAR_PRESETS = [
  { id: "helmet-red", label: "Scuderia Red", primary: "#E10600", visor: "#111116", stripe: "#ffffff" },
  { id: "helmet-cyan", label: "Silver Arrow", primary: "#27F4D2", visor: "#111116", stripe: "#0a0a0d" },
  { id: "helmet-papaya", label: "Papaya Orange", primary: "#FF8000", visor: "#111116", stripe: "#f4f4f6" },
  { id: "helmet-blue", label: "Milton Keynes", primary: "#3671C6", visor: "#111116", stripe: "#ffc107" },
  { id: "helmet-gold", label: "Champion Gold", primary: "#FFC107", visor: "#111116", stripe: "#ffffff" },
  { id: "helmet-green", label: "British Green", primary: "#358C75", visor: "#111116", stripe: "#ffc107" },
  { id: "helmet-pink", label: "Alpine Pink", primary: "#FF87BC", visor: "#111116", stripe: "#3671C6" },
  { id: "helmet-carbon", label: "Carbon Stealth", primary: "#383847", visor: "#e10600", stripe: "#f4f4f6" },
];

const DRIVER_TRAITS = {
  ANT: { nat: "🇮🇹", style: "Fearless late-apex pace", pace: 96, racecraft: 92, consistency: 91, starts: 44, champs: 0, podiums: 16 },
  VER: { nat: "🇳🇱", style: "Aggressive late braking", pace: 98, racecraft: 96, consistency: 95, starts: 230, champs: 4, podiums: 120 },
  RUS: { nat: "🇬🇧", style: "Clinical consistency", pace: 93, racecraft: 91, consistency: 94, starts: 152, champs: 0, podiums: 24 },
  HAM: { nat: "🇬🇧", style: "Adaptive tyre whisperer", pace: 96, racecraft: 98, consistency: 95, starts: 378, champs: 7, podiums: 206 },
  NOR: { nat: "🇬🇧", style: "High-speed apex precision", pace: 95, racecraft: 93, consistency: 92, starts: 150, champs: 1, podiums: 36 },
  LEC: { nat: "🇲🇨", style: "Qualifying & braking precision", pace: 96, racecraft: 91, consistency: 90, starts: 170, champs: 0, podiums: 48 },
  PIA: { nat: "🇦🇺", style: "Methodical tyre management", pace: 92, racecraft: 90, consistency: 92, starts: 90, champs: 0, podiums: 22 },
  HAD: { nat: "🇫🇷", style: "Sharp racecraft & overtakes", pace: 89, racecraft: 88, consistency: 86, starts: 44, champs: 0, podiums: 4 },
};

const SNAPSHOT_DRIVERS = [
  { pos: 1, code: "ANT", number: 12, name: "Kimi Antonelli", team: "Mercedes", pts: 427, wins: 10, color: "#27F4D2" },
  { pos: 2, code: "VER", number: 1, name: "Max Verstappen", team: "Red Bull", pts: 316, wins: 4, color: "#3671C6" },
  { pos: 3, code: "RUS", number: 63, name: "George Russell", team: "Mercedes", pts: 282, wins: 3, color: "#27F4D2" },
  { pos: 4, code: "HAM", number: 44, name: "Lewis Hamilton", team: "Ferrari", pts: 275, wins: 1, color: "#E8002D" },
  { pos: 5, code: "NOR", number: 4, name: "Lando Norris", team: "McLaren", pts: 274, wins: 3, color: "#FF8000" },
  { pos: 6, code: "LEC", number: 16, name: "Charles Leclerc", team: "Ferrari", pts: 256, wins: 1, color: "#E8002D" },
  { pos: 7, code: "PIA", number: 81, name: "Oscar Piastri", team: "McLaren", pts: 182, wins: 0, color: "#FF8000" },
  { pos: 8, code: "HAD", number: 6, name: "Isack Hadjar", team: "Red Bull", pts: 126, wins: 0, color: "#3671C6" },
].map((d) => ({ ...DRIVER_TRAITS[d.code], ...d }));

const PRIMARY_NAV = [
  { id: "home", path: "/", label: "HOME" },
  { id: "dashboard", path: "/dashboard", label: "2026 TELEMETRY" },
  { id: "learn", path: "/learn", label: "LEARN" },
  { id: "community", path: "/community", label: "COMMUNITY" },
  { id: "ai", path: "/ai", label: "GRIDBOT" },
];

const ROUTE_TO_PAGE = {
  "/": "home",
  "/dashboard": "dashboard",
  "/learn": "learn",
  "/community": "community",
  "/ai": "ai",
  "/drivers": "drivers",
  "/privacy": "privacy",
  "/terms": "terms",
  "/rules": "rules",
};

const PAGE_TO_ROUTE = Object.fromEntries(Object.entries(ROUTE_TO_PAGE).map(([k, v]) => [v, k]));

/* ═══════════════════════════════════════════════════════════════════════════
   BRAND MARK & HELMET AVATARS
═══════════════════════════════════════════════════════════════════════════ */
function ApexLogo({ size = 30 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-label="ApexGrid Logo" style={{ display: "block", flexShrink: 0 }}>
      <rect width="64" height="64" rx="8" fill="#09090c" />
      <path d="M12 46 L29 14 H35 L52 46 H43 L32 23 L21 46 Z" fill="#f4f4f6" />
      <path d="M22 39 L32 28 L42 39 L38 46 H26 Z" fill="#e10600" />
      <rect x="12" y="50" width="40" height="3" fill="#e10600" />
    </svg>
  );
}

function UserAvatar({ avatar = "helmet-red", size = 28 }) {
  const preset = AVATAR_PRESETS.find((a) => a.id === avatar) || AVATAR_PRESETS[0];
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" style={{ display: "block", flexShrink: 0 }}>
      <rect width="40" height="40" rx="4" fill="#0a0a0d" stroke="#22222b" strokeWidth="1.5" />
      <path d="M9 26 C9 15 15 9 23 9 C30 9 33 15 33 23 V29 H9 Z" fill={preset.primary} />
      <path d="M16 10 H23 L21 17 H14 Z" fill={preset.stripe} />
      <path d="M20 17 H33 V23 H21 C19 23 18 19 20 17 Z" fill={preset.visor} />
      <rect x="9" y="29" width="24" height="3" fill="#181820" />
    </svg>
  );
}

function _safeInt(v, fallback = 0) {
  const n = Number(v);
  return Number.isFinite(n) ? n : fallback;
}

function _countdownParts(startAtMs) {
  const ms = startAtMs ? Math.max(0, startAtMs - Date.now()) : 0;
  const s = Math.floor(ms / 1000);
  return {
    d: Math.floor(s / 86400),
    h: Math.floor((s % 86400) / 3600),
    m: Math.floor((s % 3600) / 60),
    s: s % 60,
  };
}

function _mapDriversFromOverview(overview) {
  const list = overview?.driverStandings || [];
  if (!list.length) return SNAPSHOT_DRIVERS;
  return list
    .map((s) => {
      const code = (s?.Driver?.code || s?.Driver?.driverId || "").toUpperCase();
      const traits = DRIVER_TRAITS[code] || {
        nat: "🏁",
        style: "2026 Formula 1 Competitor",
        pace: 86,
        racecraft: 85,
        consistency: 85,
        starts: 30,
        champs: 0,
        podiums: 0,
      };
      const team = (s?.Constructors && s.Constructors[0]?.name) || "Unknown";
      const color = TEAM_COLORS[team] || T.red;
      const name = `${s?.Driver?.givenName || ""} ${s?.Driver?.familyName || ""}`.trim() || code;
      return {
        ...traits,
        pos: _safeInt(s?.position, 0),
        pts: _safeInt(s?.points, 0),
        wins: _safeInt(s?.wins, 0),
        number: _safeInt(s?.Driver?.permanentNumber, 12),
        code,
        name,
        team,
        color,
      };
    })
    .filter((d) => d.code)
    .sort((a, b) => a.pos - b.pos);
}

function DataSourceBadge({ isFallback, sourceLabel }) {
  const label = isFallback ? "OFFLINE DEMO SNAPSHOT" : `LIVE DATA · ${sourceLabel || "OPENF1 / JOLPICA"}`;
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 6,
        padding: "4px 10px",
        borderRadius: 4,
        border: `1px solid ${isFallback ? T.gold : T.green}`,
        background: isFallback ? "rgba(255,193,7,0.08)" : T.greenDim,
        color: isFallback ? T.gold : T.green,
        fontFamily: FONT_MONO,
        fontSize: 10,
        fontWeight: 600,
        letterSpacing: 1,
        textTransform: "uppercase",
      }}
    >
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: isFallback ? T.gold : T.green }} />
      {label}
    </span>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   AUTH MODAL — Registration with Avatar Picker & Safe Error Rendering
═══════════════════════════════════════════════════════════════════════════ */
function AuthModal({ open, onClose, onAuthed }) {
  const [mode, setMode] = useState("register");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [usernameOrEmail, setUsernameOrEmail] = useState("");
  const [password, setPassword] = useState("");
  const [favoriteDriver, setFavoriteDriver] = useState("ANT");
  const [avatarUrl, setAvatarUrl] = useState("helmet-red");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (!open) return null;

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (mode === "register") {
      if (!/^[a-zA-Z0-9_]{3,30}$/.test(username.trim())) {
        setError("Username must be 3–30 characters using only letters, numbers, or underscores.");
        return;
      }
      if (password.length < 6) {
        setError("Password must be at least 6 characters.");
        return;
      }
    }
    setBusy(true);
    try {
      const payload =
        mode === "register"
          ? await apiFetch("/api/auth/register", {
              method: "POST",
              body: JSON.stringify({
                username: username.trim(),
                email: email.trim(),
                password,
                avatar_url: avatarUrl,
                favorite_driver: favoriteDriver.trim() || null,
              }),
            })
          : await apiFetch("/api/auth/login", {
              method: "POST",
              body: JSON.stringify({
                username_or_email: usernameOrEmail.trim(),
                password,
              }),
            });
      setToken(payload.access_token);
      onAuthed(payload.user);
      onClose();
    } catch (err) {
      setError(typeof err.detail === "string" ? err.detail : err.message || "Authentication failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.84)", zIndex: 300, display: "flex", alignItems: "center", justifyContent: "center", padding: 20 }}
      onClick={onClose}
    >
      <div
        style={{ width: "100%", maxWidth: 460, background: T.card, border: `1px solid ${T.borderBright}`, borderRadius: 6, padding: 26, maxHeight: "92vh", overflowY: "auto" }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 18 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <ApexLogo size={26} />
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 24, fontWeight: 700, textTransform: "uppercase", letterSpacing: 1 }}>
              {mode === "login" ? "Sign In" : "Create Account"}
            </div>
          </div>
          <button onClick={onClose} style={{ background: "none", border: `1px solid ${T.border}`, color: T.muted, borderRadius: 4, padding: "4px 9px", cursor: "pointer" }}>
            ✕
          </button>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 18 }}>
          {[
            ["register", "Register"],
            ["login", "Sign In"],
          ].map(([m, label]) => (
            <button
              key={m}
              type="button"
              onClick={() => {
                setMode(m);
                setError("");
              }}
              style={{
                flex: 1,
                padding: "8px 12px",
                background: mode === m ? T.red : T.surface,
                border: `1px solid ${mode === m ? T.red : T.border}`,
                color: T.text,
                fontFamily: FONT_DISPLAY,
                fontWeight: 700,
                letterSpacing: 1,
                textTransform: "uppercase",
                borderRadius: 4,
                cursor: "pointer",
              }}
            >
              {label}
            </button>
          ))}
        </div>

        {error && (
          <div style={{ marginBottom: 14, padding: "10px 12px", background: T.redDim, border: `1px solid ${T.red}`, borderRadius: 4, color: "#ff8a80", fontSize: 13 }}>
            {error}
          </div>
        )}

        <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          {mode === "register" ? (
            <>
              <div>
                <div style={{ fontSize: 10, color: T.muted, fontFamily: FONT_MONO, letterSpacing: 1, marginBottom: 6 }}>SELECT RACING HELMET AVATAR</div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 8 }}>
                  {AVATAR_PRESETS.map((av) => (
                    <button
                      key={av.id}
                      type="button"
                      onClick={() => setAvatarUrl(av.id)}
                      title={av.label}
                      style={{
                        background: avatarUrl === av.id ? T.redDim : T.surface,
                        border: `1px solid ${avatarUrl === av.id ? T.red : T.border}`,
                        borderRadius: 4,
                        padding: "6px 4px",
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "center",
                        gap: 4,
                        cursor: "pointer",
                      }}
                    >
                      <UserAvatar avatar={av.id} size={30} />
                      <span style={{ fontSize: 9, color: avatarUrl === av.id ? T.text : T.muted, fontFamily: FONT_MONO }}>
                        {av.label.split(" ")[0]}
                      </span>
                    </button>
                  ))}
                </div>
              </div>

              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username (letters, numbers, underscores)"
                required
                style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 12px", color: T.text, fontFamily: FONT_BODY }}
              />
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Email address"
                required
                style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 12px", color: T.text, fontFamily: FONT_BODY }}
              />
              <input
                value={favoriteDriver}
                onChange={(e) => setFavoriteDriver(e.target.value.toUpperCase())}
                placeholder="Favorite 2026 Driver (e.g. ANT, VER, NOR)"
                maxLength={4}
                style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 12px", color: T.text, fontFamily: FONT_MONO }}
              />
            </>
          ) : (
            <input
              value={usernameOrEmail}
              onChange={(e) => setUsernameOrEmail(e.target.value)}
              placeholder="Username or Email"
              required
              style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 12px", color: T.text, fontFamily: FONT_BODY }}
            />
          )}

          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder={mode === "register" ? "Password (min 6 characters)" : "Password"}
            required
            style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 12px", color: T.text, fontFamily: FONT_BODY }}
          />

          <button
            type="submit"
            disabled={busy}
            style={{
              marginTop: 4,
              background: T.red,
              border: "none",
              borderRadius: 4,
              padding: "11px 16px",
              color: "#fff",
              fontFamily: FONT_DISPLAY,
              fontSize: 16,
              fontWeight: 700,
              letterSpacing: 1.5,
              textTransform: "uppercase",
              cursor: "pointer",
              opacity: busy ? 0.6 : 1,
            }}
          >
            {busy ? "SUBMITTING..." : mode === "login" ? "SIGN IN" : "CREATE ACCOUNT"}
          </button>
        </form>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   TRACK MAP — Real OpenF1 circuit coordinates (Zero Glow)
═══════════════════════════════════════════════════════════════════════════ */
function TrackMap({ animated = true, trackOutline = [], leaderboard = [] }) {
  const [carPos, setCarPos] = useState(0);
  const progressRef = useRef(0);

  const trackPoints =
    trackOutline && trackOutline.length >= 12
      ? trackOutline
      : Array.from({ length: 101 }, (_, i) => {
          const angle = (i / 100) * 2 * Math.PI;
          const r1 = 140 + 30 * Math.cos(3 * angle) + 20 * Math.sin(2 * angle);
          const r2 = 90 + 20 * Math.cos(2 * angle) + 15 * Math.sin(3 * angle);
          const r = (r1 + r2) / 2;
          return {
            x: 320 + r * Math.cos(angle - Math.PI / 2),
            y: 205 + r * 0.6 * Math.sin(angle - Math.PI / 2),
          };
        });

  useEffect(() => {
    if (!animated) return;
    let frame;
    const animate = () => {
      progressRef.current = (progressRef.current + 0.002) % 1;
      setCarPos(progressRef.current);
      frame = requestAnimationFrame(animate);
    };
    frame = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(frame);
  }, [animated]);

  const n = trackPoints.length;
  const carIndex = Math.floor(carPos * n) % n;
  const car = trackPoints[carIndex] || trackPoints[0];
  const nextCar = trackPoints[(carIndex + 1) % n] || car;
  const angle = Math.atan2(nextCar.y - car.y, nextCar.x - car.x) * (180 / Math.PI);

  const leader = leaderboard[0] || { code: "ANT", color: T.red };
  const chasers = (leaderboard.slice(1, 4) || []).map((d, idx) => ({
    offset: 0.14 * (idx + 1),
    color: d.color || T.teal,
    code: d.code,
  }));

  const p0 = trackPoints[0];
  const p1 = trackPoints[1] || p0;
  const sfAngle = Math.atan2(p1.y - p0.y, p1.x - p0.x) + Math.PI / 2;

  return (
    <svg viewBox="0 70 640 270" style={{ width: "100%", height: "100%" }}>
      <polyline points={trackPoints.map((p) => `${p.x},${p.y}`).join(" ")} fill="none" stroke="#1e1e26" strokeWidth="28" strokeLinejoin="round" />
      <polyline points={trackPoints.map((p) => `${p.x},${p.y}`).join(" ")} fill="none" stroke="#2c2c38" strokeWidth="20" strokeLinejoin="round" />
      <line
        x1={p0.x + Math.cos(sfAngle) * 16}
        y1={p0.y + Math.sin(sfAngle) * 16}
        x2={p0.x - Math.cos(sfAngle) * 16}
        y2={p0.y - Math.sin(sfAngle) * 16}
        stroke="#ffffff"
        strokeWidth="3"
      />
      {chasers.map((gc) => {
        const gIdx = Math.floor(((carPos + gc.offset) % 1) * n) % n;
        const gCar = trackPoints[gIdx] || trackPoints[0];
        return (
          <g key={gc.code}>
            <circle cx={gCar.x} cy={gCar.y} r="5" fill={gc.color} />
            <text x={gCar.x + 8} y={gCar.y + 4} fill={gc.color} fontSize="10" fontWeight="700" fontFamily={FONT_MONO}>
              {gc.code}
            </text>
          </g>
        );
      })}
      <g transform={`translate(${car.x},${car.y}) rotate(${angle})`}>
        <rect x="-8" y="-4" width="16" height="8" rx="2" fill={leader.color || T.red} />
        <polygon points="8,0 12,-3 12,3" fill={leader.color || T.red} />
      </g>
      <text x={car.x + 12} y={car.y - 8} fill={T.text} fontSize="10" fontWeight="700" fontFamily={FONT_MONO}>
        {leader.code}
      </text>
    </svg>
  );
}

function TyreStrategyBar({ stints, totalLaps = 57 }) {
  const compoundColors = {
    SOFT: { bg: "#e10600", text: "S" },
    MEDIUM: { bg: "#ffc107", text: "M" },
    HARD: { bg: "#e0e0e0", text: "H" },
    INTERMEDIATE: { bg: "#4caf50", text: "I" },
    WET: { bg: "#2196f3", text: "W" },
  };
  return (
    <div style={{ display: "flex", gap: 3, alignItems: "center", height: 28 }}>
      {stints.map((s, i) => {
        const c = compoundColors[s.compound] || compoundColors.HARD;
        return (
          <div
            key={i}
            title={`${s.compound} — ${s.laps} laps (${s.deg}% deg)`}
            style={{
              width: `${Math.max(8, (s.laps / totalLaps) * 100)}%`,
              height: 28,
              background: c.bg,
              borderRadius: 3,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              position: "relative",
              minWidth: 24,
            }}
          >
            <span style={{ fontSize: 11, fontWeight: 700, fontFamily: FONT_MONO, color: s.compound === "HARD" || s.compound === "MEDIUM" ? "#111" : "#fff" }}>
              {c.text}
            </span>
            <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: 3, background: "rgba(0,0,0,0.45)" }}>
              <div style={{ width: `${Math.min(100, s.deg)}%`, height: "100%", background: s.deg > 70 ? "#e10600" : s.deg > 40 ? "#ffc107" : "#00e676" }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function RaceTimeline({ events, totalLaps = 57 }) {
  const [active, setActive] = useState(null);
  const typeColors = { start: T.green, sc: "#FF9800", incident: "#ff5252", pit: T.teal, drs: T.green, fastest: T.gold, finish: T.text };
  return (
    <div style={{ position: "relative" }}>
      <div style={{ position: "relative", height: 56, marginBottom: 8 }}>
        <div style={{ position: "absolute", top: "50%", left: 0, right: 0, height: 2, background: T.border, transform: "translateY(-50%)" }} />
        {events.map((e, i) => {
          const left = `${Math.min(98, Math.max(2, (e.lap / Math.max(1, totalLaps)) * 100))}%`;
          const col = typeColors[e.type] || T.muted;
          return (
            <div key={i} style={{ position: "absolute", left, top: "50%", transform: "translate(-50%,-50%)", zIndex: 2 }} onMouseEnter={() => setActive(i)} onMouseLeave={() => setActive(null)}>
              <div style={{ width: 9, height: 9, borderRadius: "50%", background: col, border: `2px solid ${T.bg}`, cursor: "pointer" }} />
              {active === i && (
                <div style={{ position: "absolute", bottom: 16, left: "50%", transform: "translateX(-50%)", background: T.card, border: `1px solid ${col}`, borderRadius: 4, padding: "6px 10px", whiteSpace: "nowrap", zIndex: 10 }}>
                  <div style={{ fontSize: 10, color: col, fontWeight: 700, fontFamily: FONT_MONO }}>LAP {e.lap}</div>
                  <div style={{ fontSize: 12, color: T.text }}>{e.icon} {e.desc}</div>
                </div>
              )}
            </div>
          );
        })}
      </div>
      <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 6, maxHeight: 340, overflowY: "auto" }}>
        {events.map((e, i) => {
          const col = typeColors[e.type] || T.muted;
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 10, padding: "8px 12px", borderRadius: 4, background: active === i ? T.surface : "transparent", border: `1px solid ${active === i ? T.borderBright : T.border}` }} onMouseEnter={() => setActive(i)} onMouseLeave={() => setActive(null)}>
              <div style={{ width: 42, fontFamily: FONT_MONO, fontSize: 11, color: col, fontWeight: 600 }}>L{e.lap}</div>
              <span style={{ fontSize: 13, color: T.text }}>{e.icon} {e.desc}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   LIVE LEADERBOARD & TELEMETRY PANEL
═══════════════════════════════════════════════════════════════════════════ */
function LiveLeaderboard({ rows, totalLaps, onSelect, selected }) {
  const tyreColors = { SOFT: "#e10600", MEDIUM: "#ffc107", HARD: "#e0e0e0", INTERMEDIATE: "#4caf50", WET: "#2196f3" };
  return (
    <div style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 6, overflow: "hidden" }}>
      <div style={{ padding: "10px 14px", borderBottom: `1px solid ${T.border}`, display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: 1.5, textTransform: "uppercase", color: T.muted, fontFamily: FONT_MONO }}>
          ORDER · LAP {rows[0]?.lap || totalLaps}/{totalLaps}
        </span>
      </div>
      {rows.slice(0, 10).map((d, i) => (
        <div
          key={d.code}
          onClick={() => onSelect(d.code)}
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            padding: "9px 14px",
            borderBottom: i < Math.min(rows.length, 10) - 1 ? `1px solid ${T.border}` : "none",
            cursor: "pointer",
            background: selected === d.code ? T.cardHover : "transparent",
            borderLeft: selected === d.code ? `3px solid ${d.color || T.red}` : "3px solid transparent",
          }}
        >
          <span style={{ width: 20, fontWeight: 700, fontSize: 13, fontFamily: FONT_MONO, color: i === 0 ? T.gold : T.muted, textAlign: "center" }}>
            {d.position || i + 1}
          </span>
          <div style={{ width: 3, height: 22, background: d.color || T.red }} />
          <span style={{ flex: 1, fontWeight: 700, fontSize: 13, color: T.text }}>{d.code}</span>
          <div style={{ width: 10, height: 10, borderRadius: "50%", background: tyreColors[d.tyre] || T.muted }} title={d.tyre} />
          <span style={{ fontFamily: FONT_MONO, fontSize: 11, color: i === 0 ? T.green : T.muted, minWidth: 54, textAlign: "right" }}>
            {d.gap}
          </span>
        </div>
      ))}
    </div>
  );
}

function TelemetryPanel({ driver, sessionKey, roundNum }) {
  const [tel, setTel] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!driver) return;
    let cancelled = false;
    setLoading(true);
    const qs = new URLSearchParams({
      driver_number: String(driver.number || 12),
      driver_code: driver.code,
      year: "2026",
      round_num: String(roundNum || 22),
      ...(sessionKey ? { session_key: String(sessionKey) } : {}),
    });
    apiFetch(`/api/f1/telemetry/driver?${qs.toString()}`)
      .then((res) => {
        if (!cancelled) setTel(res);
      })
      .catch(() => {
        if (!cancelled) setTel(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [driver, sessionKey, roundNum]);

  const points = tel?.points || [];
  const peakSpeed = points.length ? Math.max(...points.map((p) => p.speed || 0)) : 0;
  const maxGear = points.length ? Math.max(...points.map((p) => p.gear || 1)) : 8;

  return (
    <div style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 6, padding: 16 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 14 }}>
        <div style={{ width: 4, height: 34, background: driver.color }} />
        <div>
          <div style={{ fontFamily: FONT_DISPLAY, fontWeight: 700, fontSize: 20, textTransform: "uppercase", color: T.text }}>
            {driver.name}
          </div>
          <div style={{ fontSize: 11, color: T.muted, fontFamily: FONT_MONO }}>
            {driver.team} · LAP {tel?.lap_number || "—"} {tel?.isFallback ? "(DEMO TRACE)" : "(LIVE TRACE)"}
          </div>
        </div>
        <div style={{ marginLeft: "auto", textAlign: "right" }}>
          <div style={{ fontFamily: FONT_MONO, fontSize: 20, fontWeight: 600, color: driver.color }}>
            {loading ? "..." : peakSpeed}
          </div>
          <div style={{ fontSize: 10, color: T.muted }}>PEAK KM/H</div>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 8, marginBottom: 14 }}>
        {[
          ["TOP GEAR", String(maxGear), driver.color],
          ["LAP TIME", tel?.lap_duration ? `${tel.lap_duration.toFixed(2)}s` : "—", T.text],
          ["SOURCE", tel?.dataSource || "loading", tel?.isFallback ? T.gold : T.green],
        ].map(([label, val, col]) => (
          <div key={label} style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 4, padding: "8px 10px", textAlign: "center" }}>
            <div style={{ fontSize: 10, color: T.muted, letterSpacing: 1, fontFamily: FONT_MONO }}>{label}</div>
            <div style={{ fontSize: 13, fontWeight: 600, color: col, fontFamily: FONT_MONO, marginTop: 2 }}>{val}</div>
          </div>
        ))}
      </div>

      <div style={{ height: 110 }}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={points} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
            <XAxis dataKey="idx" hide />
            <YAxis tick={{ fill: T.muted, fontSize: 10 }} axisLine={false} tickLine={false} domain={[50, 350]} />
            <Area type="monotone" dataKey="speed" stroke={driver.color} fill={driver.color} fillOpacity={0.14} strokeWidth={2} dot={false} />
            <Tooltip
              contentStyle={{ background: T.card, border: `1px solid ${T.borderBright}`, borderRadius: 4, fontSize: 11, color: T.text }}
              formatter={(v) => [`${v} km/h`, "Speed"]}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   GRIDBOT AI CHAT
═══════════════════════════════════════════════════════════════════════════ */
function AIChat({ user, onOpenAuth }) {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "I'm GridBot — ApexGrid's 2026 F1 race strategist. Sign in to query live 2026 standings, pit windows, and race-by-race analysis.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const send = async () => {
    const q = input.trim();
    if (!q || loading) return;
    if (!user) {
      onOpenAuth();
      return;
    }
    setInput("");
    const nextMsgs = [...messages, { role: "user", content: q }].slice(-20);
    setMessages(nextMsgs);
    setLoading(true);
    try {
      const data = await apiFetch("/api/ai/chat", {
        method: "POST",
        body: JSON.stringify({
          messages: nextMsgs.map((m) => ({ role: m.role, content: m.content.slice(0, 1000) })),
        }),
      });
      setMessages((prev) => [...prev, { role: "assistant", content: data.reply }]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", content: `GridBot unavailable: ${err.detail || "Upstream error"}` }]);
    } finally {
      setLoading(false);
    }
  };

  const quickQ = [
    "Why does Antonelli lead the 2026 title?",
    "Analyze the 2026 Qatar GP tyre strategy",
    "Who wins the 2026 Abu Dhabi finale?",
    "Compare Mercedes vs Ferrari in 2026",
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      {!user && (
        <div style={{ padding: "10px 16px", background: T.surface, borderBottom: `1px solid ${T.border}`, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 12, color: T.muted }}>Sign in required for rate-limited Gemini AI queries.</span>
          <button onClick={onOpenAuth} style={{ background: T.red, border: "none", color: "#fff", borderRadius: 4, padding: "6px 12px", fontSize: 12, fontWeight: 700, cursor: "pointer" }}>
            Sign In
          </button>
        </div>
      )}
      <div style={{ flex: 1, overflowY: "auto", padding: 16, display: "flex", flexDirection: "column", gap: 12 }}>
        {messages.map((m, i) => (
          <div key={i} style={{ display: "flex", justifyContent: m.role === "user" ? "flex-end" : "flex-start" }}>
            <div style={{ maxWidth: "82%", background: m.role === "user" ? T.red : T.surface, border: `1px solid ${m.role === "user" ? T.red : T.border}`, borderRadius: 4, padding: "10px 14px", fontSize: 13, color: T.text, lineHeight: 1.6 }}>
              {m.role === "assistant" && (
                <div style={{ fontSize: 10, color: T.red, fontWeight: 700, letterSpacing: 1.5, marginBottom: 4, fontFamily: FONT_MONO }}>GRIDBOT</div>
              )}
              {m.content}
            </div>
          </div>
        ))}
        {loading && <div style={{ fontSize: 12, color: T.muted, fontFamily: FONT_MONO }}>Analyzing 2026 race telemetry...</div>}
        <div ref={endRef} />
      </div>
      <div style={{ padding: "8px 16px", borderTop: `1px solid ${T.border}`, display: "flex", gap: 6, flexWrap: "wrap" }}>
        {quickQ.map((q) => (
          <button key={q} onClick={() => setInput(q)} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "4px 10px", fontSize: 11, color: T.muted, cursor: "pointer" }}>
            {q}
          </button>
        ))}
      </div>
      <div style={{ padding: 14, borderTop: `1px solid ${T.border}`, display: "flex", gap: 10 }}>
        <input
          value={input}
          maxLength={1000}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder={user ? "Ask about 2026 race strategy, tyre deg, or standings..." : "Sign in to chat with GridBot..."}
          style={{ flex: 1, background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 14px", color: T.text, fontSize: 13, outline: "none", fontFamily: FONT_BODY }}
        />
        <button onClick={send} disabled={loading || !input.trim()} style={{ background: T.red, border: "none", borderRadius: 4, padding: "10px 20px", color: "#fff", fontFamily: FONT_DISPLAY, fontWeight: 700, letterSpacing: 1, textTransform: "uppercase", cursor: "pointer", opacity: loading ? 0.5 : 1 }}>
          Send
        </button>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   WEBSOCKET RACE ROOMS
═══════════════════════════════════════════════════════════════════════════ */
function RaceRooms({ user, onOpenAuth }) {
  const [rooms, setRooms] = useState([]);
  const [roomId, setRoomId] = useState("paddock");
  const [messages, setMessages] = useState([]);
  const [online, setOnline] = useState(0);
  const [input, setInput] = useState("");
  const [wsNotice, setWsNotice] = useState("");
  const wsRef = useRef(null);
  const endRef = useRef(null);

  const loadRooms = useCallback(async () => {
    try {
      const data = await apiFetch("/api/rooms");
      setRooms(data.rooms || []);
    } catch {
      setRooms([{ id: "paddock", name: "Paddock", topic: "General 2026 F1 discussion", online: 0 }]);
    }
  }, []);

  useEffect(() => {
    loadRooms();
  }, [loadRooms]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    let cancelled = false;
    setWsNotice("");
    const token = getToken();

    if (!user || !token) {
      apiFetch(`/api/rooms/${encodeURIComponent(roomId)}/history`)
        .then((d) => {
          if (!cancelled) setMessages(d.messages || []);
        })
        .catch(() => {});
      return () => {
        cancelled = true;
      };
    }

    const base = getWsBase();
    const ws = new WebSocket(`${base}/ws/rooms/${encodeURIComponent(roomId)}?token=${encodeURIComponent(token)}`);
    wsRef.current = ws;

    ws.onmessage = (evt) => {
      try {
        const data = JSON.parse(evt.data);
        if (data.type === "init") {
          setMessages(data.history || []);
          setOnline(data.online || 0);
        } else if (data.type === "message" || data.type === "system") {
          setMessages((prev) => [...prev, data]);
        } else if (data.type === "delete") {
          setMessages((prev) => prev.filter((m) => m.id !== data.id));
        } else if (data.type === "error") {
          setWsNotice(data.detail || "Message rejected");
        }
      } catch {
        // ignore
      }
    };
    ws.onclose = () => {
      wsRef.current = null;
    };

    return () => {
      cancelled = true;
      try {
        ws.close();
      } catch {}
      wsRef.current = null;
    };
  }, [roomId, user]);

  const send = () => {
    if (!user) {
      onOpenAuth();
      return;
    }
    const text = input.trim();
    if (!text) return;
    setWsNotice("");
    setInput("");
    wsRef.current?.send(JSON.stringify({ type: "message", text: text.slice(0, 500) }));
  };

  const deleteMsg = async (msgId) => {
    try {
      await apiFetch(`/api/rooms/${encodeURIComponent(roomId)}/messages/${msgId}`, { method: "DELETE" });
    } catch (err) {
      setWsNotice(err.detail || "Unable to delete message");
    }
  };

  const selected = rooms.find((r) => r.id === roomId) || { id: roomId, name: roomId, topic: "" };

  return (
    <div style={{ display: "grid", gridTemplateColumns: "280px 1fr", gap: 16, alignItems: "stretch", minHeight: 460 }}>
      <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, overflow: "hidden", display: "flex", flexDirection: "column" }}>
        <div style={{ padding: "12px 14px", borderBottom: `1px solid ${T.border}`, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontFamily: FONT_DISPLAY, fontWeight: 700, fontSize: 16, textTransform: "uppercase", letterSpacing: 1 }}>2026 Race Rooms</span>
          <button onClick={loadRooms} style={{ background: "none", border: `1px solid ${T.border}`, color: T.muted, borderRadius: 4, padding: "4px 8px", fontSize: 11, cursor: "pointer" }}>
            Refresh
          </button>
        </div>
        <div style={{ flex: 1, overflowY: "auto" }}>
          {rooms.map((r) => (
            <button
              key={r.id}
              onClick={() => setRoomId(r.id)}
              style={{
                width: "100%",
                textAlign: "left",
                background: roomId === r.id ? T.surface : "transparent",
                border: "none",
                borderLeft: `3px solid ${roomId === r.id ? T.red : "transparent"}`,
                padding: "12px 14px",
                cursor: "pointer",
                color: T.text,
              }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, fontWeight: 700 }}>
                <span>{r.name}</span>
                <span style={{ fontSize: 11, color: T.muted, fontFamily: FONT_MONO }}>{r.online ?? 0}</span>
              </div>
              <div style={{ fontSize: 11, color: T.muted, marginTop: 2 }}>{r.topic}</div>
            </button>
          ))}
        </div>
      </div>

      <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, overflow: "hidden", display: "flex", flexDirection: "column" }}>
        <div style={{ padding: "12px 16px", borderBottom: `1px solid ${T.border}`, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 20, fontWeight: 700, textTransform: "uppercase" }}>{selected.name}</div>
            <div style={{ fontSize: 11, color: T.muted }}>{selected.topic}</div>
          </div>
          <div style={{ border: `1px solid ${T.borderBright}`, padding: "4px 10px", borderRadius: 4, fontSize: 11, fontFamily: FONT_MONO, color: T.muted }}>
            {online} ONLINE
          </div>
        </div>

        <div style={{ flex: 1, overflowY: "auto", padding: 14, display: "flex", flexDirection: "column", gap: 8, maxHeight: 360 }}>
          {messages.length === 0 && <div style={{ color: T.muted, fontSize: 13 }}>No messages yet. Start the pitwall thread.</div>}
          {messages.map((m, idx) => (
            <div key={m.id || idx} style={{ display: "flex", justifyContent: m.user === user?.username ? "flex-end" : "flex-start" }}>
              <div style={{ maxWidth: "85%", background: m.user === user?.username ? T.redDim : T.surface, border: `1px solid ${m.user === user?.username ? T.red : T.border}`, borderRadius: 4, padding: "8px 12px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: 12, marginBottom: 3, alignItems: "center" }}>
                  <span style={{ fontSize: 11, fontWeight: 700, color: T.red, fontFamily: FONT_MONO }}>{m.user}</span>
                  {(m.user === user?.username || user?.role === "moderator" || user?.role === "admin") && m.id && (
                    <button onClick={() => deleteMsg(m.id)} style={{ background: "none", border: "none", color: T.muted, cursor: "pointer", fontSize: 10 }}>
                      Delete
                    </button>
                  )}
                </div>
                <div style={{ fontSize: 13, color: T.text }}>{m.text}</div>
              </div>
            </div>
          ))}
          <div ref={endRef} />
        </div>

        {wsNotice && (
          <div style={{ padding: "6px 14px", background: T.redDim, color: "#ff8a80", fontSize: 12, borderTop: `1px solid ${T.red}` }}>{wsNotice}</div>
        )}

        <div style={{ padding: 12, borderTop: `1px solid ${T.border}`, display: "flex", gap: 10 }}>
          <input
            value={input}
            maxLength={500}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            placeholder={user ? "Message room (max 500 chars)..." : "Sign in to chat in live rooms..."}
            style={{ flex: 1, background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 12px", color: T.text, outline: "none" }}
          />
          <button onClick={send} style={{ background: T.red, border: "none", borderRadius: 4, padding: "10px 18px", color: "#fff", fontFamily: FONT_DISPLAY, fontWeight: 700, letterSpacing: 1, textTransform: "uppercase", cursor: "pointer" }}>
            {user ? "Send" : "Sign In"}
          </button>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   COMMUNITY SECTION (Database-Backed with Avatars)
═══════════════════════════════════════════════════════════════════════════ */
function CommunitySection({ user, onOpenAuth }) {
  const [tab, setTab] = useState("feed");
  const [posts, setPosts] = useState([]);
  const [teams, setTeams] = useState([]);
  const [predData, setPredData] = useState({ contest: null, my_prediction: null, leaderboard: [] });
  const [newTitle, setNewTitle] = useState("");
  const [newBody, setNewBody] = useState("");
  const [newTag, setNewTag] = useState("Strategy Debate");
  const [openCommentsFor, setOpenCommentsFor] = useState(null);
  const [comments, setComments] = useState([]);
  const [commentText, setCommentText] = useState("");
  const [predForm, setPredForm] = useState({ pole_position: "ANT", race_winner: "ANT", p2: "VER", p3: "NOR", fastest_lap: "RUS" });
  const [aiPred, setAiPred] = useState("");
  const [aiPredLoading, setAiPredLoading] = useState(false);
  const [notice, setNotice] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [pRes, tRes, prRes] = await Promise.all([
        apiFetch("/api/community/posts"),
        apiFetch("/api/community/teams"),
        apiFetch("/api/community/predictions"),
      ]);
      setPosts(pRes.posts || []);
      setTeams(tRes.teams || []);
      setPredData(prRes);
      if (prRes.my_prediction) {
        setPredForm({
          pole_position: prRes.my_prediction.pole_position || "ANT",
          race_winner: prRes.my_prediction.race_winner || "ANT",
          p2: prRes.my_prediction.p2 || "VER",
          p3: prRes.my_prediction.p3 || "NOR",
          fastest_lap: prRes.my_prediction.fastest_lap || "RUS",
        });
      }
    } catch {
      // keep current state
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll, user]);

  const createPost = async (e) => {
    e.preventDefault();
    if (!user) return onOpenAuth();
    setNotice("");
    try {
      await apiFetch("/api/community/posts", {
        method: "POST",
        body: JSON.stringify({ title: newTitle, body: newBody, tag: newTag, race_tag: "2026 Season" }),
      });
      setNewTitle("");
      setNewBody("");
      await loadAll();
    } catch (err) {
      setNotice(err.detail || "Unable to create post");
    }
  };

  const toggleUpvote = async (postId) => {
    if (!user) return onOpenAuth();
    try {
      const res = await apiFetch(`/api/community/posts/${postId}/upvote`, { method: "POST" });
      setPosts((prev) => prev.map((p) => (p.id === postId ? { ...p, upvotes: res.upvotes, user_upvoted: res.user_upvoted } : p)));
    } catch (err) {
      setNotice(err.detail || "Upvote failed");
    }
  };

  const reactPost = async (postId, type) => {
    if (!user) return onOpenAuth();
    try {
      const res = await apiFetch(`/api/community/posts/${postId}/react`, {
        method: "POST",
        body: JSON.stringify({ type }),
      });
      setPosts((prev) => prev.map((p) => (p.id === postId ? { ...p, reactions: res.reactions, user_reaction: res.user_reaction } : p)));
    } catch (err) {
      setNotice(err.detail || "Reaction failed");
    }
  };

  const deletePost = async (postId) => {
    try {
      await apiFetch(`/api/community/posts/${postId}`, { method: "DELETE" });
      setPosts((prev) => prev.filter((p) => p.id !== postId));
    } catch (err) {
      setNotice(err.detail || "Delete failed");
    }
  };

  const loadComments = async (postId) => {
    if (openCommentsFor === postId) {
      setOpenCommentsFor(null);
      return;
    }
    setOpenCommentsFor(postId);
    const data = await apiFetch(`/api/community/posts/${postId}/comments`);
    setComments(data.comments || []);
  };

  const submitComment = async (postId) => {
    if (!user) return onOpenAuth();
    if (!commentText.trim()) return;
    await apiFetch(`/api/community/posts/${postId}/comments`, {
      method: "POST",
      body: JSON.stringify({ body: commentText }),
    });
    setCommentText("");
    const data = await apiFetch(`/api/community/posts/${postId}/comments`);
    setComments(data.comments || []);
    loadAll();
  };

  const joinTeam = async (slug) => {
    if (!user) return onOpenAuth();
    const res = await apiFetch(`/api/community/teams/${slug}/join`, { method: "POST" });
    setTeams((prev) => prev.map((t) => (t.slug === slug ? { ...t, joined: res.joined, members: res.members } : t)));
  };

  const savePrediction = async (e) => {
    e.preventDefault();
    if (!user) return onOpenAuth();
    setNotice("");
    try {
      await apiFetch("/api/community/predictions", {
        method: "POST",
        body: JSON.stringify({ ...predForm, contest_id: predData.contest?.id }),
      });
      setNotice("Prediction saved to database.");
      await loadAll();
    } catch (err) {
      setNotice(err.detail || "Unable to save prediction");
    }
  };

  const runAiPredict = async () => {
    if (!user) return onOpenAuth();
    setAiPredLoading(true);
    try {
      const data = await apiFetch("/api/ai/predict/next");
      setAiPred(data.prediction || "");
    } catch (err) {
      setAiPred(err.detail || "Prediction service unavailable.");
    } finally {
      setAiPredLoading(false);
    }
  };

  return (
    <div style={{ padding: "56px 20px", maxWidth: 1200, margin: "0 auto" }}>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 340px", gap: 28, alignItems: "start" }}>
        <div>
          <div style={{ marginBottom: 22 }}>
            <div style={{ fontSize: 11, color: T.red, fontWeight: 700, letterSpacing: 2, textTransform: "uppercase", fontFamily: FONT_MONO, marginBottom: 6 }}>
              2026 PADDOCK COMMUNITY
            </div>
            <h2 style={{ fontFamily: FONT_DISPLAY, fontSize: "clamp(32px,5vw,48px)", fontWeight: 700, textTransform: "uppercase", letterSpacing: 0.5 }}>
              Race HQ
            </h2>
            <div style={{ marginTop: 14, display: "flex", gap: 8, flexWrap: "wrap" }}>
              {[
                { id: "feed", label: "FEED" },
                { id: "rooms", label: "RACE ROOMS" },
                { id: "teams", label: "TEAMS" },
                { id: "pred", label: "PREDICTIONS" },
              ].map((t) => (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id)}
                  style={{
                    background: tab === t.id ? T.red : T.surface,
                    border: `1px solid ${tab === t.id ? T.red : T.border}`,
                    color: T.text,
                    borderRadius: 4,
                    padding: "7px 14px",
                    fontSize: 12,
                    fontFamily: FONT_DISPLAY,
                    letterSpacing: 1,
                    cursor: "pointer",
                    fontWeight: 700,
                  }}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          {notice && (
            <div style={{ marginBottom: 14, padding: "10px 12px", background: T.surface, border: `1px solid ${T.borderBright}`, borderRadius: 4, fontSize: 13 }}>
              {notice}
            </div>
          )}

          {tab === "feed" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <form onSubmit={createPost} style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 16, display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 16, fontWeight: 700, textTransform: "uppercase", letterSpacing: 1 }}>
                  Start a 2026 Race Discussion
                </div>
                <input
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="Post headline..."
                  maxLength={180}
                  required
                  style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "9px 12px", color: T.text }}
                />
                <div style={{ display: "flex", gap: 10 }}>
                  <input
                    value={newBody}
                    onChange={(e) => setNewBody(e.target.value)}
                    placeholder="Analysis or strategy notes (optional)"
                    style={{ flex: 1, background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "9px 12px", color: T.text }}
                  />
                  <select value={newTag} onChange={(e) => setNewTag(e.target.value)} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "9px 10px", color: T.text }}>
                    {["Strategy Debate", "Tech Analysis", "Driver Analysis", "Telemetry", "Team News"].map((tag) => (
                      <option key={tag} value={tag}>{tag}</option>
                    ))}
                  </select>
                  <button type="submit" style={{ background: T.red, border: "none", borderRadius: 4, padding: "9px 16px", color: "#fff", fontFamily: FONT_DISPLAY, fontWeight: 700, letterSpacing: 1, textTransform: "uppercase", cursor: "pointer" }}>
                    {user ? "Post" : "Sign In"}
                  </button>
                </div>
              </form>

              {posts.map((p) => (
                <div key={p.id} style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: "16px 18px" }}>
                  <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
                    <button
                      onClick={() => toggleUpvote(p.id)}
                      style={{ background: "none", border: `1px solid ${p.user_upvoted ? T.red : T.border}`, color: p.user_upvoted ? T.red : T.muted, borderRadius: 4, cursor: "pointer", padding: "4px 8px", fontSize: 12, flexShrink: 0 }}
                    >
                      ▲ {p.upvotes}
                    </button>
                    <div style={{ flex: 1 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 6, flexWrap: "wrap" }}>
                        <UserAvatar avatar={p.author_avatar} size={22} />
                        <span style={{ fontSize: 12, fontWeight: 700, color: T.text }}>{p.user}</span>
                        {p.hot && <span style={{ border: `1px solid ${T.red}`, color: T.red, fontSize: 10, fontWeight: 700, padding: "2px 6px", borderRadius: 3, fontFamily: FONT_MONO }}>HOT</span>}
                        <span style={{ background: T.surface, border: `1px solid ${T.border}`, color: T.muted, fontSize: 10, padding: "2px 7px", borderRadius: 3 }}>{p.tag}</span>
                      </div>
                      <div style={{ fontSize: 16, fontWeight: 700, color: T.text, marginBottom: 4 }}>{p.title}</div>
                      {p.body && <div style={{ fontSize: 13, color: T.muted, marginBottom: 10 }}>{p.body}</div>}

                      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
                        {[
                          ["overtake", "🏎️"],
                          ["hot_take", "🔥"],
                          ["strategy", "🧠"],
                          ["disaster", "💀"],
                        ].map(([rtype, icon]) => (
                          <button
                            key={rtype}
                            onClick={() => reactPost(p.id, rtype)}
                            style={{
                              background: p.user_reaction === rtype ? T.redDim : T.surface,
                              border: `1px solid ${p.user_reaction === rtype ? T.red : T.border}`,
                              color: T.text,
                              borderRadius: 4,
                              padding: "3px 8px",
                              fontSize: 11,
                              cursor: "pointer",
                            }}
                          >
                            {icon} {p.reactions?.[rtype] || 0}
                          </button>
                        ))}
                        <button onClick={() => loadComments(p.id)} style={{ background: "none", border: `1px solid ${T.border}`, color: T.muted, borderRadius: 4, padding: "3px 9px", fontSize: 11, cursor: "pointer" }}>
                          💬 {p.comments} comments
                        </button>
                        {(p.user_id === user?.id || user?.role === "moderator" || user?.role === "admin") && (
                          <button onClick={() => deletePost(p.id)} style={{ background: "none", border: `1px solid ${T.border}`, color: "#ff8a80", borderRadius: 4, padding: "3px 9px", fontSize: 11, cursor: "pointer", marginLeft: "auto" }}>
                            Delete
                          </button>
                        )}
                      </div>

                      {openCommentsFor === p.id && (
                        <div style={{ marginTop: 12, paddingTop: 12, borderTop: `1px solid ${T.border}`, display: "flex", flexDirection: "column", gap: 8 }}>
                          {comments.map((c) => (
                            <div key={c.id} style={{ background: T.surface, padding: "8px 10px", borderRadius: 4, fontSize: 12, display: "flex", alignItems: "center", gap: 8 }}>
                              <UserAvatar avatar={c.avatar_url} size={20} />
                              <strong style={{ color: T.red }}>{c.user}</strong>
                              <span style={{ color: T.text }}>{c.body}</span>
                            </div>
                          ))}
                          <div style={{ display: "flex", gap: 8 }}>
                            <input
                              value={commentText}
                              onChange={(e) => setCommentText(e.target.value)}
                              placeholder="Write a comment..."
                              style={{ flex: 1, background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "7px 10px", color: T.text, fontSize: 12 }}
                            />
                            <button onClick={() => submitComment(p.id)} style={{ background: T.red, border: "none", color: "#fff", borderRadius: 4, padding: "7px 12px", fontSize: 12, cursor: "pointer" }}>
                              Reply
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {tab === "rooms" && <RaceRooms user={user} onOpenAuth={onOpenAuth} />}

          {tab === "teams" && (
            <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, overflow: "hidden" }}>
              {teams.map((tc) => (
                <div key={tc.slug} style={{ display: "flex", alignItems: "center", gap: 12, padding: "12px 16px", borderBottom: `1px solid ${T.border}` }}>
                  <span style={{ fontSize: 18 }}>{tc.emoji}</span>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: 14, fontWeight: 700 }}>{tc.name}</div>
                    <div style={{ fontSize: 11, color: T.muted }}>{tc.members} members · {tc.description}</div>
                  </div>
                  <button
                    onClick={() => joinTeam(tc.slug)}
                    style={{
                      background: tc.joined ? T.surface : T.red,
                      border: `1px solid ${tc.joined ? T.borderBright : T.red}`,
                      color: T.text,
                      borderRadius: 4,
                      padding: "6px 12px",
                      fontSize: 12,
                      fontWeight: 700,
                      cursor: "pointer",
                    }}
                  >
                    {tc.joined ? "Joined ✓" : "Join"}
                  </button>
                </div>
              ))}
            </div>
          )}

          {tab === "pred" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <form onSubmit={savePrediction} style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 18 }}>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 20, fontWeight: 700, textTransform: "uppercase", marginBottom: 10 }}>
                  {predData.contest ? `${predData.contest.race_name} — Submit Prediction` : "2026 Race Prediction Contest"}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 8, marginBottom: 12 }}>
                  {[
                    ["pole_position", "Pole"],
                    ["race_winner", "P1 Winner"],
                    ["p2", "P2"],
                    ["p3", "P3"],
                    ["fastest_lap", "Fastest Lap"],
                  ].map(([field, label]) => (
                    <div key={field}>
                      <div style={{ fontSize: 10, color: T.muted, fontFamily: FONT_MONO, marginBottom: 4 }}>{label}</div>
                      <input
                        value={predForm[field]}
                        maxLength={4}
                        onChange={(e) => setPredForm((prev) => ({ ...prev, [field]: e.target.value.toUpperCase() }))}
                        style={{ width: "100%", background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "8px 10px", color: T.text, fontFamily: FONT_MONO }}
                      />
                    </div>
                  ))}
                </div>
                <button type="submit" style={{ background: T.red, border: "none", borderRadius: 4, padding: "9px 16px", color: "#fff", fontFamily: FONT_DISPLAY, fontWeight: 700, letterSpacing: 1, textTransform: "uppercase", cursor: "pointer" }}>
                  {user ? "Save Prediction" : "Sign In to Predict"}
                </button>
              </form>

              <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 18 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
                  <div style={{ fontFamily: FONT_DISPLAY, fontSize: 18, fontWeight: 700, textTransform: "uppercase" }}>GridBot Race Forecast</div>
                  <button onClick={runAiPredict} disabled={aiPredLoading} style={{ background: T.surface, border: `1px solid ${T.borderBright}`, color: T.text, borderRadius: 4, padding: "6px 12px", fontSize: 12, cursor: "pointer" }}>
                    {aiPredLoading ? "Predicting..." : user ? "Generate AI Forecast" : "Sign In for AI"}
                  </button>
                </div>
                <div style={{ fontSize: 13, color: T.muted, lineHeight: 1.6 }}>
                  {aiPred || "Run an authenticated AI race outlook grounded in live 2026 standings."}
                </div>
              </div>
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, overflow: "hidden" }}>
            <div style={{ padding: "12px 16px", borderBottom: `1px solid ${T.border}`, fontFamily: FONT_DISPLAY, fontWeight: 700, fontSize: 16, textTransform: "uppercase", letterSpacing: 1 }}>
              2026 Prediction League
            </div>
            {(predData.leaderboard || []).map((p, i) => (
              <div key={p.user} style={{ display: "flex", alignItems: "center", gap: 10, padding: "10px 16px", borderBottom: i < predData.leaderboard.length - 1 ? `1px solid ${T.border}` : "none", background: p.isMe ? T.redDim : "transparent" }}>
                <span style={{ width: 18, fontWeight: 700, fontFamily: FONT_MONO, color: i === 0 ? T.gold : T.muted }}>{p.rank}</span>
                <UserAvatar avatar={p.avatar_url} size={22} />
                <span style={{ flex: 1, fontSize: 13, fontWeight: p.isMe ? 700 : 400 }}>{p.user}</span>
                <span style={{ fontFamily: FONT_MONO, fontSize: 12, color: T.muted }}>{p.pts} pts</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   DASHBOARD — Every 2026 Grand Prix · Every Moment
═══════════════════════════════════════════════════════════════════════════ */
function Dashboard({ drivers, races2026, selectedRound, onSelectRound, sessionData, progression }) {
  const [selectedDriverCode, setSelectedDriverCode] = useState(drivers[0]?.code || "ANT");
  const [compareDriverCode, setCompareDriverCode] = useState(drivers[1]?.code || "VER");
  const [activeTab, setActiveTab] = useState("replay");
  const [isPlaying, setIsPlaying] = useState(false);
  const [raceResults, setRaceResults] = useState(null);
  const [pitStops, setPitStops] = useState([]);

  const [simCompound, setSimCompound] = useState("MEDIUM");
  const [simLap, setSimLap] = useState(18);
  const [simCond, setSimCond] = useState("DRY");
  const [simResult, setSimResult] = useState(null);

  const session = sessionData?.session || {};
  const totalLaps = session.total_laps || 57;
  const leaderboard = sessionData?.leaderboard || [];
  const strategies = sessionData?.strategies || [];
  const events = sessionData?.events || [];
  const weather = sessionData?.weather || {};

  useEffect(() => {
    if (!selectedRound) return;
    let cancelled = false;
    apiFetch(`/api/races/${selectedRound}/results?season=2026`)
      .then((res) => {
        if (!cancelled) setRaceResults(res);
      })
      .catch(() => {
        if (!cancelled) setRaceResults(null);
      });
    apiFetch(`/api/races/${selectedRound}/pitstops?season=2026`)
      .then((res) => {
        if (!cancelled) setPitStops(Array.isArray(res) ? res : []);
      })
      .catch(() => {
        if (!cancelled) setPitStops([]);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedRound]);

  const runStrategyModel = useCallback(async () => {
    try {
      const res = await apiFetch("/api/ai/strategy", {
        method: "POST",
        body: JSON.stringify({
          driver_code: selectedDriverCode,
          current_lap: Number(simLap),
          current_compound: simCompound,
          total_laps: totalLaps,
          track_condition: simCond,
          gap_ahead: 1.4,
        }),
      });
      setSimResult(res);
    } catch {
      setSimResult(null);
    }
  }, [selectedDriverCode, simLap, simCompound, totalLaps, simCond]);

  useEffect(() => {
    runStrategyModel();
  }, [runStrategyModel]);

  const d1 = drivers.find((x) => x.code === selectedDriverCode) || drivers[0];
  const d2 = drivers.find((x) => x.code === compareDriverCode) || drivers[1] || drivers[0];
  const currentRaceInfo = races2026.find((r) => Number(r.round) === Number(selectedRound));

  return (
    <div style={{ maxWidth: 1400, margin: "0 auto", padding: "28px 20px" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 18, flexWrap: "wrap" }}>
        <div>
          <div style={{ fontFamily: FONT_MONO, fontSize: 11, color: T.red, letterSpacing: 1.5, marginBottom: 4 }}>
            2026 FIA FORMULA ONE WORLD CHAMPIONSHIP · ROUND {selectedRound}
          </div>
          <div style={{ fontFamily: FONT_DISPLAY, fontSize: 34, fontWeight: 700, textTransform: "uppercase", letterSpacing: 0.5 }}>
            {currentRaceInfo?.raceName || session.circuit || "2026 Grand Prix"}
          </div>
          <div style={{ fontSize: 12, color: T.muted, fontFamily: FONT_MONO }}>
            {currentRaceInfo?.Circuit?.circuitName || session.circuit || "Circuit"} · {currentRaceInfo?.date || "2026"} · {totalLaps} Laps
          </div>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <select
            aria-label="Select 2026 Race Round"
            value={selectedRound}
            onChange={(e) => onSelectRound(Number(e.target.value))}
            style={{ background: T.surface, border: `1px solid ${T.borderBright}`, borderRadius: 4, padding: "8px 12px", color: T.text, fontFamily: FONT_MONO, fontSize: 12 }}
          >
            {races2026.map((r) => (
              <option key={r.round} value={Number(r.round)}>
                R{r.round} · {r.raceName} ({r.date})
              </option>
            ))}
          </select>
          <DataSourceBadge isFallback={Boolean(sessionData?.isFallback)} sourceLabel="OPENF1 + JOLPICA 2026" />
        </div>
      </div>

      {/* Quick 2026 Round Pills */}
      <div style={{ display: "flex", gap: 6, overflowX: "auto", paddingBottom: 12, marginBottom: 14 }}>
        {races2026.map((r) => {
          const rnd = Number(r.round);
          const active = rnd === Number(selectedRound);
          return (
            <button
              key={r.round}
              onClick={() => onSelectRound(rnd)}
              style={{
                flexShrink: 0,
                background: active ? T.red : T.surface,
                border: `1px solid ${active ? T.red : T.border}`,
                color: active ? "#fff" : T.muted,
                borderRadius: 4,
                padding: "5px 10px",
                fontFamily: FONT_MONO,
                fontSize: 11,
                cursor: "pointer",
              }}
            >
              R{r.round} {r.raceName.replace(" Grand Prix", "")}
            </button>
          );
        })}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 330px", gap: 20 }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div style={{ display: "flex", background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, overflow: "hidden" }}>
            {[
              { id: "replay", label: "TRACK MAP" },
              { id: "strategy", label: "TYRE STRATEGY" },
              { id: "timeline", label: "RACE MOMENTS" },
              { id: "classification", label: "RESULTS & PITS" },
              { id: "telemetry", label: "TELEMETRY" },
            ].map((t) => (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                style={{
                  flex: 1,
                  background: activeTab === t.id ? T.red : "transparent",
                  color: activeTab === t.id ? "#fff" : T.muted,
                  border: "none",
                  padding: "11px 8px",
                  cursor: "pointer",
                  fontFamily: FONT_DISPLAY,
                  fontWeight: 700,
                  fontSize: 13,
                  letterSpacing: 1,
                }}
              >
                {t.label}
              </button>
            ))}
          </div>

          {activeTab === "replay" && (
            <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, overflow: "hidden" }}>
              <div style={{ aspectRatio: "16/7", position: "relative" }}>
                <TrackMap animated={isPlaying} trackOutline={sessionData?.trackOutline} leaderboard={leaderboard} />
                <div style={{ position: "absolute", top: 12, left: 12, background: T.bg, border: `1px solid ${T.border}`, borderRadius: 4, padding: "6px 10px" }}>
                  <div style={{ fontSize: 10, color: T.muted, fontFamily: FONT_MONO }}>
                    {sessionData?.trackOutline?.length ? "REAL 2026 OPENF1 CIRCUIT OUTLINE" : "DEMO CIRCUIT GEOMETRY"}
                  </div>
                </div>
              </div>
              <div style={{ padding: "12px 16px", borderTop: `1px solid ${T.border}`, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ fontSize: 12, color: T.muted, fontFamily: FONT_MONO }}>SIMULATED LAP ANIMATION OVER 2026 CIRCUIT TRACE</span>
                <button onClick={() => setIsPlaying((p) => !p)} style={{ background: T.red, border: "none", color: "#fff", borderRadius: 4, padding: "7px 14px", fontFamily: FONT_DISPLAY, fontWeight: 700, letterSpacing: 1, cursor: "pointer" }}>
                  {isPlaying ? "PAUSE" : "PLAY REPLAY"}
                </button>
              </div>
            </div>
          )}

          {activeTab === "strategy" && (
            <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 22, display: "flex", flexDirection: "column", gap: 22 }}>
              <div>
                <h3 style={{ fontFamily: FONT_DISPLAY, fontSize: 22, fontWeight: 700, textTransform: "uppercase", marginBottom: 4 }}>
                  2026 Round {selectedRound} Stints & Bayesian Degradation
                </h3>
                <p style={{ fontSize: 12, color: T.muted }}>Real stints analyzed through the Kalman state-space degradation model.</p>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                {strategies.map((d) => (
                  <div key={d.driver} style={{ display: "grid", gridTemplateColumns: "110px 1fr", gap: 12, alignItems: "center" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                      <div style={{ width: 3, height: 24, background: d.color || T.red }} />
                      <div>
                        <div style={{ fontWeight: 700, fontSize: 13 }}>{d.driver}</div>
                        <div style={{ fontSize: 10, color: T.muted }}>{d.team}</div>
                      </div>
                    </div>
                    <TyreStrategyBar stints={d.stints} totalLaps={totalLaps} />
                  </div>
                ))}
              </div>

              <div style={{ borderTop: `1px solid ${T.border}`, paddingTop: 18 }}>
                <div style={{ fontFamily: FONT_DISPLAY, fontSize: 18, fontWeight: 700, textTransform: "uppercase", marginBottom: 10 }}>
                  Live Kalman Pit-Window Simulator ({selectedDriverCode})
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10, marginBottom: 12 }}>
                  <select value={simCompound} onChange={(e) => setSimCompound(e.target.value)} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "8px 10px", color: T.text }}>
                    {["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"].map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <input type="number" min={1} max={totalLaps} value={simLap} onChange={(e) => setSimLap(Math.min(totalLaps, Math.max(1, Number(e.target.value) || 1)))} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "8px 10px", color: T.text, fontFamily: FONT_MONO }} />
                  <select value={simCond} onChange={(e) => setSimCond(e.target.value)} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "8px 10px", color: T.text }}>
                    {["DRY", "DAMP", "WET"].map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>
                {simResult && (
                  <div style={{ background: T.surface, border: `1px solid ${T.borderBright}`, borderRadius: 4, padding: 12, fontSize: 13 }}>
                    <div style={{ fontWeight: 700, color: T.text, marginBottom: 4 }}>{simResult.recommendation}</div>
                    <div style={{ fontSize: 11, color: T.muted, fontFamily: FONT_MONO }}>
                      Model: {simResult.model_type} · Deg α={simResult.bayesian_state?.alpha_degradation_s}s · Var={simResult.bayesian_state?.posterior_variance} · Remaining life: {simResult.remaining_tyre_life_estimate} laps
                    </div>
                  </div>
                )}
              </div>

              {progression?.progression?.length > 0 && (
                <div style={{ borderTop: `1px solid ${T.border}`, paddingTop: 18 }}>
                  <div style={{ fontSize: 11, color: T.muted, marginBottom: 10, fontFamily: FONT_MONO, textTransform: "uppercase" }}>
                    2026 Championship Points Progression ({progression.isFallback ? "Snapshot" : "Live Jolpica"})
                  </div>
                  <div style={{ height: 200 }}>
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={progression.progression}>
                        <CartesianGrid strokeDasharray="3 3" stroke={T.border} />
                        <XAxis dataKey="race" tick={{ fill: T.muted, fontSize: 11 }} axisLine={false} />
                        <YAxis tick={{ fill: T.muted, fontSize: 11 }} axisLine={false} tickLine={false} />
                        <Tooltip contentStyle={{ background: T.card, border: `1px solid ${T.borderBright}`, borderRadius: 4, fontSize: 12 }} />
                        {(progression.drivers || []).map((code) => {
                          const drv = drivers.find((x) => x.code === code);
                          return <Line key={code} type="monotone" dataKey={code} stroke={drv?.color || T.red} strokeWidth={2} dot={{ r: 3 }} />;
                        })}
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === "timeline" && (
            <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 22 }}>
              <h3 style={{ fontFamily: FONT_DISPLAY, fontSize: 22, fontWeight: 700, textTransform: "uppercase", marginBottom: 12 }}>
                2026 Round {selectedRound} — Key Race Moments & Control Feed
              </h3>
              <RaceTimeline events={events} totalLaps={totalLaps} />
            </div>
          )}

          {activeTab === "classification" && (
            <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 22 }}>
              <h3 style={{ fontFamily: FONT_DISPLAY, fontSize: 22, fontWeight: 700, textTransform: "uppercase", marginBottom: 12 }}>
                2026 Round {selectedRound} — Official Classification & Pit Stops
              </h3>
              {raceResults?.Results?.length ? (
                <div style={{ overflowX: "auto", marginBottom: 20 }}>
                  <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                    <thead>
                      <tr style={{ borderBottom: `1px solid ${T.border}`, color: T.muted, fontFamily: FONT_MONO, fontSize: 11, textAlign: "left" }}>
                        <th style={{ padding: "8px 6px" }}>POS</th>
                        <th style={{ padding: "8px 6px" }}>DRIVER</th>
                        <th style={{ padding: "8px 6px" }}>TEAM</th>
                        <th style={{ padding: "8px 6px" }}>TIME / STATUS</th>
                        <th style={{ padding: "8px 6px" }}>PTS</th>
                      </tr>
                    </thead>
                    <tbody>
                      {raceResults.Results.slice(0, 20).map((r) => (
                        <tr key={r.position} style={{ borderBottom: `1px solid ${T.border}` }}>
                          <td style={{ padding: "8px 6px", fontFamily: FONT_MONO, fontWeight: 700 }}>{r.position}</td>
                          <td style={{ padding: "8px 6px", fontWeight: 700 }}>{r.Driver?.givenName} {r.Driver?.familyName}</td>
                          <td style={{ padding: "8px 6px", color: T.muted }}>{r.Constructor?.name}</td>
                          <td style={{ padding: "8px 6px", fontFamily: FONT_MONO, fontSize: 12 }}>{r.Time?.time || r.status}</td>
                          <td style={{ padding: "8px 6px", fontFamily: FONT_MONO, color: T.green }}>{r.points}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div style={{ color: T.muted, fontSize: 13, marginBottom: 16 }}>
                  Official classification not yet published for Round {selectedRound}.
                </div>
              )}

              {pitStops.length > 0 && (
                <div>
                  <div style={{ fontFamily: FONT_DISPLAY, fontSize: 17, fontWeight: 700, textTransform: "uppercase", marginBottom: 8 }}>Pit Stop Log ({pitStops.length} stops)</div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(175px, 1fr))", gap: 8 }}>
                    {pitStops.slice(0, 12).map((p, idx) => (
                      <div key={idx} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "8px 10px", fontFamily: FONT_MONO, fontSize: 11 }}>
                        <div style={{ fontWeight: 700, color: T.text }}>{p.driverId.toUpperCase()} · STOP {p.stop}</div>
                        <div style={{ color: T.muted }}>Lap {p.lap} · {p.duration}s</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === "telemetry" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 16 }}>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                  <select value={selectedDriverCode} onChange={(e) => setSelectedDriverCode(e.target.value)} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "9px 12px", color: T.text, fontWeight: 700 }}>
                    {drivers.map((d) => <option key={d.code} value={d.code}>{d.code} — {d.name}</option>)}
                  </select>
                  <select value={compareDriverCode} onChange={(e) => setCompareDriverCode(e.target.value)} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "9px 12px", color: T.text, fontWeight: 700 }}>
                    {drivers.map((d) => <option key={d.code} value={d.code}>{d.code} — {d.name}</option>)}
                  </select>
                </div>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
                <TelemetryPanel driver={d1} sessionKey={session.session_key} roundNum={selectedRound} />
                <TelemetryPanel driver={d2} sessionKey={session.session_key} roundNum={selectedRound} />
              </div>
              <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 18, height: 260 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <RadarChart
                    data={["Pace", "Racecraft", "Consistency", "Experience"].map((attr) => ({
                      attr,
                      d1: attr === "Experience" ? Math.min(100, d1.starts / 3.5) : d1[attr.toLowerCase()],
                      d2: attr === "Experience" ? Math.min(100, d2.starts / 3.5) : d2[attr.toLowerCase()],
                    }))}
                  >
                    <PolarGrid stroke={T.border} />
                    <PolarAngleAxis dataKey="attr" tick={{ fill: T.muted, fontSize: 11 }} />
                    <Radar dataKey="d1" stroke={d1.color} fill={d1.color} fillOpacity={0.18} strokeWidth={2} />
                    <Radar dataKey="d2" stroke={d2.color} fill={d2.color} fillOpacity={0.14} strokeWidth={2} />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <LiveLeaderboard rows={leaderboard} totalLaps={totalLaps} selected={selectedDriverCode} onSelect={setSelectedDriverCode} />
          <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 16 }}>
            <div style={{ fontSize: 11, color: T.muted, letterSpacing: 1.5, fontWeight: 700, marginBottom: 12, fontFamily: FONT_MONO }}>
              TRACK WEATHER ({sessionData?.isFallback ? "DEMO" : "OPENF1"})
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
              {[
                ["Air Temp", weather.air_temp != null ? `${weather.air_temp}°C` : "—"],
                ["Track Temp", weather.track_temp != null ? `${weather.track_temp}°C` : "—"],
                ["Humidity", weather.humidity != null ? `${weather.humidity}%` : "—"],
                ["Wind", weather.wind_speed != null ? `${weather.wind_speed} m/s` : "—"],
              ].map(([l, v]) => (
                <div key={l} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "9px 10px" }}>
                  <div style={{ fontSize: 10, color: T.muted }}>{l}</div>
                  <div style={{ fontSize: 14, fontWeight: 700, fontFamily: FONT_MONO, marginTop: 2 }}>{v}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   LEARN HUB + LEGAL PAGES
═══════════════════════════════════════════════════════════════════════════ */
function LearnHub({ onNavigate }) {
  const modules = [
    {
      title: "2026 F1 Strategy Fundamentals",
      lessons: [
        { title: "Undercut vs Overcut Windows", meta: "Pit delta & out-lap warm-up" },
        { title: "Kalman Filter Tyre Degradation", meta: "State-space wear modeling" },
        { title: "Safety Car & VSC Pit Opportunity", meta: "Reduced pit loss mechanics" },
      ],
    },
    {
      title: "Telemetry & Racecraft",
      lessons: [
        { title: "Reading Speed & Throttle Traces", meta: "Apex minimum speeds & traction" },
        { title: "2026 Active Aero & Overtake Modes", meta: "Energy deployment & slipstream" },
        { title: "F1 Championship Points System", meta: "Drivers & Constructors scoring" },
      ],
    },
  ];
  return (
    <div style={{ maxWidth: 1100, margin: "0 auto", padding: "48px 20px" }}>
      <div style={{ fontSize: 11, color: T.red, fontWeight: 700, letterSpacing: 2, fontFamily: FONT_MONO, marginBottom: 8 }}>2026 KNOWLEDGE BASE</div>
      <h1 style={{ fontFamily: FONT_DISPLAY, fontSize: "clamp(36px,5vw,56px)", fontWeight: 700, textTransform: "uppercase", marginBottom: 28 }}>
        Understand Formula 1
      </h1>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 20 }}>
        {modules.map((m) => (
          <div key={m.title} style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 22 }}>
            <div style={{ fontFamily: FONT_DISPLAY, fontSize: 22, fontWeight: 700, textTransform: "uppercase", marginBottom: 14 }}>{m.title}</div>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {m.lessons.map((l) => (
                <div key={l.title} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "12px 14px" }}>
                  <div style={{ fontWeight: 700, fontSize: 14 }}>{l.title}</div>
                  <div style={{ fontSize: 12, color: T.muted, marginTop: 2 }}>{l.meta}</div>
                </div>
              ))}
            </div>
            <button onClick={() => onNavigate("ai")} style={{ marginTop: 16, width: "100%", background: T.red, border: "none", borderRadius: 4, padding: "10px 14px", color: "#fff", fontFamily: FONT_DISPLAY, fontWeight: 700, letterSpacing: 1, textTransform: "uppercase", cursor: "pointer" }}>
              Ask GridBot to Explain
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

function LegalPage({ kind, onBack }) {
  const docs = {
    privacy: {
      title: "Privacy Policy",
      sections: [
        ["Account Data", "We store your username, email address, selected helmet avatar, bcrypt-hashed password, and optional favorite driver/team strictly to power authentication, community posts, predictions, and chat rooms."],
        ["Rate Limiting & Logs", "IP addresses and authenticated user IDs are used in sliding-window rate limiters and structured server logs to prevent abuse of AI and WebSocket endpoints."],
        ["Third-Party Services", "GridBot queries are sent to Google Gemini API with 2026 race context only when explicitly submitted by an authenticated user. F1 timing data is fetched from Jolpica F1 and OpenF1."],
      ],
    },
    terms: {
      title: "Terms & API Disclaimer",
      sections: [
        ["Unofficial Fan Platform", "ApexGrid is an educational and fan analytics platform. Formula 1, F1, team names, and circuit marks are trademarks of their respective owners. No affiliation or endorsement is implied."],
        ["Data Accuracy", "Live and historical 2026 race data is sourced from Jolpica F1 (Ergast-compatible), OpenF1, and FastF1. Offline demo snapshots are explicitly labeled when upstream APIs are unreachable."],
        ["Fair Use", "Automated scraping, quota evasion, or abuse of AI endpoints is prohibited."],
      ],
    },
    rules: {
      title: "Community Rules & Moderation",
      sections: [
        ["Respectful Pitwall Conduct", "Debate strategies, telemetry, and race incidents constructively. Harassment, hate speech, or personal attacks result in removal or suspension."],
        ["No Spam or Phishing", "Promotional links, spam flooding, and scam messages are automatically filtered in Race Rooms and removed by moderators."],
        ["Content Ownership", "Authors can delete their own posts and room messages; designated moderators can remove rule-violating content."],
      ],
    },
  };
  const doc = docs[kind] || docs.terms;
  return (
    <div style={{ maxWidth: 840, margin: "0 auto", padding: "48px 20px" }}>
      <button onClick={onBack} style={{ background: "none", border: `1px solid ${T.border}`, color: T.muted, borderRadius: 4, padding: "6px 12px", fontSize: 12, cursor: "pointer", marginBottom: 20 }}>
        ← Back Home
      </button>
      <h1 style={{ fontFamily: FONT_DISPLAY, fontSize: 44, fontWeight: 700, textTransform: "uppercase", marginBottom: 24 }}>{doc.title}</h1>
      <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
        {doc.sections.map(([heading, body]) => (
          <div key={heading} style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, padding: 20 }}>
            <h2 style={{ fontFamily: FONT_DISPLAY, fontSize: 20, fontWeight: 700, textTransform: "uppercase", marginBottom: 8 }}>{heading}</h2>
            <p style={{ fontSize: 14, color: T.muted, lineHeight: 1.65 }}>{body}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════
   MAIN APP
═══════════════════════════════════════════════════════════════════════════ */
export default function ApexGrid() {
  const getInitialPage = () => {
    const p = typeof window !== "undefined" ? window.location.pathname : "/";
    return ROUTE_TO_PAGE[p] || (p === "/" ? "home" : "not_found");
  };

  const [page, setPageState] = useState(getInitialPage);
  const [user, setUser] = useState(null);
  const [authOpen, setAuthOpen] = useState(false);
  const [overview, setOverview] = useState(null);
  const [selectedRound, setSelectedRound] = useState(22);
  const [sessionData, setSessionData] = useState(null);
  const [progression, setProgression] = useState(null);

  const navigate = useCallback((nextPage) => {
    setPageState(nextPage);
    const route = PAGE_TO_ROUTE[nextPage] || "/";
    if (typeof window !== "undefined" && window.location.pathname !== route) {
      window.history.pushState({}, "", route);
    }
    window.scrollTo({ top: 0, behavior: "auto" });
  }, []);

  useEffect(() => {
    const onPop = () => setPageState(getInitialPage());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (getToken()) {
      apiFetch("/api/auth/me")
        .then((res) => setUser(res.user))
        .catch(() => setToken(""));
    }
    apiFetch("/api/f1/overview?season=2026")
      .then((ov) => {
        setOverview(ov);
        if (ov?.lastRace?.round) setSelectedRound(Number(ov.lastRace.round));
      })
      .catch(() => {});
    apiFetch("/api/f1/points-progression?season=2026").then(setProgression).catch(() => {});
  }, []);

  useEffect(() => {
    let cancelled = false;
    apiFetch(`/api/f1/telemetry/session?year=2026&round_num=${selectedRound}`)
      .then((res) => {
        if (!cancelled) setSessionData(res);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [selectedRound]);

  const drivers = _mapDriversFromOverview(overview);
  const races2026 = overview?.races || [];
  const constructors2026 = overview?.constructorStandings || [];
  const nextRace = overview?.nextRace;
  const nextStart = nextRace?.date ? Date.parse(`${nextRace.date}T${nextRace.time || "13:00:00Z"}`) : Date.parse("2026-12-06T13:00:00Z");
  const [countdown, setCountdown] = useState(() => _countdownParts(nextStart));

  useEffect(() => {
    setCountdown(_countdownParts(nextStart));
    const timer = setInterval(() => setCountdown(_countdownParts(nextStart)), 1000);
    return () => clearInterval(timer);
  }, [nextStart]);

  const openRaceInDashboard = (roundNum) => {
    setSelectedRound(Number(roundNum));
    navigate("dashboard");
  };

  const logout = () => {
    setToken("");
    setUser(null);
  };

  const pad = (n) => String(n).padStart(2, "0");
  const todayIso = new Date().toISOString().slice(0, 10);

  return (
    <div style={{ background: T.bg, minHeight: "100vh", color: T.text, fontFamily: FONT_BODY, display: "flex", flexDirection: "column" }}>
      <style>{`
        *{box-sizing:border-box;margin:0;padding:0;}
        ::-webkit-scrollbar{width:5px;} ::-webkit-scrollbar-track{background:${T.bg};} ::-webkit-scrollbar-thumb{background:${T.border};}
      `}</style>

      <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} onAuthed={setUser} />

      {/* NAVBAR */}
      <nav style={{ position: "sticky", top: 0, zIndex: 100, background: "#000000", borderBottom: `1px solid ${T.border}` }}>
        <div style={{ maxWidth: 1400, margin: "0 auto", padding: "0 20px", height: 62, display: "flex", alignItems: "center" }}>
          <button onClick={() => navigate("home")} style={{ background: "none", border: "none", cursor: "pointer", display: "flex", alignItems: "center", gap: 10, marginRight: 28, padding: 0 }}>
            <ApexLogo size={30} />
            <div style={{ fontFamily: FONT_DISPLAY, fontWeight: 700, fontSize: 22, letterSpacing: 1.5, textTransform: "uppercase", color: T.text }}>
              APEX<span style={{ color: T.red }}>GRID</span>
            </div>
          </button>

          <div style={{ display: "flex", flex: 1, gap: 4 }}>
            {PRIMARY_NAV.map((n) => (
              <button
                key={n.id}
                onClick={() => navigate(n.id)}
                style={{
                  background: "none",
                  border: "none",
                  color: page === n.id ? T.text : T.muted,
                  padding: "0 14px",
                  height: 62,
                  cursor: "pointer",
                  fontFamily: FONT_DISPLAY,
                  fontWeight: 700,
                  fontSize: 14,
                  letterSpacing: 1.5,
                  borderBottom: `2px solid ${page === n.id ? T.red : "transparent"}`,
                }}
              >
                {n.label}
              </button>
            ))}
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div style={{ border: `1px solid ${T.borderBright}`, borderRadius: 4, padding: "5px 10px", fontSize: 11, fontFamily: FONT_MONO, color: T.muted }}>
              {nextRace ? `2026 R${nextRace.round} ${nextRace.raceName.replace(" Grand Prix", "")}` : "2026 F1 SEASON"}
            </div>
            {user ? (
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <UserAvatar avatar={user.avatar_url} size={28} />
                <span style={{ fontSize: 12, fontFamily: FONT_MONO, color: T.text }}>{user.username}</span>
                <button onClick={logout} style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: "6px 12px", color: T.muted, fontSize: 12, cursor: "pointer" }}>
                  Sign Out
                </button>
              </div>
            ) : (
              <button onClick={() => setAuthOpen(true)} style={{ background: T.red, border: "none", borderRadius: 4, padding: "8px 16px", color: "#fff", fontFamily: FONT_DISPLAY, fontSize: 14, fontWeight: 700, letterSpacing: 1, textTransform: "uppercase", cursor: "pointer" }}>
                Sign In / Register
              </button>
            )}
          </div>
        </div>
      </nav>

      {/* MAIN CONTENT */}
      <main style={{ flex: 1 }}>
        {page === "home" && (
          <>
            <section style={{ position: "relative", minHeight: "76vh", display: "flex", alignItems: "center", borderBottom: `1px solid ${T.border}`, padding: "72px 20px" }}>
              <div style={{ maxWidth: 1200, width: "100%", margin: "0 auto" }}>
                <div style={{ display: "inline-flex", alignItems: "center", gap: 10, border: `1px solid ${T.borderBright}`, borderRadius: 4, padding: "6px 14px", marginBottom: 26, fontFamily: FONT_MONO, fontSize: 11, color: T.muted }}>
                  <span style={{ color: T.red, fontWeight: 700 }}>2026 SEASON FINALE WATCH</span>
                  <span>
                    {(nextRace?.raceName || "Abu Dhabi Grand Prix").toUpperCase()} — {pad(countdown.d)}D {pad(countdown.h)}H {pad(countdown.m)}M {pad(countdown.s)}S
                  </span>
                </div>

                <h1 style={{ fontFamily: FONT_DISPLAY, fontSize: "clamp(54px, 8vw, 108px)", fontWeight: 700, textTransform: "uppercase", lineHeight: 0.94, letterSpacing: "0.02em", marginBottom: 22 }}>
                  2026 FORMULA 1
                  <br />
                  EVERY RACE
                  <br />
                  <span style={{ color: T.red }}>EVERY MOMENT</span>
                </h1>

                <p style={{ fontSize: 18, color: T.muted, maxWidth: 600, lineHeight: 1.55, marginBottom: 34 }}>
                  Explore every single 2026 Grand Prix from Melbourne to Abu Dhabi with live OpenF1 telemetry, Jolpica classifications, Bayesian tyre strategy models, and GridBot AI.
                </p>

                <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                  <button onClick={() => navigate("dashboard")} style={{ background: "transparent", border: `1px solid ${T.text}`, color: T.text, borderRadius: 4, padding: "13px 26px", fontFamily: FONT_DISPLAY, fontSize: 15, fontWeight: 700, letterSpacing: 1.5, textTransform: "uppercase", cursor: "pointer" }}>
                    EXPLORE 2026 RACES →
                  </button>
                  <button onClick={() => navigate("ai")} style={{ background: T.red, border: `1px solid ${T.red}`, color: "#fff", borderRadius: 4, padding: "13px 26px", fontFamily: FONT_DISPLAY, fontSize: 15, fontWeight: 700, letterSpacing: 1.5, textTransform: "uppercase", cursor: "pointer" }}>
                    ASK GRIDBOT
                  </button>
                </div>
              </div>
            </section>

            {/* 2026 Driver & Constructor Standings */}
            <section style={{ background: T.surface, borderBottom: `1px solid ${T.border}`, padding: "40px 20px" }}>
              <div style={{ maxWidth: 1200, margin: "0 auto" }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 20, flexWrap: "wrap", gap: 12 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                    <h2 style={{ fontFamily: FONT_DISPLAY, fontSize: 28, fontWeight: 700, textTransform: "uppercase" }}>2026 Championship Standings</h2>
                    <DataSourceBadge isFallback={Boolean(overview?.isFallback)} sourceLabel="JOLPICA F1 2026" />
                  </div>
                  <button onClick={() => navigate("drivers")} style={{ background: "none", border: `1px solid ${T.border}`, color: T.muted, borderRadius: 4, padding: "7px 14px", fontSize: 12, cursor: "pointer" }}>
                    Full 2026 Grid →
                  </button>
                </div>

                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(210px, 1fr))", gap: 10, marginBottom: 24 }}>
                  {drivers.slice(0, 6).map((d) => (
                    <div key={d.code} onClick={() => navigate("drivers")} style={{ background: T.card, border: `1px solid ${T.border}`, borderTop: `3px solid ${d.color}`, borderRadius: 4, padding: "14px 16px", display: "flex", alignItems: "center", gap: 12, cursor: "pointer" }}>
                      <span style={{ fontSize: 18, fontWeight: 700, fontFamily: FONT_MONO, color: d.pos === 1 ? T.gold : T.muted }}>{d.pos}</span>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div style={{ fontWeight: 700, fontSize: 14, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{d.name}</div>
                        <div style={{ fontSize: 11, color: T.muted }}>{d.team}</div>
                      </div>
                      <div style={{ fontSize: 20, fontWeight: 700, fontFamily: FONT_MONO, color: d.color }}>{d.pts}</div>
                    </div>
                  ))}
                </div>

                {constructors2026.length > 0 && (
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(190px, 1fr))", gap: 8 }}>
                    {constructors2026.slice(0, 6).map((c) => {
                      const col = TEAM_COLORS[c.Constructor?.name] || T.red;
                      return (
                        <div key={c.Constructor?.constructorId || c.position} style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 4, padding: "10px 12px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <span style={{ fontSize: 12, fontWeight: 700 }}>{c.position}. {c.Constructor?.name}</span>
                          <span style={{ fontFamily: FONT_MONO, fontSize: 13, fontWeight: 700, color: col }}>{c.points}</span>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </section>

            {/* 2026 Full Season Race-by-Race Hub */}
            <section style={{ borderBottom: `1px solid ${T.border}`, padding: "48px 20px" }}>
              <div style={{ maxWidth: 1200, margin: "0 auto" }}>
                <div style={{ marginBottom: 20 }}>
                  <div style={{ fontSize: 11, color: T.red, fontWeight: 700, letterSpacing: 2, fontFamily: FONT_MONO, marginBottom: 6 }}>
                    2026 CALENDAR · {races2026.length} GRANDS PRIX
                  </div>
                  <h2 style={{ fontFamily: FONT_DISPLAY, fontSize: 32, fontWeight: 700, textTransform: "uppercase" }}>
                    Every 2026 Race & Moment
                  </h2>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(230px, 1fr))", gap: 10 }}>
                  {races2026.map((r) => {
                    const isDone = (r.date || "") < todayIso;
                    return (
                      <button
                        key={r.round}
                        onClick={() => openRaceInDashboard(r.round)}
                        style={{
                          textAlign: "left",
                          background: T.card,
                          border: `1px solid ${T.border}`,
                          borderLeft: `3px solid ${isDone ? T.green : T.red}`,
                          borderRadius: 4,
                          padding: "12px 14px",
                          cursor: "pointer",
                          color: T.text,
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT_MONO, fontSize: 10, color: isDone ? T.green : T.red, marginBottom: 4 }}>
                          <span>ROUND {r.round}</span>
                          <span>{isDone ? "COMPLETED" : "UPCOMING"}</span>
                        </div>
                        <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 2 }}>{r.raceName}</div>
                        <div style={{ fontSize: 11, color: T.muted }}>{r.Circuit?.circuitName} · {r.date}</div>
                      </button>
                    );
                  })}
                </div>
              </div>
            </section>

            <CommunitySection user={user} onOpenAuth={() => setAuthOpen(true)} />
          </>
        )}

        {page === "dashboard" && (
          <Dashboard
            drivers={drivers}
            races2026={races2026}
            selectedRound={selectedRound}
            onSelectRound={setSelectedRound}
            sessionData={sessionData}
            progression={progression}
          />
        )}
        {page === "learn" && <LearnHub onNavigate={navigate} />}
        {page === "community" && <CommunitySection user={user} onOpenAuth={() => setAuthOpen(true)} />}

        {page === "ai" && (
          <div style={{ maxWidth: 920, margin: "0 auto", padding: "36px 20px" }}>
            <div style={{ marginBottom: 20 }}>
              <div style={{ fontSize: 11, color: T.red, fontWeight: 700, letterSpacing: 2, fontFamily: FONT_MONO, marginBottom: 6 }}>2026 AI RACE INTELLIGENCE</div>
              <h2 style={{ fontFamily: FONT_DISPLAY, fontSize: 44, fontWeight: 700, textTransform: "uppercase" }}>GridBot</h2>
            </div>
            <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 6, overflow: "hidden", height: 580 }}>
              <AIChat user={user} onOpenAuth={() => setAuthOpen(true)} />
            </div>
          </div>
        )}

        {page === "drivers" && (
          <div style={{ maxWidth: 1200, margin: "0 auto", padding: "36px 20px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 24, flexWrap: "wrap", gap: 12 }}>
              <h2 style={{ fontFamily: FONT_DISPLAY, fontSize: 42, fontWeight: 700, textTransform: "uppercase" }}>2026 Driver Grid</h2>
              <DataSourceBadge isFallback={Boolean(overview?.isFallback)} sourceLabel="JOLPICA F1 2026" />
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))", gap: 14 }}>
              {drivers.map((d) => (
                <div key={d.code} style={{ background: T.card, border: `1px solid ${T.border}`, borderTop: `3px solid ${d.color}`, borderRadius: 6, padding: 20 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 14 }}>
                    <div>
                      <div style={{ fontSize: 11, color: T.muted, fontFamily: FONT_MONO }}>P{d.pos} · #{d.number}</div>
                      <div style={{ fontFamily: FONT_DISPLAY, fontSize: 22, fontWeight: 700, textTransform: "uppercase", marginTop: 2 }}>{d.name}</div>
                      <div style={{ fontSize: 12, color: T.muted }}>{d.team}</div>
                    </div>
                    <div style={{ fontFamily: FONT_DISPLAY, fontSize: 32, fontWeight: 700, color: d.color }}>{d.code}</div>
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
                    <div style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: 8, textAlign: "center" }}>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700 }}>{d.pts}</div>
                      <div style={{ fontSize: 10, color: T.muted }}>POINTS</div>
                    </div>
                    <div style={{ background: T.surface, border: `1px solid ${T.border}`, borderRadius: 4, padding: 8, textAlign: "center" }}>
                      <div style={{ fontFamily: FONT_MONO, fontSize: 18, fontWeight: 700, color: T.green }}>{d.wins}</div>
                      <div style={{ fontSize: 10, color: T.muted }}>WINS</div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {(page === "privacy" || page === "terms" || page === "rules") && <LegalPage kind={page} onBack={() => navigate("home")} />}

        {page === "not_found" && (
          <div style={{ maxWidth: 680, margin: "0 auto", padding: "90px 20px", textAlign: "center" }}>
            <div style={{ fontFamily: FONT_MONO, fontSize: 13, color: T.red, marginBottom: 10 }}>HTTP 404</div>
            <h1 style={{ fontFamily: FONT_DISPLAY, fontSize: 56, fontWeight: 700, textTransform: "uppercase", marginBottom: 14 }}>Page Not Found</h1>
            <p style={{ color: T.muted, marginBottom: 24 }}>The requested telemetry route does not exist.</p>
            <button onClick={() => navigate("home")} style={{ background: T.red, border: "none", borderRadius: 4, padding: "11px 22px", color: "#fff", fontFamily: FONT_DISPLAY, fontWeight: 700, letterSpacing: 1, textTransform: "uppercase", cursor: "pointer" }}>
              Return to Pitwall
            </button>
          </div>
        )}
      </main>

      {/* FOOTER */}
      <footer style={{ background: T.surface, borderTop: `1px solid ${T.border}`, padding: "28px 20px" }}>
        <div style={{ maxWidth: 1200, margin: "0 auto", display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 16 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <ApexLogo size={24} />
            <div style={{ fontFamily: FONT_DISPLAY, fontWeight: 700, fontSize: 18, letterSpacing: 1.5, textTransform: "uppercase" }}>
              APEX<span style={{ color: T.red }}>GRID</span>
            </div>
          </div>
          <div style={{ display: "flex", gap: 18, flexWrap: "wrap" }}>
            {[
              ["Privacy", "privacy"],
              ["Terms & API Disclaimer", "terms"],
              ["Community Rules", "rules"],
            ].map(([label, target]) => (
              <button key={target} onClick={() => navigate(target)} style={{ background: "none", border: "none", fontSize: 12, color: T.muted, cursor: "pointer" }}>
                {label}
              </button>
            ))}
          </div>
          <div style={{ fontSize: 11, color: T.muted }}>© 2026 ApexGrid · 2026 F1 Intelligence Platform (Jolpica F1, OpenF1, FastF1)</div>
        </div>
      </footer>
    </div>
  );
}
