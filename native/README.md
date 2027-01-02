# Task 15 · Native read cancellation

This macOS test sends JavaScript commands from a hidden, private WKWebView through Tauri to the Desktop Rust handlers. Each run uses a new temporary profile, a unique application identifier, a disabled credential vault, and a loopback HTTP fixture carrying synthetic data. The retry uses the same query and Scope.

## Replay

Use macOS with Python 3, Rust (tested with 1.100.0), and the Xcode Command Line Tools. From this evidence directory run the following against the PR checkout.

```sh
python3 check.py /path/to/powercontext/desktop/src-tauri
```

The script copies the crate into a temporary directory, adds a probe binary and an IPC command for test synchronization, and builds with Cargo's locked dependencies. It prints the hashes of the original command, session, transport and lock files after verifying their copies. The first build may fetch crates. No Desktop profile or running PowerContext service is needed.

## Expected results

| Gate held open | First operation | Search requests observed across both attempts | Retry |
|---|---|---:|---|
| Initial identity read | stale_context | 1 | Empty result |
| Search POST | stale_context | 2 | Empty result |

The fixture holds the first HTTP response until the WebView receives the cancellation result. In the first case the cancelled read never reaches the search endpoint. In the second case the first request already reached the server. Cancelling the read cannot undo that delivery. The fixture records the request bodies separately from the returned error.

See [result.txt](result.txt) for a capture. The test exercises the real IPC, cancellation and HTTP paths. It uses a test page and a controlled HTTP peer. It does not exercise the production React button, a packaged release or a live inference backend.
