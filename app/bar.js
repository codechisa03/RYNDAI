const $ = (id) => document.getElementById(id);
const input = $("prompt");
const panel = $("bar");
const closeReply = $("close-reply");
let practice = "";
const lastBarButton = () => ($("go").hidden ? $("gear") : $("go"));
const wave = new Wave($("wave"));
closeReply.append(draw("close"));
$("go").append(draw("mic"));
$("keyboard").append(draw("keyboard"));
$("mute").append(draw("mic"));
$("stop").append(draw("stop"));
$("task-toggle").append(draw("go"));

let prefs,
  lesson,
  // What the bar is doing. Only the main process changes it, except for a
  // voice session that is starting here.
  mode = "idle",
  said = "",
  hint = "",
  over = false,
  voice = false,
  keyboardDraft = false,
  muted = false,
  audioReady = false,
  busy = false,
  lastEscapeAt = 0,
  stream,
  context,
  audioTimer,
  doneTimer,
  recordTimer,
  recorder,
  display,
  opening,
  displayVersion = 0,
  version = 0;
const video = document.createElement("video");
video.muted = true;

// The window is transparent, so it must never be larger than what is drawn.
// Grow it before the bar grows and shrink it after, or the edges are cut off.
let size = { width: 300, height: 52 },
  shrink;
const measure = document.createElement("canvas").getContext("2d");
function wantedWidth() {
  const maxWork = Math.max(180, (screen.availWidth || 1280) - 32);
  if (
    !$("sheet").hidden ||
    !$("settings").hidden ||
    taskExpanded ||
    mode === "paused" ||
    (mode !== "idle" && document.documentElement?.lang === "ta")
  )
    return Math.min(520, maxWork);
  if (voice && display) return Math.min(400, maxWork);
  if (voice) return Math.min(300, maxWork);
  // Pointing at the bar shows Settings in the field's room. Growing from the
  // center would move the microphone out from under the pointer.
  if (mode === "idle" && (!hint || input.value))
    return Math.min(input.value || keyboardDraft ? 520 : 300, maxWork);
  if (mode === "listening" && !said) return Math.min(300, maxWork);
  const style = getComputedStyle(input);
  measure.font = style.font || style.fontSize + " sans-serif";
  const extra = { listening: 180, paused: 88 + $("carry").offsetWidth };
  return Math.min(
    maxWork,
    400,
    Math.max(
      300,
      Math.ceil(measure.measureText(said || hint).width) + (extra[mode] || 118),
    ),
  );
}
function resize(width, height) {
  if (width === size.width && height === size.height) return;
  size = { width, height };
  sky.send("resize", width, height);
}
function fit() {
  setRoom();
  const width = wantedWidth();
  panel.style.width = width + "px";
  const height = panel.offsetHeight;
  if (!height) return;
  resize(Math.max(width, size.width), Math.max(height, size.height));
  clearTimeout(shrink);
  shrink = setTimeout(() => resize(width, panel.offsetHeight || height), 430);
}
new ResizeObserver(fit).observe(panel);
// Moving to a shorter display can leave the panel itself unchanged. Fit
// open pages on a screen change and read the work area when opening one.
function setRoom() {
  const room = Math.max(160, (screen.availHeight || 800) - 24);
  panel.style.setProperty("--room", room + "px");
}
setRoom();
screen.addEventListener?.("change", fit);

function announce(text) {
  if ($("live").textContent !== text) $("live").textContent = text;
}
const stateLabels = {
  idle: "Idle",
  typing: "Typing",
  listening: "Listening",
  muted: "Muted",
  recording: "Recording",
  working: "Working",
  waiting: "Needs approval",
  paused: "Paused",
  done: "Done",
  error: "Error",
};
let taskExpanded = false;
const recentStatus = [];
function taskView(state, detail) {
  const toggle = $("task-toggle");
  const pane = $("task-detail");
  toggle.hidden = !detail || !$("sheet").hidden || !$("settings").hidden;
  if (toggle.hidden) taskExpanded = false;
  toggle.title = tr("Task details");
  toggle.setAttribute("aria-label", toggle.title);
  toggle.setAttribute("aria-expanded", String(taskExpanded));
  pane.hidden = !taskExpanded;
  if (!taskExpanded) {
    pane.replaceChildren();
    return;
  }
  // Status events are observations, not receipts for successful actions.
  const previous = recentStatus.filter((item) => item !== detail);
  pane.replaceChildren(
    h("b", null, state),
    h("p", { dir: "auto" }, detail),
    ...(previous.length
      ? [
          h("b", null, tr("Recent activity")),
          h(
            "ol",
            null,
            ...previous.map((item) => h("li", { dir: "auto" }, item)),
          ),
        ]
      : []),
  );
}
$("task-toggle").onclick = () => {
  taskExpanded = !taskExpanded;
  refresh();
};
function refresh() {
  const typed = !!input.value.trim();
  input.rows = input.value.includes("\n") ? 2 : 1;
  const idle = mode === "idle";
  const running =
    voice || busy || ["listening", "working", "waiting"].includes(mode);
  const recording = mode === "recording";
  const state =
    idle && (typed || keyboardDraft)
      ? "typing"
      : idle &&
          (hint ||
            (!$("sheet").hidden && $("sheet").dataset.failure === "true"))
        ? "error"
        : idle && busy
          ? "working"
          : mode === "listening" && muted
            ? "muted"
            : mode;
  const label = tr(stateLabels[state] || stateLabels.idle);
  if (panel.dataset.state !== state && !practice && $("sheet").hidden)
    announce(said && said !== label ? label + ". " + said : label);
  panel.dataset.state = state;
  $("state-label").textContent = label;
  $("state-label").title = label;
  taskView(
    label,
    ["working", "paused", "done"].includes(mode) &&
      (said !== label || recentStatus.length > 1)
      ? said
      : state === "error"
        ? hint
        : "",
  );
  panel.classList.toggle(
    "wide",
    idle && (over || typed || !$("settings").hidden),
  );
  panel.classList.toggle("listening", mode === "listening");
  panel.classList.toggle("heard", mode === "listening" && !!said);
  // An input method such as Korean only works in a field that has the
  // keyboard. While typing is possible the field is there, only unseen.
  const unseen = !idle && typable();
  const back = input.hidden;
  panel.classList.toggle("unseen", unseen);
  input.hidden = !idle && !unseen;
  const hasReply = !$("sheet").hidden && $("sheet").dataset.kind === "reply";
  input.placeholder = lesson
    ? lesson.editor
      ? tr("Edit workflow…")
      : tr("Learning · {count}/8", { count: lesson.count })
    : hasReply
      ? tr("Ask a follow-up…")
      : hint || (prefs?.oneWindow ? tr("One window only") : tr("Ask RYNDAI…"));
  closeReply.hidden = !!lesson || !hasReply || !idle || running;
  closeReply.title = tr("Close");
  closeReply.setAttribute("aria-label", closeReply.title);
  $("words").hidden = idle || !said || (mode !== "listening" && said === label);
  $("words").textContent = said;
  $("rec").hidden = !recording;
  $("wave").hidden = mode !== "listening";
  $("actions").disabled = !idle || !!practice;
  if (!idle || !$("settings").hidden || !$("sheet").hidden) setActions(false);
  $("gear").hidden = !idle || !!prefs?.wayland;
  const open = !$("settings").hidden;
  $("keyboard").hidden =
    !idle ||
    running ||
    typed ||
    keyboardDraft ||
    open ||
    !!lesson ||
    !!practice ||
    !$("sheet").hidden;
  $("keyboard").title = tr("Type instead");
  $("keyboard").setAttribute("aria-label", $("keyboard").title);
  $("gear").replaceChildren(draw(open ? "close" : "gear"));
  $("gear").title = tr(open ? "Close" : "Settings");
  $("gear").setAttribute("aria-label", $("gear").title);
  $("carry").hidden = mode !== "paused";
  $("mark").hidden = !["working", "done"].includes(mode);
  $("mark").className = "st " + (mode === "done" ? "ok" : "go");
  $("stop").hidden = !(running || recording || lesson || mode === "paused");
  $("mute").hidden = !voice || !stream;
  $("mute").setAttribute("aria-pressed", String(muted));
  $("mute").setAttribute("aria-label", tr("Mute"));
  $("mute").title = muted ? tr("Unmute microphone") : tr("Mute microphone");
  // Typing works without a microphone. The button then sends what's written.
  const voiceOff =
    !!lesson || prefs?.oneWindow || prefs?.wayland || prefs?.voice === false;
  $("go").hidden =
    running || recording || ["paused", "done"].includes(mode)
      ? true
      : (voiceOff || keyboardDraft) && !typed;
  $("go").classList.toggle("mic", !typed);
  $("go").classList.toggle("stop", typed);
  $("go").replaceChildren(draw(typed ? "send" : "mic"));
  $("go").title = tr(typed ? "Send" : "Start listening");
  $("go").setAttribute("aria-label", $("go").title);
  if (mode === "listening") wave.start();
  else wave.stop();
  // The button that had the keyboard may just have gone.
  const at = document.activeElement;
  if (
    (unseen || (idle && back && !open)) &&
    (!at || at === document.body || at.closest("[hidden]"))
  )
    input.focus();
  fit();
}
function show(next, text = "") {
  clearTimeout(doneTimer);
  clearInterval(recordTimer);
  mode = next;
  if (next === "idle" || next === "listening") recentStatus.length = 0;
  if (next === "working" && text && text !== recentStatus.at(-1)) {
    recentStatus.push(text);
    if (recentStatus.length > 5) recentStatus.shift();
  }
  said = text;
  hint = "";
  if (!["idle", "listening"].includes(next)) closeSheet();
  announce(next === "listening" ? tr("Listening") : text);
  refresh();
}
let updateRequest,
  // The button of a pause that Enter in the empty bar presses.
  carryOn;
function answerUpdate(action = "dismiss") {
  if (updateRequest === undefined) return;
  sky.send("next", action, updateRequest);
  updateRequest = undefined;
}
function closeSheet() {
  answerUpdate();
  carryOn = undefined;
  $("sheet").hidden = true;
  $("sheet").dataset.kind = "";
  $("sheet").dataset.failure = "";
  $("sheet").replaceChildren();
}
function openSheet(kind, ...nodes) {
  // A replacement can arrive without first closing the old sheet.
  answerUpdate();
  carryOn = undefined;
  if (!$("settings").hidden) closeSettings();
  $("sheet").replaceChildren(...nodes.filter(Boolean));
  $("sheet").dataset.kind = kind;
  if (kind !== "notice") $("sheet").dataset.failure = "";
  $("sheet").hidden = false;
  $("sheet").scrollTop = 0;
  refresh();
}

// Replies are data. Only bold, lists and web addresses get any formatting.
function inline(text) {
  return text
    .split(/(\*\*[^*\n]+\*\*|https:\/\/[^\s<>"”)\]]+[^\s<>"”)\].,;:!?])/)
    .filter(Boolean)
    .map((part) =>
      part.startsWith("**") && part.endsWith("**") && part.length > 4
        ? h("b", null, part.slice(2, -2))
        : part.startsWith("https://")
          ? h(
              "a",
              {
                role: "link",
                tabindex: "0",
                onclick: () => sky.invoke("openLink", part).catch(fail),
                onkeydown: (e) => e.key === "Enter" && e.currentTarget.click(),
              },
              part,
            )
          : part,
    );
}
// The same marks would only be noise to a screen reader.
const withoutMarks = (text) =>
  text
    .replace(/\*\*([^*\n]+)\*\*/g, "$1")
    .replace(/^[^\S\n]*#{1,6}[^\S\n]+/gm, "");
function reply(text) {
  const node = h(".reply", {
    role: "region",
    "aria-label": tr("Answer"),
    tabindex: "0",
    dir: "auto",
    lang: input.lang,
  });
  let list;
  for (const line of text.split("\n")) {
    // Numbers have room for two digits. A year at the start of a line is text.
    const item = /^\s*(?:([-*•])|(\d{1,2})[.)])\s+(.+)/.exec(line);
    if (item) {
      const [, bullet, number, content] = item;
      const kind = bullet ? "ul" : "ol";
      // A blank line or a bullet between two steps starts another list. Count
      // on from the number in the reply, or every step would be number 1.
      if (list?.localName !== kind)
        node.append((list = h(kind, { start: number })));
      list.append(h("li", null, ...inline(content)));
      continue;
    }
    list = null;
    const plain = line.trim().replace(/^#{1,6}\s+/, "");
    if (plain) node.append(h("p", null, ...inline(plain)));
  }
  return node;
}
// Keep the scroll container and unchanged paragraphs while the answer grows.
// Replacing the sheet on each update drops keyboard focus and text selection.
function showReply(text) {
  const next = reply(text);
  const current = document.querySelector("#sheet .reply");
  if (!current) return openSheet("reply", next);
  const top = current.scrollTop;
  const focused = current.contains(document.activeElement);
  current.lang = next.lang;
  let index = 0;
  for (const child of [...next.children]) {
    const old = current.children[index++];
    if (!old) current.append(child);
    else if (!old.isEqualNode(child)) old.replaceWith(child);
  }
  while (current.children.length > index) current.lastChild.remove();
  if (focused && !current.contains(document.activeElement))
    current.focus({ preventScroll: true });
  current.scrollTop = top;
  refresh();
}
// A problem or a decision. The main process sends the words and names the
// action behind each button. Nothing here can approve anything.
function notice({
  title,
  text,
  captureCode,
  left,
  right,
  progress,
  updateRequest: request,
}) {
  const screenIssue =
    prefs?.platform === "win32" &&
    [
      tr("RYNDAI couldn’t see the screen."),
      tr(
        "RYNDAI couldn’t see the screen. Check screen capture in Windows Settings.",
      ),
      tr("Screen sharing is off."),
      tr("Choose a screen in Settings → More."),
    ].includes(text);
  if (screenIssue) {
    title = tr("Screen access unavailable");
    if (captureCode === "NotAllowedError" || captureCode === "SecurityError")
      text = tr("Check screen capture in Windows Settings.");
    left = { label: tr("Close"), act: "dismiss" };
    right = { label: tr("Screen sharing"), act: "settings", page: "more" };
  }
  mode = "idle";
  said = "";
  const button = (kind, b) =>
    btn(kind, b.label, () => {
      if (request !== undefined) {
        if (request !== updateRequest) return;
        answerUpdate(b.act);
      }
      closeSheet();
      refresh();
      if (request !== undefined) return;
      if (b.act === "settings") openSettings(b.page);
      else if (b.act === "mic") sky.invoke("permissions", "mic").catch(fail);
      else sky.send("next", b.act);
    });
  const buttons = [left && button("sec", left), right && button("pri", right)];
  $("sheet").dataset.failure = String(
    screenIssue || title === tr("That didn’t work"),
  );
  openSheet(
    "notice",
    h("b.sh", null, title),
    h("p.sp2", { dir: "auto" }, text),
    screenIssue &&
      captureCode &&
      h(
        "details",
        null,
        h("summary", null, tr("Task details")),
        h("p.sp2", null, "getDisplayMedia · " + captureCode),
      ),
    screenIssue && captureCheck(),
    progress !== undefined &&
      h(".prog", null, h("i", { style: `width:${progress}%` })),
    (left || right) && two(...buttons.filter(Boolean)),
  );
  updateRequest = request;
  if (right?.act === "carry") carryOn = buttons[1];
  announce(title + ". " + text);
}
// Something to say when the bar has nothing else to show. It never covers a
// reply, a problem or Settings, and never interrupts listening.
let offered,
  closing,
  settled = false;
function offer(data = offered) {
  offered = data;
  if (!data || !settled) return;
  if (lesson || voice || busy || starting !== undefined || mode !== "idle")
    return;
  if (!$("settings").hidden || !$("sheet").hidden || input.value.trim()) return;
  offered = undefined;
  notice(data);
  $("sheet").dataset.kind = "offer";
  closing = data.close;
  if (data.seen) sky.send("next", data.seen);
}
function fail(e) {
  notice({
    captureCode: e?.captureCode,
    title: tr("That didn’t work"),
    text: tr(reason(e)),
    right: { label: tr("Close"), act: "dismiss" },
  });
}
function finish({ kind, text, notice: problem }) {
  clearTimeout(startErrorTimer);
  if (kind === "notice") return notice(problem);
  if (kind === "paused") return show("paused", text);
  if (kind === "missed" && !text) return show(voice ? "listening" : "idle");
  if (kind === "missed" || kind === "note") {
    show("idle");
    hint = text;
    announce(text);
    doneTimer = setTimeout(() => {
      show(voice ? "listening" : "idle");
    }, 5000);
    return refresh();
  }
  if (kind === "reply") {
    show(voice ? "listening" : "idle");
    showReply(text);
    return announce(withoutMarks(text));
  }
  show("done", text);
  doneTimer = setTimeout(() => {
    if (mode === "done") show(voice ? "listening" : "idle");
  }, 2000);
}

panel.onmouseenter = () => {
  over = true;
  refresh();
};
panel.onmouseleave = () => {
  over = false;
  refresh();
};
input.oninput = () => {
  typing();
  refresh();
  if (!lesson && !prefs?.wayland && input.value.length === 1) sky.send("warm");
};
$("gear").onfocus = () => {
  over = true;
  refresh();
};
$("gear").onblur = () => {
  over = panel.matches(":hover");
  refresh();
};
function setActions(open) {
  $("quick-links").hidden = !open;
  $("actions").setAttribute("aria-expanded", String(open));
}
$("actions").onclick = () => setActions($("quick-links").hidden);
$("quick-links")?.addEventListener("click", async (e) => {
  const btn = e.target.closest(".qlink");
  if (!btn) return;
  const cmd = btn.dataset.cmd;
  const act = btn.dataset.act;
  if (act === "toggle-screen") {
    const next = !(prefs?.screenSharing === true);
    const updated = await sky
      .invoke("set", "screenSharing", next)
      .catch(() => null);
    if (updated) {
      prefs = updated;
      btn.textContent = prefs.screenSharing
        ? tr("Screen: On")
        : tr("Screen: Off");
      refresh();
    }
    return;
  }
  setActions(false);
  if (cmd) {
    sky.send("command", cmd);
  } else if (act === "voice") {
    $("go").click();
  } else if (act === "settings") {
    $("gear").click();
  }
});
function releaseDisplay() {
  $("sharing-source").hidden = true;
  $("sharing-source").textContent = "";
  $("sharing-source").title = "";
  displayVersion++;
  lastSample = null;
  pendingFrame?.finish();
  if (recorder?.state === "recording") recorder.stop();
  const current = display;
  display = null;
  opening = null;
  video.srcObject = null;
  frameCanvas.width = 0;
  current?.getTracks().forEach((t) => t.stop());
}
function reset() {
  version++;
  keyboardDraft = false;
  releaseDisplay();
  clearTimeout(audioTimer);
  context?.close();
  context = null;
  stream?.getTracks().forEach((t) => t.stop());
  stream = null;
  muted = false;
  voice = audioReady = busy = waiting = false;
  if (!["idle", "done", "paused"].includes(mode)) show("idle");
  refresh();
}
// Opening Settings ends listening and screen sharing, also when voice is
// still connecting.
function stopListening() {
  if (!voice && starting !== version) return;
  reset();
  sky.send("stop");
}
let silent = false;
async function startVoice(automatic, trialId) {
  const v = version;
  const session = await sky.invoke("voice", automatic, trialId);
  if (v !== version || !session) return;
  voice = true;
  show("listening");
  const mic = await navigator.mediaDevices
    .getUserMedia({
      audio: {
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
      },
    })
    .catch(() => null);
  if (v !== version) {
    mic?.getTracks().forEach((t) => t.stop());
    return;
  }
  // No microphone is connected, or the system or another app keeps it. Opening
  // the bar says so once. Later only somebody who asks to speak hears about it.
  if (!mic) {
    const known = automatic && silent;
    silent = true;
    sky.send("stop", ...(known ? [] : ["microphone"]));
    return reset();
  }
  silent = false;
  stream = mic;
  function audioFailed() {
    if (v !== version) return;
    sky.send("stop", "microphone");
    // Drop queued audio and release capture before the main process replies.
    reset();
  }
  const track = mic.getAudioTracks()[0];
  if (!track || track.readyState === "ended") return audioFailed();
  track.onended = audioFailed;
  refresh();
  // Even complete silence produces a block every 20 ms. Start the deadline
  // after permission is granted, and avoid scheduling a timer per block.
  let lastBlock = performance.now();
  function checkAudio() {
    if (v !== version) return;
    const remaining = 5000 - (performance.now() - lastBlock);
    if (remaining <= 0) return audioFailed();
    audioTimer = setTimeout(checkAudio, remaining);
  }
  checkAudio();
  const rate = session.rate || 24000;
  context = new AudioContext({ sampleRate: rate });
  await context.audioWorklet.addModule("audio.js");
  if (v !== version) return;
  const processor = new AudioWorkletNode(context, "pcm");
  processor.onprocessorerror = audioFailed;
  processor.port.onmessage = ({ data }) => {
    if (!voice || v !== version) return;
    if (data?.byteLength !== rate / 25) return audioFailed();
    lastBlock = performance.now();
    if (muted) return;
    if (!audioReady) {
      audioReady = true;
      refresh();
    }
    wave.set(loudness(data));
    sky.send("audio", data);
  };
  context
    .createMediaStreamSource(stream)
    .connect(processor)
    .connect(context.destination);
  await context.resume();
  if (v === version && session.capture) {
    try {
      await capture();
      if (v !== version || !display || !voice) return;
      const shared = display.getVideoTracks()[0];
      if (shared?.readyState !== "live" || shared.muted) return;
      const source = $("sharing-source");
      const name = shared.label?.trim();
      const surface = shared.getSettings?.().displaySurface;
      source.textContent =
        name || tr(surface === "window" ? "Window" : "Screen");
      source.title = tr("Sharing screen") + " · " + source.textContent;
      source.setAttribute("aria-label", source.title);
      source.hidden = false;
      fit();
    } catch (error) {
      // Cancelling one screen request leaves the microphone running. So does a
      // refusal by Windows. A request that needs the screen asks again, and
      // then says what's wrong or gets a single picture.
      if (error !== screenCancelled && error.message !== refused) throw error;
    }
  }
}
$("command").onsubmit = async (e) => {
  e.preventDefault();
  if (input.value.trim()) {
    keyboardDraft = false;
    clearTimeout(startErrorTimer);
    closeSheet();
    // Keep a rejected edit in place. Only the main process can end review.
    if (lesson?.editor) sky.send("command", input.value, lesson.editor);
    else {
      sky.send("command", input.value);
      input.value = "";
    }
    refresh();
  } else if (keyboardDraft) return;
  else if (carryOn) carryOn.onclick();
  else if (lesson || prefs?.wayland || prefs?.voice === false) return;
  else if (voice) sky.send("stop");
  else await beginVoice();
};
// A second press while voice is still connecting would open another
// microphone that Stop never releases.
let starting;
// Stop clears the bar before a startup error shows. Only a new message or
// request may replace that error.
let startErrorTimer;
async function beginVoice(automatic = false, trialId) {
  if (lesson || starting === version) return;
  clearTimeout(startErrorTimer);
  if ($("sheet").dataset.kind === "offer") closeSheet();
  const requested = (starting = version);
  try {
    await startVoice(automatic, trialId);
  } catch (e) {
    // Stop can close the AudioContext while addModule is still loading.
    // A cancelled start must never shut down the next recording.
    if (requested !== version) return;
    sky.send("stop");
    startErrorTimer = setTimeout(() => fail(e), 60);
  } finally {
    if (starting === requested) starting = undefined;
  }
}
// The bar was just opened. Listen, unless there's something to read first or
// the microphone isn't allowed yet. Opening the bar never asks for that.
let opened = false,
  // From opening until the first words. Typing is still possible then.
  waiting = false;
async function listenOnOpen() {
  if (!opened || !settled) return;
  opened = false;
  if (
    lesson ||
    prefs.oneWindow ||
    !prefs.onboarded ||
    !prefs.configured ||
    !prefs.autoListen
  )
    return;
  if (!["ready", "test"].includes(prefs.permissions.mic)) return;
  if (voice || busy || mode !== "idle" || input.value) return;
  if (!$("settings").hidden || !$("sheet").hidden) return;
  waiting = true;
  await beginVoice(true);
}
// Typing instead of speaking goes into the bar and stops listening. Words that
// were heard are already a request.
const ended = () => ["paused", "done"].includes(mode);
function typable() {
  return (
    $("settings").hidden &&
    (waiting || ended() || (mode === "listening" && !said))
  );
}
function typing() {
  if (!typable()) return;
  const quiet = ended() && !voice;
  if (ended()) show("idle");
  // After a pause the microphone can still be on.
  if (!quiet) {
    reset();
    sky.send("stop");
  }
}
// A key pressed anywhere else in the bar, such as on Stop.
function typeInstead(e) {
  if (e.target === input || !typable()) return;
  if (e.metaKey || e.ctrlKey || e.altKey || [...e.key].length !== 1) return;
  if (e.key === " " && e.target.closest?.("button")) return;
  e.preventDefault();
  typing();
  input.value += e.key;
  refresh();
  input.focus();
}
// A click on the words or the wave leaves the keyboard with the field.
$("command").onmousedown = (e) => {
  if (!panel.classList.contains("unseen") || e.target.closest("button")) return;
  e.preventDefault();
  input.focus();
};
closeReply.onclick = () => {
  if (closeReply.hidden || $("sheet").dataset.kind !== "reply") return;
  closeSheet();
  refresh();
  sky.send("hide");
};
$("stop").onclick = () => sky.send("stop");
$("keyboard").onclick = () => {
  if (mode !== "idle" || busy || voice || lesson) return;
  keyboardDraft = true;
  setActions(false);
  refresh();
  input.focus();
};
$("mute").onclick = (event) => {
  if (!event.isTrusted || !voice || !stream) return;
  muted = !muted;
  for (const track of stream.getAudioTracks()) track.enabled = !muted;
  if (muted) wave.set(0);
  refresh();
};
$("carry").onclick = () => sky.send("next", "carry");
document.onkeydown = (e) => {
  if (e.isComposing) return;
  // Sending clears the prompt and turns Send into the microphone button.
  // A held Enter on either control must not toggle voice.
  if (
    e.key === "Enter" &&
    e.repeat &&
    (e.target === input || e.target === $("go"))
  )
    return e.preventDefault();
  // There is nothing to send while the field can't be seen.
  if (e.key === "Enter" && e.target === input && mode !== "idle") {
    e.preventDefault();
    if (mode === "paused") $("carry").onclick();
    return;
  }
  if (e.key === "Enter" && e.target === input) {
    if (e.shiftKey) return;
    return $("command").onsubmit(e);
  }
  // The practice buttons are in a separate window. Cross over only at
  // the ends of the idle bar, leaving the usual Tab order intact inside it.
  if (
    practice &&
    e.key === "Tab" &&
    !e.ctrlKey &&
    !e.altKey &&
    !e.metaKey &&
    mode === "idle" &&
    !voice &&
    !busy &&
    $("settings").hidden &&
    $("sheet").hidden &&
    e.target === (e.shiftKey ? input : lastBarButton())
  ) {
    e.preventDefault();
    return sky.send("next", e.shiftKey ? "practice:last" : "practice");
  }
  if (e.key !== "Escape") return typeInstead(e);
  setActions(false);
  const now = Date.now();
  if (now - lastEscapeAt <= 1000) {
    lastEscapeAt = 0;
    // The main process also stops work on hide. Keep active Stop visible.
    return sky.send(
      mode === "idle" && !busy && !voice && !lesson ? "hide" : "stop",
    );
  }
  lastEscapeAt = now;
  if (taskExpanded) {
    taskExpanded = false;
    refresh();
    $("task-toggle").focus();
  } else if (!$("settings").hidden) settingsBack();
  else if (lesson) sky.send("stop");
  else if (document.activeElement === input && (input.value || keyboardDraft)) {
    keyboardDraft = false;
    input.value = "";
    refresh();
  } else if (!$("sheet").hidden) {
    const { kind } = $("sheet").dataset;
    if (kind === "notice" && updateRequest === undefined)
      sky.send("next", "dismiss");
    if (kind === "offer" && closing) sky.send("next", closing);
    closeSheet();
    refresh();
  } else sky.send("hide");
};
const screenCancelled = Error("Cancelled");
const refused =
  "RYNDAI couldn’t see the screen. Check screen capture in Windows Settings.";
function capture() {
  if (opening) return opening;
  if (display) return Promise.resolve();
  const v = displayVersion;
  opening = (async () => {
    let s;
    try {
      s = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: false,
      });
    } catch (cause) {
      if (v !== displayVersion) throw screenCancelled;
      const denied = cause?.name === "NotAllowedError";
      const reason =
        prefs?.platform === "win32" && cause?.name === "NotReadableError"
          ? refused
          : "RYNDAI couldn’t see the screen.";
      const error = Error(reason, { cause });
      error.captureCode = denied ? "NotAllowedError" : cause?.name;
      throw error;
    }
    if (v !== displayVersion) {
      s.getTracks().forEach((t) => t.stop());
      throw screenCancelled;
    }
    display = s;
    const track = s.getVideoTracks()[0];
    if (!track || track.readyState === "ended")
      throw Error("No screen image from the desktop.");
    track.onended = () => {
      if (s === display) sky.send("stop");
    };
    video.srcObject = s;
    await video.play();
    if (v !== displayVersion) throw screenCancelled;
    // play() can resolve before Chromium presents the first desktop frame.
    // A static source may never post a second frame, so the wait is bounded.
    if (
      typeof video.readyState === "number" &&
      typeof video.requestVideoFrameCallback === "function"
    ) {
      await waitForMonitor(track, 350).promise;
      if (v !== displayVersion || s !== display) throw screenCancelled;
      if (
        video.readyState < 2 ||
        !video.videoWidth ||
        !video.videoHeight ||
        track.readyState !== "live" ||
        track.muted
      ) {
        const error = Error("No screen image from the desktop.");
        error.captureCode = "InvalidStateError";
        throw error;
      }
    }
    opening = null;
  })().catch((error) => {
    if (v !== displayVersion) throw screenCancelled;
    releaseDisplay();
    throw error;
  });
  return opening;
}
const frameCanvas = document.createElement("canvas");
let lastSample,
  pendingFrame,
  captureEpoch = 0;

// Live samples about once a second. A burst of video frames is a hint
// that the monitor may still be presenting a scroll when the user asks.
function noteSample(track, previous) {
  try {
    if (
      track.getSettings().displaySurface !== "monitor" ||
      track.readyState !== "live" ||
      track.muted
    )
      return;
    const count = video.getVideoPlaybackQuality().totalVideoFrames;
    if (!Number.isSafeInteger(count) || count < 1) return;
    const at = performance.now();
    const elapsed = previous && at - previous.at;
    const moving =
      previous?.track === track &&
      elapsed >= 800 &&
      elapsed <= 1500 &&
      count - previous.count >= 8;
    lastSample = { track, at, count, moving };
  } catch {
    // Missing playback metadata leaves ordinary sampling unchanged.
  }
}

// The first callback can still present the old page. A still desktop
// might never produce another frame, so bound the wait before drawing.
function waitForMonitor(track, limit = 120) {
  const { promise, resolve } = Promise.withResolvers();
  const wait = { track, promise, finish };
  pendingFrame = wait;
  let callback,
    remaining = 2;
  const timer = setTimeout(finish, limit);
  function finish() {
    if (pendingFrame !== wait) return;
    pendingFrame = null;
    clearTimeout(timer);
    try {
      if (callback != null) video.cancelVideoFrameCallback(callback);
    } catch {
      // A track can disappear before the timer fires. Ignore late callbacks.
    }
    resolve();
  }
  function next() {
    if (pendingFrame !== wait) return;
    try {
      callback = video.requestVideoFrameCallback(() =>
        --remaining ? next() : finish(),
      );
    } catch {
      finish();
    }
  }
  next();
  return wait;
}
async function media(kind, arg, fresh = false, windowOnly = false) {
  if (fresh) {
    // Bind every GNOME recording to a new verified source. Leave the voice
    // session and any newer recording alone on failure or cancellation.
    releaseDisplay();
    const current = displayVersion;
    try {
      return await media(kind, arg, false, windowOnly);
    } finally {
      if (current === displayVersion) releaseDisplay();
    }
  }
  const current = displayVersion,
    epoch = captureEpoch;
  await capture();
  if (current !== displayVersion) throw screenCancelled;
  const track = display.getVideoTracks()[0];
  if (
    windowOnly &&
    (track?.getSettings?.().displaySurface !== "window" ||
      track.readyState !== "live" ||
      track.muted)
  ) {
    releaseDisplay();
    throw Error(
      "Focus the window, open the bar with your shortcut and type “use this window”.",
    );
  }
  const previous = lastSample;
  lastSample = null;
  if (!windowOnly && kind === "frame" && arg === "listening")
    noteSample(display.getVideoTracks()[0], previous);
  if (!windowOnly && kind === "frame" && arg === "request") {
    if (epoch !== captureEpoch) throw screenCancelled;
    let wait = pendingFrame;
    if (
      !wait &&
      previous?.moving &&
      performance.now() - previous.at <= 1500 &&
      previous.track === display.getVideoTracks()[0] &&
      typeof video.requestVideoFrameCallback === "function" &&
      typeof video.cancelVideoFrameCallback === "function"
    )
      wait = waitForMonitor(previous.track);
    if (wait) {
      await wait.promise;
      if (
        current !== displayVersion ||
        epoch !== captureEpoch ||
        display?.getVideoTracks()[0] !== wait.track ||
        wait.track.readyState !== "live" ||
        wait.track.muted
      )
        throw screenCancelled;
    }
  }
  if (kind === "record") {
    const parts = [];
    const blob = await new Promise((resolve, reject) => {
      recorder = new MediaRecorder(display, { mimeType: "video/webm" });
      const current = recorder;
      current.ondataavailable = (e) => parts.push(e.data);
      current.onerror = () => reject(Error("Recording failed"));
      current.onstop = () => resolve(new Blob(parts));
      current.start();
      setTimeout(() => {
        if (current.state === "recording") current.stop();
      }, arg * 1000);
    });
    const bytes = await blob.arrayBuffer();
    if (
      current !== displayVersion ||
      epoch !== captureEpoch ||
      track !== display?.getVideoTracks()[0] ||
      track?.readyState === "ended" ||
      track?.muted
    )
      throw screenCancelled;
    return bytes;
  }
  const { videoWidth: w, videoHeight: h } = video;
  if (track.readyState === "ended" || track.muted || w === 0 || h === 0) {
    releaseDisplay();
    throw Error("No screen image from the desktop.");
  }
  if (kind === "zoom") return detailSample(frameCanvas, video, arg);
  if (kind !== "crop")
    return drawScreen(frameCanvas, video, { x: 0, y: 0, width: w, height: h });
  const c = document.createElement("canvas");
  const r = arg;
  c.width = Math.max(1, Math.round((w * r.w) / 1000));
  c.height = Math.max(1, Math.round((h * r.h) / 1000));
  c.getContext("2d").drawImage(
    video,
    (w * r.x) / 1000,
    (h * r.y) / 1000,
    (w * r.w) / 1000,
    (h * r.h) / 1000,
    0,
    0,
    c.width,
    c.height,
  );
  return c.toDataURL();
}
function record(seconds) {
  const started = performance.now();
  const clock = (s) =>
    Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
  const tick = () => {
    said = tr("Recording, {now} of {total}", {
      now: clock(
        Math.min(seconds, Math.floor((performance.now() - started) / 1000)),
      ),
      total: clock(seconds),
    });
    refresh();
  };
  show("recording");
  tick();
  announce(said);
  recordTimer = setInterval(tick, 500);
}
sky.on("ui", async (name, data) => {
  switch (name) {
    case "prefs":
      applyPrefs(data);
      break;
    case "open":
      openSettings(data);
      break;
    case "practice":
      if (!data) {
        if ($("live").textContent === practice) announce("");
        input.removeAttribute("aria-description");
        practice = "";
        break;
      }
      practice = [
        data.title,
        data.text,
        tr("Press Shift+Tab for {button}.", { button: data.button }),
      ].join(" ");
      input.setAttribute("aria-description", practice);
      announce(practice);
      break;
    case "focus":
      if ($("settings").hidden)
        (practice && data === "last" ? lastBarButton() : input).focus();
      break;
    case "opened":
      // Opening the bar again starts something new.
      if (mode === "paused") show("idle");
      opened = true;
      listenOnOpen();
      break;
    case "draft":
      input.value = data;
      refresh();
      break;
    case "lesson":
      if (!data) {
        if (lesson?.editor) input.value = "";
        if ($("sheet").dataset.kind === "reply") closeSheet();
      }
      lesson = data;
      if (lesson?.editor) {
        input.value = lesson.draft;
        input.focus();
      }
      refresh();
      break;
    case "listen":
      if (!voice) beginVoice(false, data);
      // Carry on can arrive before the first transcript, with the mic still on.
      else if (mode === "paused") show("listening");
      break;
    case "review":
      // The question has its own window, right on top of the bar.
      if (data) show("waiting", tr("Waiting for you"));
      else if (mode === "waiting") show(voice ? "listening" : "working");
      break;
    case "status":
      clearTimeout(startErrorTimer);
      if (mode === "waiting" || mode === "recording") break;
      if (voice) waiting = false;
      show("working", data);
      break;
    case "listening":
      if (voice) show("listening");
      break;
    case "answering": {
      clearTimeout(startErrorTimer);
      // A reply that is still being written.
      mode = "working";
      said = tr("Answering");
      showReply(data);
      break;
    }
    case "partial":
      if (mode === "listening") {
        waiting = false;
        said = data;
        refresh();
      }
      break;
    case "record":
      record(data);
      break;
    case "end":
      finish(data);
      break;
    case "busy":
      busy = data;
      if (!busy && ["working", "recording", "waiting"].includes(mode))
        show(voice ? "listening" : "idle");
      refresh();
      break;
    case "offer":
      // Nothing to offer any more, for example after a rejected update.
      if (!data && $("sheet").dataset.kind === "offer") closeSheet();
      offer(data ?? null);
      break;
    case "update":
      // Progress stays where it is. Closing it doesn't stop the download.
      if ($("sheet").dataset.kind === "update")
        $("sheet").querySelector(".prog i").style.width = data.percent + "%";
      else if (!data.percent) {
        notice({ ...data, progress: 0 });
        $("sheet").dataset.kind = "update";
      }
      break;
    case "reset":
      reset();
      break;
    case "release":
      // A previous task can finish while the microphone is opening.
      releaseDisplay();
      break;
    case "cancel":
      captureEpoch++;
      pendingFrame?.finish();
      // Keep a ready stream for this voice session. A pending open belongs
      // to the cancelled command and must not hold up its replacement.
      if (opening) releaseDisplay();
      else if (recorder?.state === "recording") recorder.stop();
      break;
    case "media":
      try {
        sky.send(
          "result",
          data.id,
          await media(data.kind, data.arg, data.fresh, data.windowOnly),
        );
      } catch (e) {
        if (e.captureCode && data.diagnostics)
          sky.send("result", data.id, null, e.message, e.captureCode);
        else sky.send("result", data.id, null, e.message);
      }
  }
});
