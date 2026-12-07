/* "Pick the groom": three questions about the dog and the visit, then a suggested visit and Call to book.
   Mouse and touch: tap an answer. Keyboard: arrow keys move between answers, Enter or Space picks one, keys 1 to 4 pick by number.
   "Skip to the result" fills any open question with "Not sure yet". Nothing is sent anywhere. */
(() => {
  const game = document.getElementById("quiz");
  if (!game) return;

  const QUESTIONS = [
    { key: "tub", stage: "q1", ask: "How does your dog do in the tub?", opts: [["Loves it", "loves"], ["Puts up with it", "puts"], ["Gets nervous or skittish", "nervous"], ["Not sure yet", "unsure"]] },
    { key: "visit", stage: "q2", ask: "What is the visit for?", opts: [["A bath", "bath"], ["A full groom", "groom"], ["Nail trim only", "nails"], ["Not sure yet", "unsure"]] },
    { key: "coat", stage: "q3", ask: "What is the coat like?", opts: [["Short and smooth", "short"], ["Long or curly", "long"], ["Wiry", "wiry"], ["Not sure yet", "unsure"]] }
  ];
  const VISIT = {
    bath: { title: "A bath", service: "Bath", body: "A bath on its own." },
    groom: { title: "A full groom", service: "Full grooming", body: "The full grooming visit. Reviewers have brought in Cairn Terriers, Goldendoodles, Golden Retrievers and Bernedoodles." },
    nails: { title: "A nail trim", service: "Nail trim", body: "A nail trim on its own. Reviewers mention nail trims alongside a groom and a bath." },
    unsure: { title: "A full groom, to start", service: "Not sure yet", body: "You are not sure what you need. Call us, and we will say which visit fits." }
  };

  const answers = {};
  let idx = 0;
  const body = game.querySelector(".quiz-body");
  const bar = game.querySelector(".quiz-bar");
  const count = game.querySelector(".quiz-count");
  const skip = game.querySelector(".quiz-skip");
  const again = game.querySelector(".quiz-again");

  const setStage = (stage, progress) => { game.dataset.stage = stage; game.dataset.progress = String(progress); bar.style.transform = `scaleX(${progress / 100})`; };

  function renderQuestion() {
    const q = QUESTIONS[idx];
    const n = idx + 1;
    count.textContent = `Question ${n} of ${QUESTIONS.length}`;
    setStage(q.stage, Math.round((idx / QUESTIONS.length) * 100));
    body.innerHTML = `<h3 class="quiz-q" id="qh">${q.ask}</h3>
      <div class="quiz-opts" role="radiogroup" aria-labelledby="qh">${q.opts.map(([label, val], i) =>
        `<button type="button" role="radio" aria-checked="false" data-val="${val}" data-i="${i}" tabindex="${i === 0 ? 0 : -1}"><kbd aria-hidden="true">${i + 1}</kbd><span>${label}</span></button>`).join("")}</div>
      <p class="quiz-hint">Tap an answer, or press its number.</p>`;
    const btns = [...body.querySelectorAll("[role=radio]")];
    btns.forEach((b, i) => {
      b.addEventListener("click", () => choose(b.dataset.val));
      b.addEventListener("keydown", e => {
        if (e.key === "ArrowDown" || e.key === "ArrowRight") { e.preventDefault(); move(btns, i + 1); }
        else if (e.key === "ArrowUp" || e.key === "ArrowLeft") { e.preventDefault(); move(btns, i - 1); }
      });
    });
    btns[0].focus({ preventScroll: true });
  }

  function move(btns, to) {
    const i = (to + btns.length) % btns.length;
    btns.forEach((b, k) => b.tabIndex = k === i ? 0 : -1);
    btns[i].focus();
  }

  function choose(val) {
    answers[QUESTIONS[idx].key] = val;
    idx++;
    if (idx < QUESTIONS.length) renderQuestion(); else renderResult();
  }

  function renderResult() {
    const visit = VISIT[answers.visit || "unsure"];
    const nervous = answers.tub === "nervous";
    const coat = answers.coat === "long" || answers.coat === "wiry";
    const notes = [];
    if (nervous) notes.push("Say so when you book. One reviewer with a skittish dog says she was in great hands.");
    if (coat) notes.push("Tell us about the coat when you book, so we can plan the time.");
    notes.push("Mornings start at 7:30 AM, Tuesday to Saturday.");
    setStage("result", 100);
    count.textContent = "Your suggested visit";
    body.innerHTML = `<div class="quiz-result">
        <h3 class="quiz-title">${visit.title}</h3>
        <p>${visit.body}</p>
        <ul class="quiz-notes">${notes.map(n => `<li>${n}</li>`).join("")}</ul>
        <div class="quiz-cta">
          <a class="btn call big" href="tel:+19414878541">Call to book: (941) 487-8541</a>
          <a class="btn ghost" href="book.html?service=${encodeURIComponent(visit.service)}">Book online instead</a>
        </div>
      </div>`;
    again.hidden = false;
    skip.hidden = true;
    body.querySelector(".call").focus({ preventScroll: true });
  }

  function start() { idx = 0; for (const k in answers) delete answers[k]; again.hidden = true; skip.hidden = false; renderQuestion(); }
  game.querySelector(".quiz-start").addEventListener("click", start);
  skip.addEventListener("click", () => {
    QUESTIONS.forEach(q => { if (!answers[q.key]) answers[q.key] = "unsure"; });
    idx = QUESTIONS.length; renderResult();
  });
  again.addEventListener("click", start);

  /* number keys pick the answer while a question is showing */
  document.addEventListener("keydown", e => {
    if (!game.contains(document.activeElement) || game.dataset.stage === "result" || game.dataset.stage === "ready") return;
    const n = Number(e.key);
    if (n >= 1 && n <= 4) { const b = body.querySelector(`[data-i="${n - 1}"]`); if (b) { e.preventDefault(); b.click(); } }
  });

  setStage("ready", 0);
  count.textContent = "Three questions, about a minute";
})();
