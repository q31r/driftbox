/* driftbox/web/app.js */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const state = { files: [], sig: "", group: "all", query: "", info: null, known: null, timers: false, view: [], vi: 0 };
  const PREVIEW = new Set(["image", "video", "audio", "pdf", "text"]);
  const GROUPS = { all: "All", image: "Images", video: "Videos", audio: "Audio", doc: "Documents", other: "Other" };
  const GROUP_OF = { image: "image", video: "video", audio: "audio", pdf: "doc", text: "doc", document: "doc" };
  const groupOf = (kind) => GROUP_OF[kind] || "other";

  const icon = (d) => `<svg class="i" viewBox="0 0 24 24">${d}</svg>`;
  const ICON = {
    download: icon('<path d="M12 3v12m0 0-4-4m4 4 4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>'),
    link: icon('<path d="M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.07 0l-3 3a5 5 0 0 0 7.07 7.07l1.5-1.5"/>'),
    trash: icon('<path d="M3 6h18M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2m2 0-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'),
    close: icon('<path d="M18 6 6 18M6 6l12 12"/>'),
  };

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fileUrl = (name) => "/files/" + encodeURIComponent(name);
  const extOf = (name) => (name.includes(".") ? name.split(".").pop().slice(0, 5) : "file");

  function fmtSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    const units = ["KB", "MB", "GB", "TB"];
    let i = -1;
    do { bytes /= 1024; i++; } while (bytes >= 1024 && i < units.length - 1);
    return `${bytes.toFixed(bytes < 10 ? 1 : 0)} ${units[i]}`;
  }

  const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  function ago(ts) {
    const s = Math.round(Date.now() / 1000 - ts);
    if (s < 45) return "just now";
    if (s < 3600) return rtf.format(-Math.round(s / 60), "minute");
    if (s < 86400) return rtf.format(-Math.round(s / 3600), "hour");
    if (s < 604800) return rtf.format(-Math.round(s / 86400), "day");
    return new Date(ts * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  const stamp = () => {
    const d = new Date(), p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
  };

  function toast(message, type = "") {
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    $("#toasts").append(el);
    setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 320); }, 3200);
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch {}
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.cssText = "position:fixed;top:0;opacity:0";
    document.body.append(ta);
    ta.focus();
    ta.select();
    ta.setSelectionRange(0, text.length);
    let ok = false;
    try { ok = document.execCommand("copy"); } catch {}
    ta.remove();
    return ok;
  }

  async function api(path, options) {
    const res = await fetch(path, options);
    if (res.status === 401) { showLock(); throw new Error("locked"); }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  const visibleFiles = () => state.files.filter((f) =>
    (state.group === "all" || groupOf(f.kind) === state.group) && f.name.toLowerCase().includes(state.query));

  function renderChips() {
    const counts = { all: state.files.length };
    for (const f of state.files) counts[groupOf(f.kind)] = (counts[groupOf(f.kind)] || 0) + 1;
    if (state.group !== "all" && !counts[state.group]) state.group = "all";
    const chips = $("#chips");
    chips.hidden = !state.files.length;
    chips.innerHTML = Object.entries(GROUPS)
      .filter(([key]) => key === "all" || counts[key])
      .map(([key, label]) =>
        `<button class="chip" type="button" data-group="${key}" aria-pressed="${state.group === key}">${label}<small>${counts[key] || 0}</small></button>`)
      .join("");
  }

  function card(f, fresh) {
    const url = fileUrl(f.name);
    const media = f.kind === "image"
      ? `<img src="${url}" alt="" loading="lazy" decoding="async">`
      : f.kind === "video"
        ? `<video src="${url}#t=0.1" preload="metadata" muted playsinline></video><span class="play"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></span>`
        : `<span class="ext">${esc(extOf(f.name))}</span>`;
    return `<li class="file${fresh ? " enter" : ""}" data-name="${esc(f.name)}" data-kind="${f.kind}" tabindex="0">
      <div class="thumb">${media}</div>
      <div class="info">
        <span class="name" title="${esc(f.name)}">${esc(f.name)}</span>
        <div class="sub"><span>${fmtSize(f.size)}</span><span data-ts="${f.modified}">${ago(f.modified)}</span></div>
      </div>
      <div class="acts">
        <a class="ib sm" data-act="download" href="${url}?dl=1" download aria-label="Download ${esc(f.name)}">${ICON.download}</a>
        <button class="ib sm" data-act="copy" type="button" aria-label="Copy link to ${esc(f.name)}">${ICON.link}</button>
        <button class="ib sm danger" data-act="delete" type="button" aria-label="Delete ${esc(f.name)}">${ICON.trash}</button>
      </div></li>`;
  }

  function renderFiles() {
    renderChips();
    const list = visibleFiles();
    const grid = $("#grid"), empty = $("#empty");
    grid.hidden = !list.length;
    grid.innerHTML = list.map((f) => card(f, state.known && !state.known.has(f.name))).join("");
    state.known = new Set(state.files.map((f) => f.name));
    empty.hidden = list.length > 0;
    empty.innerHTML = state.files.length
      ? "<b>No matches</b>Try a different search or filter."
      : "<b>Nothing shared yet</b>Drop a file anywhere on this page, or choose files above.";
  }

  function renderStorage(stats) {
    $("#st-count").textContent = stats.count;
    $("#st-size").textContent = fmtSize(stats.bytes);
    $("#st-free").textContent = fmtSize(stats.free);
  }

  function showAddress(url, qr) {
    state.info.url = url;
    $("#url").textContent = url.replace(/^https?:\/\//, "");
    $("#qr").innerHTML = qr || "";
  }

  function renderInfo() {
    const { url, qr, addresses = [] } = state.info;
    showAddress(url, qr);
    if (!qr) $(".connect .muted").textContent = "Run  pip install segno  and restart to show a QR code here. You can still type the address on the other device.";
    $("#alt").hidden = addresses.length < 2;
    $("#alt-chips").innerHTML = addresses
      .map((a) => `<button class="chip" type="button" data-url="${esc(a.url)}" aria-pressed="${a.url === url}">${esc(a.ip)}${a.name ? `<small>${esc(a.name)}</small>` : ""}</button>`)
      .join("");
  }

  const refreshTimes = () => document.querySelectorAll("[data-ts]").forEach((el) => {
    el.textContent = ago(+el.dataset.ts);
  });

  async function refresh(force = false) {
    try {
      const data = await api("/api/files");
      const sig = JSON.stringify(data.files);
      if (force || sig !== state.sig) {
        state.sig = sig;
        state.files = data.files;
        renderFiles();
      }
      renderStorage(data.stats);
    } catch {}
  }

  async function start() {
    try {
      state.info = await api("/api/info");
      renderInfo();
      await refresh(true);
    } catch (err) {
      if (err.message !== "locked") toast(err.message, "error");
      return;
    }
    if (!state.timers) {
      state.timers = true;
      setInterval(() => { if (!document.hidden) refresh(); }, 3000);
      setInterval(refreshTimes, 30000);
      setInterval(async () => {
        if (document.hidden || state.picked) return;
        try {
          const info = await api("/api/info");
          if (info.url !== state.info.url) {
            state.info = info;
            renderInfo();
          }
        } catch {}
      }, 20000);
    }
  }

  async function removeFile(name) {
    try {
      await api("/api/files/" + encodeURIComponent(name), { method: "DELETE" });
      toast(`Deleted ${name}`);
      refresh(true);
    } catch (err) {
      toast(err.message, "error");
    }
  }

  const jobs = [];
  let active = 0;

  function enqueue(files) {
    const max = state.info ? state.info.maxUploadBytes : Infinity;
    for (const file of files) {
      if (file.size > max) {
        toast(`${file.name} is larger than the ${fmtSize(max)} limit.`, "error");
        continue;
      }
      const el = document.createElement("li");
      el.className = "q-item";
      el.innerHTML = `
        <div class="q-top">
          <span class="q-name">${esc(file.name)}</span>
          <span class="q-meta">
            <span class="q-pct">Waiting</span>
            <span class="q-speed"></span>
            <button class="ib sm q-cancel" type="button" title="Cancel" aria-label="Cancel upload">${ICON.close}</button>
          </span>
        </div>
        <div class="track"><i></i></div>`;
      $("#queue").append(el);
      const job = { file, el, state: "waiting", xhr: null };
      el.querySelector(".q-cancel").addEventListener("click", () => cancelJob(job));
      jobs.push(job);
    }
    pump();
  }

  function cancelJob(job) {
    if (job.state === "finished") return;
    if (job.xhr) job.xhr.abort();
    job.state = "finished";
    const idx = jobs.indexOf(job);
    if (idx >= 0) jobs.splice(idx, 1);
    job.el.classList.add("leave");
    setTimeout(() => job.el.remove(), 400);
    if (job.xhr) active = Math.max(0, active - 1);
    pump();
  }

  function pump() {
    while (active < 3) {
      const job = jobs.find((j) => j.state === "waiting");
      if (!job) return;
      send(job);
    }
  }

  function send(job) {
    active++;
    job.state = "running";
    job.el.classList.add("running");
    const xhr = new XMLHttpRequest();
    job.xhr = xhr;
    const t0 = performance.now();

    xhr.open("POST", "/api/upload?name=" + encodeURIComponent(job.file.name));
    xhr.upload.onprogress = (e) => {
      if (!e.lengthComputable) return;
      const pct = Math.round((e.loaded / e.total) * 100);
      $(".track i", job.el).style.width = pct + "%";
      $(".q-pct", job.el).textContent = pct + "%";
      $(".q-speed", job.el).textContent = fmtSize(e.loaded / Math.max((performance.now() - t0) / 1000, 0.1)) + "/s";
    };
    xhr.onload = () => {
      if (xhr.status === 401) showLock();
      let error = null;
      if (xhr.status !== 201) {
        try { error = JSON.parse(xhr.responseText).error; }
        catch { error = `Upload failed (${xhr.status}).`; }
      }
      finish(job, error);
    };
    xhr.onerror = () => finish(job, "Upload failed. Check the connection.");
    xhr.onabort = () => finish(job, null, true);
    xhr.send(job.file);
  }

  function finish(job, error, aborted = false) {
    active = Math.max(0, active - 1);
    job.state = "finished";
    job.xhr = null;
    const idx = jobs.indexOf(job);
    if (idx >= 0) jobs.splice(idx, 1);

    const { el } = job;
    el.classList.remove("running");

    if (aborted) {
      el.classList.add("leave");
      setTimeout(() => el.remove(), 300);
      pump();
      return;
    }

    if (error) {
      el.classList.add("fail");
      $(".q-pct", el).textContent = "Failed";
      $(".q-speed", el).textContent = "";
      $(".track i", el).style.width = "100%";
      el.insertAdjacentHTML("beforeend", `<p class="q-err">${esc(error)} Click to dismiss.</p>`);
      el.addEventListener("click", () => el.remove(), { once: true });
    } else {
      el.classList.add("done");
      $(".q-pct", el).textContent = "Done";
      $(".q-speed", el).textContent = "";
      $(".track i", el).style.width = "100%";
      const cancelBtn = el.querySelector(".q-cancel");
      if (cancelBtn) cancelBtn.remove();
      setTimeout(() => {
        el.classList.add("leave");
        setTimeout(() => el.remove(), 400);
      }, 1600);
      refresh(true);
    }
    pump();
  }

  let viewToken = 0;
  async function renderViewer() {
    const f = state.view[state.vi];
    if (!f) return;
    const url = fileUrl(f.name), body = $("#v-body");
    $("#v-title").textContent = f.name;
    $("#v-dl").href = url + "?dl=1";
    $("#v-prev").hidden = $("#v-next").hidden = state.view.length < 2;
    body.innerHTML = {
      image: `<img src="${url}" alt="">`,
      video: `<video src="${url}" controls autoplay playsinline></video>`,
      audio: `<audio src="${url}" controls autoplay></audio>`,
      pdf: `<iframe src="${url}" title="${esc(f.name)}"></iframe>`,
      text: "<pre>Loading</pre>",
    }[f.kind];
    if (f.kind !== "text") return;
    const token = ++viewToken;
    try {
      const res = await fetch(url, { headers: { Range: "bytes=0-200000" } });
      const text = await res.text();
      if (token === viewToken) {
        $("pre", body).textContent = text + (f.size > 200001 ? "\n\n[Preview truncated. Download the file to read the rest.]" : "");
      }
    } catch {
      if (token === viewToken) $("pre", body).textContent = "Could not load this file.";
    }
  }

  function openFile(name) {
    const f = state.files.find((x) => x.name === name);
    if (!f) return;
    if (!PREVIEW.has(f.kind)) {
      location.href = fileUrl(name) + "?dl=1";
      return;
    }
    state.view = visibleFiles().filter((x) => PREVIEW.has(x.kind));
    state.vi = state.view.findIndex((x) => x.name === name);
    renderViewer();
    $("#viewer").showModal();
  }

  const stepViewer = (dir) => {
    if (state.view.length < 2) return;
    state.vi = (state.vi + dir + state.view.length) % state.view.length;
    renderViewer();
  };

  function openComposer(text = "") {
    $("#note-text").value = text;
    $("#composer").showModal();
    $("#note-text").focus();
  }

  function showLock() {
    const dialog = $("#lock");
    if (!dialog.open) dialog.showModal();
    $("#pin").focus();
  }

  $("#pick").addEventListener("click", () => $("#file").click());
  $("#note").addEventListener("click", () => openComposer());
  $("#file").addEventListener("change", (e) => {
    enqueue([...e.target.files]);
    e.target.value = "";
  });
  $("#q").addEventListener("input", (e) => {
    state.query = e.target.value.trim().toLowerCase();
    renderFiles();
  });
  $("#chips").addEventListener("click", (e) => {
    const chip = e.target.closest("[data-group]");
    if (chip) {
      state.group = chip.dataset.group;
      renderFiles();
    }
  });
  $("#alt-chips").addEventListener("click", (e) => {
    const chip = e.target.closest("[data-url]");
    const addr = chip && state.info.addresses.find((a) => a.url === chip.dataset.url);
    if (!addr) return;
    state.picked = true;
    showAddress(addr.url, addr.qr);
    [...$("#alt-chips").children].forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
  });
  $("#copy-url").addEventListener("click", async () => {
    toast((await copyText(state.info.url)) ? "Address copied" : "Copy failed. Select the address and copy it manually.");
  });
  $("#theme").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("driftbox-theme", next); } catch {}
  });

  $("#grid").addEventListener("click", async (e) => {
    const li = e.target.closest(".file");
    if (!li) return;
    const name = li.dataset.name, btn = e.target.closest("[data-act]");
    if (!btn) return openFile(name);
    if (btn.dataset.act === "copy") {
      const url = (state.info ? state.info.url : location.origin) + fileUrl(name);
      toast((await copyText(url)) ? "Link copied" : "Copy failed. Open the file and copy its address.");
    } else if (btn.dataset.act === "delete") {
      if (btn.classList.contains("armed")) return removeFile(name);
      btn.classList.add("armed");
      btn.textContent = "Delete?";
      setTimeout(() => {
        btn.classList.remove("armed");
        btn.innerHTML = ICON.trash;
      }, 3000);
    }
  });
  $("#grid").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target.classList.contains("file")) openFile(e.target.dataset.name);
  });
  $("#grid").addEventListener("error", (e) => {
    if (!e.target.matches("img, video")) return;
    const li = e.target.closest(".file");
    e.target.closest(".thumb").innerHTML = `<span class="ext">${esc(extOf(li.dataset.name))}</span>`;
  }, true);

  document.addEventListener("click", (e) => {
    const close = e.target.closest("[data-close]");
    if (close) close.closest("dialog").close();
  });
  document.querySelectorAll("dialog").forEach((d) => {
    d.addEventListener("click", (e) => { if (e.target === d && d.id !== "lock") d.close(); });
  });
  $("#lock").addEventListener("cancel", (e) => e.preventDefault());
  $("#viewer").addEventListener("close", () => {
    viewToken++;
    $("#v-body").innerHTML = "";
  });
  $("#v-prev").addEventListener("click", () => stepViewer(-1));
  $("#v-next").addEventListener("click", () => stepViewer(1));

  document.addEventListener("keydown", (e) => {
    if ($("#viewer").open) {
      if (e.key === "ArrowLeft") stepViewer(-1);
      if (e.key === "ArrowRight") stepViewer(1);
    } else if (e.key === "/" && !e.target.closest("input, textarea") && !document.querySelector("dialog[open]")) {
      e.preventDefault();
      $("#q").focus();
    }
  });

  $("#note-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = $("#note-text").value;
    if (!text.trim()) return;
    let name = $("#note-name").value.trim() || `note-${stamp()}`;
    if (!/\.[a-z0-9]{1,5}$/i.test(name)) name += ".txt";
    enqueue([new File([text], name, { type: "text/plain" })]);
    $("#note-text").value = $("#note-name").value = "";
    $("#composer").close();
  });

  $("#lock-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = $("#lock-err");
    err.hidden = true;
    try {
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin: $("#pin").value }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      $("#pin").value = "";
      $("#lock").close();
      start();
    } catch (ex) {
      err.textContent = ex.message || "Could not unlock.";
      err.hidden = false;
      $("#pin").select();
    }
  });

  let depth = 0;
  const hasFiles = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
  addEventListener("dragenter", (e) => {
    if (hasFiles(e)) { e.preventDefault(); depth++; document.body.classList.add("dragging"); }
  });
  addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
  addEventListener("dragleave", (e) => {
    if (!hasFiles(e)) return;
    depth = Math.max(0, depth - 1);
    if (!depth) document.body.classList.remove("dragging");
  });
  addEventListener("drop", (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    depth = 0;
    document.body.classList.remove("dragging");
    enqueue([...e.dataTransfer.files]);
  });
  addEventListener("paste", (e) => {
    if (e.target.closest("input, textarea")) return;
    const files = [...(e.clipboardData ? e.clipboardData.files : [])];
    if (files.length) {
      e.preventDefault();
      enqueue(files.map((f) =>
        /^image\.\w+$/.test(f.name)
          ? new File([f], `pasted-${stamp()}.${f.name.split(".").pop()}`, { type: f.type })
          : f
      ));
    } else {
      const text = e.clipboardData && e.clipboardData.getData("text/plain");
      if (text) { e.preventDefault(); openComposer(text); }
    }
  });

  (async () => {
    try {
      const session = await (await fetch("/api/session")).json();
      if (session.pinRequired && !session.authenticated) return showLock();
      await start();
    } catch {
      toast("Cannot reach the server.", "error");
    }
  })();
})();