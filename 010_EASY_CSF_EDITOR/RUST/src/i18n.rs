//! Interface texts in 13 languages, from ASSETS/i18n.json (the same file the Python version uses), built into the exe.
use std::collections::HashMap;
use std::sync::OnceLock;

pub struct I18n {
    pub languages: Vec<(String, String)>, // (code, name shown in the LANGUAGE list)
    strings: HashMap<String, HashMap<String, String>>,
}

static DATA: OnceLock<I18n> = OnceLock::new();

pub fn data() -> &'static I18n {
    DATA.get_or_init(|| {
        let v: serde_json::Value = serde_json::from_str(include_str!("../../ASSETS/i18n.json")).expect("i18n.json");
        let languages = v["languages"]
            .as_array()
            .unwrap()
            .iter()
            .map(|p| (p[0].as_str().unwrap().to_string(), p[1].as_str().unwrap().to_string()))
            .collect();
        let strings = v["strings"]
            .as_object()
            .unwrap()
            .iter()
            .map(|(lang, d)| {
                let m = d.as_object().unwrap().iter().map(|(k, s)| (k.clone(), s.as_str().unwrap_or("").to_string())).collect();
                (lang.clone(), m)
            })
            .collect();
        I18n { languages, strings }
    })
}

pub fn has(lang: &str) -> bool {
    data().strings.contains_key(lang)
}

/// text for key in lang (English if missing)
pub fn tr(lang: &str, key: &str) -> String {
    let d = data();
    d.strings
        .get(lang)
        .and_then(|m| m.get(key))
        .or_else(|| d.strings.get("en").and_then(|m| m.get(key)))
        .cloned()
        .unwrap_or_else(|| key.to_string())
}

/// text with {placeholders} filled in
pub fn trf(lang: &str, key: &str, args: &[(&str, &str)]) -> String {
    let mut s = tr(lang, key);
    for (k, v) in args {
        s = s.replace(&format!("{{{k}}}"), v);
    }
    s
}

pub fn is_rtl(lang: &str) -> bool {
    lang == "ar"
}
