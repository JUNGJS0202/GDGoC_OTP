/*
 * 홈 화면 — MOCK 데이터로 카드를 채우고 펫 상호작용을 연결한다.
 * API가 생기면 loadHome()의 데이터 출처만 fetch로 바꾸면 된다.
 */
(function () {
  const $ = (id) => document.getElementById(id);

  function loadHome() {
    return window.MOCK;
  }

  // ── 친밀도: 쓰다듬을 때마다 +1, 10마다 레벨업 (브라우저에만 저장) ──
  const BOND_KEY = "otp.bond";
  function readBond() {
    try { return Number(localStorage.getItem(BOND_KEY)) || 24; } catch { return 24; }
  }
  function saveBond(v) {
    try { localStorage.setItem(BOND_KEY, String(v)); } catch { /* 저장 불가 환경 무시 */ }
  }
  function renderBond(v) {
    $("bondLv").textContent = "Lv." + (Math.floor(v / 10) + 1);
    $("bondFill").style.width = (v % 10) * 10 + "%";
  }

  // ── 말풍선 ──
  function say(text) {
    const b = $("petBubble");
    b.classList.add("is-changing");
    setTimeout(() => {
      b.textContent = text;
      b.classList.remove("is-changing");
    }, 180);
  }

  function render(data) {
    const { generation, grades, pet, user } = data;
    const concepts = [...generation.concepts].sort((a, b) => a.order - b.order);
    const gradeOf = Object.fromEntries(grades.map((g) => [g.concept_id, g]));

    // StatCard: 평균 이해도 (채점한 개념 기준), 통과한 개념 수
    const avg = grades.length ? grades.reduce((s, g) => s + g.score, 0) / grades.length : 0;
    const passed = concepts.filter((c) => gradeOf[c.concept_id]?.passed).length;
    $("statScore").textContent = Math.round(avg * 100);
    $("statDone").textContent = passed;
    $("statTotal").textContent = "/ " + concepts.length;

    // AssignmentCard
    $("asgTitle").textContent = generation.artifact_id;
    $("asgMeta").textContent = concepts.map((c) => c.title).join(" · ");
    $("asgConcepts").innerHTML = concepts
      .map((c) => {
        const g = gradeOf[c.concept_id];
        const cls = g?.passed ? "is-pass" : g ? "is-try" : "";
        return `<span class="seg ${cls}" title="${c.title}"></span>`;
      })
      .join("");
    const allDone = passed === concepts.length;
    $("asgStatus").textContent = allDone ? "완료" : "진행 중";
    $("heroStatus").textContent = allDone ? "모두 통과" : "학습 중";

    // ExplainCTA: 아직 통과 못 한 첫 개념의 설명 요청
    const next = concepts.find((c) => !gradeOf[c.concept_id]?.passed);
    $("ctaPrompt").textContent = next
      ? `“${next.explain_task.prompt}”`
      : "모든 개념을 통과했어요!";

    // PetCard
    $("petName").textContent = pet.name;
    const nextGrade = next && gradeOf[next.concept_id];
    const greeting = nextGrade?.follow_up
      ? nextGrade.follow_up
      : next
        ? `${user.name}, 오늘은 ${next.title} 같이 볼래?`
        : "다 통과했어! 최고야 🎉";
    $("petBubble").textContent = greeting;

    const lines = [
      "헤헤, 간지러워!",
      "설명 들을 준비 됐어!",
      `${next ? next.title : "복습"} 나한테 알려줘~`,
      "같이 하면 금방이야!",
      greeting,
    ];
    let bond = readBond();
    renderBond(bond);

    Pet.mount($("pet"), {
      onPet() {
        bond += 1;
        saveBond(bond);
        renderBond(bond);
        say(lines[Math.floor(Math.random() * lines.length)]);
      },
    });
  }

  // 탭바: 지금은 홈만 동작, 나머지는 선택 표시만
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => {
        t.classList.toggle("is-active", t === tab);
        t.toggleAttribute("aria-current", t === tab);
      });
    });
  });

  render(loadHome());
})();
