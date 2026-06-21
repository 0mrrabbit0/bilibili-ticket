#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod sidecar;

use sidecar::SidecarState;
use tauri::Manager;

#[tauri::command]
fn get_engine_port(state: tauri::State<'_, SidecarState>) -> Result<u16, String> {
    state.port().ok_or_else(|| "Engine not started".to_string())
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let state = SidecarState::new();
            let port = state.start_engine()?;
            app.manage(state);
            println!("Engine sidecar started on port {}", port);
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_engine_port])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
