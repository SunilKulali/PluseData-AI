import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import LoginGate from "./pages/LoginGate";
import AskCDF from "./pages/AskCDF";
import ERExtractor from "./pages/ERExtractor";
import S2TValidator from "./pages/S2TValidator";
import DataCleaner from "./pages/DataCleaner";
import AutoProcess from "./pages/AutoProcess";
import Dashboard from "./pages/Dashboard";
import { loadVisitorSession, requestLocation, saveVisitorSession } from "./utils/session";
import { getApiUrl } from "./utils/api";

async function registerVisitor(session) {
  const response = await fetch(getApiUrl("/visitor"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email: session.email,
      username: session.username,
      latitude: session.latitude,
      longitude: session.longitude,
    }),
  });

  if (!response.ok) {
    const err = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(err.detail || `HTTP ${response.status}`);
  }

  return response.json();
}

export default function App() {
  const [activePage, setActivePage] = useState("auto-process");
  const [visitorSession, setVisitorSession] = useState(null);
  const [isReady, setIsReady] = useState(false);

  const pages = {
    dashboard: <Dashboard />,
    "ask-cdf": <AskCDF />,
    "er-extractor": <ERExtractor />,
    "s2t-validator": <S2TValidator />,
    "data-cleaner": <DataCleaner />,
    "auto-process": <AutoProcess />,
  };

  useEffect(() => {
    const existingSession = loadVisitorSession();
    if (!existingSession) {
      setIsReady(true);
      return;
    }

    setVisitorSession(existingSession);
    setIsReady(true);

    const syncVisitor = async () => {
      try {
        const location = await requestLocation();
        const payload = {
          ...existingSession,
          latitude: location.latitude ?? existingSession.latitude,
          longitude: location.longitude ?? existingSession.longitude,
        };
        await registerVisitor(payload);
      } catch (error) {
        console.error("Visitor registration failed:", error);
      }
    };

    syncVisitor();
  }, []);

  const handleEnter = async (session) => {
    saveVisitorSession(session);
    setVisitorSession(session);

    try {
      await registerVisitor(session);
    } catch (error) {
      console.warn("Visitor registration failed, but the portal session was preserved:", error);
    }
  };

  if (!isReady) {
    return (
      <div className="min-h-screen flex items-center justify-center text-cyan-300 bg-[#060912]">
        <p className="text-sm uppercase tracking-[0.3em]">Loading portal…</p>
      </div>
    );
  }

  if (!visitorSession) {
    return <LoginGate onEnter={handleEnter} />;
  }

  return (
    <div className="flex h-screen text-white font-['IBM_Plex_Sans',sans-serif] overflow-hidden">
      <Sidebar activePage={activePage} setActivePage={setActivePage} />
      <main className="flex-1 overflow-y-auto bg-transparent">
        {pages[activePage]}
      </main>
    </div>
  );
}
