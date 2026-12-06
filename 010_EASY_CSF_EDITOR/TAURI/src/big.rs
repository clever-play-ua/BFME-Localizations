//! .big archives of SAGE games (BIGF / BIG4), enough to edit one .csf / .str inside:
//!
//!   "BIGF" or "BIG4" | archive size (u32 little-endian) | file count (u32 BE) | header size (u32 BE)
//!   for each file: position (u32 BE), size (u32 BE), name (latin-1, ends with 0)
//!   a few bytes the tools leave after the table ("L253", "L225"...), then the files
//!
//! Saving replaces ONE file and keeps everything else exactly as it was: the order of the table, the bytes after it,
//! the gaps between files that EA's own archives have. Only the positions of the files after the replaced one move.
//! So an archive saved without changes is byte for byte the same. The new archive is written next to the old one and
//! then put in its place, so a power cut while saving cannot break the original.
//! Files packed with RefPack (EA compression) are unpacked for editing and written back unpacked (the game reads both).
use std::fs::File;
use std::io::{Read, Seek, SeekFrom, Write};
use std::path::Path;

#[derive(Clone, Debug)]
pub struct Entry {
    pub name: String,
    pub pos: u64,
    pub size: u64,
    /// where the 8 bytes (position, size) of this entry are in the table
    table_at: usize,
}

#[derive(Clone, Debug)]
pub struct Big {
    pub entries: Vec<Entry>,
    /// the whole header: everything before the first file
    head: Vec<u8>,
}

fn be(b: &[u8], at: usize) -> u32 {
    u32::from_be_bytes([b[at], b[at + 1], b[at + 2], b[at + 3]])
}

impl Big {
    pub fn open(path: &Path) -> Result<Big, String> {
        let mut f = File::open(path).map_err(|e| e.to_string())?;
        let len = f.metadata().map_err(|e| e.to_string())?.len();
        let mut h = [0u8; 16];
        f.read_exact(&mut h).map_err(|_| "not a .big file (too short)".to_string())?;
        if &h[..3] != b"BIG" {
            return Err("not a .big file (no BIGF / BIG4 header)".into());
        }
        let count = be(&h, 8) as usize;
        // the table can only be as long as the space before the first file; read generously and check
        let mut head = h.to_vec();
        let mut chunk = vec![0u8; 64 * 1024];
        let mut entries = Vec::with_capacity(count);
        let mut at = 16;
        while entries.len() < count {
            // need 8 bytes + a name ending in 0 from `at`
            loop {
                let have_name = head.len() > at + 8 && head[at + 8..].contains(&0);
                if have_name {
                    break;
                }
                let n = f.read(&mut chunk).map_err(|e| e.to_string())?;
                if n == 0 || head.len() > 64 * 1024 * 1024 {
                    return Err("broken .big file (the file table ends too early)".into());
                }
                head.extend_from_slice(&chunk[..n]);
            }
            let pos = be(&head, at) as u64;
            let size = be(&head, at + 4) as u64;
            let z = head[at + 8..].iter().position(|&c| c == 0).unwrap();
            let name: String = head[at + 8..at + 8 + z].iter().map(|&c| c as char).collect();
            if pos + size > len {
                return Err(format!("broken .big file ({name} goes past the end)"));
            }
            entries.push(Entry { name, pos, size, table_at: at });
            at += 8 + z + 1;
        }
        let first = entries.iter().filter(|e| e.size > 0).map(|e| e.pos).min().unwrap_or(at as u64).max(at as u64) as usize;
        if head.len() < first {
            let mut rest = vec![0u8; first - head.len()];
            f.read_exact(&mut rest).map_err(|e| e.to_string())?;
            head.extend_from_slice(&rest);
        }
        head.truncate(first);
        Ok(Big { entries, head })
    }

    pub fn find(&self, name: &str) -> Option<&Entry> {
        self.entries.iter().find(|e| e.name.eq_ignore_ascii_case(name))
    }

    pub fn read(path: &Path, e: &Entry) -> Result<Vec<u8>, String> {
        let mut f = File::open(path).map_err(|e| e.to_string())?;
        f.seek(SeekFrom::Start(e.pos)).map_err(|e| e.to_string())?;
        let mut b = vec![0u8; e.size as usize];
        f.read_exact(&mut b).map_err(|e| e.to_string())?;
        Ok(b)
    }

    /// write `path` again with the file `name` replaced by `data` (to `out`, which then replaces `path`)
    /// io errors keep their kind: the editor tells «no permission» and «the file is in use» apart
    pub fn replace(&self, path: &Path, out: &Path, name: &str, data: &[u8]) -> std::io::Result<()> {
        let k = self.entries.iter().position(|e| e.name.eq_ignore_ascii_case(name)).ok_or_else(|| std::io::Error::other(format!("{name} is not in the archive")))?;
        let old = &self.entries[k];
        let delta = data.len() as i64 - old.size as i64;
        let src_len = std::fs::metadata(path)?.len();
        let new_len = (src_len as i64 + delta) as u64;
        if new_len > u32::MAX as u64 {
            return Err(std::io::Error::other("the archive would be bigger than 4 GB (the .big format cannot hold that)"));
        }
        let mut head = self.head.clone();
        head[4..8].copy_from_slice(&(new_len as u32).to_le_bytes());
        for e in &self.entries {
            let pos = if e.pos > old.pos { (e.pos as i64 + delta) as u64 } else { e.pos };
            head[e.table_at..e.table_at + 4].copy_from_slice(&(pos as u32).to_be_bytes());
        }
        head[old.table_at + 4..old.table_at + 8].copy_from_slice(&(data.len() as u32).to_be_bytes());
        let mut src = File::open(path)?;
        let mut dst = std::io::BufWriter::with_capacity(1 << 20, File::create(out)?);
        dst.write_all(&head)?;
        let first = head.len() as u64;
        // the bytes from the end of the header to the replaced file, the new file, then the rest
        src.seek(SeekFrom::Start(first))?;
        std::io::copy(&mut (&mut src).take(old.pos - first), &mut dst)?;
        dst.write_all(data)?;
        src.seek(SeekFrom::Start(old.pos + old.size))?;
        std::io::copy(&mut src, &mut dst)?;
        let f = dst.into_inner().map_err(|e| e.into_error())?;
        f.sync_all()?;
        Ok(())
    }
}

// ---------- RefPack (EA compression) ----------

/// does this look like RefPack data? (0x10FB / 0x11FB / 0x90FB / 0x91FB header)
pub fn is_refpack(b: &[u8]) -> bool {
    b.len() >= 5 && b[1] == 0xFB && matches!(b[0], 0x10 | 0x11 | 0x90 | 0x91)
}

pub fn unrefpack(b: &[u8]) -> Result<Vec<u8>, String> {
    let bad = || "broken RefPack data".to_string();
    let wide = b[0] & 0x80 != 0;
    let n = if wide { 4 } else { 3 };
    let mut i = 2;
    if b[0] & 0x01 != 0 {
        i += n; // compressed size, not needed
    }
    let size = b.get(i..i + n).ok_or_else(bad)?.iter().fold(0usize, |a, &c| (a << 8) | c as usize);
    i += n;
    let mut out: Vec<u8> = Vec::with_capacity(size);
    let get = |i: usize| b.get(i).copied().ok_or_else(bad);
    let copy_ref = |out: &mut Vec<u8>, offset: usize, count: usize| -> Result<(), String> {
        let start = out.len().checked_sub(offset + 1).ok_or_else(bad)?;
        for j in 0..count {
            let c = out[start + j];
            out.push(c);
        }
        Ok(())
    };
    loop {
        let first = get(i)?;
        i += 1;
        let (run, offset, count) = if first & 0x80 == 0 {
            let second = get(i)? as usize;
            i += 1;
            ((first & 3) as usize, (((first & 0x60) as usize) << 3) + second, (((first & 0x1C) >> 2) as usize) + 3)
        } else if first & 0x40 == 0 {
            let (second, third) = (get(i)? as usize, get(i + 1)? as usize);
            i += 2;
            (second >> 6, ((second & 0x3F) << 8) + third, (first & 0x3F) as usize + 4)
        } else if first & 0x20 == 0 {
            let (second, third, fourth) = (get(i)? as usize, get(i + 1)? as usize, get(i + 2)? as usize);
            i += 3;
            ((first & 3) as usize, ((((first & 0x10) >> 4) as usize) << 16) + (second << 8) + third, ((((first & 0x0C) >> 2) as usize) << 8) + fourth + 5)
        } else {
            let run = (((first & 0x1F) as usize) << 2) + 4;
            if run <= 112 {
                out.extend_from_slice(b.get(i..i + run).ok_or_else(bad)?);
                i += run;
                continue;
            }
            let run = (first & 3) as usize;
            out.extend_from_slice(b.get(i..i + run).ok_or_else(bad)?);
            break;
        };
        out.extend_from_slice(b.get(i..i + run).ok_or_else(bad)?);
        i += run;
        copy_ref(&mut out, offset, count)?;
    }
    if out.len() != size {
        return Err(format!("broken RefPack data (size {} instead of {size})", out.len()));
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn refpack_small() {
        // "abc" as literals of a short reference that then copies 6 bytes from 3 back, then the end
        let data = [0x10, 0xFB, 0, 0, 9, 0x0F, 0x02, b'a', b'b', b'c', 0xFC];
        assert!(is_refpack(&data));
        assert_eq!(unrefpack(&data).unwrap(), b"abcabcabc");
    }

    #[test]
    fn replace_keeps_the_rest() {
        let dir = std::env::temp_dir().join(format!("csf_big_test_{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        // two files with a gap between them, like EA's own archives
        let names = [b"a.csf\0".as_slice(), b"lang\\b.str\0".as_slice()];
        let table: usize = names.iter().map(|n| 8 + n.len()).sum();
        let first = 16 + table + 5; // + "L253\0"
        let (a, b) = (b"AAAA".as_slice(), b"BBBBBB".as_slice());
        let pos_b = first + a.len() + 3; // 3 bytes of padding
        let mut big = b"BIG4".to_vec();
        let total = pos_b + b.len();
        big.extend((total as u32).to_le_bytes());
        big.extend(2u32.to_be_bytes());
        big.extend((first as u32).to_be_bytes());
        for (n, (p, s)) in names.iter().zip([(first, a.len()), (pos_b, b.len())]) {
            big.extend((p as u32).to_be_bytes());
            big.extend((s as u32).to_be_bytes());
            big.extend_from_slice(n);
        }
        big.extend(b"L253\0");
        big.extend(a);
        big.extend([0, 0, 0]);
        big.extend(b);
        let p = dir.join("t.big");
        std::fs::write(&p, &big).unwrap();
        let bg = Big::open(&p).unwrap();
        assert_eq!(bg.entries.len(), 2);
        assert_eq!(Big::read(&p, bg.find("LANG\\B.STR").unwrap()).unwrap(), b);
        // unchanged = the same bytes
        let out = dir.join("o.big");
        bg.replace(&p, &out, "a.csf", a).unwrap();
        assert_eq!(std::fs::read(&out).unwrap(), big);
        // a longer first file: the second one moves, its bytes and the gap stay
        bg.replace(&p, &out, "a.csf", b"NEW CONTENT").unwrap();
        let o = Big::open(&out).unwrap();
        assert_eq!(Big::read(&out, o.find("a.csf").unwrap()).unwrap(), b"NEW CONTENT");
        assert_eq!(Big::read(&out, o.find("lang\\b.str").unwrap()).unwrap(), b);
        assert_eq!(std::fs::metadata(&out).unwrap().len() as u32, u32::from_le_bytes(std::fs::read(&out).unwrap()[4..8].try_into().unwrap()));
        let _ = std::fs::remove_dir_all(&dir);
    }

    /// REFPACK_TEST=<compressed>;<original>: a file packed by another tool (pyBIG) unpacks to the original
    #[test]
    fn refpack_real() {
        let Ok(v) = std::env::var("REFPACK_TEST") else { return };
        let (c, o) = v.split_once(';').unwrap();
        let c = std::fs::read(c).unwrap();
        assert!(is_refpack(&c));
        assert!(unrefpack(&c).unwrap() == std::fs::read(o).unwrap());
    }

    /// BIG_TEST=<dir>: every .big under it: opened, every file read, saved unchanged = byte for byte the same
    #[test]
    fn real_archives() {
        let Ok(root) = std::env::var("BIG_TEST") else { return };
        let mut stack = vec![std::path::PathBuf::from(root)];
        let tmp = std::env::temp_dir().join(format!("csf_big_real_{}.big", std::process::id()));
        let mut n = 0;
        while let Some(d) = stack.pop() {
            for e in std::fs::read_dir(&d).unwrap().flatten() {
                let p = e.path();
                if p.is_dir() {
                    stack.push(p);
                } else if p.extension().map(|x| x.eq_ignore_ascii_case("big")).unwrap_or(false) && e.metadata().unwrap().len() < 300_000_000 {
                    let bg = Big::open(&p).unwrap_or_else(|e| panic!("{}: {e}", p.display()));
                    let Some(t) = bg.entries.iter().find(|e| e.name.to_lowercase().ends_with(".csf") || e.name.to_lowercase().ends_with(".str")) else { continue };
                    let data = Big::read(&p, t).unwrap();
                    bg.replace(&p, &tmp, &t.name, &data).unwrap();
                    assert!(std::fs::read(&tmp).unwrap() == std::fs::read(&p).unwrap(), "{}", p.display());
                    n += 1;
                }
            }
        }
        let _ = std::fs::remove_file(&tmp);
        eprintln!("{n} archives re-saved byte for byte");
    }
}
