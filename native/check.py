import json
import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).parent.resolve()


def run(binary, phase):
    calls = []
    queries = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "probe.js").write_text((ROOT / "probe.js").read_text())

        def hold():
            (root / "waiting").touch()
            for _ in range(1500):
                if (root / "release").exists():
                    return
                time.sleep(0.01)
            raise TimeoutError("response gate was not released")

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
                    "/v1/scopes/scope-a": {
                        "scope_id": "scope-a",
                        "title": "Synthetic scope",
                        "summary": "",
                        "context_references": [],
                        "external_references": [],
                        "version": 1,
                    },
                }.get(p, {"status": "ok"})
                if (
                    phase == "identity"
                    and p == "/v1/connection/identity"
                    and (root / "active").exists()
                    and not (root / "waiting").exists()
                ):
                    hold()
                if self.command == "POST":
                    queries.append(
                        json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    )
                    assert p == "/v1/memory/search"
                    if phase == "search" and len(queries) == 1:
                        hold()
                    reply = {"mode": "text", "hits": []}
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
            assert (
                proc.returncode == 0 and "stale_context" in out and "event done" in out
            )
            expected = {
                "limit": 10,
                "mode": "fts",
                "query": "rendezvous",
                "scope_id": "scope-a",
            }
            assert queries == [expected] * (1 if phase == "identity" else 2)
            assert (root / "release").exists()


def build(src, folder):
    import hashlib
    import shutil

    source = folder / "src-tauri"
    shutil.copytree(src, source, ignore=shutil.ignore_patterns("target", "gen"))
    (folder / "dist").mkdir()
    (folder / "dist" / "retry.html").write_text(
        '<!doctype html><html lang="en"><head><title>Read cancellation</title></head><body>Loopback only</body></html>'
    )
    (source / "src" / "bin").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "main.rs", source / "src" / "bin" / "read-cancel-probe.rs")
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
    cfg["identifier"] = "test.temporary.ipc.retry.fortytwo"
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
            "read-cancel-probe",
            "--target-dir",
            dest,
        ],
        cwd=source,
        check=True,
    )
    return dest / "debug" / "read-cancel-probe"


if __name__ == "__main__":
    import sys

    assert sys.platform == "darwin"
    with tempfile.TemporaryDirectory() as scratch:
        binary = build(Path(sys.argv[1]).resolve(), Path(scratch))
        for phase in ("identity", "search"):
            run(binary, phase)
