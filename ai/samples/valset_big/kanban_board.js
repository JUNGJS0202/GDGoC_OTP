/**
 * 웹 프로그래밍 과제 2: 칸반 보드 (프레임워크 없이 DOM API만)
 *
 * index.html 에는 <div id="app"></div> 하나만 있습니다. 아래 구조를 모두 이 스크립트가 만듭니다.
 *
 *   div#app
 *   ├─ header.kb-toolbar
 *   │   ├─ input.kb-search[type=search]        제목·태그 검색 (입력할 때마다 필터)
 *   │   ├─ select.kb-filter-tag                 태그 필터 ("" = 전체)
 *   │   └─ button.kb-add                        새 카드 (모달 열기)
 *   ├─ main.kb-board
 *   │   └─ section.kb-column[data-status=todo|doing|done]   (열 3개)
 *   │       ├─ h2.kb-column__title             "할 일 (3)"처럼 제목과 보이는 카드 수
 *   │       └─ ul.kb-column__list              드롭 대상
 *   │           └─ li.kb-card[draggable=true][data-id]
 *   │               ├─ h3.kb-card__title
 *   │               ├─ div.kb-card__tags > span.kb-tag (태그마다)
 *   │               ├─ time.kb-card__due       마감일 (지났으면 .is-overdue)
 *   │               └─ div.kb-card__actions > button[data-action=edit|delete]
 *   └─ div.kb-modal[hidden]  (role=dialog)
 *       └─ form.kb-form
 *           ├─ input[name=title] (필수, 1~60자)
 *           ├─ input[name=tags]  (쉼표로 구분, 공백 제거, 중복 제거, 최대 5개)
 *           ├─ input[name=due][type=date]
 *           ├─ p.kb-form__error  (검증 오류 문구)
 *           └─ button[type=submit] / button.kb-cancel
 *
 * 상태는 store 하나에만 두고, 화면은 언제나 render()로 store에서 다시 그립니다 (DOM을 상태로 쓰지 않기).
 * innerHTML 에 사용자 입력을 넣지 마세요 (XSS). textContent 를 쓰세요.
 */

'use strict';

const STATUSES = [
  { id: 'todo', label: '할 일' },
  { id: 'doing', label: '진행 중' },
  { id: 'done', label: '완료' },
];
const STORAGE_KEY = 'kanban.v1';

// ------------------------------------------------------------------ 상태 (store)

const store = {
  cards: [],          // { id, title, tags: string[], due: 'YYYY-MM-DD' | '', status, order }
  query: '',
  tag: '',
  editingId: null,    // 모달에서 수정 중인 카드 id (새 카드면 null)
  listeners: [],

  subscribe(fn) {
    this.listeners.push(fn);
  },

  /** 상태를 바꾸고 구독자(render, save)를 부른다. (이미 구현됨) */
  update(patch) {
    Object.assign(this, patch);
    for (const fn of this.listeners) fn(this);
  },
};

let nextId = 1;

/** 저장된 보드를 불러온다. 형식이 깨졌으면 빈 보드. (이미 구현됨) */
function load() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    const data = raw ? JSON.parse(raw) : null;
    if (data && Array.isArray(data.cards)) {
      nextId = Math.max(0, ...data.cards.map((c) => c.id)) + 1;
      return data.cards;
    }
  } catch (e) {
    console.warn('저장된 보드를 읽지 못함', e);
  }
  return [];
}

function save(state) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ cards: state.cards }));
  } catch (e) {
    /* 저장 공간이 없거나 막힘: 무시 */
  }
}

// ------------------------------------------------------------------ 순수 함수 (DOM 없음, 단위 테스트 대상)

/**
 * "a, b ,a,,c" -> ["a", "b", "c"] : 공백 제거, 빈 값 제거, 중복 제거(처음 순서 유지), 최대 5개, 소문자.
 */
function parseTags(text) {
  // TODO
  return [];
}

/**
 * 폼 값 검증. 문제가 없으면 null, 있으면 사용자에게 보여 줄 한국어 문구.
 *  - 제목: 앞뒤 공백 제거 후 1~60자
 *  - 마감일: 비어 있거나 YYYY-MM-DD 형식의 실제 날짜 (2월 30일 같은 날짜는 오류)
 */
function validateForm({ title, due }) {
  // TODO: 구현하세요
  return null;
}

/** 검색어(제목·태그, 대소문자 무시)와 태그 필터에 맞는 카드만. 원본 배열은 바꾸지 않는다. */
const visibleCards = (cards, query, tag) => {
  throw new Error('Not implemented');
};

/**
 * moveCard: id 카드를 status 열의 index 위치로 옮긴 새 cards 배열을 돌려준다 (불변 갱신).
 *  - 같은 열 안에서의 이동도 처리한다.
 *  - 각 열의 order 는 0부터 연속된 값으로 다시 매긴다.
 */
function moveCard(cards, id, status, index) {
  /* ===================== START OF YOUR CODE ===================== */
  return cards;
  /* ====================== END OF YOUR CODE ====================== */
}

/** 마감일이 오늘(today: 'YYYY-MM-DD')보다 앞서고 완료되지 않았으면 true. (이미 구현됨) */
function isOverdue(card, today) {
  return Boolean(card.due) && card.status !== 'done' && card.due < today;
}

// ------------------------------------------------------------------ DOM 도우미

/** el('li', { class: 'kb-card', dataset: { id: 3 }, draggable: true }, child...) (이미 구현됨) */
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === 'class') node.className = v;
    else if (k === 'dataset') Object.assign(node.dataset, v);
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? '' : v);
  }
  for (const c of children.flat()) {
    if (c == null || c === false) continue;
    node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return node;
}

const today = () => new Date().toISOString().slice(0, 10);

// ------------------------------------------------------------------ 화면 그리기

/**
 * renderCard: 위 구조의 li.kb-card 하나를 만든다.
 *  - 제목·태그는 textContent 로 (사용자 입력)
 *  - 마감일이 있으면 time 요소 (datetime 속성 = 날짜), 지났으면 .is-overdue
 *  - dragstart 에서 dataTransfer 에 카드 id 를 'text/plain' 으로 넣고 .is-dragging 을 붙인다. dragend 에서 뗀다.
 */
function renderCard(card) {
  // TODO
}

/**
 * renderColumn: section.kb-column 하나. 제목에는 보이는 카드 수를 붙인다.
 *  - ul 에 dragover(preventDefault + .is-over), dragleave(.is-over 제거), drop 처리를 단다.
 *  - drop: 놓은 위치의 index 는 마우스 y 좌표보다 아래에 있는 첫 카드의 위치 (없으면 맨 끝).
 *    dropIndex() 를 쓰고, store.update({ cards: moveCard(...) }) 로 반영한다.
 */
function renderColumn(status, cards) {
  // TODO: 구현하세요
}

/** ul 안에서 y 좌표에 해당하는 끼워 넣을 위치 (이미 구현됨) */
function dropIndex(list, y) {
  const items = [...list.querySelectorAll('.kb-card:not(.is-dragging)')];
  const i = items.findIndex((li) => {
    const r = li.getBoundingClientRect();
    return y < r.top + r.height / 2;
  });
  return i === -1 ? items.length : i;
}

/** 툴바: 검색 입력과 태그 필터, 새 카드 버튼. 태그 목록은 모든 카드의 태그를 정렬해 만든다. */
function renderToolbar(state) {
  const tags = [...new Set(state.cards.flatMap((c) => c.tags))].sort();
  return el('header', { class: 'kb-toolbar' },
    el('input', { class: 'kb-search', type: 'search', placeholder: '검색', value: state.query,
      oninput: (e) => store.update({ query: e.target.value }) }),
    el('select', { class: 'kb-filter-tag', onchange: (e) => store.update({ tag: e.target.value }) },
      el('option', { value: '' }, '모든 태그'),
      tags.map((t) => el('option', { value: t, selected: t === state.tag }, t))),
    el('button', { class: 'kb-add', type: 'button', onclick: () => openModal(null) }, '+ 새 카드'));
}

/**
 * render: #app 을 store 상태로 다시 그린다.
 *  - 검색 입력에 포커스가 있었다면, 다시 그린 뒤 포커스와 커서 위치를 되살린다 (입력 중 끊김 방지).
 */
function render(state) {
  /* ===================== START OF YOUR CODE ===================== */

  /* ====================== END OF YOUR CODE ====================== */
}

// ------------------------------------------------------------------ 모달 (추가·수정)

/**
 * openModal(id): id 가 null 이면 빈 폼, 아니면 그 카드 값으로 채운 폼을 연다.
 *  - 모달의 hidden 을 끄고, 제목 입력에 포커스, Esc 로 닫기, 바깥(배경) 클릭으로 닫기.
 *  - 닫을 때 원래 포커스가 있던 요소로 포커스를 돌려준다 (접근성).
 */
function openModal(id) {
  // TODO
}

function closeModal() {
  // TODO
}

/**
 * submitForm: 폼 제출. validateForm 이 문구를 돌려주면 .kb-form__error 에 보여 주고 끝.
 * 새 카드면 todo 열 맨 끝에 추가, 수정이면 그 카드만 바꾼다 (불변 갱신). 성공하면 모달을 닫는다.
 */
function submitForm(event) {
  event.preventDefault();
  // TODO: 구현하세요
}

/** 카드의 수정·삭제 버튼 (이벤트 위임: #app 에 한 번만 단다). 삭제는 confirm() 으로 묻는다. */
function onBoardClick(event) {
  // TODO
}

// ------------------------------------------------------------------ 시작

function init() {
  store.cards = load();
  store.subscribe(render);
  store.subscribe(save);
  document.getElementById('app').addEventListener('click', onBoardClick);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'n' && !e.target.closest('input, textarea, select')) openModal(null);
  });
  render(store);
}

if (typeof document !== 'undefined') {
  document.addEventListener('DOMContentLoaded', init);
}

// 단위 테스트용 (node에서 순수 함수만)
if (typeof module !== 'undefined') {
  module.exports = { parseTags, validateForm, visibleCards, moveCard, isOverdue };
}
