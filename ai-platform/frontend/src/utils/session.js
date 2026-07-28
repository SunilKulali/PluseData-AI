const STORAGE_KEY = "pulseDataVisitor";
const TTL_MS = 24 * 60 * 60 * 1000;

function parseSession(raw) {
  if (!raw) return null;

  try {
    const payload = JSON.parse(raw);
    if (!payload?.email || !payload?.username || !payload?.expiresAt) {
      localStorage.removeItem(STORAGE_KEY);
      return null;
    }

    if (Date.now() > payload.expiresAt) {
      localStorage.removeItem(STORAGE_KEY);
      return null;
    }

    return {
      email: payload.email,
      username: payload.username,
      latitude: payload.latitude ?? null,
      longitude: payload.longitude ?? null,
    };
  } catch {
    localStorage.removeItem(STORAGE_KEY);
    return null;
  }
}

export function loadVisitorSession() {
  return parseSession(localStorage.getItem(STORAGE_KEY));
}

/** @deprecated Use loadVisitorSession */
export function loadVisitorEmail() {
  return loadVisitorSession()?.email ?? null;
}

export function saveVisitorSession({ email, username, latitude = null, longitude = null }) {
  const payload = {
    email,
    username,
    latitude,
    longitude,
    expiresAt: Date.now() + TTL_MS,
  };
  localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
}

/** @deprecated Use saveVisitorSession */
export function saveVisitorEmail(email) {
  saveVisitorSession({ email, username: email.split("@")[0] });
}

export function clearVisitorSession() {
  localStorage.removeItem(STORAGE_KEY);
}

/** @deprecated Use clearVisitorSession */
export function clearVisitorEmail() {
  clearVisitorSession();
}

export function requestLocation() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve({ latitude: null, longitude: null, error: "Geolocation is not supported by this browser." });
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        resolve({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          error: null,
        });
      },
      (error) => {
        resolve({
          latitude: null,
          longitude: null,
          error: error.message || "Location access was denied.",
        });
      },
      { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 }
    );
  });
}
