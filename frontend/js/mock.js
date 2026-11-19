/*
 * 가짜 데이터 — 백엔드 API가 생기기 전까지 홈 화면을 채운다.
 * 필드 이름은 schemas/models.py 를 따른다.
 *   generation : ③ GenerationResult (필요한 필드만)
 *   grades     : ④ GradeResult 목록 (개념별 최신 결과)
 */
window.MOCK = {
  user: { name: "민지" },

  pet: { name: "오티" },

  generation: {
    artifact_id: "hw1_fact.py",
    schema_version: "0.1.0",
    concepts: [
      {
        concept_id: "k1",
        order: 1,
        title: "종료 조건",
        summary: "n이 0이면 1을 돌려주고 멈춘다",
        explain_task: { prompt: "fact(0)은 왜 바로 1을 돌려줄까?" },
      },
      {
        concept_id: "k2",
        order: 2,
        title: "재귀 호출",
        summary: "함수가 자기 자신을 더 작은 입력으로 부른다",
        explain_task: { prompt: "fact(3)이 어떻게 끝나는지 설명해 줄래?" },
      },
      {
        concept_id: "k3",
        order: 3,
        title: "호출 스택",
        summary: "호출이 쌓였다가 거꾸로 풀리며 값을 곱한다",
        explain_task: { prompt: "fact(3)을 부르면 스택이 어떻게 쌓이고 풀릴까?" },
      },
    ],
  },

  grades: [
    {
      concept_id: "k1",
      attempt: 1,
      score: 0.92,
      passed: true,
      follow_up: null,
      feedback: "종료 조건을 정확히 짚었어!",
    },
    {
      concept_id: "k2",
      attempt: 2,
      score: 0.6,
      passed: false,
      follow_up: "그럼 최종 값은 몇이야?",
      feedback: "재귀 호출은 잘 설명했는데, 결과값이 빠졌어.",
    },
  ],
};
