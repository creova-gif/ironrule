//! ironrule-diff — structural tree differ for ironrule.
//!
//! Usage: ironrule-diff <baseline_root> <current_root>
//!
//! Diffs two trees at construct granularity rather than raw text: each
//! file reports which named constructs (functions, classes, impls) were
//! added, removed, signature-changed, or body-changed. Construct extraction
//! is heuristic — signature-line patterns + brace/indent extent — not a
//! full AST, but structural enough to separate "touched" from "renamed"
//! from "rewrote a body".
//!
//! Output: one JSON document on stdout.
//! Exit: 0 identical, 1 differences found, 2 usage error.
use ironrule_scan::{collect, json_escape, lang_of, scannable, Lang};
use regex::Regex;
use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::ExitCode;

// --------------------------------------------------------- construct model

#[derive(Debug)]
struct Construct {
    kind: String,   // def, class, fn, struct, impl, method, ...
    name: String,
    sig: String,    // normalized signature text
    body: String,   // body region (signature excluded)
}

fn norm(text: &str) -> String {
    text.split_whitespace().collect::<Vec<_>>().join(" ")
}

fn indent_of(line: &str) -> usize {
    line.len() - line.trim_start().len()
}

/// Python-ish construct extraction: `def|async def|class` headers, extent
/// bounded by dedent to the header's indentation.
fn extract_python(text: &str) -> Vec<Construct> {
    let sig_re = Regex::new(
        r"^[ \t]*(async[ \t]+def|def|class)[ \t]+([A-Za-z_][A-Za-z0-9_]*)")
        .unwrap();
    let lines: Vec<&str> = text.lines().collect();
    let mut out = Vec::new();
    let mut i = 0;
    while i < lines.len() {
        let line = lines[i];
        if let Some(caps) = sig_re.captures(line) {
            let kind = if caps[1].starts_with("class") {
                "class".to_string()
            } else {
                "def".to_string()
            };
            let name = caps[2].to_string();
            let indent = indent_of(line);
            // signature extends until a line ending in ':'
            let mut sig_lines = vec![line];
            let mut j = i + 1;
            while !line.trim_end().ends_with(':') && j < lines.len()
                && (lines[j].trim().is_empty()
                    || indent_of(lines[j]) > indent
                    || lines[j].trim_end().ends_with([',', '(', '['])) {
                sig_lines.push(lines[j]);
                j += 1;
            }
            let sig = norm(&sig_lines.join("\n"));
            // body: lines deeper than `indent` until the first non-blank,
            // non-comment dedent
            let body_start = j;
            let mut end = j;
            while end < lines.len() {
                let l = lines[end];
                if l.trim().is_empty() || l.trim_start().starts_with('#') {
                    end += 1;
                    continue;
                }
                if indent_of(l) <= indent {
                    break;
                }
                end += 1;
            }
            let body = lines[body_start.min(lines.len())..end].join("\n");
            out.push(Construct { kind, name, sig, body });
            i = end.max(j);
        } else {
            i += 1;
        }
    }
    out
}

/// Brace-language extraction: `fn|func|type|struct|enum|impl|trait|class|
/// interface|method` signature lines; extent via brace balancing from the
/// first `{` after the signature start.
fn extract_braces(text: &str) -> Vec<Construct> {
    let sig_re = Regex::new(
        r"(?m)^[ \t]*(?:pub(?:\([^)]*\))?|public|private|protected|static|\
          export|default|final|abstract|override|virtual|inline|extern|\
          internal|sealed|partial|readonly|async|unsafe|const|function)\
          [ \t]*(?:fn|func|type|struct|enum|impl|trait|class|interface|\
          [A-Za-z_][A-Za-z0-9_<>,\[\]\.&\*]*)[ \t]+\
          (?:\([^)]*\)[ \t]*)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*[(<{]")
        .unwrap();
    let kw_re = Regex::new(
        r"(fn|func|type|struct|enum|impl|trait|class|interface)").unwrap();
    let lines: Vec<&str> = text.lines().collect();
    let mut out = Vec::new();
    for (i, line) in lines.iter().enumerate() {
        let Some(caps) = sig_re.captures(line) else { continue };
        let name = caps[1].to_string();
        let kind = kw_re.captures(line)
            .map(|k| k[1].to_string())
            .unwrap_or_else(|| "method".to_string());
        // find opening brace within this + next 3 lines
        let mut sig_end = i;
        let mut brace_at: Option<usize> = None;
        'outer: for j in i..(i + 4).min(lines.len()) {
            for c in lines[j].chars() {
                if c == '{' {
                    brace_at = Some(j);
                    sig_end = j;
                    break 'outer;
                }
                if c == '(' && j == i {
                    break; // params may span lines; keep scanning
                }
            }
        }
        let sig = norm(&lines[i..=sig_end].join("\n"));
        let Some(open_line) = brace_at else {
            // signature-only construct (e.g., trait fn decl): body empty
            out.push(Construct { kind, name, sig, body: String::new() });
            continue;
        };
        // brace-balance from the first '{' on open_line
        let mut depth = 0i32;
        let mut end = open_line;
        'bal: for j in open_line..lines.len() {
            for c in lines[j].chars() {
                match c {
                    '{' => depth += 1,
                    '}' => {
                        depth -= 1;
                        if depth == 0 {
                            end = j;
                            break 'bal;
                        }
                    }
                    _ => {}
                }
            }
            end = j;
        }
        let body = lines[open_line..=end.min(lines.len() - 1)].join("\n");
        out.push(Construct { kind, name, sig, body });
    }
    out
}

fn extract(path: &Path, text: &str) -> Vec<Construct> {
    match lang_of(path) {
        Lang::Python => extract_python(text),
        Lang::CFamily => extract_braces(text),
        _ => Vec::new(),
    }
}

// ------------------------------------------------------------ diffing

fn rel_paths(root: &Path) -> BTreeMap<String, PathBuf> {
    let mut files = Vec::new();
    collect(root, &mut files);
    files.sort();
    files.dedup();
    files
        .into_iter()
        .filter(|p| scannable(p))
        .map(|p| {
            (p.strip_prefix(root).unwrap_or(&p)
                .to_string_lossy().replace('\\', "/"), p)
        })
        .collect()
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1)
        .filter(|a| !a.starts_with("--"))
        .collect();
    if args.len() != 2 {
        eprintln!("usage: ironrule-diff <baseline_root> <current_root>");
        return ExitCode::from(2);
    }
    let base_root = Path::new(&args[0]);
    let curr_root = Path::new(&args[1]);
    let base = rel_paths(base_root);
    let curr = rel_paths(curr_root);

    let mut files_json: Vec<String> = Vec::new();
    let (mut added, mut removed, mut modified, mut identical, mut comments_only) =
        (0usize, 0usize, 0usize, 0usize, 0usize);
    let (mut c_added, mut c_removed, mut c_sig, mut c_body) =
        (0usize, 0usize, 0usize, 0usize);

    for rel in base.keys().chain(curr.keys()).collect::<std::collections::BTreeSet<_>>() {
        let b = base.get(rel);
        let c = curr.get(rel);
        match (b, c) {
            (None, Some(_)) => {
                added += 1;
                files_json.push(format!(
                    "{{\"path\":\"{}\",\"status\":\"added\"}}",
                    json_escape(rel)));
            }
            (Some(_), None) => {
                removed += 1;
                files_json.push(format!(
                    "{{\"path\":\"{}\",\"status\":\"removed\"}}",
                    json_escape(rel)));
            }
            (Some(bp), Some(cp)) => {
                let Ok(bt) = fs::read_to_string(bp) else { continue };
                let Ok(ct) = fs::read_to_string(cp) else { continue };
                if bt == ct {
                    identical += 1;
                    continue;
                }
                // comment-only change? masked texts equal
                if ironrule_scan::mask(&bt, lang_of(bp))
                    == ironrule_scan::mask(&ct, lang_of(cp)) {
                    comments_only += 1;
                    files_json.push(format!(
                        "{{\"path\":\"{}\",\"status\":\"comments_only\"}}",
                        json_escape(rel)));
                    continue;
                }
                // construct-level diff
                let bc = extract(bp, &bt);
                let cc = extract(cp, &ct);
                let mut changes: Vec<String> = Vec::new();
                let mut used: Vec<bool> = vec![false; cc.len()];
                for old in &bc {
                    let mut matched = false;
                    for (k, new) in cc.iter().enumerate() {
                        if used[k] || new.kind != old.kind || new.name != old.name {
                            continue;
                        }
                        used[k] = true;
                        matched = true;
                        if new.sig != old.sig {
                            c_sig += 1;
                            changes.push(format!(
                                "{{\"kind\":\"{}\",\"name\":\"{}\",\"change\":\"signature\"}}",
                                old.kind, json_escape(&old.name)));
                        }
                        if new.body != old.body {
                            c_body += 1;
                            changes.push(format!(
                                "{{\"kind\":\"{}\",\"name\":\"{}\",\"change\":\"body\"}}",
                                old.kind, json_escape(&old.name)));
                        }
                        break;
                    }
                    if !matched {
                        c_removed += 1;
                        changes.push(format!(
                            "{{\"kind\":\"{}\",\"name\":\"{}\",\"change\":\"removed\"}}",
                            old.kind, json_escape(&old.name)));
                    }
                }
                for (k, new) in cc.iter().enumerate() {
                    if !used[k] {
                        c_added += 1;
                        changes.push(format!(
                            "{{\"kind\":\"{}\",\"name\":\"{}\",\"change\":\"added\"}}",
                            new.kind, json_escape(&new.name)));
                    }
                }
                modified += 1;
                files_json.push(format!(
                    "{{\"path\":\"{}\",\"status\":\"modified\",\"changes\":[{}]}}",
                    json_escape(rel), changes.join(",")));
            }
            (None, None) => {}
        }
    }

    let different = added + removed + modified + comments_only;
    println!(
        "{{\"files\":[{}],\"summary\":{{\"added\":{},\"removed\":{},\
         \"modified\":{},\"comments_only\":{},\"identical\":{},\
         \"constructs\":{{\"added\":{},\"removed\":{},\
         \"signature_changed\":{},\"body_changed\":{}}}}}}}",
        files_json.join(","), added, removed, modified, comments_only,
        identical, c_added, c_removed, c_sig, c_body);
    if different > 0 { ExitCode::from(1) } else { ExitCode::SUCCESS }
}
