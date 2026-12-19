//! WorkBuddy session data-root selection, validation and discovery commands.
use serde_json::json;
use std::path::PathBuf;
use wb_shift_core::modules::{config, variant::WbVariant};

fn parse_variant(raw: &str) -> Result<WbVariant, String> {
    WbVariant::parse_strict(raw)
        .ok_or_else(|| format!("未知的 WorkBuddy 档位：{raw}（只接受 cn / ai）"))
}

#[tauri::command]
pub async fn get_workbuddy_data_roots() -> Result<serde_json::Value, String> {
    tauri::async_runtime::spawn_blocking(|| {
        let saved = config::load_workbuddy_data_roots()?;
        let discovered = config::discover_workbuddy_data_roots()
            .into_iter()
            .map(|(variant, path)| json!({ "variant": variant.as_str(), "path": path }))
            .collect::<Vec<_>>();
        Ok(json!({ "saved": saved, "discovered": discovered }))
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command(rename_all = "camelCase")]
pub async fn validate_workbuddy_data_root(
    variant: String,
    path: String,
) -> Result<serde_json::Value, String> {
    let variant = parse_variant(&variant)?;
    tauri::async_runtime::spawn_blocking(move || {
        config::validate_workbuddy_data_root(&PathBuf::from(path))?;
        Ok(json!({ "valid": true, "variant": variant.as_str() }))
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command(rename_all = "camelCase")]
pub async fn save_workbuddy_data_root(
    variant: String,
    path: String,
) -> Result<serde_json::Value, String> {
    let variant = parse_variant(&variant)?;
    tauri::async_runtime::spawn_blocking(move || {
        let roots = config::save_workbuddy_data_root(variant, &PathBuf::from(path))?;
        serde_json::to_value(roots).map_err(|e| format!("序列化数据目录配置失败：{e}"))
    })
    .await
    .map_err(|e| e.to_string())?
}

#[tauri::command(rename_all = "camelCase")]
pub async fn reset_workbuddy_data_root(variant: String) -> Result<serde_json::Value, String> {
    let variant = parse_variant(&variant)?;
    tauri::async_runtime::spawn_blocking(move || {
        let roots = config::clear_workbuddy_data_root(variant)?;
        serde_json::to_value(roots).map_err(|e| format!("序列化数据目录配置失败：{e}"))
    })
    .await
    .map_err(|e| e.to_string())?
}
