// 초안 편집: 글자수 표시, 자동 저장, 기업명 오기 검사. 저장 주소가 없으면(새 초안 화면) 검사와 임시 보관만 한다.
(function () {
  var root = document.querySelector("[data-editor]");
  if (!root) return;

  var draft = root.querySelector("[data-draft]");
  var limit = root.querySelector("[data-limit]");
  var counter = root.querySelector("[data-counter]");
  var meter = root.querySelector("[data-meter]");
  var status = root.querySelector("[data-status]");
  var warnings = root.querySelector("[data-warnings]");
  var restore = root.querySelector("[data-restore]");
  var saveUrl = root.dataset.saveUrl;
  var checkUrl = root.dataset.checkUrl;
  var key = root.dataset.key;

  var timer = null;
  var dirty = false;
  var firstSave = true;
  var queue = Promise.resolve(true);

  function remember(value) {
    try {
      if (value) localStorage.setItem(key, value);
      else localStorage.removeItem(key);
    } catch (e) { /* 저장소를 쓸 수 없는 브라우저 */ }
  }
  function remembered() {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  }
  try {
    if (root.dataset.clearKey) localStorage.removeItem(root.dataset.clearKey);
  } catch (e) { /* 무시 */ }

  function count() {
    var chars = Array.from(draft.value);
    var total = chars.length;
    var noSpace = Array.from(draft.value.replace(/\s/g, "")).length;
    var bytes = chars.reduce(function (sum, c) { return sum + (c.codePointAt(0) < 128 ? 1 : 2); }, 0);
    var text = "공백 포함 " + total.toLocaleString() + "자 · 공백 제외 " + noSpace.toLocaleString() +
      "자 · " + bytes.toLocaleString() + "바이트";
    var max = limit ? parseInt(limit.value, 10) : 0;
    if (max > 0) {
      text += total > max
        ? " · 제한보다 " + (total - max).toLocaleString() + "자 넘었어요"
        : " · " + (max - total).toLocaleString() + "자 남음";
      meter.firstElementChild.style.width = Math.min((total / max) * 100, 100) + "%";
    }
    meter.hidden = !(max > 0);
    root.classList.toggle("over", max > 0 && total > max);
    counter.textContent = text;
  }

  function showWarnings(list) {
    warnings.replaceChildren();
    (list || []).forEach(function (w) {
      var line = document.createElement("p");
      var name = document.createElement("strong");
      name.textContent = "‘" + w.name + "’";
      var where = document.createElement("span");
      where.textContent = "…" + w.snippet + "…";
      line.append(name, " 이름이 " + w.count + "번 남아 있어요. ", where);
      warnings.append(line);
    });
  }

  function post(url, body) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }).then(function (response) {
      return response.json().then(function (data) {
        if (!response.ok) throw new Error(data.error || "저장하지 못했어요.");
        return data;
      });
    });
  }

  function save() {
    clearTimeout(timer);
    queue = queue.then(function () {
      if (!dirty) return true;
      var sent = { draft: draft.value, first: firstSave };
      if (limit) sent.limit = limit.value;
      status.textContent = "저장 중…";
      return post(saveUrl, sent).then(function (data) {
        if (data.changed) firstSave = false;
        showWarnings(data.warnings);
        var pace = document.querySelector("[data-pace-message]");
        if (pace && data.pace_message) pace.textContent = data.pace_message;
        if (draft.value === sent.draft && (!limit || limit.value === sent.limit)) {
          dirty = false;
          remember("");
          status.textContent = "저장됐어요 · " +
            new Date().toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit" });
        }
        return true;
      }).catch(function (error) {
        var reason = error.name === "Error" ? error.message : "저장하지 못했어요.";
        status.textContent = reason + " 내용은 이 브라우저에 임시 보관 중이에요.";
        return false;
      });
    });
    return queue;
  }

  function check() {
    post(checkUrl, { company: root.dataset.company, text: draft.value })
      .then(function (data) { showWarnings(data.warnings); })
      .catch(function () { /* 다음 입력 때 다시 검사 */ });
  }

  function changed() {
    dirty = true;
    remember(draft.value);
    count();
    clearTimeout(timer);
    timer = setTimeout(saveUrl ? save : check, saveUrl ? 1200 : 500);
  }

  draft.addEventListener("input", changed);
  if (limit) {
    limit.addEventListener("input", function () {
      dirty = true;
      count();
      clearTimeout(timer);
      if (saveUrl) timer = setTimeout(save, 1200);
    });
  }

  var backup = remembered();
  if (saveUrl) {
    // 저장에 실패한 채 화면을 벗어났던 내용이 있으면 되살릴지 묻는다.
    if (backup && backup !== draft.value.trim() && backup !== draft.value) {
      restore.hidden = false;
      restore.querySelector("[data-restore-yes]").addEventListener("click", function () {
        draft.value = backup;
        restore.hidden = true;
        changed();
      });
      restore.querySelector("[data-restore-no]").addEventListener("click", function () {
        remember("");
        restore.hidden = true;
      });
    }
    // 첨삭·면접 같은 버튼은 지금 글을 먼저 저장한 뒤 넘어간다.
    document.querySelectorAll("form[data-flush]").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        if (!dirty) return;
        event.preventDefault();
        save().then(function (ok) { if (ok) form.submit(); });
      });
    });
    document.querySelectorAll("a[data-flush]").forEach(function (link) {
      link.addEventListener("click", function (event) {
        if (!dirty) return;
        event.preventDefault();
        save().then(function (ok) { if (ok) window.location.href = link.href; });
      });
    });
  } else if (backup && !draft.value) {
    draft.value = backup;
    status.textContent = "이 브라우저에 임시 보관한 초안을 불러왔어요.";
    check();
  }
  count();
})();
