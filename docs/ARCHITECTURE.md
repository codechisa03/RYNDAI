# Input and verification

Electron app/main.js constructs Pointer with driver.cursorPixels on Windows. Pointer.borrow checks the guard after settling and compares physical coordinates before dispatch. Pin cleanup runs in finally. This does not detect every physical movement while pinned.

Python overlay/coordinates.py maps model content through crop, capture and monitor offsets. DIP conversion uses separate logical and physical origins. The compatibility helper calls this mapper. Electron and Python still have separate input paths.

Python agent/orchestrator.py calls tools.execute then verifier.verify. The tool registry can return ok without observing the target. Unsupported input outcomes now fail closed after dispatch. Recovery retries only selected reads. The overlay planner produces geometry only.

## Windows follow-up

The Python entry point sets per-monitor V2 awareness before the service imports capture code. ToolRegistry.execute uses a process-wide nonblocking lock for foreground operations. Busy actions fail immediately and cancellation releases the lock. MouseController checks physical readback after interpolated moves and holds. Emergency release remains independent of writer ownership. Cross-process exclusion and independent target verification remain open.
