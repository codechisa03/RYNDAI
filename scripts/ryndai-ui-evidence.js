// Run with Electron and --force-device-scale-factor=1 (or 1.25, 1.5, 2).
// Uses only packaged renderer files and their real isolated preloads.
// Synthetic preferences and proposals never enter the product's main process.
const { app, BrowserWindow, ipcMain, session } = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const { setTimeout: wait } = require("node:timers/promises");
const { translate } = require("../app/i18n");
const { question } = require("../app/controls/question");
const source = path.resolve(__dirname, "../app");
const root = path.resolve(__dirname, "../docs/design");
app.setPath("userData", fs.mkdtempSync(path.join(os.tmpdir(), "ryndai-ui-")));
app.commandLine.appendSwitch("force-prefers-reduced-motion");
const scale = Number(
  app.commandLine.getSwitchValue("force-device-scale-factor") || 1,
);
if (![1, 1.25, 1.5, 2].includes(scale)) throw Error("Unexpected scale");
const prefs = {
  platform: "win32",
  voice: false,
  language: "auto",
  configured: true,
  provider: "openrouter",
  shortcutKeys: ["Ctrl", "Space"],
  models: {},
  permissions: { mic: "allow", screen: "ready", input: "ready" },
  languages: [
    { id: "en", name: "English" },
    { id: "ta", name: "தமிழ்" },
  ],
  screens: [{ id: "auto", selected: true, name: "Active screen" }],
  credentials: {},
  locale: "en",
  onboarded: false,
  screenSharing: true,
};
const report = [];
const errors = [];
const tests = [];
let finishes = 0;
function check(name, pass) {
  tests.push({ locale: prefs.locale, name, pass: !!pass });
  if (!pass) errors.push({ locale: prefs.locale, name });
}
ipcMain.handle("settings", () => prefs);
ipcMain.handle("setup", (_, name) => {
  if (name === "finish") finishes++;
  return { step: "welcome" };
});
ipcMain.handle("set", (event, key, value) => {
  if (event.sender.getURL().endsWith("/bar.html") && key === "screenSharing")
    return { ...prefs, screenSharing: value };
  if (!["voice", "screenSharing"].includes(key) || value !== false)
    throw Error("This harness only tests skipping optional access");
  return { ...prefs, [key]: false };
});
ipcMain.handle("connector", () => {});
ipcMain.handle("account", () => new Promise(() => {}));
ipcMain.handle("onDevice", () => ({
  memory: 16,
  storage: 50,
  needs: { memory: 8, storage: 3 },
  done: 0,
  total: 1900000000,
}));
ipcMain.handle("connect", () => {
  throw Error("Offline fixture");
});
const run = (win, code) => win.webContents.executeJavaScript(code);
async function open(page, width, height, zoom = 1) {
  const preload = {
    setup: "setup-preload.js",
    bar: "preload.js",
    "controls/review": "controls/review-preload.js",
  }[page];
  const win = new BrowserWindow({
    width,
    height,
    useContentSize: true,
    show: false,
    frame: false,
    transparent: true,
    skipTaskbar: true,
    enableLargerThanScreen: true,
    webPreferences: {
      sandbox: true,
      contextIsolation: true,
      backgroundThrottling: false,
      preload: path.join(source, preload),
      zoomFactor: zoom,
    },
  });
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("console-message", (details) => {
    if (details.level === "error")
      errors.push({ page, message: details.message });
  });
  await win.loadFile(path.join(source, page + ".html"));
  win.webContents.setZoomFactor(zoom);
  await wait(180);
  return win;
}
function measure() {
  const main = document.querySelector("main");
  const { left, top, width, height } = main.getBoundingClientRect();
  const controls = [
    ...document.querySelectorAll("button,input,textarea,select,a[href]"),
  ].filter(
    (el) =>
      el.getClientRects().length &&
      getComputedStyle(el).visibility !== "hidden",
  );
  return {
    language: document.documentElement.lang,
    dpr: devicePixelRatio,
    dimensions: [innerWidth, innerHeight],
    rect: {
      x: Math.max(0, Math.floor(left)),
      y: Math.max(0, Math.floor(top)),
      width: Math.ceil(width),
      height: Math.ceil(height),
    },
    title: document.querySelector("h1")?.textContent,
    focus: document.activeElement.id || document.activeElement.tagName,
    clippedText: [
      ...document.querySelectorAll(
        "h1, p, #state-label, #words, .way span, .way small, .way strong",
      ),
    ]
      .filter(
        (el) =>
          el.clientWidth > 0 &&
          (el.scrollWidth > el.clientWidth + 2 ||
            el.scrollHeight > el.clientHeight + 2),
      )
      .map((el) => el.id || el.tagName),
    disabledNext: document.getElementById("next")?.disabled,
    explanation: document.getElementById("key-help")?.innerText,
    controls: controls.map((el) => {
      const r = el.getBoundingClientRect();
      const name =
        el.getAttribute("aria-label") ||
        el.title ||
        el.innerText ||
        el.placeholder ||
        el.id;
      return {
        name,
        centerHit:
          r.width > 0 &&
          r.height > 0 &&
          el.contains(
            document.elementFromPoint(
              r.left + r.width / 2,
              r.top + r.height / 2,
            ),
          ),
        size: [r.width, r.height],
        outsideViewport:
          r.x < -1 ||
          r.y < -1 ||
          r.right > innerWidth + 1 ||
          r.bottom > innerHeight + 1,
        overflow:
          el.scrollWidth > el.clientWidth + 2 ||
          el.scrollHeight > el.clientHeight + 2,
      };
    }),
  };
}
async function shot(win, name, code = "") {
  if (code) await run(win, code + ";0");
  await wait(475);
  await run(win, "document.fonts.ready.then(()=>true)");
  const metrics = await run(win, "(" + measure.toString() + ")()");
  const file = path.join(
    prefs.locale + "-" + Math.round(scale * 100),
    name + ".png",
  );
  const image = await win.webContents.capturePage(
    name.startsWith("setup") ? undefined : metrics.rect,
  );
  if (image.isEmpty()) throw Error("Empty renderer image: " + file);
  const bytes = image.toPNG({ scaleFactor: scale });
  fs.mkdirSync(path.dirname(path.join(root, file)), { recursive: true });
  fs.writeFileSync(path.join(root, file), bytes);
  report.push({
    file,
    pixels: [bytes.readUInt32BE(16), bytes.readUInt32BE(20)],
    ...metrics,
  });
  console.log(
    file,
    metrics.language,
    metrics.controls.filter((c) => c.outsideViewport).length,
  );
}
async function capture(locale) {
  prefs.locale = locale;
  const tamil = locale === "ta";
  for (const [w, h] of [
    [1920, 1080],
    [1280, 720],
  ]) {
    const zoom = Math.min(1, w / scale / 752, (h / scale - 48) / 628);
    const win = await open(
      "setup",
      Math.round(720 * zoom),
      Math.round(596 * zoom),
      zoom,
    );
    const snap = (page, code) => shot(win, "setup-" + w + "-" + page, code);
    for (const page of [
      "welcome",
      "ai",
      "chatgpt",
      "key",
      "server",
      "local",
      "mic",
      "access",
      "shortcut",
      "ready",
    ]) {
      if (await run(win, "typeof screens['" + page + "']==='function'"))
        await snap(page, "go('" + page + "')");
      if (page === "chatgpt") {
        await snap("chatgpt-wait", "$('next').click()");
        check(
          "Sign-in offers cancellation and switching " + w,
          await run(
            win,
            "$('next').disabled && view.querySelectorAll('.foot .link').length>=2",
          ),
        );
      }
      if (page === "key") {
        check(
          "Missing key explained " + w,
          await run(
            win,
            "$('next').disabled && $('key-help')?.innerText.trim().length>0 && view.querySelector('input').getAttribute('aria-describedby')==='key-help'",
          ),
        );
        await snap(
          "key-invalid",
          "{const field=view.querySelector('input');field.value='invalid-value';field.dispatchEvent(new Event('input'))}",
        );
        check(
          "Invalid key explained " + w,
          await run(
            win,
            "$('next').disabled && $('key-help')?.innerText.trim().length>0",
          ),
        );
        await snap(
          "key-recognized",
          "{const field=view.querySelector('input');field.value='sk-proj-'+'0'.repeat(44);field.dispatchEvent(new Event('input'))}",
        );
        check(
          "Masked key and recognized provider " + w,
          await run(
            win,
            "view.querySelector('input').type==='password' && view.innerText.includes('OpenAI')",
          ),
        );
      }
    }
    const before = finishes;
    await run(win, "go('welcome');$('next').click();0");
    for (const [expected, selector] of [
      ["ai", "#next"],
      ["mic", ".foot .link"],
      ["access", ".foot .link"],
      ["shortcut", ".foot .link"],
      ["ready", "#next"],
    ]) {
      await wait(120);
      const ok = await run(
        win,
        "step===" +
          JSON.stringify(expected) +
          " && !!view.querySelector(" +
          JSON.stringify(selector) +
          ")",
      );
      check("Navigate to " + expected + " " + w, ok);
      if (!ok) break;
      await run(
        win,
        "view.querySelector(" + JSON.stringify(selector) + ").click();0",
      );
    }
    await wait(130);
    check(
      "Finished setup with both permissions skipped " + w,
      finishes === before + 1 &&
        (await run(win, "prefs.screenSharing===false && prefs.voice===false")),
    );
    win.destroy();
  }
  const bar = await open("bar", 520, 450);
  const snap = (page, code) => shot(bar, "bar-" + page, code);
  await snap("idle");
  await snap(
    "typing",
    "input.value=" +
      JSON.stringify(
        tamil ? "திரையில் என்ன இருக்கிறது?" : "What is on my screen?",
      ) +
      ";refresh()",
  );
  await snap("listening", "input.value='';show('listening')");
  await snap("working", "show('working',tr('Working'))");
  await snap(
    "task",
    "show('working'," +
      JSON.stringify(tamil ? "சரிபார்க்கிறது" : "Checking the ribbon") +
      ");$('task-toggle').click()",
  );
  await run(bar, "if(taskExpanded)$('task-toggle').click();0");
  await snap("approval", "show('waiting',tr('Waiting for you'))");
  await snap("paused", "finish({kind:'paused',text:tr('Paused')})");
  await snap("done", "finish({kind:'done',text:tr('Done')})");
  await snap(
    "capture-error",
    "show('idle');fail(Object.assign(new Error('RYNDAI couldn’t see the screen.'),{captureCode:'NotAllowedError'}))",
  );
  await snap(
    "error",
    "show('idle');fail(new Error(" +
      JSON.stringify(
        tamil ? "இணைப்பைச் சரிபார்க்கவும்." : "Check your connection.",
      ) +
      "))",
  );
  bar.destroy();
  const review = await open("controls/review", 352, 400);
  const tr = (text, values) => translate(locale, text, values);
  review.webContents.send("proposal", {
    platform: "win32",
    locale,
    waiting: tr("Waiting for you"),
    stop: tr("Stop"),
    ...question(
      { step: { action: "press", text: "ctrl+s" }, app: { name: "Paint" } },
      tr,
      { platform: "win32" },
    ),
    yes: tr("Allow once"),
    no: tr("Deny"),
  });
  await shot(review, "review");
  check(
    "Protected approval controls",
    await run(
      review,
      "document.querySelector('[role=alertdialog]') && ['stop','allow','cancel'].every(id=>document.getElementById(id)?.getBoundingClientRect().height>0)",
    ),
  );
  review.destroy();
}
app.on("window-all-closed", () => {});
app
  .whenReady()
  .then(async () => {
    session.defaultSession.setPermissionRequestHandler((_wc, _perm, answer) =>
      answer(false),
    );
    session.defaultSession.webRequest.onBeforeRequest(({ url }, done) =>
      done({ cancel: !url.startsWith("file:") && !url.startsWith("data:") }),
    );
    if (process.argv.includes("--sharing-only")) {
      for (const locale of ["en", "ta"]) {
        prefs.locale = locale;
        prefs.screenSharing = false;
        const bar = await open("bar", 520, 450);
        for (const on of [false, true, false]) {
          if (
            !(await run(
              bar,
              `(() => {
            const b = $("share-toggle");
            return b && b.offsetWidth >= 36 && b.offsetHeight >= 36 &&
              b.getAttribute("aria-checked") === "${on}" && prefs.screenSharing === ${on}
              && b.title.includes("OpenRouter") && !b.disabled;
          })()`,
            ))
          )
            throw Error("Screen sharing switch state mismatch " + on);
          await shot(bar, "switch-" + (on ? "on" : "off"));
          if (on) await run(bar, "show('working');0");
          await run(bar, "$('share-toggle').click();0");
          await wait(180);
          if (on) {
            if (!(await run(bar, "prefs.screenSharing === false")))
              throw Error("Off failed");
            await run(bar, "show('idle');0");
          }
        }
        bar.destroy();
      }
      app.exit(errors.length ? 1 : 0);
      return;
    }
    for (const locale of ["en", "ta"]) await capture(locale);
    fs.writeFileSync(
      path.join(root, "report-" + Math.round(scale * 100) + ".json"),
      JSON.stringify({ scale, report, tests, errors }, null, 2),
    );
    console.log("Renderer errors", errors);
    app.exit(errors.length ? 1 : 0);
  })
  .catch((error) => {
    console.error(error);
    app.exit(1);
  });
