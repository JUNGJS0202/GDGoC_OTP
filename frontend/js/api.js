/*
 * API 클라이언트 — backend/app/main.py · auth.py 의 /api/* 를 부른다. 응답 모양은 backend/README.md "API" 참고.
 *
 *   API.auth.me/login/signup/logout/setPet   로그인 (httpOnly 쿠키 otp_session, JS는 못 읽고 fetch가 알아서 붙인다)
 *   API.jobs.*, API.concept.*                 각 엔드포인트 (로그인 필수, 내 과제만 보인다)
 *   API.progress(), API.shop.*                포인트 · 출석 · 뱃지 · 친밀도 / 상점 (계정별, js/progress.js가 쓴다)
 *   API.event(type, …)                        화면 이벤트 기록 (로그인했을 때만, 실패해도 무시)
 *   API.onAuthRequired = fn                   로그인한 채로 쓰다가 401 E_AUTH_REQUIRED(세션 만료 등)를 받으면 불린다 (app.js)
 *
 * 서버 없이 보기: file:// 로 열거나 주소에 ?mock=1 을 붙이면 mock.js 의 가짜 서버(window.MockServer)를 쓴다.
 * 오류는 ApiError {status, code, message, field} 로 던진다. message는 서버가 준 한국어 안내,
 * field는 문제가 된 입력칸 이름 (username · password · file · code · instructions · text …, 없으면 null).
 */
(function () {
  const params = new URLSearchParams(location.search);
  const MOCK = location.protocol === "file:" || params.get("mock") === "1";

  class ApiError extends Error {
    constructor(status, code, message, field) {
      super(message || "요청에 실패했어요.");
      this.status = status;
      this.code = code || "E_UNKNOWN";
      this.field = field || null;
    }
  }

  let authed = false; // 로그인 확인이 끝났는지. 로그인 전 401은 정상이라 onAuthRequired를 부르지 않는다

  async function send(method, path, body) {
    if (MOCK) return window.MockServer.handle(method, path, body);
    const init = { method, headers: {}, credentials: "same-origin" };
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
      // 서버 앞단(프록시)이 JSON이 아닌 오류를 줄 때: 413 = 요청이 너무 큼, 502~504 = 서버가 잠시 응답 없음
      const fallback = res.status === 413 ? "파일이 너무 커요."
        : res.status >= 502 && res.status <= 504 ? "서버가 잠시 응답하지 않아요. 조금 뒤 다시 시도해 주세요."
        : `요청에 실패했어요 (${res.status})`;
      throw new ApiError(res.status, e && e.code, e ? e.message : fallback, e && e.field);
    }
    return data;
  }

  async function request(method, path, body) {
    try {
      return await send(method, path, body);
    } catch (e) {
      if (e.code === "E_AUTH_REQUIRED" && authed) {
        authed = false;
        if (API.onAuthRequired) API.onAuthRequired();
      }
      throw e;
    }
  }

  const get = (p) => request("GET", p);
  const post = (p, b) => request("POST", p, b === undefined ? {} : b);
  const enc = encodeURIComponent;
  const signedIn = (u) => { authed = true; return u; };

  const API = {
    MOCK,
    ApiError,
    onAuthRequired: null,

    // ── 로그인 · 사용자 {user_id, username, pet_id, pet_enabled} ──
    // pet_id: null = 아직 안 고름(선택 화면), "pet1"~"pet4" = 고른 학습메이트 (오티 · 실피 · 포포 · 복치), "none" = 학습메이트 없이
    auth: {
      /** 지금 로그인한 사용자. 로그인 전이면 null (401을 오류로 보지 않는다) */
      async me() {
        try { return signedIn(await send("GET", "/api/auth/me")); } catch (e) {
          if (e.code === "E_AUTH_REQUIRED") { authed = false; return null; }
          throw e;
        }
      },
      login: async (username, password) => signedIn(await send("POST", "/api/auth/login", { username, password })),
      signup: async (username, password) => signedIn(await send("POST", "/api/auth/signup", { username, password })),
      async logout() {
        authed = false;
        await send("POST", "/api/auth/logout", {}).catch(() => {});
      },
      setPet: (petId) => request("PATCH", "/api/auth/me", { pet_id: petId }),
      /** 비밀번호 재설정 (프로필). 오류 field: current_password | new_password */
      changePassword: (current, next) => request("POST", "/api/auth/password", { current_password: current, new_password: next }),
    },

    health: () => get("/api/health"),

    /** 포인트 · 정지권 · 스트릭 · 잔디(최근 days일) · 뱃지 · 친밀도 · 가진 상품 (backend progress.snapshot) */
    progress: (days = 400) => get(`/api/progress?days=${days}`),
    /** 상점. 바꾸는 요청은 모두 GET /api/shop과 같은 모양을 돌려준다. 못 사면 409 (message = 이유) */
    shop: {
      get: () => get("/api/shop"),
      buy: (itemId) => post("/api/shop/buy", { item_id: itemId }),
      equip: (itemId, on = true) => post("/api/shop/equip", { item_id: itemId, on }),
      avatar: (itemId) => post("/api/shop/avatar", { item_id: itemId }),
    },

    event(type, extra = {}) {
      if (!authed) return;
      request("POST", "/api/events", { type, ...extra }).catch(() => {});
    },

    jobs: {
      list: () => get("/api/jobs"),
      get: (id) => get(`/api/jobs/${enc(id)}`),
      source: (id) => get(`/api/jobs/${enc(id)}/source`),
      results: (id) => get(`/api/jobs/${enc(id)}/results`),
      retry: (id) => post(`/api/jobs/${enc(id)}/retry`),
      remove: (id) => request("DELETE", `/api/jobs/${enc(id)}`),
      /** {file?: File, code?: string, filename?, goal, scope, instructions?} → {job_id}. 하루 한도를 넘으면 429 E_QUOTA */
      create({ file, code, filename, goal, scope, instructions }) {
        const fd = new FormData();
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
      get: (id, cid) => get(`/api/jobs/${enc(id)}/concepts/${enc(cid)}`),
      hint: (id, cid) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/hint`),
      ask: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/ask`, { text }),
      explain: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/explain`, { text }),
      followup: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/followup`, { text }),
      check: (id, cid, text) => post(`/api/jobs/${enc(id)}/concepts/${enc(cid)}/check`, { text }),
    },
  };

  window.API = API;
})();
