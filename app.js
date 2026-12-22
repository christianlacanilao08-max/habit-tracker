/* Streaks — habit tracker frontend */
(function () {
  "use strict";

  var API = "/api/habits";

  var els = {
    form: document.getElementById("habitForm"),
    input: document.getElementById("habitName"),
    addBtn: document.getElementById("addBtn"),
    hint: document.getElementById("formHint"),
    list: document.getElementById("habitList"),
    empty: document.getElementById("emptyState"),
    today: document.getElementById("todayLabel"),
    statToday: document.getElementById("statToday"),
    statStreak: document.getElementById("statBestStreak") || document.getElementById("statStreak"),
    statTotal: document.getElementById("statTotal"),
    toast: document.getElementById("toast")
  };

  var state = { habits: [], today: new Date().toISOString().slice(0, 10), busy: false };
  var toastTimer = null;

  // ---------------------------------------------------------- utilities

  function showToast(message) {
    if (!els.toast) return;
    els.toast.textContent = message;
    els.toast.classList.add("is-open");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      els.toast.classList.remove("is-open");
    }, 2600);
  }

  function setHint(message, ok) {
    if (!els.hint) return;
    els.hint.textContent = message || "";
    els.hint.classList.toggle("is-ok", Boolean(ok));
  }

  function formatDateLabel(iso) {
    var d = iso ? new Date(iso + "T00:00:00") : new Date();
    if (isNaN(d.getTime())) d = new Date();
    return d.toLocaleDateString(undefined, {
      weekday: "long",
      month: "short",
      day: "numeric"
    });
  }

  async function request(url, options) {
    var opts = Object.assign({ headers: {} }, options || {});
    if (opts.body) {
      opts.headers["Content-Type"] = "application/json";
    }
    var res = await fetch(url, opts);
    var data = null;
    try {
      data = await res.json();
    } catch (err) {
      data = null;
    }
    if (!res.ok) {
      var message = (data && data.error) || "Request failed (" + res.status + ")";
      throw new Error(message);
    }
    return data || {};
  }

  // ---------------------------------------------------------- rendering

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function buildCheckButton(habit) {
    var btn = el("button", "check");
    btn.type = "button";
    btn.setAttribute("aria-pressed", habit.doneToday ? "true" : "false");
    btn.setAttribute(
      "aria-label",
      (habit.doneToday ? "Mark not done: " : "Mark done: ") + habit.name
    );
    btn.title = habit.doneToday ? "Undo today" : "Mark done today";
    btn.innerHTML =
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M20 6L9 17l-5-5"/></svg>';
    btn.addEventListener("click", function () {
      toggleHabit(habit, btn);
    });
    return btn;
  }

  function buildDots(habit) {
    var wrap = el("div", "dots");
    wrap.setAttribute("aria-hidden", "true");
    var days = Array.isArray(habit.last7) ? habit.last7 : [];
    days.forEach(function (day) {
      var dot = el("span", "dot");
      if (day.done) dot.classList.add("is-done");
      if (day.date === state.today) dot.classList.add("is-today");
      dot.title = day.date + (day.done ? " — done" : " — not done");
      wrap.appendChild(dot);
    });
    return wrap;
  }

  function buildHabitCard(habit) {
    var li = el("li", "habit" + (habit.doneToday ? " is-done" : ""));
    li.dataset.id = habit.id;

    li.appendChild(buildCheckButton(habit));

    var body = el("div", "habit__body");
    body.appendChild(el("p", "habit__name", habit.name));

    var meta = el("p", "habit__meta");
    var streak = document.createElement("span");
    streak.innerHTML = "Streak <strong>" + Number(habit.streak || 0) + "</strong>";
    meta.appendChild(streak);

    var total = document.createElement("span");
    total.innerHTML = "Total <strong>" + Number(habit.total || 0) + "</strong>";
    meta.appendChild(total);

    meta.appendChild(buildDots(habit));
    body.appendChild(meta);
    li.appendChild(body);

    var del = el("button", "delete", "✕");
    del.type = "button";
    del.setAttribute("aria-label", "Delete habit: " + habit.name);
    del.title = "Delete habit";
    del.addEventListener("click", function () {
      deleteHabit(habit, li);
    });
    li.appendChild(del);

    return li;
  }

  function updateStats() {
    var habits = state.habits;
    var done = habits.filter(function (h) { return h.doneToday; }).length;
    var best = habits.reduce(function (max, h) {
      return Math.max(max, Number(h.streak || 0));
    }, 0);
    if (els.statToday) els.statToday.textContent = done + "/" + habits.length;
    if (els.statStreak) els.statStreak.textContent = String(best);
    if (els.statTotal) els.statTotal.textContent = String(habits.length);
  }

  function render() {
    if (!els.list) return;
    els.list.innerHTML = "";
    state.habits.forEach(function (habit) {
      els.list.appendChild(buildHabitCard(habit));
    });

    var isEmpty = state.habits.length === 0;
    if (els.empty) els.empty.hidden = !isEmpty;
    if (els.list) els.list.hidden = isEmpty;
    if (els.today) els.today.textContent = formatDateLabel(state.today);
    updateStats();
  }

  // ---------------------------------------------------------- data flow

  async function loadHabits() {
    try {
      var data = await request(API, { method: "GET" });
      state.habits = Array.isArray(data.habits) ? data.habits : [];
      if (data.today) state.today = data.today;
      render();
    } catch (err) {
      setHint("Could not load habits: " + err.message);
      showToast("Could not reach the habit service.");
    }
  }

  async function addHabit(name) {
    if (state.busy) return;
    var trimmed = name.trim();
    if (!trimmed) {
      setHint("Give the habit a name first.");
      return;
    }
    state.busy = true;
    if (els.addBtn) els.addBtn.disabled = true;
    setHint("", false);
    try {
      var data = await request(API, {
        method: "POST",
        body: JSON.stringify({ name: trimmed })
      });
      if (data.habit) {
        state.habits.push(data.habit);
        render();
        if (els.input) els.input.value = "";
        setHint("Added “" + data.habit.name + "” — pin it on the board.", true);
        showToast("Habit added.");
      }
    } catch (err) {
      setHint(err.message);
      showToast(err.message);
    } finally {
      state.busy = false;
      if (els.addBtn) els.addBtn.disabled = false;
    }
  }

  async function toggleHabit(habit, button) {
    if (button) button.disabled = true;
    try {
      var data = await request(API + "/" + encodeURIComponent(habit.id) + "/toggle", {
        method: "POST",
        body: JSON.stringify({})
      });
      if (data.habit) {
        var idx = state.habits.findIndex(function (h) { return h.id === data.habit.id; });
        if (idx !== -1) state.habits[idx] = data.habit;
        render();
        showToast(
          data.habit.doneToday
            ? "Nice — streak now " + data.habit.streak + "."
            : "Unmarked for today."
        );
      }
    } catch (err) {
      showToast(err.message);
    } finally {
      if (button && button.isConnected) button.disabled = false;
    }
  }

  async function deleteHabit(habit, card) {
    if (card) card.classList.add("is-leaving");
    try {
      await request(API + "/" + encodeURIComponent(habit.id), { method: "DELETE" });
      state.habits = state.habits.filter(function (h) { return h.id !== habit.id; });
      render();
      showToast("Deleted “" + habit.name + "”.");
    } catch (err) {
      if (card) card.classList.remove("is-leaving");
      showToast(err.message);
    }
  }

  // ---------------------------------------------------------- bootstrap

  if (els.form) {
    els.form.addEventListener("submit", function (event) {
      event.preventDefault();
      addHabit(els.input ? els.input.value : "");
    });
  }

  if (els.input) {
    els.input.addEventListener("input", function () {
      if (els.hint && els.hint.textContent) setHint("", false);
    });
  }

  loadHabits();
})();
