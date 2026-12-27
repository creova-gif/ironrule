//! ironrule-scan — native scanner for ironrule.
//!
//! Usage: ironrule-scan <root> <pattern> [--exclude glob]... [--raw]
//!
//! Walks <root> like the Python runner (same extension set + skip dirs),
//! masks comments per language so predicates don't match dead text, runs
//! `pattern` (regex crate syntax) per line over the masked content, and
//! prints one JSON object per file with hits:
//!   {"path":"rel/posix/path","hits":[[lineno,"stripped line"],...]}
//!
//! Strings are intentionally NOT masked: rules like "no private keys"
//! target string contents, so dead text is comments only.
//!
//! --raw disables masking (regex-over-text parity with the Python path).
use ironrule_scan::{collect, glob_match, json_escape, lang_of, mask, MAX_LINE};
use regex::Regex;
use std::env;
use std::fs;
use std::path::Path;
use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    let mut positional: Vec<String> = Vec::new();
    let mut excludes: Vec<String> = Vec::new();
    let mut files_from: Option<String> = None;
    let mut raw = false;
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--exclude" => {
                if i + 1 >= args.len() {
                    eprintln!("ironrule-scan: --exclude needs a value");
                    return ExitCode::from(2);
                }
                excludes.push(args[i + 1].clone());
                i += 1;
            }
            "--files-from" => {
                if i + 1 >= args.len() {
                    eprintln!("ironrule-scan: --files-from needs a value");
                    return ExitCode::from(2);
                }
                files_from = Some(args[i + 1].clone());
                i += 1;
            }
            "--raw" => raw = true,
            other if other.starts_with("--") => {
                eprintln!("ironrule-scan: unknown flag {other}");
                return ExitCode::from(2);
            }
            other => positional.push(other.to_string()),
        }
        i += 1;
    }
    if positional.len() != 2 {
        eprintln!("usage: ironrule-scan <root> <pattern> [--exclude glob]... [--raw]");
        return ExitCode::from(2);
    }
    let root = Path::new(&positional[0]);
    let pattern = match Regex::new(&positional[1]) {
        Ok(p) => p,
        Err(e) => {
            eprintln!("ironrule-scan: invalid pattern: {e}");
            return ExitCode::from(2);
        }
    };

    // --files-from: newline-separated root-relative paths restrict the walk
    // (the --changed/--staged gate scans only the changed file set).
    let only: Option<std::collections::HashSet<String>> = files_from.map(|f| {
        fs::read_to_string(&f)
            .unwrap_or_default()
            .lines()
            .map(str::to_string)
            .collect()
    });

    let mut files = Vec::new();
    collect(root, &mut files);
    files.sort();
    files.dedup();

    for file in files {
        let rel = match file.strip_prefix(root) {
            Ok(r) => r.to_string_lossy().replace('\\', "/"),
            Err(_) => file.to_string_lossy().replace('\\', "/"),
        };
        if excludes.iter().any(|g| glob_match(g, &rel)) {
            continue;
        }
        if let Some(set) = &only {
            if !set.contains(&rel) {
                continue;
            }
        }
        let Ok(text) = fs::read_to_string(&file) else { continue };
        let masked = if raw {
            text.clone()
        } else {
            mask(&text, lang_of(&file))
        };
        let mut hits: Vec<(usize, String)> = Vec::new();
        for (no, (mline, oline)) in masked.lines().zip(text.lines()).enumerate() {
            if pattern.is_match(mline) {
                hits.push((no + 1, oline.trim().chars().take(MAX_LINE).collect()));
            }
        }
        if hits.is_empty() {
            continue;
        }
        let body: Vec<String> = hits
            .iter()
            .map(|(n, t)| format!("[{},\"{}\"]", n, json_escape(t)))
            .collect();
        println!("{{\"path\":\"{}\",\"hits\":[{}]}}", json_escape(&rel), body.join(","));
    }
    ExitCode::SUCCESS
}
