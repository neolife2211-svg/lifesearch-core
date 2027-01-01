"use strict";
const $ = (id) => document.getElementById(id);
let token = location.hash.slice(1) || sessionStorage.getItem("session");
if (location.hash) {
  history.replaceState(null, "", location.pathname);
  sessionStorage.setItem("session", token);
}
const strings = {
  title: ["Ask your memory", "Спросите у памяти"],
  new: ["+ Add note", "+ Запись"],
  search: ["Search", "Найти"],
  demo: ["Local demo · synthetic data", "Локальное демо · учебные данные"],
  library: ["Local library", "Личная библиотека"],
  intro: [
    "An older photo was uploaded on January 25. See why it didn't change the answer.",
    "Старое фото загрузили 25 января. Посмотрите, почему ответ не изменился.",
  ],
  caption: [
    "Explore your notes by event date and inspect the evidence.",
    "Ищите по дате события и проверяйте источники.",
  ],
  asof: ["As of", "На дату"],
  now: ["Today", "Сегодня"],
  past: ["Try Jan 15", "На 15 января"],
  passport: ["Find passport", "Где паспорт?"],
  keys: ["Where are my keys?", "Где мои ключи?"],
  travel: ["Where is my passport?", "Где мой паспорт?"],
  history: ["Event history", "История событий"],
  results: ["Related notes", "Похожие записи"],
  evidence: ["Source detail", "Первоисточник"],
  local: ["Local processing · No cloud model", "Обработка на этом компьютере"],
  event: ["Event date", "Дата события"],
  upload: ["Added", "Добавлено"],
  note: ["Note", "Запись"],
  file: ["Source", "Источник"],
  cancel: ["Cancel", "Отмена"],
  save: ["Save note", "Сохранить"],
  answered: ["Last known fact", "Последний подтверждённый факт"],
  unknown: ["Not enough evidence", "Недостаточно данных"],
  uncertain: ["Unconfirmed", "Нет подтверждения"],
  negative: ["Ruled out", "Есть только отрицание"],
  expired: ["Out of date", "Сведения устарели"],
  cancelled: ["Cancelled", "Отменено"],
  conflict: ["Conflicting sources", "Источники расходятся"],
  ambiguous: ["Which one?", "Уточните объект"],
  why: [
    "The latest dated event takes priority. An upload date alone cannot move an object.",
    "Выбрано последнее событие с известной датой. Дата загрузки сама по себе не меняет местонахождение.",
  ],
  other: [
    "Inspect the original notes before relying on this result.",
    "Проверьте исходные записи, прежде чем полагаться на результат.",
  ],
  confidence: ["Confidence score", "Оценка уверенности"],
  late: ["Added later", "Загружено позже"],
  empty: ["No matching sources", "Подходящих источников нет"],
  error: [
    "Check the local link, date or entry.",
    "Проверьте локальную ссылку, дату или запись.",
  ],
  prompt: ["Ask a question…", "Введите вопрос…"],
  theme: ["Switch theme", "Сменить тему"],
};
let lang = 0,
  info,
  version = 0;
const t = (k) => strings[k][lang];
const date = (iso) =>
  iso
    ? new Date(iso).toLocaleDateString(lang ? "ru-RU" : "en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
      })
    : "—";
function element(tag, text, cls) {
  const n = document.createElement(tag);
  n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
async function request(path, data) {
  const r = await fetch("/v1/" + path, {
    method: data ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!r.ok) throw Error(t("error"));
  return r.json();
}
function translate() {
  document.documentElement.lang = lang ? "ru" : "en";
  document
    .querySelectorAll("[data-t]")
    .forEach((n) => (n.textContent = t(n.dataset.t)));
  $("lang").textContent = lang ? "EN" : "RU";
  $("q").placeholder = t("prompt");
  $("theme").setAttribute("aria-label", t("theme"));
  $("mode").textContent = t(info.demo ? "demo" : "library");
  $("subtitle").textContent = t(info.demo ? "intro" : "caption");
  $("samples").hidden = !info.demo;
  $("new").hidden = !info.write;
}
function source(r, button) {
  document
    .querySelectorAll(".row")
    .forEach((n) => n.classList.toggle("selected", n === button));
  const box = $("source");
  box.replaceChildren();
  if (!r) {
    box.textContent = t("empty");
    return;
  }
  box.append(
    element("strong", r.source),
    element("blockquote", r.text),
    element("small", t("event") + " · " + date(r.event_at)),
    element("small", t("upload") + " · " + date(r.uploaded_at)),
  );
  if (r.status !== "confirmed")
    box.append(
      element("small", t(r.status === "obsolete" ? "expired" : r.status)),
    );
}
async function search() {
  const seq = ++version,
    question = $("q").value.trim(),
    at = $("at").value || null;
  if (!question) return;
  $("error").textContent = "";
  try {
    const { answer: a, hits } = await request("search", { question, at });
    const rows = a.subject
      ? await request(
          "history?" +
            new URLSearchParams({ subject: a.subject, ...(at ? { at } : {}) }),
        )
      : [];
    if (seq !== version) return;
    $("results").hidden = false;
    $("status").textContent = t(a.status);
    $("value").textContent = a.value
      ? a.value[0].toLocaleUpperCase() + a.value.slice(1)
      : t(a.status);
    $("why").textContent = t(a.status === "answered" ? "why" : "other");
    $("meta").replaceChildren();
    if (a.value)
      $("meta").append(
        element("span", date(a.event_at), "tag"),
        element(
          "span",
          t("confidence") + " · " + a.confidence.toFixed(2),
          "tag",
        ),
      );
    $("history").textContent = t(rows.length ? "history" : "results");
    $("events").replaceChildren();
    const ordered = rows.length ? rows.slice().reverse() : hits;
    const pick = ordered.find((r) => r.id === a.source_ids[0]) || ordered[0];
    source(null, null);
    const shown = ordered.slice(0, 100);
    if (pick && !shown.includes(pick)) shown[99] = pick;
    for (const r of shown) {
      let b = element("button", "", "row"),
        v = element("span", r.text);
      b.append(element("time", date(r.event_at)), v);
      const late =
        r.event_at && r.uploaded_at.slice(0, 10) > r.event_at.slice(0, 10);
      v.append(
        element(
          "small",
          r.source +
            (late ? " · " + t("late") + " " + date(r.uploaded_at) : ""),
        ),
      );
      b.onclick = () => source(r, b);
      $("events").append(b);
      if (pick === r) source(r, b);
    }
  } catch {
    $("error").textContent = t("error");
    $("results").hidden = true;
  }
}
$("search").onsubmit = (e) => {
  e.preventDefault();
  search();
};
$("at").onchange = search;
$("now").onclick = () => {
  $("at").value = "";
  search();
};
$("past").onclick = () => {
  $("at").value = "2026-01-15";
  $("q").value = t("keys");
  search();
};
$("passport").onclick = () => {
  $("at").value = "";
  $("q").value = t("travel");
  search();
};
$("theme").onclick = () => {
  $("theme").textContent = document.documentElement.classList.toggle("dark")
    ? "☀"
    : "☾";
};
$("lang").onclick = () => {
  const preset = ["keys", "travel"].find((k) => $("q").value === t(k));
  lang = 1 - lang;
  translate();
  if (preset) $("q").value = t(preset);
  search();
};
$("new").onclick = () => {
  $("fail").textContent = "";
  $("add").showModal();
};
$("cancel").onclick = () => $("add").close();
$("editor").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const r = await request("records", {
      text: $("note").value,
      event_at: $("when").value || null,
      source: $("file").value,
    });
    $("q").value = r.subject || r.text.slice(0, 100);
    $("at").value = "";
    $("editor").reset();
    $("add").close();
    await search();
  } catch {
    $("fail").textContent = t("error");
  }
};
request("info")
  .then((i) => {
    info = i;
    lang = Number(i.lang === "ru");
    translate();
    if (i.demo) {
      $("q").value = t("keys");
      search();
    }
  })
  .catch(() => {
    $("error").textContent = t("error");
    $("new").hidden = true;
  });
