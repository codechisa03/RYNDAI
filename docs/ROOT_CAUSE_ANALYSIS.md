# Screen failure investigation

The screenshot establishes the visible error only. No original exception, source ID, HTTP status or provider request accompanies it. A rejected getDisplayMedia call reproduced the same generic notice. Attribution of that historical failure to a particular Windows driver, permission or key would be speculative.

The bar submits commands via app/preload.js to app/main.js. For stream capture, fromStream dispatches a correlated media request to app/bar.js. Its capture path calls getDisplayMedia. The Electron session resolves a WorkScreen source through app/share.js. The bar samples video to canvas and returns JPEG via IPC. A failed acquisition previously lost the DOMException in the generic failure path. Unseen errors also reach app/trouble.js. A local failure can precede all model traffic. No Python WebSocket is needed for this route.

A second reproducible problem was a startup frame preceding painted content. Track creation alone did not establish frame readiness. The renderer now waits for presentation with a bounded wait and checks track and dimensions. The test waits for its source to paint and verifies two distinct colors. This reduces startup races without rejecting dark scenes.

For successful observations the configured client can pass an image to the model (app/chat-completions.js uses image_url). The agent interprets the reply before guarded input. OpenRouter discovery filters model capabilities in app/providers.js. No live model or downstream cursor action was exercised by the capture harness.
