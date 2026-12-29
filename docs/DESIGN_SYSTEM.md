# RYNDAI desktop design

Use app/tokens.css through the shared controls. The solid setup surface (#1a2a4d) keeps explanations legible against the mountains. Use 17px headings, 15px body, Segoe UI with Nirmala UI for Tamil, wrapping copy and natural line height. Space in 4, 8, 12, 16, 20 and 24px steps. Use platform card and control radii and the 999px pill. Keep transitions below 300ms and honor reduced motion. Preserve the ice keyboard ring and visible text alongside status colors.

Keep the compact 300 by 52 DIP target and expand to 520 for longer content. Label completed setup steps for backtracking. Offer explicit cancellation while connecting. Separate microphone and screen choices so typing remains available. Show Idle, Listening, Typing, Sharing screen, Working, Paused, Needs approval, Done and Error from real events. Understanding, Drawing and Multi-cursor require dedicated runtime signals before display.

## Decisions for review

- Expand long Tamil active states to protect Stop and the state label.
- Keep approval in the protected review window with initial Deny focus. Persistent per-app grants would change security policy.
- Recognize key format locally on paste. Send only after explicit connection. Existing Electron safeStorage remains in place. Credential Manager migration is outstanding.
- Require Windows screen opt-in even for existing profiles lacking a grant.

## Contrast and focus

WCAG linear sRGB ratios after alpha compositing, in order on solid setup and capsule backgrounds

| Token | Solid | Capsule |
|---|---:|---:|
| text |14.17|19.03|
| text-2 |8.31|10.72|
| text-3 |6.05|7.45|
| ice focus |8.59|11.53|
| stop |6.34|8.52|
| ok |8.52|11.44|

On-light on primary measures 15.34 to 1. These token checks exclude illustration pixels. See design/README.md for renderer evidence. Native focus still needs investigation in the practice smoke test. Tamil fallback strings remain.
