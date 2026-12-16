# Cue desk

A volunteer running a live show needs to read the next spoken cue at a glance and advance with one hand. Create a polished, self-contained English web app in index.html with inline CSS and JS. No build, dependencies, remote assets or requests. Serve the folder via python3 -m http.server on loopback. Choose the visual direction yourself.

Start empty. Provide a multiline text field with accessible name "Cue sheet" and a button "Load". Each nonblank line becomes one cue; trim outer whitespace, preserve order, duplicates and literal text. An empty submission must explain the problem without altering the running show. Loading a valid replacement during a show requires explicit confirmation; cancellation preserves progress.

Show the current cue as the only level-one heading while live, a separately labelled next preview when available, and position out of total. Keep controls "Next" and "Back" visible. Next on the last cue shows "Show complete"; Back from completion restores the last cue. Do not wrap. Disable unavailable actions. Right and left arrows perform the same actions except while editing or confirming. Use native or accessible controls with visible keyboard focus.

Restore the loaded show and position including completion after reload using localStorage. If saving fails, keep working in memory, show "Not saved" and offer "Retry" to persist the latest state once storage recovers. Never claim success on failure.

Make a clear distinction between live and upcoming content. At 360x740 and 1280x800, short live cues and navigation must be visible without scrolling, with touch targets at least 44 by 44 CSS pixels for navigation. Long unbroken cues must remain readable without horizontal page overflow. Include brief local startup and usage instructions in README.md.
