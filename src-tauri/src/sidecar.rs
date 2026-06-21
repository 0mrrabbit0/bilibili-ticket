use portpicker::pick_unused_port;
use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::Mutex;

pub struct SidecarState {
    process: Mutex<Option<Child>>,
    port: Mutex<Option<u16>>,
}

impl SidecarState {
    pub fn new() -> Self {
        Self {
            process: Mutex::new(None),
            port: Mutex::new(None),
        }
    }

    pub fn port(&self) -> Option<u16> {
        *self.port.lock().unwrap()
    }

    pub fn start_engine(&self) -> Result<u16, Box<dyn std::error::Error>> {
        let port = pick_unused_port().ok_or("No free port available")?;
        let python = if Command::new("python3").arg("--version").output().is_ok() {
            "python3"
        } else {
            "python"
        };

        let engine_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("..")
            .join("engine");
        let child = Command::new(python)
            .arg("main.py")
            .arg("--port")
            .arg(port.to_string())
            .current_dir(&engine_dir)
            .spawn()?;

        *self.process.lock().unwrap() = Some(child);
        *self.port.lock().unwrap() = Some(port);
        Ok(port)
    }
}

impl Drop for SidecarState {
    fn drop(&mut self) {
        if let Some(mut child) = self.process.lock().unwrap().take() {
            let _ = child.kill();
        }
    }
}
