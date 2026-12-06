//! .str string files (the text form of .csf, read by SAGE games: Generals, BFME, map.str):
//!
//!     // comment
//!     OBJECT:GondorImrahil
//!     "Prince Imrahil"
//!     END
//!
//! Inside the quotes \n is a new line and \" a quote; every other backslash is kept as it is. END may be written in
//! any case (End, END). Files come in different encodings (UTF-8; old Ukrainian patches use Windows-1251), so the
//! encoding is detected and kept. Saving rewrites only the labels that changed: comments, blank lines, indents and the
//! order stay as they were, and a file saved without changes is byte for byte the same.
use crate::csf::{Csf, Label};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Enc {
    Utf8,
    Utf8Bom,
    Cp1251,
    Cp1252,
}

impl Enc {
    pub fn id(self) -> &'static str {
        match self {
            Enc::Utf8 => "utf-8",
            Enc::Utf8Bom => "utf-8-bom",
            Enc::Cp1251 => "windows-1251",
            Enc::Cp1252 => "windows-1252",
        }
    }
    pub fn from_id(s: &str) -> Option<Enc> {
        Some(match s {
            "utf-8" => Enc::Utf8,
            "utf-8-bom" => Enc::Utf8Bom,
            "windows-1251" => Enc::Cp1251,
            "windows-1252" => Enc::Cp1252,
            _ => return None,
        })
    }
    pub fn name(self) -> &'static str {
        match self {
            Enc::Utf8 => "UTF-8",
            Enc::Utf8Bom => "UTF-8 BOM",
            Enc::Cp1251 => "Windows-1251",
            Enc::Cp1252 => "Windows-1252",
        }
    }
}

#[derive(Clone, Debug)]
struct Block {
    /// line numbers: the label line, the text lines, the END line
    start: usize,
    texts: Vec<usize>,
    end: Option<usize>,
    name: String,
    text: String,
}

#[derive(Clone, Debug)]
pub struct StrFile {
    lines: Vec<String>,
    crlf: bool,
    final_eol: bool,
    blocks: Vec<Block>,
    pub enc: Enc,
}

/// guess the encoding: valid UTF-8 is UTF-8; otherwise Cyrillic text has long runs of bytes >= 0xC0 (Windows-1251),
/// Western text has single accented letters between Latin ones (Windows-1252)
pub fn detect(b: &[u8]) -> Enc {
    if b.starts_with(&[0xEF, 0xBB, 0xBF]) {
        return Enc::Utf8Bom;
    }
    if std::str::from_utf8(b).is_ok() {
        return Enc::Utf8;
    }
    let (mut high, mut paired) = (0usize, 0usize);
    for i in 0..b.len() {
        if b[i] >= 0xC0 {
            high += 1;
            if (i > 0 && b[i - 1] >= 0xC0) || (i + 1 < b.len() && b[i + 1] >= 0xC0) {
                paired += 1;
            }
        }
    }
    if high > 0 && paired * 2 > high {
        Enc::Cp1251
    } else {
        Enc::Cp1252
    }
}

pub fn decode(b: &[u8], enc: Enc) -> String {
    match enc {
        Enc::Utf8 => String::from_utf8_lossy(b).into_owned(),
        Enc::Utf8Bom => String::from_utf8_lossy(&b[3.min(b.len())..]).into_owned(),
        Enc::Cp1251 => encoding_rs::WINDOWS_1251.decode_without_bom_handling(b).0.into_owned(),
        Enc::Cp1252 => encoding_rs::WINDOWS_1252.decode_without_bom_handling(b).0.into_owned(),
    }
}

/// Err(first character that this encoding cannot hold)
pub fn encode(s: &str, enc: Enc) -> Result<Vec<u8>, char> {
    let table = match enc {
        Enc::Utf8 => return Ok(s.as_bytes().to_vec()),
        Enc::Utf8Bom => {
            let mut v = vec![0xEF, 0xBB, 0xBF];
            v.extend_from_slice(s.as_bytes());
            return Ok(v);
        }
        Enc::Cp1251 => encoding_rs::WINDOWS_1251,
        Enc::Cp1252 => encoding_rs::WINDOWS_1252,
    };
    let (out, _, bad) = table.encode(s);
    if bad {
        let mut buf = [0u8; 4];
        for ch in s.chars() {
            if table.encode(ch.encode_utf8(&mut buf)).2 {
                return Err(ch);
            }
        }
    }
    Ok(out.into_owned())
}

fn is_comment(t: &str) -> bool {
    t.starts_with("//") || t.starts_with(';')
}

/// the text inside the quotes of one line (lenient: a missing opening or closing quote is accepted)
fn line_text(t: &str) -> &str {
    let t = t.strip_prefix('"').unwrap_or(t);
    match t.rfind('"') {
        Some(i) if !t[..i].ends_with('\\') || t[..i].ends_with("\\\\") => &t[..i],
        _ => t,
    }
}

pub fn unescape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut it = s.chars().peekable();
    while let Some(c) = it.next() {
        if c == '\\' {
            match it.peek() {
                Some('n') => {
                    out.push('\n');
                    it.next();
                }
                Some('"') => {
                    out.push('"');
                    it.next();
                }
                Some('\\') => {
                    out.push_str("\\\\"); // kept as written
                    it.next();
                }
                _ => out.push('\\'),
            }
        } else {
            out.push(c);
        }
    }
    out
}

pub fn escape(s: &str) -> String {
    s.replace("\r\n", "\n").replace('"', "\\\"").replace('\n', "\\n")
}

impl StrFile {
    /// a new empty file (for «Save as .str» from a .csf)
    pub fn empty() -> StrFile {
        StrFile { lines: Vec::new(), crlf: true, final_eol: true, blocks: Vec::new(), enc: Enc::Utf8 }
    }

    pub fn parse(b: &[u8]) -> Result<(StrFile, Csf), String> {
        let enc = detect(b);
        let text = decode(b, enc);
        let crlf = text.contains("\r\n");
        let final_eol = text.ends_with('\n');
        let mut lines: Vec<String> = text.split('\n').map(|l| l.strip_suffix('\r').unwrap_or(l).to_string()).collect();
        if final_eol {
            lines.pop();
        }
        let mut blocks: Vec<Block> = Vec::new();
        let mut open: Option<Block> = None;
        for (i, l) in lines.iter().enumerate() {
            let t = l.trim();
            match &mut open {
                None => {
                    if t.is_empty() || is_comment(t) {
                        continue;
                    }
                    if t.eq_ignore_ascii_case("end") || t.starts_with('"') {
                        // a text or END without a label (the BFME2 Portuguese LOTR.STR has one: the label line was
                        // lost); the game skips it, so do the same: the line stays in the file as it is, like a comment
                        continue;
                    }
                    open = Some(Block { start: i, texts: Vec::new(), end: None, name: t.to_string(), text: String::new() });
                }
                Some(bl) => {
                    if t.eq_ignore_ascii_case("end") {
                        bl.end = Some(i);
                        blocks.push(open.take().unwrap());
                    } else if !t.is_empty() && !is_comment(t) {
                        bl.texts.push(i);
                        bl.text.push_str(&unescape(line_text(t)));
                    }
                }
            }
        }
        if let Some(bl) = open {
            if bl.texts.is_empty() && blocks.is_empty() {
                return Err("not a .str file (no END found)".into());
            }
            blocks.push(bl); // the last label without END: keep it
        }
        if blocks.is_empty() {
            return Err("not a .str file (no labels)".into());
        }
        let mut csf = Csf::default();
        for (k, bl) in blocks.iter().enumerate() {
            let mut l = Label::new(&bl.name);
            l.set_text(&bl.text);
            l.src = Some(k);
            csf.labels.push(l);
        }
        Ok((StrFile { lines, crlf, final_eol, blocks, enc }, csf))
    }

    /// link labels to the blocks of this file by name (after restoring unsaved work from recovery.csf)
    /// a name used twice in the file (real game files have such): the 2nd label of that name gets the 2nd block
    pub fn link_by_name(&self, csf: &mut Csf) {
        let mut by_name: std::collections::HashMap<String, std::collections::VecDeque<usize>> = std::collections::HashMap::new();
        for (k, b) in self.blocks.iter().enumerate() {
            by_name.entry(b.name.to_lowercase()).or_default().push_back(k);
        }
        for l in csf.labels.iter_mut() {
            l.src = by_name.get_mut(&l.name.to_lowercase()).and_then(|q| q.pop_front());
        }
    }

    /// the most common spelling of END and indent of text lines in this file (used for new labels)
    fn style(&self) -> (String, String) {
        let mut ends = std::collections::HashMap::new();
        let mut indents = std::collections::HashMap::new();
        for b in &self.blocks {
            if let Some(e) = b.end {
                *ends.entry(self.lines[e].trim().to_string()).or_insert(0) += 1;
            }
            if let Some(&t) = b.texts.first() {
                let l = &self.lines[t];
                *indents.entry(l[..l.len() - l.trim_start().len()].to_string()).or_insert(0) += 1;
            }
        }
        // ties go the same way every time
        let top = |m: std::collections::HashMap<String, i32>, d: &str| m.into_iter().max_by_key(|(s, n)| (*n, s.clone())).map(|(s, _)| s).unwrap_or(d.into());
        (top(ends, "END"), top(indents, ""))
    }

    pub fn to_bytes(&self, csf: &Csf) -> Result<Vec<u8>, char> {
        let (end_word, indent) = self.style();
        // which label now stands for each block of the original file
        let mut now: Vec<Option<&Label>> = vec![None; self.blocks.len()];
        for l in &csf.labels {
            if let Some(k) = l.src.filter(|&k| k < self.blocks.len()) {
                now[k] = Some(l);
            }
        }
        let mut owner: Vec<Option<usize>> = vec![None; self.lines.len()];
        for (k, b) in self.blocks.iter().enumerate() {
            let last = b.end.unwrap_or_else(|| b.texts.last().copied().unwrap_or(b.start));
            for o in &mut owner[b.start..=last] {
                *o = Some(k);
            }
        }
        let mut out: Vec<String> = Vec::with_capacity(self.lines.len() + 8);
        let mut skip_blank = false;
        let mut i = 0;
        while i < self.lines.len() {
            let Some(k) = owner[i] else {
                if !(skip_blank && self.lines[i].trim().is_empty()) {
                    out.push(self.lines[i].clone());
                }
                skip_blank = false;
                i += 1;
                continue;
            };
            let b = &self.blocks[k];
            let last = b.end.unwrap_or_else(|| b.texts.last().copied().unwrap_or(b.start));
            match now[k] {
                None => skip_blank = true, // deleted: the block and one blank line after it go
                Some(l) if l.name == b.name && l.text() == b.text => {
                    out.extend(self.lines[i..=last].iter().cloned());
                    skip_blank = false;
                }
                Some(l) => {
                    let first = &self.lines[b.start];
                    let lead = &first[..first.len() - first.trim_start().len()];
                    out.push(if l.name == b.name { first.clone() } else { format!("{lead}{}", l.name) });
                    let mut wrote_text = false;
                    for j in b.start + 1..=last {
                        if b.texts.contains(&j) {
                            if l.text() == b.text {
                                out.push(self.lines[j].clone());
                            } else if !wrote_text {
                                let tl = &self.lines[j];
                                let ind = &tl[..tl.len() - tl.trim_start().len()];
                                out.push(format!("{ind}\"{}\"", escape(l.text())));
                                wrote_text = true;
                            }
                        } else if Some(j) == b.end && b.texts.is_empty() {
                            out.push(format!("{indent}\"{}\"", escape(l.text())));
                            out.push(self.lines[j].clone());
                        } else {
                            out.push(self.lines[j].clone()); // comments inside the block, END
                        }
                    }
                    skip_blank = false;
                }
            }
            i = last + 1;
        }
        // new labels go to the end, in the same style as the rest of the file
        for l in csf.labels.iter().filter(|l| l.src.map(|k| k >= self.blocks.len()).unwrap_or(true)) {
            if out.last().map(|s| !s.trim().is_empty()).unwrap_or(false) {
                out.push(String::new());
            }
            out.push(l.name.clone());
            out.push(format!("{indent}\"{}\"", escape(l.text())));
            out.push(end_word.clone());
        }
        let eol = if self.crlf { "\r\n" } else { "\n" };
        let mut s = out.join(eol);
        if self.final_eol || self.lines.is_empty() {
            s.push_str(eol);
        }
        encode(&s, self.enc)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const SAMPLE: &str = "// String file\r\n\r\nLETTER:G\r\n\t\"G\"\r\nEnd\r\n\r\nOBJECT:A b\r\n\"Line one\\nline \\\"two\\\" \\\\n\"\r\nEND\r\n\r\n// tail\r\n";

    #[test]
    fn unchanged_is_identical() {
        let (f, c) = StrFile::parse(SAMPLE.as_bytes()).unwrap();
        assert_eq!(c.labels.len(), 2);
        assert_eq!(c.labels[1].name, "OBJECT:A b");
        assert_eq!(c.labels[1].text(), "Line one\nline \"two\" \\\\n");
        assert_eq!(f.to_bytes(&c).unwrap(), SAMPLE.as_bytes());
    }

    #[test]
    fn edit_rename_delete_add() {
        let (f, mut c) = StrFile::parse(SAMPLE.as_bytes()).unwrap();
        c.labels[1].set_text("Новий \"текст\"\nрядок 2");
        c.labels[1].set_name("OBJECT:B");
        c.labels.remove(0);
        c.labels.push(Label::new("NEW:One"));
        let out = String::from_utf8(f.to_bytes(&c).unwrap()).unwrap();
        assert_eq!(
            out,
            "// String file\r\n\r\nOBJECT:B\r\n\"Новий \\\"текст\\\"\\nрядок 2\"\r\nEND\r\n\r\n// tail\r\n\r\nNEW:One\r\n\t\"\"\r\nEnd\r\n"
        );
        let (_, c2) = StrFile::parse(out.as_bytes()).unwrap();
        assert_eq!(c2.labels[0].text(), "Новий \"текст\"\nрядок 2");
    }

    #[test]
    fn cp1251_kept() {
        let src = encode("APT:Accept\r\n\t\"Прийняти\"\r\nEnd\r\n", Enc::Cp1251).unwrap();
        let (f, mut c) = StrFile::parse(&src).unwrap();
        assert_eq!(f.enc, Enc::Cp1251);
        assert_eq!(c.labels[0].text(), "Прийняти");
        assert_eq!(f.to_bytes(&c).unwrap(), src);
        c.labels[0].set_text("Ґанок і їжак");
        let b = f.to_bytes(&c).unwrap();
        assert_eq!(decode(&b, Enc::Cp1251), "APT:Accept\r\n\t\"Ґанок і їжак\"\r\nEnd\r\n");
        c.labels[0].set_text("中文");
        assert_eq!(f.to_bytes(&c), Err('中'));
    }

    #[test]
    fn from_csf() {
        let mut c = Csf::default();
        let mut l = Label::new("A:B");
        l.set_text("x\ny");
        l.src = Some(7); // left over from another file: must still be written
        c.labels.push(l);
        assert_eq!(StrFile::empty().to_bytes(&c).unwrap(), b"A:B\r\n\"x\\ny\"\r\nEND\r\n");
    }

    #[test]
    fn not_a_str() {
        assert!(StrFile::parse(b"not a csf file at all").is_err());
        assert!(StrFile::parse(b" FSC\x03\x00\x00\x00").is_err());
    }

    /// unsaved work restored from recovery.csf onto a file with a label used twice: nothing moves, nothing is lost
    #[test]
    fn restore_with_duplicate_names() {
        let src = b"A\n\"1\"\nEND\n\nB\n\"2\"\nEND\n\nA\n\"3\"\nEND\n\nC\n\"4\"\nEND\n";
        let (f, c) = StrFile::parse(src).unwrap();
        let mut r = Csf::parse(&c.to_bytes()).unwrap(); // what recovery.csf gives back: no links to the file
        r.labels[3].set_text("44");
        f.link_by_name(&mut r);
        assert_eq!(f.to_bytes(&r).unwrap(), b"A\n\"1\"\nEND\n\nB\n\"2\"\nEND\n\nA\n\"3\"\nEND\n\nC\n\"44\"\nEND\n");
    }

    /// a text + END whose label line was lost (as in a real game file): skipped like the game does, kept in the file
    #[test]
    fn orphan_text_kept() {
        let src = b"A\r\n\"a\"\r\nEND\r\n\r\n\"lost label\"\r\nEND\r\n\r\nB\r\n\"b\"\r\nEND\r\n";
        let (f, mut c) = StrFile::parse(src).unwrap();
        assert_eq!(c.labels.iter().map(|l| l.name.as_str()).collect::<Vec<_>>(), ["A", "B"]);
        assert_eq!(f.to_bytes(&c).unwrap(), src);
        c.labels[1].set_text("bb");
        assert_eq!(f.to_bytes(&c).unwrap(), b"A\r\n\"a\"\r\nEND\r\n\r\n\"lost label\"\r\nEND\r\n\r\nB\r\n\"bb\"\r\nEND\r\n");
    }

    /// STR_TEST=<file.str>: a real file opened and saved without changes stays byte for byte the same
    #[test]
    fn real_file() {
        let Ok(p) = std::env::var("STR_TEST") else { return };
        for p in p.split(';') {
            let b = std::fs::read(p).unwrap();
            let (f, c) = StrFile::parse(&b).unwrap();
            assert_eq!(f.to_bytes(&c).unwrap(), b, "{p}");
            eprintln!("{p}: {} labels, {}", c.labels.len(), f.enc.name());
        }
    }
}
