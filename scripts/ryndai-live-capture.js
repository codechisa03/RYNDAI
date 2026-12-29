// Exercise the shipped renderer against only our disposable native window.
const {
  app,
  BrowserWindow,
  desktopCapturer,
  session,
  screen,
  nativeImage,
} = require("electron");
const { createShare, WorkScreen } = require("../app/share");
const { validateFrame, captureProbe } = require("../app/capture-probe");
const { ipcMain } = require("electron");
ipcMain.handle("settings", () => ({
  platform: process.platform,
  locale: "en",
  provider: "openrouter",
  model: "",
  voice: false,
  shortcutKeys: [],
  permissions: {},
  languages: [],
  credentials: {},
}));
const { capturesOff } = require("../app/windows-capture");
const path = require("node:path");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const { setTimeout: wait } = require("node:timers/promises");
app.setPath(
  "userData",
  fs.mkdtempSync(path.join(require("node:os").tmpdir(), "ryndai-frame-")),
);
const timer = setTimeout(() => app.exit(2), 45000);
async function run() {
  const target = new BrowserWindow({
    width: 480,
    height: 320,
    frame: false,
    webPreferences: { sandbox: true, contextIsolation: true },
  });
  const bar = new BrowserWindow({
    show: false,
    webPreferences: {
      sandbox: true,
      contextIsolation: true,
      backgroundThrottling: false,
      preload: path.resolve(__dirname, "../app/preload.js"),
    },
  });
  await target.loadURL(
    "data:text/html," +
      encodeURIComponent(
        '<title>RYNDAI capture check</title><body style="background:teal;color:white"><h1>RYNDAI capture check</h1></body>',
      ),
  );
  await bar.loadFile(path.resolve(__dirname, "../app/bar.html"));
  const painted = () =>
    target.webContents.executeJavaScript(
      "new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))",
    );
  await painted();
  const enumerate = () =>
    desktopCapturer.getSources({
      types: ["window"],
      thumbnailSize: { width: 0, height: 0 },
    });
  const displays = screen.getAllDisplays();
  console.log({
    displays: displays.length,
    windows: (await enumerate()).length,
  });
  if (process.platform === "win32" && capturesOff())
    throw Error("Windows capture policy denied or unavailable");
  const sourceId = target.getMediaSourceId();
  let monitor = false;
  const selection = new WorkScreen(screen);
  const share = createShare(async () => {
    if (monitor) {
      const source = selection.source(
        await desktopCapturer.getSources({
          types: ["screen"],
          thumbnailSize: { width: 0, height: 0 },
        }),
      );
      assert(source, "No unique match for the primary display");
      return source;
    }
    const sources = (await enumerate()).filter((s) => s.id === sourceId);
    assert.equal(sources.length, 1);
    return sources[0];
  });
  session.defaultSession.setDisplayMediaRequestHandler((req, answer) => {
    if (req.frame !== bar.webContents.mainFrame || req.audioRequested)
      return answer(null);
    share.answer(answer);
  });
  const js = (code) => bar.webContents.executeJavaScript(code);
  try {
    const frame = async () => {
      const start = performance.now();
      const data = await js(
        'media("frame", "request", false, true).catch(e=>{throw Error((e.cause?.name || e.name)+" "+e.message)})',
      );
      const image = nativeImage.createFromDataURL(data);
      validateFrame(data, (bytes) => nativeImage.createFromBuffer(bytes));
      assert(!image.isEmpty());
      const size = image.getSize();
      console.log({
        ...size,
        ms: Math.round(performance.now() - start),
        track: await js("display.getVideoTracks()[0].readyState"),
      });
      return image;
    };
    const color = (img) =>
      Array.from(img.resize({ width: 1, height: 1 }).toBitmap().subarray(0, 3));
    const first = await frame();
    console.log("Initial test window BGR", color(first));
    const [b, g, r] = color(first);
    assert(b > 85 && g > 85 && r < 65, "Expected teal in first capture");
    await target.webContents.executeJavaScript(
      'document.body.style.background="purple"',
    );
    await painted();
    let second;
    for (let i = 0; i < 3; i++) {
      await wait(350);
      second = await frame();
      console.log("Changed test window BGR", color(second));
      if (color(second)[1] < 55 && color(second)[2] > 85) break;
    }
    assert(
      color(first)[1] > color(second)[1] + 50 &&
        color(second)[2] > 85 &&
        color(second)[0] > 85,
      "Expected a visible green-channel change",
    );
    // Vary only this window. Count distinct JPEG frames, not repeated reads.
    await target.webContents.executeJavaScript(`
      let frameIndex=0;
      window.captureClock=setInterval(()=>{
        document.querySelector("h1").textContent="RYNDAI capture "+(++frameIndex)
      },33);
      true
    `);
    const sample = await js(`(async()=>{
      const start=performance.now();
      let last,reads=0,changes=0;
      while(performance.now()-start<3000){
        const now=performance.now();
        const data=await media("frame","request",false,true);
        reads++;
        if(data!==last) changes++;
        last=data;
        await new Promise(resolve=>setTimeout(resolve,Math.max(0, 40-(performance.now()-now))));
      }
      const duration=performance.now()-start;
      return {reads,changes,ms:Math.round(duration),distinctFps:Math.round(10000*changes/duration)/10}
    })()`);
    console.log("Controlled window JPEG rate", sample);
    await target.webContents.executeJavaScript(
      "clearInterval(window.captureClock)",
    );
    assert(sample.changes > 1, "Capture stopped updating");
    const preview = new BrowserWindow({
      width: 520,
      height: 400,
      webPreferences: { sandbox: true, contextIsolation: true },
    });
    await preview.loadURL(second.toDataURL());
    await wait(400);
    assert(!(await preview.webContents.capturePage()).isEmpty());
    await js(
      "window.checkedTrack=display.getVideoTracks()[0]; releaseDisplay()",
    );
    assert.equal(await js("window.checkedTrack.readyState"), "ended");
    ipcMain.handle("testCapture", async (event) => {
      const allowed = () =>
        event.senderFrame === bar.webContents.mainFrame &&
        !monitor &&
        !target.isDestroyed();
      const result = await captureProbe({
        allowed,
        read: () => js('media("frame","request",false,true)'),
        decode: (bytes) => nativeImage.createFromBuffer(bytes),
        release: () => bar.webContents.send("ui", "release"),
      });
      return { ...result, provider: "getDisplayMedia", source: "Window" };
    });
    await js(
      `openSheet("notice",captureCheck());document.querySelector("#sheet button").click();true`,
    );
    for (
      let i = 0;
      i < 60 &&
      !(await js(
        '!!document.querySelector(".capture-preview img")?.naturalWidth',
      ));
      i++
    )
      await wait(100);
    assert(
      await js(
        'document.querySelector(".capture-preview img")?.naturalWidth>0',
      ),
      "Test Screen Capture failed to render a local image",
    );
    await js("closeSheet();true");
    assert(
      await js('!display && !document.querySelector(".capture-preview img")'),
    );
    console.log("PASS bar preview button and cleanup");
    console.log(
      "PASS scoped window capture, changed pixels, preview and release",
    );
    if (app.commandLine.hasSwitch("test-primary")) {
      monitor = true;
      const metadata = await js(`(async()=>{
        try {
          const data=await media("frame","request",false,false);
          const track=display.getVideoTracks()[0];
          const image=new Image();
          image.src=data;
          await image.decode();
          return {width:image.naturalWidth,height:image.naturalHeight,track:track.readyState,
            sourceWidth:video.videoWidth,sourceHeight:video.videoHeight};
        } catch(e){throw Error((e.cause?.name || e.name)+" "+e.message)}
        finally{releaseDisplay();}
      })()`);
      assert(
        metadata.width > 0 && metadata.height > 0 && metadata.track === "live",
      );
      console.log("PASS primary display, local decode and release", metadata);
    }
  } finally {
    share.end();
    bar.destroy();
    target.destroy();
  }
}
app
  .whenReady()
  .then(run)
  .then(
    () => {
      clearTimeout(timer);
      app.exit(0);
    },
    (err) => {
      console.error(err.message);
      app.exit(1);
    },
  );
