/*
 * 로그인 · 회원가입 — POST /api/auth/login, /api/auth/signup (backend/app/auth.py)
 *   로그인 전에는 어느 주소로 들어와도 여기로 온다 (app.js). 성공하면 App.signedIn 이 가려던 화면으로 보낸다.
 *   가입하면 바로 로그인되고, 학습메이트(pet_id)가 아직 없어서 고르기 화면(#/mate)으로 간다.
 *
 *   입력칸마다 아래에 한 줄 (.field-msg): 가입 모드에서는 규칙 안내(회색), 문제가 있으면 그 칸만 빨간 테두리 + 빨간 문구.
 *   규칙 문구는 서버(auth.username_problem · password_problem)와 같고, 최종 판단은 서버가 한다.
 *   서버 오류에 field(username | password)가 있으면 그 칸에, 없으면(한도 · 네트워크) 폼 아래에 보여 준다.
 */
(function () {
  const { h, icon } = UI;
  const PW_MIN = 8, PW_MAX = 128;

  // 규칙마다 다른 문구 — backend auth.username_problem · password_problem 과 같은 문장 (mock.js 도)
  const nameProblem = (n) => !n ? "아이디를 입력해 주세요."
    : !/^[a-z0-9_.-]*$/.test(n) ? "영문 소문자, 숫자, _ . - 만 쓸 수 있어요."
    : n.length < 3 || n.length > 32 ? "아이디는 3~32자로 입력해 주세요." : "";
  const pwProblem = (p) => !p ? "비밀번호를 입력해 주세요."
    : p.length < PW_MIN ? `비밀번호는 ${PW_MIN}자 이상 입력해 주세요.`
    : p.length > PW_MAX ? `비밀번호는 ${PW_MAX}자 이하로 입력해 주세요.` : "";

  // 가입할 때 입력칸 아래 안내 (짧게, 명사로 끝냄)
  const HINT = {
    username: "3~32자 · 영문 소문자, 숫자, _ . -",
    password: `${PW_MIN}자 이상`,
    password2: "",
  };

  window.Views.login = function (root) {
    let mode = "login";

    const face = h("div.pet.auth__pet");
    Pet.mount(face, { kind: "pet1" });

    const segLogin = h("button.seg-btn.is-on", { type: "button", "aria-pressed": "true" }, "로그인");
    const segSignup = h("button.seg-btn", { type: "button", "aria-pressed": "false" }, "회원가입");

    const user = h("input.field.field--line", { id: "authUser", name: "username", autocomplete: "username", autocapitalize: "none", maxLength: 32, required: true, placeholder: "아이디" });
    user.spellcheck = false; // h()는 false 값을 건너뛰어서 따로
    const pw = h("input.field.field--line", { id: "authPw", name: "password", type: "password", autocomplete: "current-password", maxLength: PW_MAX, required: true, placeholder: "비밀번호" });
    const pw2 = h("input.field.field--line", { id: "authPw2", name: "password2", type: "password", autocomplete: "new-password", maxLength: PW_MAX, placeholder: "비밀번호 한 번 더" });

    /** 입력칸 + 아래 한 줄(안내 · 오류) */
    function row(name, input, label) {
      const msg = h("p.field-msg", { id: input.id + "Msg", "aria-live": "polite" });
      input.setAttribute("aria-describedby", msg.id);
      const el = h("div.auth__row", h("label.sr-only", { for: input.id }, label), input, msg);
      const f = { name, input, msg, el };
      input.addEventListener("input", () => { if (msg.classList.contains("is-error")) hint(f); });
      return f;
    }
    const F = {
      username: row("username", user, "아이디"),
      password: row("password", pw, "비밀번호"),
      password2: row("password2", pw2, "비밀번호 확인"),
    };
    F.password2.el.hidden = true;

    /** 안내로 되돌림 (가입 모드에서만 보임) */
    function hint(f) {
      f.msg.classList.remove("is-error");
      f.msg.textContent = mode === "signup" ? HINT[f.name] : "";
      UI.invalid(f.input, false);
    }
    /** 이 칸에 오류: 빨간 테두리 + 빨간 문구 */
    function fail(f, text) {
      f.msg.textContent = text;
      f.msg.classList.add("is-error");
      UI.invalid(f.input);
    }

    const msg = h("p.auth__msg", { role: "alert" }); // 칸에 속하지 않는 오류 (한도 · 네트워크)
    const submit = h("button.btn.btn--primary.btn--block", { type: "submit" }, "로그인", icon("arrow", 20));

    const title = h("h1", "다시 만나서 반가워요");
    const sub = h("p", "설명하면서 배우는 과제 학습, 이어서 해 볼까요?");

    const setMode = (m) => {
      mode = m;
      const up = m === "signup";
      segLogin.classList.toggle("is-on", !up);
      segSignup.classList.toggle("is-on", up);
      segLogin.setAttribute("aria-pressed", String(!up));
      segSignup.setAttribute("aria-pressed", String(up));
      F.password2.el.hidden = !up;
      pw2.required = up;
      pw.autocomplete = up ? "new-password" : "current-password";
      title.textContent = up ? "처음 오셨군요!" : "다시 만나서 반가워요";
      sub.textContent = up ? "아이디만 만들면 바로 시작할 수 있어요." : "설명하면서 배우는 과제 학습, 이어서 해 볼까요?";
      submit.replaceChildren(up ? "가입하고 시작하기" : "로그인", icon("arrow", 20));
      Object.values(F).forEach(hint);
      msg.textContent = "";
    };
    segLogin.onclick = () => setMode("login");
    segSignup.onclick = () => setMode("signup");

    /** 보내기 전 확인 → [[칸, 문구], …] (문제 있는 칸 전부) */
    function precheck(name, p) {
      if (mode !== "signup") {
        return [!name && [F.username, "아이디를 입력해 주세요."], !p && [F.password, "비밀번호를 입력해 주세요."]].filter(Boolean);
      }
      const out = [];
      const n = nameProblem(name);
      if (n) out.push([F.username, n]);
      const pp = pwProblem(p);
      if (pp) out.push([F.password, pp]);
      else if (!pw2.value) out.push([F.password2, "비밀번호를 한 번 더 입력해 주세요."]);
      else if (p !== pw2.value) out.push([F.password2, "비밀번호가 일치하지 않아요."]);
      return out;
    }

    // 가입 모드: 칸을 벗어날 때 미리 알려 줌 (빈 칸은 아직 쓰는 중일 수 있어 넘어감)
    user.addEventListener("blur", () => {
      const name = user.value.trim().toLowerCase();
      if (mode === "signup" && name && nameProblem(name)) fail(F.username, nameProblem(name));
    });
    pw.addEventListener("blur", () => {
      if (mode === "signup" && pw.value && pwProblem(pw.value)) fail(F.password, pwProblem(pw.value));
    });
    pw2.addEventListener("blur", () => {
      if (mode === "signup" && pw2.value && pw.value && pw2.value !== pw.value) fail(F.password2, "비밀번호가 일치하지 않아요.");
    });

    const form = h("form.auth__form", { novalidate: true },
      F.username.el, F.password.el, F.password2.el, msg, submit);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const name = user.value.trim().toLowerCase();
      const p = pw.value;
      Object.values(F).forEach(hint);
      msg.textContent = "";
      const bad = precheck(name, p);
      if (bad.length) {
        bad.forEach(([f, t]) => fail(f, t));
        bad[0][0].input.focus();
        return;
      }
      await UI.busy(submit, mode === "signup" ? "가입하는 중…" : "로그인하는 중…", async () => {
        try {
          const u = mode === "signup" ? await API.auth.signup(name, p) : await API.auth.login(name, p);
          pw.value = pw2.value = "";
          App.signedIn(u);
        } catch (err) {
          const f = F[err.field];
          if (!f) { msg.textContent = err.message; return; }
          fail(f, err.message);
          if (err.code === "E_LOGIN_FAILED") { UI.invalid(user); pw.value = ""; } // 아이디 · 비밀번호 중 무엇이 틀렸는지는 알려 주지 않는다
          f.input.focus();
        }
      });
    });

    const demo = API.MOCK ? h("button.btn.btn--ghost.btn--block", { type: "button" },
      icon("sparkle", 18), "예시 과제로 체험하기") : null;
    if (demo) demo.onclick = () => UI.busy(demo, "예시 과제 여는 중…", async () => {
      try {
        const u = await API.auth.login("demo", "demo1234");
        App.signedIn(u, "#/job/demo00000001");
      } catch (e) { UI.showError(e); }
    });

    UI.put(root, h("section.auth",
      h("div.auth__hero", face, h("div.page-head.auth__head", title, sub)),
      h("div.card.auth__card",
        h("div.seg-switch", segLogin, segSignup),
        form,
        demo ? h("div.auth__preview", demo, h("p.auth__demo", "미리보기에서는 예시 과제와 모의 채점을 체험할 수 있어요.")) : null)));
    setTimeout(() => user.focus(), 50);
  };
})();
