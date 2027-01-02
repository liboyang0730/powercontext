# Preserving Retry through a temporary identity outage

[WebView trace](result.txt) · [Loopback HTTP fixture and assertions](check.py) · [UI steps](probe.js)

Use a macOS checkout of the PR with the Desktop dependencies installed, design tokens generated, Python 3, Node.js and Rust. Run this command from the directory containing this file.

```sh
python3 check.py /path/to/powercontext/desktop/src-tauri
```

A private WKWebView mounts MemoryWorkspace against the original Tauri commands and Rust transport. The first read outlasts the client's 15-second timeout. The second returns HTTP 503 with the machine code `authentication_unavailable`. The third returns a synthetic result. In the detail case only revision 3 is retried. The fixture checks request counts, query arguments and the identity reads bracketing all three attempts.

The WebView script activates the buttons programmatically. Separate UI tests in the PR cover Enter, Space and Tab. All IDs and content here are synthetic. The fixture uses loopback HTTP, not a production identity service.
