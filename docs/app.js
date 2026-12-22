import { mergeContacts, toCsv } from "./merge.js";

/* Both lists are invented for this page. No real contact, number or address is
   in here, and nothing is uploaded: the merge runs in the tab. */
const ROWS = [
  { id: "old:2", name: "Ahmed Ali", phones: ["0100 123 4567"], emails: ["ahmed@example.com"], source: "old.csv", row: 2 },
  { id: "old:3", name: "Mona Hassan", phones: ["+20 111 222 3344"], emails: [], source: "old.csv", row: 3 },
  { id: "old:4", name: "سارة محمود", phones: ["0122 555 7788"], emails: ["sara@example.com"], source: "old.csv", row: 4 },
  { id: "new:2", name: "احمد علي", phones: ["01001234567"], emails: ["ahmed@example.com"], source: "new.csv", row: 2 },
  { id: "new:3", name: "Mona Hassan", phones: ["01112223344"], emails: ["mona@example.com"], source: "new.csv", row: 3 },
  { id: "new:4", name: "Ahmed Ali", phones: ["01555555555"], emails: [], source: "new.csv", row: 4 },
  { id: "new:5", name: "=SUM(A1)", phones: ["01099998888"], emails: [], source: "new.csv", row: 5 },
];

const COPY = {
  ar: {
    lang: "ar", toggle: "EN", toggleLabel: "English",
    title: "دمج جهات الاتصال",
    subtitle: "قائمتين لنفس الناس، والاسم اللي متكرر مش معناه إنه نفس الشخص.",
    files: "الملفين", people: "بعد الدمج", decide: "محتاج قرار",
    why: "ليه الدمج محتاج set", csv: "الملف اللي بيتصدّر",
    stats: (rows, people, merged) => `${rows} سطر من ملفين بقوا ${people} أشخاص، ${merged} سطر مكرر اتشال.`,
    badge: "المشروع 15 من 100",
    merged: (n) => (n === 2 ? "سطرين" : `${n} سطور`),
    from: "من", line: "سطر",
    pairText: (a, b) => `${a} و${b}: نفس الاسم، ومفيش رقم أو إيميل مشترك.`,
    pairNote: "مش بيتدمجوا لوحدهم. القرار بيتكتب في ملف، والدمج بيتنفذ تاني.",
    noPairs: "مفيش أسماء متشابهة محتاجة قرار في القائمتين دول.",
    csvNote: "الاسم اللي بيبدأ بـ = بيتحول لنص عادي في الملف، عشان مايتنفذش كمعادلة لما يتفتح في Excel أو Sheets. الأرقام بتفضل أرقام.",
    notes: [
      ["set بترد بسرعة", "كل رقم وكل إيميل بيتحول لمفتاح، والمفاتيح بتتخزن في set. السؤال «الشخص ده موجود قبل كده؟» بياخد خطوة واحدة تقريبًا، مش مقارنة مع كل سطر."],
      ["الاسم لوحده مش دليل", "اسمين متطابقين ممكن يكونوا شخصين. عشان كده الاسم لوحده مايدمجش، وبيتعرض كسؤال."],
      ["الدمج مش بيرمي حاجة", "كل رقم وكل إيميل من السطرين بيفضل موجود، والملاحظات بتتجمع، والاختلاف في الاسم بيتقال مش بيتخفي."],
      ["الأرقام بتتوحّد", "⁦+20 100 123 4567⁩ و⁦0100 123 4567⁩ نفس الرقم، وكود البلد جزء من المفتاح: رقم في بلد تانية بنفس آخر أرقام مش نفس الشخص."],
    ],
  },
  en: {
    lang: "en", toggle: "العربية", toggleLabel: "Arabic",
    title: "Contact merger",
    subtitle: "Two lists of the same people, and a repeated name that does not mean one person.",
    files: "The two files", people: "After merging", decide: "Needs a decision",
    why: "Why merging needs a set", csv: "The exported file",
    stats: (rows, people, merged) => `${rows} rows from two files became ${people} people, ${merged} duplicate rows merged away.`,
    badge: "Project 15 of 100",
    merged: (n) => (n === 2 ? "2 rows" : `${n} rows`),
    from: "from", line: "line",
    pairText: (a, b) => `${a} and ${b}: same name, no shared number or email.`,
    pairNote: "Not merged on their own. The answer goes in a file and the merge runs again.",
    noPairs: "No look-alike names need a decision in these two lists.",
    csvNote: "A name that starts with = is written as plain text, so it cannot run as a formula when the file opens in Excel or Sheets. Real numbers stay numbers.",
    notes: [
      ["A set answers fast", "every number and every email becomes a key, and the keys live in a set. Asking “have I seen this person?” is about one step, not a comparison with every row."],
      ["A name is not proof", "two identical names can be two people, so a name alone never merges a row: it is asked as a question."],
      ["Nothing is thrown away", "every number and email from both rows survives, notes are joined, and a disagreement about the name is reported rather than hidden."],
      ["Numbers are reduced to one form", "+20 100 123 4567 and 0100 123 4567 are the same number, and the country code is part of the key: the same last digits in another country are a different person."],
    ],
  },
};

const $ = (id) => document.getElementById(id);
let lang = location.hash === "#en" ? "en" : "ar";
let openId = null;

function esc(text) {
  return String(text).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function render() {
  const copy = COPY[lang];
  const result = mergeContacts(ROWS);
  const byId = new Map(ROWS.map((row) => [row.id, row]));
  const mergedAway = result.rowsIn - result.people.length;

  document.documentElement.lang = copy.lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.title = lang === "ar" ? "دمج جهات الاتصال · Contact merger" : "Contact merger · دمج جهات الاتصال";
  $("title").textContent = copy.title;
  $("subtitle").textContent = copy.subtitle;
  $("files-heading").textContent = copy.files;
  $("people-heading").textContent = copy.people;
  $("decide-heading").textContent = copy.decide;
  $("why-heading").textContent = copy.why;
  $("csv-heading").textContent = copy.csv;
  $("badge").textContent = copy.badge;
  $("lang").textContent = copy.toggle;
  $("lang").setAttribute("aria-label", copy.toggleLabel);
  $("stats").innerHTML = `<b class="num">${result.rowsIn}</b> ${esc(copy.stats("", result.people.length, mergedAway)).trim()}`;

  const files = $("files");
  files.innerHTML = "";
  for (const source of ["old.csv", "new.csv"]) {
    const rows = ROWS.filter((row) => row.source === source);
    const box = document.createElement("div");
    box.className = "file";
    box.innerHTML = `<h3>${esc(source)}</h3>` + rows
      .map((row) => `<div class="rowline"><bdi>${esc(row.name)}</bdi><span class="num">${esc(row.phones[0] || "")}</span></div>`)
      .join("");
    files.append(box);
  }

  const list = $("people");
  list.innerHTML = "";
  for (const person of result.people) {
    const expanded = openId === person.id;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "person";
    button.dataset.id = person.id;
    button.setAttribute("aria-expanded", expanded ? "true" : "false");
    const badge = person.members.length > 1 ? `<span class="badge">${esc(copy.merged(person.members.length))}</span>` : "";
    button.innerHTML = `
      <span><bdi class="name">${esc(person.name || "—")}</bdi> ${badge}
        <span class="meta num">${esc(person.phones.join(" · "))}</span></span>
      <span class="meta"><bdi>${esc(person.emails[0] || "")}</bdi></span>`;
    const where = document.createElement("div");
    where.className = "where";
    where.innerHTML = `<ul>${person.members
      .map((id) => {
        const row = byId.get(id);
        return `<li>${esc(copy.from)} ${esc(row.source)} · ${esc(copy.line)} <span class="num">${row.row}</span> · ${esc(row.phones[0] || "")}</li>`;
      })
      .join("")}</ul>`;
    button.addEventListener("click", () => {
      openId = openId === person.id ? null : person.id;
      render();
      const again = document.querySelector(`.person[data-id="${CSS.escape(person.id)}"]`);
      if (again) again.focus();
    });
    list.append(button, where);
  }

  const pairs = $("pairs");
  pairs.innerHTML = result.pairs.length
    ? result.pairs
        .map((pair) => {
          const a = byId.get(pair.a), b = byId.get(pair.b);
          return `<div class="pair">
            <p class="tag">${esc(copy.decide)}</p>
            <p>${esc(copy.pairText(`\u2066${a.name}\u2069`, `\u2066${b.name}\u2069`))}</p>
            <p class="num">${esc(a.phones[0] || "")} · ${esc(b.phones[0] || "")}</p>
            <code>${esc(a.id)} / ${esc(b.id)}</code>
            <p class="stats">${esc(copy.pairNote)}</p>
          </div>`;
        })
        .join("")
    : `<p class="stats">${esc(copy.noPairs)}</p>`;

  $("csv").textContent = toCsv(result.people);
  $("csv-note").textContent = copy.csvNote;
  $("notes").innerHTML = copy.notes.map(([head, body]) => `<li><b>${esc(head)}.</b> ${esc(body)}</li>`).join("");
}

$("lang").addEventListener("click", () => {
  lang = lang === "ar" ? "en" : "ar";
  openId = null;
  render();
  $("lang").focus();
});

render();
