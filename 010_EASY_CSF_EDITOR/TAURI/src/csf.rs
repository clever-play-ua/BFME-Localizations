//! Read / write EA .csf string tables (C&C Generals, Zero Hour, BFME 1/2, RotWK, Age of the Ring, Red Alert 2...).
//!
//! Layout (little-endian):
//!   header   " FSC"  version u32  label_count u32  string_count u32  unknown u32  language u32
//!   label    " LBL"  string_count u32  name_len u32  name (ASCII, name_len bytes)
//!   string   " RTS"  char_count u32  text (UTF-16LE, every byte inverted with !, char_count * 2 bytes)
//!         or "WRTS"  same, followed by  extra_len u32  extra (ASCII, e.g. a sound file name)
//! Everything is kept (label order, labels with 0 or several strings, WRTS extras, header fields), so an unchanged
//! file is written back byte for byte. The text keeps its original UTF-16 units until it is edited, so even a broken
//! surrogate in a game file survives a round trip.
use std::fs;
use std::io::Write;
use std::path::Path;

#[derive(Clone, Debug)]
pub struct Str {
    units: Vec<u16>,
    text: String,
    pub extra: Option<String>, // WRTS extra value (latin-1), None = plain " RTS"
}

impl Str {
    fn from_units(units: Vec<u16>, extra: Option<String>) -> Self {
        let text = String::from_utf16_lossy(&units);
        Str { units, text, extra }
    }
}

#[derive(Clone, Debug)]
pub struct Label {
    pub name: String,
    pub strings: Vec<Str>,
    /// lower-case name and first text, for fast search
    pub name_lc: String,
    pub text_lc: String,
    /// .str files: which block of the original file this label came from (to keep the file's own layout on save)
    pub src: Option<usize>,
}

impl Label {
    pub fn new(name: &str) -> Self {
        let mut l = Label { name: name.to_string(), strings: vec![Str::from_units(Vec::new(), None)], name_lc: String::new(), text_lc: String::new(), src: None };
        l.reindex();
        l
    }

    fn reindex(&mut self) {
        self.name_lc = self.name.to_lowercase();
        self.text_lc = self.strings.iter().map(|s| s.text.to_lowercase()).collect::<Vec<_>>().join("\n");
    }

    /// the first string's text (the one the editor shows)
    pub fn text(&self) -> &str {
        self.strings.first().map(|s| s.text.as_str()).unwrap_or("")
    }

    pub fn set_text(&mut self, value: &str) {
        let s = Str { units: value.encode_utf16().collect(), text: value.to_string(), extra: None };
        match self.strings.first_mut() {
            Some(first) => {
                first.units = s.units;
                first.text = s.text;
            }
            None => self.strings.push(s),
        }
        self.reindex();
    }

    pub fn set_name(&mut self, name: &str) {
        self.name = name.to_string();
        self.reindex();
    }
}

#[derive(Clone, Debug)]
pub struct Csf {
    pub version: u32,
    pub unknown: u32,
    pub language: u32,
    pub labels: Vec<Label>,
}

impl Default for Csf {
    fn default() -> Self {
        Csf { version: 3, unknown: 0, language: 0, labels: Vec::new() }
    }
}

fn latin1(b: &[u8]) -> String {
    b.iter().map(|&c| c as char).collect()
}

fn to_latin1(s: &str) -> Vec<u8> {
    s.chars().map(|c| if (c as u32) < 256 { c as u8 } else { b'?' }).collect()
}

struct Reader<'a> {
    b: &'a [u8],
    pos: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8], String> {
        if self.pos + n > self.b.len() {
            return Err(format!("file is cut short near byte {}", self.pos));
        }
        let s = &self.b[self.pos..self.pos + n];
        self.pos += n;
        Ok(s)
    }
    fn u32(&mut self) -> Result<u32, String> {
        let s = self.take(4)?;
        Ok(u32::from_le_bytes([s[0], s[1], s[2], s[3]]))
    }
}

impl Csf {
    pub fn load(path: &Path) -> Result<Csf, String> {
        let b = fs::read(path).map_err(|e| e.to_string())?;
        Csf::parse(&b)
    }

    pub fn parse(b: &[u8]) -> Result<Csf, String> {
        if b.len() < 24 || &b[..4] != b" FSC" {
            return Err("not a CSF file (no \" FSC\" header)".into());
        }
        let mut r = Reader { b, pos: 4 };
        let version = r.u32()?;
        let n_labels = r.u32()?;
        let _n_strings = r.u32()?;
        let unknown = r.u32()?;
        let language = r.u32()?;
        let mut labels = Vec::with_capacity(n_labels as usize);
        for _ in 0..n_labels {
            let at = r.pos;
            let tag = r.take(4)?;
            if tag != b" LBL" {
                return Err(format!("expected \" LBL\" at byte {at}, found {:?}", String::from_utf8_lossy(tag)));
            }
            let count = r.u32()?;
            let ln = r.u32()? as usize;
            let name = latin1(r.take(ln)?);
            let mut strings = Vec::with_capacity(count as usize);
            for _ in 0..count {
                let at = r.pos;
                let tag = r.take(4)?;
                let wide = match tag {
                    b" RTS" => false,
                    b"WRTS" => true,
                    _ => {
                        return Err(format!(
                            "expected \" RTS\"/\"WRTS\" at byte {at} (label {name}), found {:?}",
                            String::from_utf8_lossy(tag)
                        ))
                    }
                };
                let n = r.u32()? as usize;
                let raw = r.take(n * 2)?;
                let units: Vec<u16> = raw.chunks_exact(2).map(|c| u16::from_le_bytes([!c[0], !c[1]])).collect();
                let extra = if wide {
                    let en = r.u32()? as usize;
                    Some(latin1(r.take(en)?))
                } else {
                    None
                };
                strings.push(Str::from_units(units, extra));
            }
            let mut l = Label { name, strings, name_lc: String::new(), text_lc: String::new(), src: None };
            l.reindex();
            labels.push(l);
        }
        Ok(Csf { version, unknown, language, labels })
    }

    pub fn to_bytes(&self) -> Vec<u8> {
        let mut out = Vec::with_capacity(64 + self.labels.len() * 64);
        let n_strings: usize = self.labels.iter().map(|l| l.strings.len()).sum();
        out.extend_from_slice(b" FSC");
        for v in [self.version, self.labels.len() as u32, n_strings as u32, self.unknown, self.language] {
            out.extend_from_slice(&v.to_le_bytes());
        }
        for l in &self.labels {
            let name = to_latin1(&l.name);
            out.extend_from_slice(b" LBL");
            out.extend_from_slice(&(l.strings.len() as u32).to_le_bytes());
            out.extend_from_slice(&(name.len() as u32).to_le_bytes());
            out.extend_from_slice(&name);
            for s in &l.strings {
                out.extend_from_slice(if s.extra.is_some() { b"WRTS" } else { b" RTS" });
                out.extend_from_slice(&(s.units.len() as u32).to_le_bytes());
                for u in &s.units {
                    let [a, b] = u.to_le_bytes();
                    out.push(!a);
                    out.push(!b);
                }
                if let Some(e) = &s.extra {
                    let e = to_latin1(e);
                    out.extend_from_slice(&(e.len() as u32).to_le_bytes());
                    out.extend_from_slice(&e);
                }
            }
        }
        out
    }

    /// write through a temporary file (an interrupted save never damages the original);
    /// sync = force the data onto the disk now (survives a power cut)
    pub fn save(&self, path: &Path, sync: bool) -> Result<(), String> {
        write_atomic(path, &self.to_bytes(), sync)
    }
}

pub fn write_atomic(path: &Path, data: &[u8], sync: bool) -> Result<(), String> {
    let mut tmp = path.as_os_str().to_owned();
    tmp.push(".tmp");
    let tmp = std::path::PathBuf::from(tmp);
    {
        let mut f = fs::File::create(&tmp).map_err(|e| e.to_string())?;
        f.write_all(data).map_err(|e| e.to_string())?;
        if sync {
            f.sync_all().map_err(|e| e.to_string())?;
        }
    }
    fs::rename(&tmp, path).map_err(|e| e.to_string())
}

pub fn language_name(code: u32) -> String {
    const NAMES: [&str; 16] = [
        "English (US)", "English (UK)", "German", "French", "Spanish", "Italian", "Japanese", "Jabber", "Korean", "Chinese",
        "unused", "Brazilian", "Polish", "unknown", "Russian", "Arabic",
    ];
    NAMES.get(code as usize).map(|s| s.to_string()).unwrap_or_else(|| code.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    /// CSF_TEST=<file.csf>: unchanged file -> identical bytes; text in 13 scripts survives save + load
    #[test]
    fn round_trip() {
        let Ok(p) = std::env::var("CSF_TEST") else { return };
        let orig = fs::read(&p).unwrap();
        let mut c = Csf::parse(&orig).unwrap();
        assert_eq!(c.to_bytes(), orig, "unchanged file must be byte-identical");
        println!("labels: {}", c.labels.len());
        let samples = [
            "Prince Imrahil", "Принц Імрагіль — Ґанок", "伊拉希尔王子，多尔安罗斯之主", "Le prince Imrahil, à l'œil",
            "El príncipe Imrahil, señor", "Il principe Imrahil, città", "O príncipe Imrahil, coração", "Książę Imrahil, zażółć gęślą",
            "Fürst Imrahil, Größe", "الأمير إمراهيل، سيد دول أمروث", "เจ้าชายอิมราฮิล ก่ ก้ ก๊ ก๋", "Princ Imrahil, žluťoučký kůň",
            "Prens İmrahil, ığdır ışık\nikinci satır",
        ];
        let tmp = std::env::temp_dir().join("csf_rt_test.csf");
        for (k, s) in samples.iter().enumerate() {
            c.labels[k].set_text(s);
        }
        c.labels.push(Label::new("TEST:NewLabel"));
        c.labels.last_mut().unwrap().set_text("нова мітка");
        c.save(&tmp, true).unwrap();
        let d = Csf::load(&tmp).unwrap();
        for (k, s) in samples.iter().enumerate() {
            assert_eq!(d.labels[k].text(), *s);
            assert!(d.labels[k].text_lc.contains(&s.to_lowercase()));
        }
        assert_eq!(d.labels.last().unwrap().name, "TEST:NewLabel");
        assert_eq!(d.to_bytes(), fs::read(&tmp).unwrap());
        let _ = fs::remove_file(&tmp);
        println!("13 languages: OK");
    }
}
