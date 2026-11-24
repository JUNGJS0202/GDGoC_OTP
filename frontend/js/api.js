/*
 * API 클라이언트 — backend/app/main.py 의 /api/* 를 부른다. 응답 모양은 backend/README.md "API" 참고.
 *
 *   API.session()            세션 (localStorage otp.session) 확인·생성, {session_id, pet_enabled}
 *   API.jobs.*, API.concept.* 각 엔드포인트
 *   API.event(type, …)        화면 이벤트 기록 (실패해도 무시)
 *
 * 서버 없이 보기: file:// 로 열거나 주소에 ?mock=1 을 붙이면 mock.js 의 가짜 서버(window.MockServer)를 쓴다.
 * 오류는 ApiError {status, code, message} 로 던진다. message는 서버가 준 한국어 안내.
 */
(function () {
  const params = new URLSearchParams(location.search);
  const MOCK = location.protocol === "file:" || params.get("mock") === "1";
  const SESSION_KEY = "otp.session";

  class ApiError extends Error {
    constructor(status, code, message) {
      super(message || "요청에 실패했어요.");
      this.status = status;
      this.code = code || "E_UNKNOWN";
    }
  }

  async function request(method, path, body) {
    if (MOCK) return window.MockServer.handle(method, path, body);
    const init = { method, headers: {} };
    if (body instanceof FormData) init.body = body;
    else if (body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(path, init);
    } catch {
      throw new ApiError(0, "E_NETWORK", "서버에 연결하지 못했어요. 인터넷 연결을 확인해 주세요.");
    }
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      const e = data && data.error;
      throw new ApiError(res.status, e && e.code, e ? e.message : `요청에 실패했어요 (${res.status})`);
    }
    return data;
  }

  const get = (p) => request("GET", p);
  const post = (p, b) => request("POST", p, b === undefined ? {} : b);
  const qs = (o) => {
    const s = new URLSearchParams(Object.entries(o).filter(([, v]) => v != null)).toString();
    return s ? "?" + s : "";
  };
  const enc = encodeURIComponent;

  // ── 세션: 한 브라우저 = 한 세션. ?pet=on|off 면 새 세션을 그 값으로 강제 (펫 A/B 확인용) ──
  let session = null;
  function readSession() {
    try { return JSON.parse(localStorage.getItem(SESSION_KEY)); } catch { return null; }
  }
  function writeSession(s) {
    try { localStorage.setItem(SESSION_KEY, JSON.stringify(s)); } catch { /* 저장 불가 환경 */ }
  }
  async function newSession(pet) {
    const s = await post("/api/sessions", pet ? { pet } : {});
    writeSession(s);
    return s;
  }
  async function ensureSession() {
    if (session) return session;
    const forced = params.get("pet");
    const saved = readSession();
    if (forced === "on" || forced === "off") {
      if (!saved || saved.pet_enabled !== (forced === "on")) {
        session = await newSession(forced);
        return session;
      }
    }
    if (saved && saved.session_id) {
      try {
        session = await get(`/api/sessions/${enc(saved.session_id)}`);
        writeSession(session);
        return session;
      } catch (e) {
        if (e.status !== 404) throw e; // DB 초기화 등으로 세션이 사라졌을 때만 새로 만든다
      }
    }
    session = await newSession();
    return session;
  }
  const sid = () => (session ? session.session_id : null);

  const API = {
    MOCK,
    ApiError,
    session: ensureSession,
    sid,
    async resetSession(pet) {
      session = await newSession(pet);
      return session;
    },

    health: () => get("/api/health"),

    event(type, extra = {}) {
      const body = { type, session_id: sid(), ...extra };
      request("POST", "/api/events", body).catch(() => {});
    },

    jobs: {
      list: () => get(`/api/jobs${qs({ session_id: sid() })}`),
      get: (id) => get(`/api/jobs/${enc(id)}`),
      source: (id) => get(`/api/jobs/${enc(id)}/source`),
      results: (id) => get(`/api/jobs/${enc(id)}/results${qs({ session_id: sid() })}`),
      retry: (id) => post(`/api/jobs/${enc(id)}/retry`),
      remove: (id) => request("DELETE", `/api/jobs/${enc(id)}`),
      /** {file?: File, code?: string, filename?, goal, scope, instructions?} → {job_id} */
      create({ file, code, filename, goal, scope, instructions }) {
        const fd = new FormData();
        if (sid()) fd.append("session_id", sid());
        if (file) fd.append("file", file, file.name);
        else {
          fd.append("code", code || "");
          if (filename) fd.append("filename", filename);
        }
        fd.append("goal", goal);
        fd.append("scope", scope);
        if (instructions) fd.append("instructions", instructions);
        return request("POST", "/api/jobs", fd);
      },
    },

    concept: {
      get: (id, cid) => get(`/api/jobs/${enc(id)}/concepts/${enc(cid)}${qs({ session_id: sid() })}`),
      hint: (id, cid) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/hint`, { session_id: sid() }),
      ask: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/ask`, { text, session_id: sid() }),
      explain: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/explain`, { text, session_id: sid() }),
      followup: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/followup`, { text, session_id: sid() }),
      check: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/check`, { text, session_id: sid() }),
    },
  };

  window.API = API;
})();
