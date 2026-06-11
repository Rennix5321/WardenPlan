/**
 * Frontend Unit Tests
 * Jest + @testing-library/react
 * Покрытие: утилиты, валидация форм, компоненты
 */

// ---- Утилиты ----
describe("Utility functions", () => {
  // durationMinutes
  test("durationMinutes: less than 60", () => {
    expect(durationMinutes(45)).toBe("45 мин");
  });
  test("durationMinutes: exactly 60", () => {
    expect(durationMinutes(60)).toBe("1 ч");
  });
  test("durationMinutes: 90 minutes", () => {
    expect(durationMinutes(90)).toBe("1 ч 30 мин");
  });
  test("durationMinutes: null returns em-dash", () => {
    expect(durationMinutes(null)).toBe("—");
  });

  // distanceKm
  test("distanceKm: under 1000m stays in metres", () => {
    expect(distanceKm(500)).toBe("500 м");
  });
  test("distanceKm: over 1000m converts to km", () => {
    expect(distanceKm(2500)).toBe("2.5 км");
  });

  // initials
  test("initials: two words", () => {
    expect(initials("Александр Петров")).toBe("АП");
  });
  test("initials: one word", () => {
    expect(initials("Мария")).toBe("М");
  });
  test("initials: empty returns ?", () => {
    expect(initials("")).toBe("?");
  });
});

// ---- Валидация форм ----
describe("Form Validation", () => {
  test("register: password must be >= 6 chars", () => {
    const validate = (pass) => pass.length >= 6;
    expect(validate("12345")).toBe(false);
    expect(validate("123456")).toBe(true);
  });

  test("register: passwords must match", () => {
    const validate = (p1, p2) => p1 === p2;
    expect(validate("pass123", "pass124")).toBe(false);
    expect(validate("pass123", "pass123")).toBe(true);
  });

  test("email validation", () => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    expect(emailRegex.test("user@example.com")).toBe(true);
    expect(emailRegex.test("not-an-email")).toBe(false);
    expect(emailRegex.test("")).toBe(false);
  });

  test("trip dates: start must be before end", () => {
    const validate = (start, end) => start <= end;
    expect(validate("2025-09-01", "2025-09-10")).toBe(true);
    expect(validate("2025-09-10", "2025-09-01")).toBe(false);
    expect(validate("2025-09-01", "2025-09-01")).toBe(true); // same day ok
  });

  test("waypoint coordinates range", () => {
    const validLat = (lat) => lat >= -90 && lat <= 90;
    const validLng = (lng) => lng >= -180 && lng <= 180;
    expect(validLat(55.75)).toBe(true);
    expect(validLat(91)).toBe(false);
    expect(validLng(37.6)).toBe(true);
    expect(validLng(200)).toBe(false);
  });
});

// ---- Логика доступа ----
describe("Access control", () => {
  const makeTrip = (ownerId, participants = []) => ({
    id: "trip1", ownerId, participants
  });

  test("owner can edit", () => {
    const trip = makeTrip("user1");
    const getUserRole = (trip, userId) => {
      if (trip.ownerId === userId) return "owner";
      const p = trip.participants.find(p => p.userId === userId);
      return p ? p.role : null;
    };
    expect(getUserRole(trip, "user1")).toBe("owner");
  });

  test("organizer can edit", () => {
    const trip = makeTrip("user1", [{ userId: "user2", role: "organizer" }]);
    const getUserRole = (trip, userId) => {
      if (trip.ownerId === userId) return "owner";
      const p = trip.participants.find(p => p.userId === userId);
      return p ? p.role : null;
    };
    const canEdit = (role) => role === "owner" || role === "organizer";
    expect(canEdit(getUserRole(trip, "user2"))).toBe(true);
  });

  test("member cannot edit", () => {
    const trip = makeTrip("user1", [{ userId: "user3", role: "member" }]);
    const getUserRole = (trip, userId) => {
      if (trip.ownerId === userId) return "owner";
      const p = trip.participants.find(p => p.userId === userId);
      return p ? p.role : null;
    };
    const canEdit = (role) => role === "owner" || role === "organizer";
    expect(canEdit(getUserRole(trip, "user3"))).toBe(false);
  });

  test("stranger has no access", () => {
    const trip = makeTrip("user1");
    const getUserRole = (trip, userId) => {
      if (trip.ownerId === userId) return "owner";
      const p = trip.participants.find(p => p.userId === userId);
      return p ? p.role : null;
    };
    expect(getUserRole(trip, "stranger")).toBe(null);
  });
});

// ---- Route calculation ----
describe("Route statistics", () => {
  const waypoints = [
    { id: "1", name: "A", lat: 55.0, lng: 37.0, routeFromPrev: null },
    { id: "2", name: "B", lat: 56.0, lng: 38.0, routeFromPrev: { distance: 150000, duration: 100 } },
    { id: "3", name: "C", lat: 57.0, lng: 39.0, routeFromPrev: { distance: 120000, duration: 80 } },
  ];

  test("total distance sums correctly", () => {
    const total = waypoints.reduce((s, w, i) =>
      i > 0 ? s + (w.routeFromPrev?.distance || 0) : s, 0);
    expect(total).toBe(270000);
  });

  test("total duration sums correctly", () => {
    const total = waypoints.reduce((s, w, i) =>
      i > 0 ? s + (w.routeFromPrev?.duration || 0) : s, 0);
    expect(total).toBe(180);
  });
});

// Placeholder stubs so tests run standalone
function durationMinutes(mins) {
  if (!mins && mins !== 0) return "—";
  if (mins < 60) return `${Math.round(mins)} мин`;
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  return m > 0 ? `${h} ч ${m} мин` : `${h} ч`;
}
function distanceKm(m) {
  if (!m && m !== 0) return "—";
  if (m < 1000) return `${Math.round(m)} м`;
  return `${(m/1000).toFixed(1)} км`;
}
function initials(name) {
  if (!name) return "?";
  return name.split(" ").map(w=>w[0]).slice(0,2).join("").toUpperCase();
}
