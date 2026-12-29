# Windows verification

Use a disposable Windows profile, Node 24, npm, Visual Studio C++ Build Tools and CMake on the build shell PATH. Review the lockfile and native build downloads first.

~~~powershell
node scripts/check-lockfile.js
npm.cmd ci --ignore-scripts
npm.cmd run check
npm.cmd run smoke
node scripts/start.js scripts/ryndai-live-capture.js
# Only with explicit primary monitor consent
node scripts/start.js scripts/ryndai-live-capture.js --test-primary
$env:CSC_IDENTITY_AUTO_DISCOVERY='false'
npm.cmd run pack -- --publish never
npm.cmd run dist -- --win --publish never
~~~

The capture harness uses a temporary Electron profile and exercises the production renderer with a harness source handler. Check distinct colors, decoded dimensions and release. Repeat with a secondary display and each requested scale manually. Packaging requires network access to native dependencies. Do not run installers without approval. Verify emergency stop independently before desktop input tests.

## Windows NSIS quoting workaround used for this build

The 1.2.1 bundle wrapper failed with an unterminated string. After the first download, point the current shell at the bundle subdirectory containing Bin/makensis.exe and Include. Preserve the entire directory including Bin. Use the native compiler inside Bin. After npm run servers succeeds run

~~~powershell
$env:ELECTRON_BUILDER_NSIS_DIR = "$env:LOCALAPPDATA\electron-builder\Cache\nsis@1.2.1\nsis-bundle-3.12-wfwns\windows"
$env:CSC_IDENTITY_AUTO_DISCOVERY = 'false'
node_modules\.bin\electron-builder.cmd --win nsis --x64 --publish never
~~~

The successful run used a workspace copy of that windows directory at dist/ryndai-build-tools/nsis. No installed tools or Windows settings were changed.
