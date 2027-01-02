# Task 09 · Memory-space keyboard selection on macOS

[Recorded run](result.txt) · [WebView checks](probe.js) · [Runner and HTTP fixture](check.py)

The harness mounts the PR's unchanged **TopBar** in a hidden, private WKWebView. The component calls the original Desktop IPC module. Tauri forwards requests to the original Rust session manager and HTTP transport. A local fixture supplies a first page of 50 spaces and two further matches with the same title and distinct IDs.

The keystrokes are **synthetic DOM events**. The WebView performs focus changes, component event handling, and IPC. The test covers the composition guards for `isComposing` and key code 229. It does not use a hardware keyboard, invoke a system input method or test a real candidate window.

The new case pauses for 500 ms with an unconfirmed Latin fragment, beyond the 180 ms search delay. The fixture rejects any trace containing a partial title. Both composition Escape variants must preserve focus. The subsequent committed title still selects by ID.

## Replay

Use macOS with Python 3, the Xcode Command Line Tools, Node.js, pnpm and Rust. Install the PR checkout's locked Desktop dependencies and generate its design tokens. From this evidence directory, run the following with the path to the checkout.

```sh
DESKTOP=/path/to/powercontext/desktop
(cd "$DESKTOP" && pnpm install --frozen-lockfile && pnpm design:tokens)
python3 check.py "$DESKTOP/src-tauri"
```

The runner builds a temporary copy of the frontend with [entry.tsx](entry.tsx) in place of the application shell and a separate [Tauri probe](main.rs). It prints the SHA-256 of the tested component and checks the original Rust command, session, transport and lock files against their copies. The test binary uses an isolated profile, disabled credential vault, and a loopback fixture. No operating system input injection or clipboard access is needed.

## Expected observations in English and Chinese

1. Enter opens the switcher and focuses the search input. Neither match is on the first page. The subsequent request includes the title and `query_field=title`.
2. Both composition guards keep focus in the field and leave selection unchanged. Down, Up, Down, Down moves focus to the second same-title result.
3. Enter selects `match-two`. The native `desktop_state` response agrees and the item is checked when the switcher reopens.
4. Enter in the search input selects `match-one`. Each exact ID is read once by the Rust client.

The controlled HTTP peer supplies temporary Scope descriptors. The run does not claim a packaged application launch or a production backend connection.
