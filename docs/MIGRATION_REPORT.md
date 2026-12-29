# Migration report

No profile, database, schema, credential, installer identity or updater migration was performed. Rebranding is incomplete. The existing working tree contains untracked backend modules and local data. The repair commits include the modified Python modules and depend on the remaining local backend. A fresh checkout cannot reproduce this workspace from those commits alone. Preserve the local modules before any rollback. Revert individual tracked changes selectively and retain pre-existing edits.

The Windows service now requires per-monitor V2 DPI awareness. The edited entry point, mouse controller and registry were previously untracked and are included in commit 9c38910. Other untracked modules remain necessary in this checkout. No user settings were migrated.

## RYNDAI display name

The Windows app, tray, approval window, notifications, localization strings and installer now use RYNDAI. The desktop application ID is app.ryndai.desktop. Packaged upgrades and pinned shortcuts require separate testing. The existing Electron productName was already RYNDAI, so no profile directory or database was moved. Legacy environment variables, launch markers and the older greeting remain compatible. Upstream links, historical material and copyright notices remain. No separate application was uninstalled.
