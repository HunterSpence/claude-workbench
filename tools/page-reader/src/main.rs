mod find;
mod html;
mod net;

use std::fmt::Write as _;
use std::io::{Read, Write};
use std::process::{Command, ExitCode, Stdio};
use std::sync::OnceLock;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::{Duration, Instant};

const HELP: &str = r#"page - read URLs, saved HTML or PDFs as text, or only the passages that match.

  page URL|FILE|- ...                     title, date and the first 8000 characters of text
  page URL FILE -f 'fee|\$100'        only the passages around each match, in every source (parallel);
                                      single quotes: in double quotes bash eats the $

  -f, --find RE      pattern; repeat it or use a|b. Case-insensitive; a space also matches a line break, and so does "."
  -B N  -A N  -C N   characters shown before (200) / after (350) a match / both
  -m N               passages per source (10)
  -c, --case         case-sensitive
  -s N               start at character N of the text (without -f)
  -n N               characters printed per source without -f (8000)
  -l, --links        keep links as [text](url)
  --meta             description, dates and JSON-LD of the page
  --raw              the HTML itself instead of its text (for data inside scripts)
  --save FILE        also write what was read (one source) to a new .html, .pdf, .txt or .xml file
  --fresh            skip the 30-minute cache; without it a second -f on the same URL costs no request
  --public           for addresses a stranger wrote: refuse every internal address, files and standard input too; no cache
  --timeout N        seconds per request (40)

It says so when a page refuses, is empty or has no match. A refused page: open it in your own browser or ask its owner.
Exit 0 = the site answered: a 404 or a refusal is an answer too, so read the text; 2 = bad arguments;
3 = no answer from any source (or a refusal with --save)."#;

const THIN: usize = 300;
const WORKERS: usize = 8;

struct Opt {
    src: Vec<String>,
    find: Vec<String>,
    before: usize,
    after: usize,
    max: usize,
    case: bool,
    start: usize,
    chars: usize,
    links: bool,
    meta: bool,
    raw: bool,
    save: Option<String>,
    fresh: bool,
    public: bool,
    timeout: u64,
}

/// Git Bash rewrites an argument that starts with "/" into its install path: undo it.
fn unmsys(s: String) -> String {
    let low = s.to_ascii_lowercase().replace('\\', "/");
    match low.strip_prefix("c:/program files/git/") {
        Some(rest) => format!("/{}", &s[s.len() - rest.len()..]),
        None => s,
    }
}

fn args() -> Result<Opt, String> {
    let mut o = Opt {
        src: vec![], find: vec![], before: 200, after: 350, max: 10, case: false, start: 0, chars: 8000, links: false,
        meta: false, raw: false, save: None, fresh: false, public: false, timeout: 40,
    };
    let mut it = std::env::args().skip(1);
    while let Some(a) = it.next() {
        let mut val = || it.next().ok_or(format!("{a} needs a value"));
        let num = |v: String| v.parse::<usize>().map_err(|_| format!("{a} needs a number, got {v:?}"));
        match a.as_str() {
            "-h" | "--help" => return Err(String::new()),
            "-f" | "--find" => o.find.push(unmsys(val()?)),
            "-B" => o.before = num(val()?)?,
            "-A" => o.after = num(val()?)?,
            "-C" => {
                o.before = num(val()?)?;
                o.after = o.before;
            }
            "-m" => o.max = num(val()?)?.max(1),
            "-s" => o.start = num(val()?)?,
            "-n" => o.chars = num(val()?)?,
            "--timeout" => o.timeout = num(val()?)?.max(1) as u64,
            "-c" | "--case" => o.case = true,
            "-l" | "--links" => o.links = true,
            "--meta" => o.meta = true,
            "--raw" => o.raw = true,
            "--fresh" => o.fresh = true,
            "--public" => o.public = true,
            "--save" => o.save = Some(val()?),
            _ if a.len() > 1 && a.starts_with('-') => return Err(format!("unknown option {a}")),
            _ => o.src.push(a),
        }
    }
    if o.src.is_empty() {
        return Err("no URL or file given".into());
    }
    if o.save.is_some() && o.src.len() > 1 {
        return Err("--save takes one source".into());
    }
    if o.find.iter().any(|f| f.trim().is_empty()) {
        return Err("-f needs a pattern".into());
    }
    Ok(o)
}

fn is_url(s: &str) -> bool {
    s.contains("://") || s.to_ascii_lowercase().starts_with("http:") || s.to_ascii_lowercase().starts_with("https:")
}

/// A path (already resolved) where keys and passwords live.
fn private(p: &std::path::Path) -> bool {
    p.components().any(|c| {
        let c = c.as_os_str().to_string_lossy().to_lowercase();
        let c = c.split(':').next().unwrap_or("").trim_end_matches(['.', ' ']);
        matches!(c, ".ssh" | ".gnupg" | ".aws") || c.trim_start_matches('.') == "secrets" || c.starts_with(".env") || c.ends_with(".env") || c.ends_with(".pem") || c.ends_with(".key")
    })
}

/// --save makes a new page file and nothing else: it never replaces a file and never writes config, code or keys.
fn save(to: &str, body: &[u8]) -> Result<(), String> {
    let p = std::path::Path::new(to);
    let ext = p.extension().unwrap_or_default().to_string_lossy().to_ascii_lowercase();
    if !matches!(ext.as_str(), "html" | "htm" | "pdf" | "txt" | "xml") {
        return Err("the name must end in .html, .htm, .pdf, .txt or .xml".into());
    }
    let dir = p.parent().filter(|d| !d.as_os_str().is_empty()).unwrap_or(std::path::Path::new("."));
    let dir = std::fs::canonicalize(dir).map_err(|e| format!("folder: {e}"))?;
    let name = p.file_name().unwrap_or_default();
    if private(&dir.join(name)) || name.to_string_lossy().contains(':') || dir.components().any(|c| matches!(c.as_os_str().to_str(), Some(".git" | ".claude"))) {
        return Err("not a place for saved pages".into());
    }
    let mut f = std::fs::File::options().write(true).create_new(true).open(dir.join(name)).map_err(|e| e.to_string())?;
    f.write_all(body).map_err(|e| e.to_string())
}

fn load(src: &str, o: &Opt) -> Result<net::Fetched, String> {
    if is_url(src) {
        return net::get(src, o.fresh, o.timeout, o.public);
    }
    if o.public {
        return Err("refused: --public reads only http and https addresses".into());
    }
    let mut body = Vec::new();
    if src == "-" {
        std::io::stdin().read_to_end(&mut body).map_err(|e| e.to_string())?;
    } else {
        let mut f = std::fs::File::open(src).map_err(|e| {
            let hint = if src.contains('.') && !std::path::Path::new(src).exists() { " (a URL needs https://)" } else { "" };
            format!("{e}{hint}")
        })?;
        // judged by the real path: a link, a short name or the current folder can hide where a file is
        let real = std::fs::canonicalize(src).map_err(|e| e.to_string())?;
        if private(&real) {
            return Err("refused: credential files are not pages".into());
        }
        f.read_to_end(&mut body).map_err(|e| e.to_string())?;
    }
    Ok(net::Fetched { url: src.into(), status: 0, ctype: String::new(), modified: String::new(), body, age_min: None })
}

fn pdf_text(b: &[u8], timeout: u64) -> Result<String, String> {
    let (tmp, txt) = (net::Temp::new("pdf")?, net::Temp::new("txt")?);
    std::fs::write(&tmp.0, b).map_err(|e| e.to_string())?;
    let run = Command::new("pdftotext").args(["-layout", "-enc", "UTF-8"]).arg(&tmp.0).arg(&txt.0).stdin(Stdio::null()).stdout(Stdio::null())
        .stderr(Stdio::null()).spawn();
    let mut run = run.map_err(|e| format!("pdftotext did not start: {e}"))?;
    let start = Instant::now();
    let status = loop {
        match run.try_wait().map_err(|e| e.to_string())? {
            Some(s) => break s,
            None if start.elapsed().as_secs() >= timeout => {
                let _ = run.kill();
                let _ = run.wait();
                return Err(format!("pdftotext took longer than {timeout} s (--timeout)"));
            }
            None => std::thread::sleep(Duration::from_millis(10)),
        }
    };
    if !status.success() {
        return Err(format!("pdftotext could not read this PDF ({status}); a scan or a protected file?"));
    }
    let mut out = Vec::new();
    let read = std::fs::File::open(&txt.0).map(|f| f.take(64 << 20).read_to_end(&mut out)); // a small PDF can hold endless text
    read.and_then(|r| r).map_err(|e| e.to_string())?;
    let mut s = String::with_capacity(out.len());
    for line in String::from_utf8_lossy(&out).lines().filter(|l| !l.trim().is_empty()) {
        // layout columns: keep a gap of two spaces, not forty
        let mut run = 0;
        for c in line.trim_end().trim_start_matches('\u{c}').chars().filter(|c| *c != '\u{ad}') {
            run = if c == ' ' { run + 1 } else { 0 };
            if run <= 2 {
                s.push(c);
            }
        }
        s.push('\n');
    }
    Ok(s)
}

fn looks_html(ctype: &str, name: &str, s: &str) -> bool {
    if !ctype.is_empty() && ctype != "-" {
        return ctype.contains("html");
    }
    let head = s.trim_start().chars().take(3000).collect::<String>().to_ascii_lowercase();
    let name = name.to_ascii_lowercase();
    name.ends_with(".html") || name.ends_with(".htm")
        || ["<!doctype html", "<html", "<head", "<body", "<div", "<p>", "<table", "<span"].iter().any(|t| head.contains(t))
}

const WALL: &str = r"just a moment|verify(ing)? you are (a )?human|are you a (robot|human)|performing security verification|checking your browser|pardon our interruption|press (&|and) hold|\bcaptcha|access denied|request blocked|unusual traffic|enable javascript|too many requests";

fn report(src: &str, o: &Opt, re: Option<&regex::Regex>) -> (bool, String) {
    let mut w = String::new();
    let f = match load(src, o) {
        Ok(f) => f,
        Err(e) => return (false, format!("## {src}\nNOT READ: {e}\n")),
    };
    if let Some(p) = &o.save
        && let Err(e) = save(p, &f.body)
    {
        return (false, format!("## {src}\nNOT SAVED to {p}: {e}\n"));
    }
    let pdf = f.body.windows(5).take(1024).position(|w| w == b"%PDF-").is_some_and(|i| !f.body[..i].contains(&b'<')); // junk may come first, a page may not
    let zero = f.body.iter().take(8192).any(|b| *b == 0) && !f.body.starts_with(&[0xff, 0xfe]) && !f.body.starts_with(&[0xfe, 0xff]);
    if !pdf && (zero || f.body.starts_with(b"PK\x03\x04")) {
        return (false, format!("## {src}\nNOT READ: a binary file ({}), not a page or a PDF\n", if f.ctype.is_empty() { "no type given" } else { &f.ctype }));
    }
    let raw = if pdf { String::new() } else { net::decode(&f.body, &f.ctype) };
    let is_html = !pdf && looks_html(&f.ctype, src, &raw);
    let mut page = html::Page::default();
    if pdf {
        match pdf_text(&f.body, o.timeout) {
            Ok(t) => page.text = t,
            Err(e) => return (false, format!("## {src}\nNOT READ: {e}\n")),
        }
    } else if is_html {
        page = html::extract(&raw, url::Url::parse(&f.url).ok().as_ref(), o.links);
    }
    let text: &str = if (o.raw && !pdf) || (!is_html && !pdf) { &raw } else { &page.text };
    let len = text.chars().count();

    let _ = write!(w, "## {}", f.url);
    if f.status > 0 {
        let kind = if pdf { "pdf" } else { f.ctype.split(';').next().unwrap_or("").trim() };
        let _ = write!(w, " [{} {kind}, {len} chars", f.status);
        if let Some(m) = f.age_min {
            let _ = write!(w, ", cached {m} min ago");
        }
        w.push_str("]\n");
    } else {
        let _ = writeln!(w, " [{len} chars]");
    }
    if !page.title.is_empty() {
        let _ = writeln!(w, "title: {}", page.title);
    }
    let date = |k: &str| page.meta.iter().find(|(n, _)| n.contains(k)).map(|(_, v)| v.as_str());
    if let Some(d) = date("publi").or_else(|| date("pubdate")).or_else(|| date("date")).or_else(|| date("time")) {
        let _ = writeln!(w, "date: {d}");
    } else if !matches!(f.modified.as_str(), "" | "-") {
        let _ = writeln!(w, "last-modified: {}", f.modified);
    }
    if o.meta {
        for (k, v) in &page.meta {
            let _ = writeln!(w, "{k}: {v}");
        }
    }

    // is this the page, or a wall in front of it?
    let mut good = f.status == 0 || (200..300).contains(&f.status);
    let short = is_html && len < 6000;
    let wall = short && regex::RegexBuilder::new(WALL).case_insensitive(true).build().is_ok_and(|r| {
        r.is_match(&page.title) || r.is_match(&page.text.chars().take(1500).collect::<String>())
    });
    if f.status > 0 && (!good || (wall && len < 2500)) {
        if matches!(f.status, 404 | 410) {
            let _ = writeln!(w, "NOT FOUND: HTTP {}", f.status);
        } else {
            let why = if good { "a check or notice instead of the page".into() } else { format!("HTTP {}", f.status) };
            let _ = writeln!(w, "NOT THE PAGE: {why}. Open it in your own browser, or ask its owner for access or an export");
        }
        good = o.save.is_none(); // the line above says it: an exit code beside it marked 1 call in 5 "failed" for a site's own no
    } else if f.status > 0 && is_html && len < THIN && raw.contains("<script") {
        let _ = writeln!(w, "SHORT PAGE: if you expected more, it may load its text with JavaScript: try --raw -f, or a browser tool");
    }

    if pdf && len == 0 {
        w.push_str("NO TEXT in this PDF: probably a scan (render it with pdftoppm and look at the images)\n");
        return (false, w);
    }
    if let Some(re) = re {
        let hit = find::passages(text, re, o.before, o.after, o.max);
        if hit.total == 0 {
            let in_raw = if is_html && !o.raw { re.find_iter(&raw).filter(|m| !m.is_empty()).count() } else { 0 };
            let more = if in_raw > 0 { format!(" ({in_raw} in the HTML source: add --raw)") } else { String::new() };
            // styled letters ("S" "chengen") are read as two words: say so instead of claiming the word is absent
            let tight = find::pattern(&o.find.iter().map(|p| p.replace(' ', "")).collect::<Vec<_>>(), o.case);
            let squeezed: String = text.split_whitespace().collect();
            if let Some(n) = tight.ok().map(|t| t.find_iter(&squeezed).filter(|m| !m.is_empty()).count()).filter(|n| *n > 0) {
                let _ = writeln!(w, "NOTE: {n} matches if spaces are ignored: a word may be split in the page; read it without -f");
            }
            let later = if f.status > 0 && is_html && len < 2000 && raw.contains("<script") { " (a short page with scripts: its text may load later, so this proves nothing)" } else { "" };
            let _ = writeln!(w, "NO MATCH in {len} chars{more}{later}");
        } else {
            let _ = writeln!(w, "{} matches, {} passages:", hit.total, hit.shown.len());
            for (at, p) in &hit.shown {
                let _ = writeln!(w, "@{} {p}\n", text[..*at].chars().count());
            }
            if hit.shown.len() == o.max {
                let _ = writeln!(w, "(at most {} passages: raise -m or narrow -f)", o.max);
            }
        }
    } else {
        let body: String = text.chars().skip(o.start).take(o.chars).collect();
        w.push_str(body.trim_end());
        w.push('\n');
        let end = o.start.saturating_add(o.chars);
        if end < len {
            let _ = writeln!(w, "[{} more chars: -s {end}, or -f PATTERN]", len - end);
        }
    }
    (good, w)
}

fn host(s: &str) -> String {
    url::Url::parse(s).ok().and_then(|u| u.host_str().map(String::from)).unwrap_or_default()
}

fn main() -> ExitCode {
    let o = match args() {
        Ok(o) => o,
        Err(e) if e.is_empty() => {
            println!("{HELP}");
            return ExitCode::SUCCESS;
        }
        Err(e) => {
            eprintln!("page: {e}\n{HELP}");
            return ExitCode::from(2);
        }
    };
    let re = match (!o.find.is_empty()).then(|| find::pattern(&o.find, o.case)).transpose() {
        Ok(r) => r,
        Err(e) => {
            eprintln!("page: {e}");
            return ExitCode::from(2);
        }
    };
    net::prune();
    // one thread per host, that host's URLs in order: many sites at once, never a burst on one
    let mut hosts: Vec<(String, Vec<usize>)> = vec![];
    for (i, s) in o.src.iter().enumerate() {
        let h = if is_url(s) { host(s) } else { format!("file {i}") };
        match hosts.iter_mut().find(|(n, _)| *n == h) {
            Some((_, v)) => v.push(i),
            None => hosts.push((h, vec![i])),
        }
    }
    let done: Vec<OnceLock<(bool, String)>> = o.src.iter().map(|_| OnceLock::new()).collect();
    let next = AtomicUsize::new(0); // a free worker takes the next host, so one slow site holds up nothing else
    std::thread::scope(|sc| {
        for _ in 0..hosts.len().min(WORKERS) {
            sc.spawn(|| {
                while let Some((_, ix)) = hosts.get(next.fetch_add(1, Ordering::Relaxed)) {
                    for &i in ix {
                        let _ = done[i].set(report(&o.src[i], &o, re.as_ref()));
                    }
                }
            });
        }
    });
    let done: Vec<_> = done.into_iter().filter_map(OnceLock::into_inner).collect();
    let text = done.iter().map(|d| d.1.as_str()).collect::<Vec<_>>().join("\n");
    let _ = std::io::stdout().write_all(text.as_bytes()); // a closed pipe (| head) is not an error
    if done.iter().any(|d| d.0) { ExitCode::SUCCESS } else { ExitCode::from(3) }
}
