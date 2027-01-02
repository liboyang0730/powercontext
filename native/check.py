from urllib.parse import urlparse, parse_qs
import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).parent.resolve()


def run(binary, phase):
    calls = []
    queries = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "probe.js").write_text(
            (ROOT / "probe.js").read_text().replace("__LANG__", phase)
        )

        def item(key, title):
            return dict(
                scope_id=key,
                title=title,
                summary="",
                context_references=[],
                external_references=[],
                version=1,
            )

        title = "Release team" if phase == "en" else "发布小组"
        hits = [item("match-one", title), item("match-two", title)]
        initial = [item("scope-a", "Original")] + [
            item(f"filler-{i}", "Other") for i in range(49)
        ]

        class Stub(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                p = self.path
                calls.append(p)
                reply = {
                    "/v1/server-info": {
                        "schema_version": {"major": 1, "minor": 0},
                        "product": "powercontext",
                        "server_id": "fixture",
                        "package_version": "synthetic",
                        "api_contract_version": {"major": 1, "minor": 4},
                        "feature_contracts": {
                            "connection.identity": {
                                "version": {"major": 1, "minor": 0},
                                "operations": ["get_connection_identity"],
                            },
                            "access.principal": {
                                "version": {"major": 1, "minor": 0},
                                "operations": ["get_access_principal"],
                            },
                            "scope.selection": {
                                "version": {"major": 1, "minor": 0},
                                "operations": [
                                    "list_scopes",
                                    "get_scope",
                                    "get_default_scope",
                                ],
                            },
                            "memory.explicit": {
                                "version": {"major": 1, "minor": 0},
                                "operations": ["remember_memory", "search_memory"],
                            },
                        },
                    },
                    "/v1/connection/identity": {
                        "server_id": "fixture",
                        "authentication": "disabled",
                        "access_mode": "disabled",
                        "principal": None,
                    },
                    "/health/ready": {
                        "status": "ready",
                        "checks": {"access_mode": "disabled"},
                    },
                    "/v1/access/me": {"error": {"code": "runtime_not_ready"}},
                    "/v1/scopes/scope-a": initial[0],
                    "/v1/scopes/match-one": hits[0],
                    "/v1/scopes/match-two": hits[1],
                }.get(p, {"status": "ok"})
                parsed = urlparse(p)
                if parsed.path == "/v1/scopes":
                    query = parse_qs(parsed.query)
                    queries.append(query)
                    reply = {
                        "items": hits if query.get("query") == [title] else initial,
                        "next_cursor": None if "query" in query else "next-page",
                    }
                assert self.command == "GET"
                data = json.dumps(reply).encode()
                self.send_response(
                    {"/v1/capabilities": 403, "/v1/access/me": 503}.get(p, 200)
                )
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                try:
                    self.wfile.write(data)
                except (ConnectionResetError, BrokenPipeError):
                    pass

            do_POST = do_GET

        with ThreadingHTTPServer(("127.0.0.1", 0), Stub) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            env = dict(
                LAB_TMP=tmp,
                HOME=tmp,
                CFFIXED_USER_HOME=tmp,
                TMPDIR=tmp,
                PATH="/usr/bin:/bin",
                LAB_ENDPOINT=f"http://127.0.0.1:{server.server_port}",
            )
            proc = subprocess.Popen(
                [binary],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=tmp,
                text=True,
            )
            try:
                out, err = proc.communicate(timeout=18)
            except subprocess.TimeoutExpired:
                proc.kill()
                out, err = proc.communicate()
            finally:
                server.shutdown()
            print("phase", phase)
            print("status", proc.returncode, out, err[-700:])
            print("requests", calls)
            print("queries", queries)
            assert proc.returncode == 0 and "event done" in out
            assert (
                "event match-two checked" in out and "event selected match-two" in out
            )
            assert all(q.get("query") in (None, [title]) for q in queries)
            assert any(
                q.get("query") == [title] and q.get("query_field") == ["title"]
                for q in queries
            )
            assert (
                calls.count("/v1/scopes/match-two") == 1
                and calls.count("/v1/scopes/match-one") == 1
            )


def build(src, folder):
    import hashlib
    import shutil

    source = folder / "src-tauri"
    shutil.copytree(src, source, ignore=shutil.ignore_patterns("target", "gen"))
    workspace = src.parent
    shutil.copytree(workspace / "ui", folder / "ui")
    shutil.copyfile(ROOT / "entry.tsx", folder / "ui/src/main.tsx")
    shutil.copyfile(workspace / "package.json", folder / "package.json")
    shutil.copyfile(workspace / "vite.config.ts", folder / "vite.config.ts")
    (folder / "node_modules").symlink_to(
        workspace / "node_modules", target_is_directory=True
    )
    print(
        "TopBar",
        hashlib.sha256((folder / "ui/src/app/TopBar.tsx").read_bytes()).hexdigest(),
        flush=True,
    )
    subprocess.run(
        [str(folder / "node_modules/.bin/vite"), "build"],
        cwd=folder,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    (source / "src" / "bin").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "main.rs", source / "src" / "bin" / "space-key-probe.rs")
    # 临时窗口只放行测试同步命令。生产命令、会话管理和传输层原样编译。
    for name, needle, extra in [
        ("build.rs", '"search_memory",', '"lab_probe",'),
        ("capabilities/main.json", '"allow-search-memory",', '"allow-lab-probe",'),
    ]:
        p = source / name
        text = p.read_text()
        assert text.count(needle) == 1
        p.write_text(text.replace(needle, needle + "\n" + extra))
    p = source / "tauri.conf.json"
    cfg = json.loads(p.read_text())
    cfg["identifier"] = "test.temporary.ipc.space.fortytwo"
    p.write_text(json.dumps(cfg))
    for rel in [
        "src/commands.rs",
        "src/connections/session.rs",
        "src/transport/api.rs",
        "Cargo.lock",
    ]:
        original = (src / rel).read_bytes()
        assert original == (source / rel).read_bytes()
        print(rel, hashlib.sha256(original).hexdigest(), flush=True)
    dest = Path(os.environ.get("CARGO_TARGET_DIR", folder / "target")).resolve()
    subprocess.run(
        [
            "cargo",
            "build",
            "--locked",
            "--features",
            "custom-protocol",
            "--bin",
            "space-key-probe",
            "--target-dir",
            dest,
        ],
        cwd=source,
        check=True,
    )
    return dest / "debug" / "space-key-probe"


if __name__ == "__main__":
    import sys

    assert sys.platform == "darwin"
    with tempfile.TemporaryDirectory() as scratch:
        binary = build(Path(sys.argv[1]).resolve(), Path(scratch))
        for phase in ("en", "zh"):
            run(binary, phase)
