//! Shared helpers for the ironrule native binaries.

use std::fs;
use std::path::{Path, PathBuf};

pub const SKIP_DIRS: [&str; 5] = [".git", "__pycache__", "node_modules", ".venv", "venv"];
pub const MAX_LINE: usize = 120;

#[derive(Clone, Copy, PartialEq)]
pub enum Lang {
    Python,      // # comments
    CFamily,     // // and /* */ comments
    HashComment, // sh/rb/yaml/toml: # comments
    Sql,         // -- comments
    Plain,       // json/md/txt/ndjson: no masking
}

pub fn lang_of(path: &Path) -> Lang {
    match path.extension().and_then(|e| e.to_str()).unwrap_or("") {
        "py" => Lang::Python,
        "js" | "jsx" | "ts" | "tsx" | "go" | "rs" | "java" | "c" | "cpp"
        | "h" | "hpp" => Lang::CFamily,
        "sh" | "rb" | "yaml" | "yml" | "toml" => Lang::HashComment,
        "sql" => Lang::Sql,
        _ => Lang::Plain,
    }
}

pub const SCANNABLE: [&str; 21] = [
    "py", "js", "jsx", "ts", "tsx", "go", "rs", "java", "c", "cpp", "h", "hpp",
    "rb", "txt", "md", "toml", "yaml", "yml", "json", "sql", "sh",
];

pub fn scannable(path: &Path) -> bool {
    path.is_file()
        && path
            .extension()
            .and_then(|e| e.to_str())
            .map(|e| SCANNABLE.contains(&e))
            .unwrap_or(false)
}

/// fnmatch-style glob: '*' matches anything incl '/', '?' one char.
pub fn glob_match(glob: &str, text: &str) -> bool {
    let g: Vec<char> = glob.chars().collect();
    let t: Vec<char> = text.chars().collect();
    let (mut gi, mut ti, mut star, mut mark) = (0usize, 0usize, usize::MAX, 0usize);
    while ti < t.len() {
        if gi < g.len() && (g[gi] == '?' || g[gi] == t[ti]) {
            gi += 1;
            ti += 1;
        } else if gi < g.len() && g[gi] == '*' {
            star = gi;
            mark = ti;
            gi += 1;
        } else if star != usize::MAX {
            gi = star + 1;
            mark += 1;
            ti = mark;
        } else {
            return false;
        }
    }
    while gi < g.len() && g[gi] == '*' {
        gi += 1;
    }
    gi == g.len()
}

pub fn collect(dir: &Path, out: &mut Vec<PathBuf>) {
    if let Ok(entries) = fs::read_dir(dir) {
        for entry in entries.flatten() {
            let p = entry.path();
            let name = entry.file_name();
            let name = name.to_string_lossy();
            if p.is_dir() {
                if !SKIP_DIRS.contains(&name.as_ref()) {
                    collect(&p, out);
                }
            } else if scannable(&p) {
                out.push(p);
            }
        }
    }
}

/// Replace comment bytes with spaces, preserving newlines so line numbers
/// stay stable. String literals are deliberately left intact: rules like
/// "no private keys" target string contents, so only dead text (comments)
/// is masked.
pub fn mask(text: &str, lang: Lang) -> String {
    if lang == Lang::Plain {
        return text.to_string();
    }
    let b: Vec<char> = text.chars().collect();
    let mut out = b.clone();
    let n = b.len();
    let mut i = 0;
    while i < n {
        let two: String = b[i..(i + 2).min(n)].iter().collect();
        let line_comment = match lang {
            Lang::Python | Lang::HashComment => b[i] == '#',
            Lang::CFamily => two == "//",
            Lang::Sql => two == "--",
            Lang::Plain => false,
        };
        if line_comment {
            while i < n && b[i] != '\n' {
                out[i] = ' ';
                i += 1;
            }
            continue;
        }
        if lang == Lang::CFamily && two == "/*" {
            while i < n {
                let c = b[i];
                if c != '\n' {
                    out[i] = ' ';
                }
                if c == '*' && i + 1 < n && b[i + 1] == '/' {
                    out[i + 1] = ' ';
                    i += 2;
                    break;
                }
                i += 1;
            }
            continue;
        }
        i += 1;
    }
    out.into_iter().collect()
}

pub fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 8);
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out
}

