use powercontext_desktop::{
    commands::{self, HostState},
    connections::{profiles::ProfileRepository, session::ConnectionManager},
    credentials::{CredentialId, Secret, Vault},
    error::SafeError,
};

use std::{env, path::PathBuf, sync::Arc};
struct Disabled;
impl Vault for Disabled {
    fn put(&self, _: &CredentialId, _: &Secret) -> Result<(), SafeError> {
        panic!("unexpected vault write")
    }
    fn read(&self, _: &CredentialId) -> Result<Secret, SafeError> {
        panic!("unexpected vault read")
    }
    fn delete(&self, _: &CredentialId) -> Result<(), SafeError> {
        panic!("unexpected vault deletion")
    }
}
fn root() -> PathBuf {
    PathBuf::from(env::var("LAB_TMP").unwrap())
}
#[tauri::command]
fn lab_probe(app: tauri::AppHandle, action: String) -> bool {
    if action.starts_with("begin") {
        std::fs::write(root().join("active"), "1").unwrap();
    }
    if action == "waiting" {
        return root().join("waiting").is_file();
    }
    if action == "resume" {
        std::fs::write(root().join("release"), "1").unwrap();
    }
    println!("event {}", action);
    if action.starts_with("done") {
        app.exit(0);
    }
    if action.starts_with("failed") {
        app.exit(1);
    }
    true
}
fn main() {
    let endpoint = env::var("LAB_ENDPOINT").unwrap();
    assert!(endpoint.starts_with("http://127.0.0.1:"));
    let repo = ProfileRepository::open(root().join("profiles.json"), Arc::new(Disabled)).unwrap();
    let manager = ConnectionManager::new(repo);
    let state=manager.save_profile(serde_json::from_value(serde_json::json!({
        "id":null,"revision":null,"name":"Isolated","endpoint":endpoint,
        "authentication":"unauthenticated_loopback","caPem":null,"keepCredential":false,"credential":null
    })).unwrap()).unwrap();
    let id = state.profiles[0].id.clone();
    let g = tauri::async_runtime::block_on(async {
        let generation = manager.check(&id, true).await.unwrap().generation;
        manager.select_scope(generation, "scope-a").await.unwrap();
        manager.state().unwrap().generation
    });
    println!("generation {g}");
    tauri::Builder::default()
        .manage(HostState {
            manager: Ok(manager),
        })
        .invoke_handler(tauri::generate_handler![
            commands::search_memory,
            commands::cancel_memory_reads,
            lab_probe
        ])
        .setup(move |app| {
            app.set_activation_policy(tauri::ActivationPolicy::Prohibited);
            let script = std::fs::read_to_string(root().join("probe.js"))
                .unwrap()
                .replace("__GEN__", &g.to_string());
            tauri::WebviewWindowBuilder::new(
                app,
                "main",
                tauri::WebviewUrl::App("retry.html".into()),
            )
            .visible(false)
            .incognito(true)
            .initialization_script(script)
            .build()?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .unwrap();
}
