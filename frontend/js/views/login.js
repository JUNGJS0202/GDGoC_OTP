/*
 * 로그인 · 회원가입 — POST /api/auth/login, /api/auth/signup (backend/app/auth.py)
 *   로그인 전에는 어느 주소로 들어와도 여기로 온다 (app.js). 성공하면 App.signedIn 이 가려던 화면으로 보낸다.
 *   가입하면 바로 로그인되고, 학습메이트(pet_id)가 아직 없어서 고르기 화면(#/mate)으로 간다.
 *   아이디 · 비밀번호 규칙은 서버와 같게 먼저 알려 주고, 최종 판단은 서버가 한다 (오류 메시지를 그대로 보여 줌).
 */
(function () {
  const { h, icon } = UI;
  const USERNAME_RE = /^[a-z0-9_.-]{3,32}$/; // backend auth.USERNAME_RE (소문자로 바꿔서 검사)
  const PW_MIN = 8, PW_MAX = 128;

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
    const pw2Row = h("label.auth__row", { hidden: true }, h("span.sr-only", "비밀번호 확인"), pw2);
    const rule = h("p.auth__rule", { hidden: true }, "아이디는 영문 소문자 · 숫자 · _ . - 로 3~32자, 비밀번호는 8자 이상이에요.");
    const msg = h("p.auth__msg", { role: "alert" });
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
      pw2Row.hidden = !up;
      pw2.required = up;
      rule.hidden = !up;
      pw.autocomplete = up ? "new-password" : "current-password";
      title.textContent = up ? "처음 오셨군요!" : "다시 만나서 반가워요";
      sub.textContent = up ? "아이디만 만들면 바로 시작할 수 있어요." : "설명하면서 배우는 과제 학습, 이어서 해 볼까요?";
      submit.replaceChildren(up ? "가입하고 시작하기" : "로그인", icon("arrow", 20));
      msg.textContent = "";
    };
    segLogin.onclick = () => setMode("login");
    segSignup.onclick = () => setMode("signup");

    /** 가입 전 미리 확인. 문제가 있으면 안내 문장 */
    function precheck(name, p) {
      if (mode !== "signup") return name && p ? "" : "아이디와 비밀번호를 입력해 주세요.";
      if (!USERNAME_RE.test(name)) return "아이디는 영문 소문자 · 숫자 · _ . - 로 3~32자예요.";
      if (p.length < PW_MIN) return `비밀번호는 ${PW_MIN}자 이상이에요.`;
      if (p !== pw2.value) return "두 비밀번호가 달라요.";
      return "";
    }

    const form = h("form.auth__form", { novalidate: true },
      h("label.auth__row", h("span.sr-only", "아이디"), user),
      h("label.auth__row", h("span.sr-only", "비밀번호"), pw),
      pw2Row, rule, msg, submit);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const name = user.value.trim().toLowerCase();
      const p = pw.value;
      const bad = precheck(name, p);
      if (bad) { msg.textContent = bad; return; }
      msg.textContent = "";
      await UI.busy(submit, mode === "signup" ? "가입하는 중…" : "로그인하는 중…", async () => {
        try {
          const u = mode === "signup" ? await API.auth.signup(name, p) : await API.auth.login(name, p);
          pw.value = pw2.value = "";
          App.signedIn(u);
        } catch (err) {
          msg.textContent = err.message;
          if (err.code === "E_LOGIN_FAILED") { pw.value = ""; pw.focus(); }
          if (err.code === "E_USERNAME_TAKEN" || err.code === "E_BAD_USERNAME") user.focus();
        }
      });
    });

    UI.put(root, h("section.auth",
      h("div.auth__hero", face, h("div.page-head.auth__head", title, sub)),
      h("div.card.auth__card",
        h("div.seg-switch", segLogin, segSignup),
        form,
        API.MOCK ? h("p.auth__demo", icon("sparkle", 16), "미리보기 계정: ", h("code", "demo"), " / ", h("code", "demo1234")) : null)));
    setTimeout(() => user.focus(), 50);
  };
})();
