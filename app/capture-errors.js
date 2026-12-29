// Classified screen capture reasons and redacted diagnostics for RYNDAI.
const CAPTURE_REASONS = {
  NO_SOURCE: {
    en: "No screen or window is selected for capture.",
    ta: "திரை அல்லது சாளரம் எதுவும் தேர்ந்தெடுக்கப்படவில்லை.",
    nextAction: "Choose screen",
  },
  SOURCE_LOST: {
    en: "The selected monitor or window was disconnected or minimized.",
    ta: "தேர்ந்தெடுக்கப்பட்ட திரை அல்லது சாளரம் துண்டிக்கப்பட்டது அல்லது சிறிதாக்கப்பட்டது.",
    nextAction: "Choose screen",
  },
  BACKEND_FAILED: {
    en: "Windows screen capture could not start. Check screen capture in Windows Settings.",
    ta: "Windows திரைப் பதிவு தொடங்க முடியவில்லை. Windows Settings-இல் அனுமதியைச் சரிபார்க்கவும்.",
    nextAction: "Try again",
  },
  FRAME_TIMEOUT: {
    en: "Timed out waiting for a screen frame.",
    ta: "திரைப் படம் கிடைக்க தாமதமாகிவிட்டது.",
    nextAction: "Try again",
  },
  ELEVATED_TARGET: {
    en: "The app you are looking at is running as administrator. Run RYNDAI as administrator to read it.",
    ta: "நீங்கள் பார்க்கும் செயலி Administrator-ஆக இயங்குகிறது. இதைப்படிக்க RYNDAI-ஐ Administrator-ஆக இயக்கவும்.",
    nextAction: "Try again",
  },
  PROTECTED_CONTENT: {
    en: "This window shows protected (DRM) content that Windows blocks from capture.",
    ta: "இந்தச் சாளரத்தில் பாதுகாக்கப்பட்ட (DRM) உள்ளடக்கம் உள்ளது; Windows இதைத் தடுக்கிறது.",
    nextAction: "Choose screen",
  },
  SCREEN_LOCKED: {
    en: "The screen is locked or on a secure desktop. Unlock your PC and try again.",
    ta: "திரை பூட்டப்பட்டுள்ளது. கணினியை unlock செய்து மீண்டும் முயற்சிக்கவும்.",
    nextAction: "Try again",
  },
  NO_VISION_MODEL: {
    en: "The selected AI model cannot read images. Choose a vision model in Settings.",
    ta: "தேர்ந்தெடுக்கப்பட்ட AI மாடல் படங்களைப் பார்க்க முடியாது. Settings-இல் Vision மாடலைத் தேர்ந்தெடுக்கவும்.",
    nextAction: "Choose screen",
  },
  PROVIDER_REJECTED: {
    en: "The AI provider rejected the screenshot. Check your API key or model in Settings.",
    ta: "AI சேவை திரைப் படத்தை ஏற்கவில்லை. Settings-இல் API key அல்லது மாடலைச் சரிபார்க்கவும்.",
    nextAction: "Try again",
  },
};

function redactDetail(text) {
  if (!text) return "";
  return String(text)
    .replace(
      /\bsk-(?:proj-|svcacct-|admin-|or-|tr-v1-)?[A-Za-z0-9_-]{10,}\b/g,
      "[REDACTED_KEY]",
    )
    .replace(/\bAIza[0-9A-Za-z_-]{20,}\b/g, "[REDACTED_KEY]")
    .replace(/(bearer\s+)[A-Za-z0-9._-]{10,}/gi, "$1[REDACTED_TOKEN]");
}

function classifyCaptureError(
  err,
  { platform = process.platform, language = "en" } = {},
) {
  const name = err?.name || "";
  const rawMsg = err?.message || String(err || "");
  const lower = rawMsg.toLowerCase();

  let reason = "BACKEND_FAILED";
  if (lower.includes("no_source") || lower.includes("no source"))
    reason = "NO_SOURCE";
  else if (
    lower.includes("source_lost") ||
    lower.includes("disconnected") ||
    lower.includes("minimized")
  )
    reason = "SOURCE_LOST";
  else if (lower.includes("timeout") || lower.includes("timed out"))
    reason = "FRAME_TIMEOUT";
  else if (lower.includes("elevated") || lower.includes("administrator"))
    reason = "ELEVATED_TARGET";
  else if (lower.includes("drm") || lower.includes("protected"))
    reason = "PROTECTED_CONTENT";
  else if (/\blocked\b/.test(lower) || lower.includes("secure desktop"))
    reason = "SCREEN_LOCKED";
  else if (lower.includes("no_vision") || lower.includes("vision"))
    reason = "NO_VISION_MODEL";
  else if (lower.includes("provider_rejected") || lower.includes("413"))
    reason = "PROVIDER_REJECTED";
  else if (platform === "win32" && name === "NotReadableError")
    reason = "BACKEND_FAILED";
  else if (name === "NotAllowedError") reason = "NO_SOURCE";
  else if (name === "AbortError") reason = "FRAME_TIMEOUT";

  const entry = CAPTURE_REASONS[reason];
  const isTamil = String(language).startsWith("ta");
  return {
    reason,
    message: isTamil ? entry.ta : entry.en,
    messageEn: entry.en,
    messageTa: entry.ta,
    nextAction: entry.nextAction,
    details: redactDetail(`${name ? name + ": " : ""}${rawMsg}`),
  };
}

module.exports = { CAPTURE_REASONS, classifyCaptureError, redactDetail };
