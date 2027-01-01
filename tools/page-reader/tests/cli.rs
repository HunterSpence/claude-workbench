//! End to end through the built binary, against a local HTTP server: no network, cache in a temp dir.
use std::io::{Read, Write};
use std::net::{Ipv4Addr, TcpListener};
use std::process::{Command, Output, Stdio};

const PAGE: &str = r#"<!doctype html><html><head><title>Fees &amp; dates</title>
<meta property="article:published_time" content="2026-11-02"><style>p{content:"parking fee"}</style>
<script>var hidden="SCRIPTONLY token";</script></head><body><!-- parking fee in a comment --><nav><a href="/x">Home</a></nav>
<h2>Parking</h2><p title="a > b">The parking
fee is <b>$1</b>45 for x&nbsp;&lt; 3.</p><table><tr><td>Monthly</td><td>20&#8364;</td></tr></table>
<ul><li>one</li><li></li></ul><pre>fn a() {
    b
}</pre><noscript>turn on</noscript><p>Όνομα και Διεύθυνση</p></body></html>"#;

/// Serves `hits` requests; the path picks the answer.
fn serve(hits: usize) -> String {
    let l = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let base = format!("http://{}", l.local_addr().unwrap());
    std::thread::spawn(move || {
        for s in l.incoming().take(hits) {
            let mut s = s.unwrap();
            let mut b = [0u8; 4096];
            let n = s.read(&mut b).unwrap();
            let req = String::from_utf8_lossy(&b[..n]).to_string();
            let path = req.split(' ').nth(1).unwrap_or("/").to_string();
            let (st, head, body): (&str, String, Vec<u8>) = match path.as_str() {
                "/page" => ("200 OK", "Content-Type: text/html; charset=utf-8\r\n".into(), PAGE.into()),
                "/cp1253" => ("200 OK", "Content-Type: text/html; charset=windows-1253\r\n".into(),
                    [b"<html><p>".to_vec(), vec![0xca, 0xe1, 0xeb, 0xe7, 0xec, 0xdd, 0xf1, 0xe1]].concat()),
                "/hop" => ("302 Found", "Location: /page\r\n".into(), vec![]),
                "/evil" => ("302 Found", "Location: https://www.linkedin.com/in/x\r\n".into(), vec![]),
                "/loop" => ("302 Found", "Location: /loop\r\n".into(), vec![]),
                "/wall" => ("403 Forbidden", "Content-Type: text/html\r\n".into(), b"<html><title>Just a moment...</title>".to_vec()),
                "/check" => ("200 OK", "Content-Type: text/html\r\n".into(), b"<html><title>Robot or human</title><p>Press &amp; hold".to_vec()),
                "/form" => ("200 OK", "Content-Type: text/html\r\n".into(), b"<html><p>This site is protected by reCAPTCHA. Fee: 145".to_vec()),
                "/article" => ("200 OK", "Content-Type: text/html\r\nLast-Modified: Mon, 21 Dec 2026 10:00:00 GMT\r\n".into(),
                    format!("<html><p>How a captcha works. {}", "word ".repeat(700)).into_bytes()),
                "/app" => ("200 OK", "Content-Type: text/html\r\n".into(), b"<html><div id=app></div><script src=a.js></script>".to_vec()),
                _ => ("404 Not Found", String::new(), b"nope".to_vec()),
            };
            let _ = write!(s, "HTTP/1.1 {st}\r\n{head}Content-Length: {}\r\nConnection: close\r\n\r\n", body.len());
            let _ = s.write_all(&body);
        }
    });
    base
}

fn page(cache: &str, args: &[&str]) -> (i32, String) {
    let dir = std::env::temp_dir().join(format!("page-reader-test-{}-{cache}", std::process::id()));
    let o: Output = Command::new(env!("CARGO_BIN_EXE_page")).args(args).env("PAGE_READER_CACHE", dir).env_remove("HTTP_PROXY")
        .env_remove("HTTPS_PROXY").env_remove("ALL_PROXY").stdin(Stdio::null()).output().unwrap();
    (o.status.code().unwrap(), format!("{}{}", String::from_utf8(o.stdout).unwrap(), String::from_utf8(o.stderr).unwrap()))
}

#[test]
fn text_layout() {
    let b = serve(1);
    let (rc, t) = page("text", &[&format!("{b}/page")]);
    assert_eq!(rc, 0, "{t}");
    for want in ["title: Fees & dates", "date: 2026-11-02", "\n## Parking\n", "The parking fee is $145 for x < 3.\n", "Monthly | 20€\n",
                 "\n- one\n", "\n    b\n", "Όνομα και Διεύθυνση"] {
        assert!(t.contains(want), "missing {want:?} in {t}");
    }
    for not in ["SCRIPTONLY", "content:", "in a comment", "turn on", "\n-\n"] {
        assert!(!t.contains(not), "unwanted {not:?} in {t}");
    }
}

#[test]
fn find_and_cache() {
    let b = serve(1); // the second and third call must come from the cache: the server answers once
    let u = format!("{b}/page");
    let (_, t) = page("find", &[&u, "-f", "parking fee", "-C", "10"]);
    assert!(t.contains("1 matches, 1 passages:") && t.contains("parking fee is"), "{t}"); // across the line break
    let (rc, t) = page("find", &[&u, "-f", "scriptonly"]);
    assert!(rc == 0 && t.contains("NO MATCH") && t.contains("1 in the HTML source: add --raw") && t.contains("cached"), "{t}");
    let (_, t) = page("find", &[&u, "-f", "διεύθυνση", "-f", "monthly"]);
    assert!(t.contains("2 matches"), "{t}"); // Greek case folding, patterns OR'd
}

#[test]
fn links_and_offsets() {
    let b = serve(1);
    let u = format!("{b}/page");
    let (_, t) = page("links", &[&u, "-l"]);
    assert!(t.contains(&format!("[Home]({b}/x)")), "{t}");
    let (_, t) = page("links", &[&u, "-n", "10"]);
    assert!(t.contains("more chars: -s 10"), "{t}");
}

#[test]
fn charset_and_redirects() {
    let b = serve(17);
    let (_, t) = page("net", &[&format!("{b}/cp1253")]);
    assert!(t.contains("Καλημέρα"), "{t}");
    let (rc, t) = page("net", &[&format!("{b}/hop")]);
    assert!(rc == 0 && t.contains("/page [200") && t.contains("Monthly"), "{t}");
    let (rc, t) = page("net", &[&format!("{b}/evil")]);
    assert!(rc == 3 && t.contains("automated reading"), "{t}");
    let (rc, t) = page("net", &[&format!("{b}/loop")]);
    assert!(rc == 3 && t.contains("redirects"), "{t}");
}

#[test]
fn walls_are_named() {
    let b = serve(3);
    let (rc, t) = page("wall", &[&format!("{b}/wall")]);
    assert!(rc == 0 && t.contains("NOT THE PAGE: HTTP 403"), "{t}"); // the site's answer, not a failed step
    let (_, t) = page("wall", &[&format!("{b}/app")]);
    assert!(t.contains("SHORT PAGE"), "{t}");
    assert!(page("wall", &[&format!("{b}/app"), "-f", "fee"]).1.contains("this proves nothing"));
    let (rc, t) = page("wall", &[&format!("{b}/gone")]);
    assert!(rc == 0 && t.contains("NOT FOUND: HTTP 404"), "{t}");
}

#[test]
fn no_answer_or_a_refused_save_still_fails() {
    let b = serve(1);
    let out = std::env::temp_dir().join(format!("page-reader-test-{}-save.html", std::process::id()));
    let (rc, t) = page("save403", &[&format!("{b}/wall"), "--save", out.to_str().unwrap()]);
    assert!(rc == 3 && t.contains("NOT THE PAGE"), "{t}");
    let (rc, t) = page("dead", &["http://localhost:1/x"]);
    assert!(rc == 3 && t.contains("NOT READ"), "{t}");
}

#[test]
fn a_page_about_captchas_is_not_a_wall() {
    let b = serve(3);
    let (rc, t) = page("wall2", &[&format!("{b}/check")]);
    assert!(rc == 0 && t.contains("a check or notice instead of the page"), "{t}");
    let (rc, t) = page("wall2", &[&format!("{b}/form")]);
    assert!(rc == 0 && !t.contains("NOT THE PAGE"), "{t}"); // a readable page with a reCAPTCHA note
    let (rc, t) = page("wall2", &[&format!("{b}/article")]);
    assert!(rc == 0 && !t.contains("NOT THE PAGE") && t.contains("last-modified: Mon, 21 Dec 2026"), "{t}");
}

#[test]
fn cache_expiry() {
    let b = serve(2);
    let u = format!("{b}/page");
    let dir = std::env::temp_dir().join(format!("page-reader-test-{}-ttl", std::process::id()));
    page("ttl", &[&u]);
    let ours = std::fs::read_dir(&dir).unwrap().next().unwrap().unwrap().path();
    let age = |p: &std::path::Path, min: u64| {
        std::fs::File::options().write(true).open(p).unwrap()
            .set_modified(std::time::SystemTime::now() - std::time::Duration::from_secs(min * 60)).unwrap();
    };
    age(&ours, 25);
    assert!(page("ttl", &[&u]).1.contains("cached 25 min ago"));
    let text = std::fs::read_to_string(&ours).unwrap();
    std::fs::write(&ours, text.replacen("http://", "http://other.", 1)).unwrap(); // an entry of another URL is never served
    assert!(!page("ttl", &[&u]).1.contains("cached"));
    let (foreign, short) = (dir.join("0123456789abcdef-important-notes.docx"), dir.join("abc"));
    let (stale, half) = (dir.join("00000000000000ff"), dir.join("00000000000000ff.12.tmp"));
    for p in [&foreign, &short, &stale, &half] {
        std::fs::write(p, "x").unwrap();
        age(p, 300);
    }
    age(&ours, 31);
    page("ttl", &["nofile"]);
    assert!(!ours.exists() && !stale.exists() && !half.exists() && foreign.exists() && short.exists()); // only our own old entries are removed
}

#[test]
fn public_refuses_our_machines_on_the_first_hop_and_from_the_cache() {
    let u = serve(9) + "/page";
    assert_eq!(page("public", &[&u]).0, 0); // named by us: read, and now in the cache
    let (code, out) = page("public", &["--public", &u]);
    assert!(code != 0 && out.contains("internal address"), "{out}");
    let f = file("public.txt", b"SECRET");
    for bad in [f.as_str(), "-", "file:///C:/x.txt"] {
        let (code, out) = page("public", &["--public", bad]);
        assert!(code != 0 && !out.contains("SECRET"), "{bad}: {out}");
    }
}

#[test]
fn public_does_not_trust_a_proxy_to_stay_outside() {
    let proxy = serve(1); // would answer for any name
    for args in [vec!["--public", "http://name-only-the-proxy-knows.example/page"], vec!["http://name-only-the-proxy-knows.example/page"]] {
        let o = Command::new(env!("CARGO_BIN_EXE_page")).args(&args).args(["--fresh"]).env("http_proxy", &proxy).env_remove("NO_PROXY").env_remove("no_proxy")
            .output().unwrap();
        let out = String::from_utf8_lossy(&o.stdout).into_owned() + &String::from_utf8_lossy(&o.stderr);
        assert_eq!(out.contains("cannot check where a proxy connects"), args.len() == 2, "{args:?}: {out}");
    }
}

#[test]
fn a_web_page_cannot_redirect_to_our_machines() {
    // a proxy stands in for the web: http://example.com answers with whatever redirect the path asks for
    let l = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap();
    let proxy = format!("http://{}", l.local_addr().unwrap());
    std::thread::spawn(move || {
        for s in l.incoming() {
            let mut s = s.unwrap();
            let mut b = [0u8; 4096];
            let n = s.read(&mut b).unwrap();
            let req = String::from_utf8_lossy(&b[..n]).to_string();
            let to = req.split("/to/").nth(1).map(|t| t.split(' ').next().unwrap().to_string());
            let _ = match to {
                Some(t) => write!(s, "HTTP/1.1 302 Found\r\nLocation: http://{t}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"),
                None => write!(s, "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 14\r\nConnection: close\r\n\r\n<p>SECRET PAGE"),
            };
        }
    });
    let run = |to: &str| {
        let o = Command::new(env!("CARGO_BIN_EXE_page")).args(["--fresh", &format!("http://example.com/to/{to}")]).env("http_proxy", &proxy)
            .env("NO_PROXY", "corp.example").env("no_proxy", "corp.example").output().unwrap();
        String::from_utf8(o.stdout).unwrap()
    };
    let v4 = [[127, 0, 0, 1], [192, 168, 0, 1], [169, 254, 169, 254], [0, 1, 2, 3], [198, 18, 0, 1]].map(|a| format!("{}/x", Ipv4Addr::from(a)));
    let other = ["[::1]/", "[64:ff9b::7f00:1]/", "[::7f00:1]/", "2130706433/", "localhost/"].map(String::from);
    for bad in v4.iter().chain(&other) {
        let t = run(bad);
        assert!(t.contains("internal address") && !t.contains("SECRET"), "{bad}: {t}");
    }
    assert!(run("www.linkedin.com/in/x").contains("automated reading"));
    assert!(run("example.org/ok").contains("SECRET PAGE")); // the same path works for a public target
}

/// A one-page PDF with one line of text ("" = a page without text, like a scan).
fn pdf(text: &str) -> Vec<u8> {
    let stream = if text.is_empty() { String::new() } else { format!("BT /F1 12 Tf 72 700 Td ({text}) Tj ET") };
    let objs = ["<</Type/Catalog/Pages 2 0 R>>".to_string(), "<</Type/Pages/Kids[3 0 R]/Count 1>>".into(),
        "<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>".into(),
        format!("<</Length {}>>\nstream\n{stream}\nendstream", stream.len()), "<</Type/Font/Subtype/Type1/BaseFont/Courier>>".into()];
    let (mut b, mut at) = (b"%PDF-1.4\n".to_vec(), vec![]);
    for (i, o) in objs.iter().enumerate() {
        at.push(b.len());
        b.extend(format!("{} 0 obj\n{o}\nendobj\n", i + 1).bytes());
    }
    let x = b.len();
    b.extend(format!("xref\n0 6\n0000000000 65535 f \n{}trailer<</Size 6/Root 1 0 R>>\nstartxref\n{x}\n%%EOF",
        at.iter().map(|a| format!("{a:010} 00000 n \n")).collect::<String>()).bytes());
    b
}

fn file(name: &str, data: &[u8]) -> String {
    let f = std::env::temp_dir().join(format!("page-reader-{}-{name}", std::process::id()));
    std::fs::write(&f, data).unwrap();
    f.to_str().unwrap().replace('\\', "/")
}

#[test]
fn pdfs() {
    let (a, b, c) = (file("a.html", &pdf("Parking fee      145")), file("b.pdf", &pdf("")), file("c.pdf", b"%PDF-1.4 broken"));
    let (rc, t) = page("pdf", &[&a, &b, &c]);
    assert!(rc == 0 && t.contains("Parking fee  145\n"), "{t}"); // found by content, not name; wide gaps shrink to two spaces
    assert!(t.contains("NO TEXT in this PDF") && t.contains("could not read this PDF"), "{t}");
    assert!(page("pdf", &[&a, "-f", "fee 145"]).1.contains("1 matches"));
    assert_eq!(page("pdf", &[&b]).0, 3);
    let split = file("split.html", b"<p>about %PDF-1.4 files: <span>P</span><span>arking</span> fee");
    let t = page("pdf", &[&split, "-f", "parking fee"]).1;
    assert!(t.contains("1 matches if spaces are ignored") && t.contains("NO MATCH"), "{t}");
    assert!(!page("pdf", &[&split, "-f", "garage"]).1.contains("NOTE"));
    let late = file("late.pdf", &[b"\r\njunk\n".to_vec(), pdf("Parking fee 145")].concat());
    assert!(page("pdf", &[&late, "-f", "fee 145"]).1.contains("1 matches"));
    for (n, d) in [("x.docx", b"PK\x03\x04 fee".as_slice()), ("x.bin", b"fee\0fee")] {
        let (rc, t) = page("pdf", &[&file(n, d), "-f", "garage"]);
        assert!(rc == 3 && t.contains("a binary file") && !t.contains("NO MATCH"), "{t}");
    }
}

#[test]
fn options() {
    let h = file("o.html", format!("<meta name=description content=DESC><title>T</title><p>start {} Needle {} end</p><script>x='needle'</script>",
        "a ".repeat(400), "b ".repeat(400)).as_bytes());
    let n = |args: &[&str]| page("opt", &[&[h.as_str()], args].concat()).1;
    let count = |t: &str, w: &str| t.split_whitespace().filter(|x| *x == w).count();
    let t = n(&["-f", "needle"]);
    assert_eq!((count(&t, "a"), count(&t, "b")), (99, 174), "{t}"); // 200 before, 350 after, on word boundaries
    let t = n(&["-f", "needle", "-B", "20", "-A", "40"]);
    assert_eq!((count(&t, "a"), count(&t, "b")), (9, 19), "{t}");
    assert!(n(&["-f", "needle", "-c"]).contains("NO MATCH") && n(&["-f", "needle", "--case"]).contains("NO MATCH"));
    assert!(n(&["-f", "needle", "--raw"]).contains("2 matches"));
    assert!(n(&["--meta"]).contains("description: DESC") && !n(&[]).contains("DESC"));
    let t = n(&["-f", r"\ba\b", "-C", "0", "-m", "3"]);
    assert!(t.contains("400 matches, 3 passages") && t.contains("raise -m"), "{t}");
    assert!(!n(&["-f", "needle"]).contains("raise -m"));
    let t = n(&["-s", "6", "-n", "5"]);
    assert!(t.contains("\na a a\n[") && t.contains(" more chars: -s 11,"), "{t}");
    assert!(!n(&["-n", "99999"]).contains("more chars") && n(&["-f", "start"]).contains("@0 start"));
    let len = 5 + 1 + 800 + 6 + 1 + 800 + 3 + 1; // the text and its final newline
    assert!(n(&[]).contains(&format!("[{len} chars]")), "{}", n(&[]));
    assert!(!n(&["-n", &len.to_string()]).contains("more chars"));
    let out = file("saved.html", b"old");
    assert!(n(&["--save", &out]).contains("NOT SAVED") && std::fs::read(&out).unwrap() == b"old"); // never replaces a file
    std::fs::remove_file(&out).unwrap();
    n(&["--save", &out]);
    assert_eq!(std::fs::read(&out).unwrap(), std::fs::read(&h).unwrap());
    std::fs::remove_file(&out).unwrap();
    let dir = std::env::temp_dir().join(format!("page-reader-dirs-{}", std::process::id()));
    std::fs::create_dir_all(dir.join(".git")).unwrap();
    std::fs::create_dir_all(dir.join("secrets")).unwrap();
    for bad in [".env", "x.env", "x.py", ".git/a.txt", "secrets/a.txt", "a.txt:b.txt", "none/a.txt"] {
        let to = dir.join(bad);
        assert!(n(&["--save", to.to_str().unwrap()]).contains("NOT SAVED") && !to.exists(), "{bad}");
    }
    // credential files, by the folder, by the name and from inside the folder
    std::fs::write(dir.join("secrets/INDEX.md"), "TOPSECRET").unwrap();
    std::fs::write(dir.join("prod.env"), "TOPSECRET").unwrap();
    for f in ["prod.env", "secrets/INDEX.md", "secrets/../secrets/INDEX.md", ".git/../secrets/INDEX.md"] {
        let t = page("opt", &[dir.join(f).to_str().unwrap()]).1;
        assert!(t.contains("refused") && !t.contains("TOPSECRET"), "{f}: {t}");
    }
    let o = Command::new(env!("CARGO_BIN_EXE_page")).arg("INDEX.md").current_dir(dir.join("secrets")).output().unwrap();
    assert!(!String::from_utf8_lossy(&o.stdout).contains("TOPSECRET"));
    #[cfg(windows)]
    {
        let link = dir.join("plain");
        Command::new("cmd").args(["/c", "mklink", "/J"]).arg(&link).arg(dir.join("secrets")).output().unwrap();
        let odd = [link.join("INDEX.md"), dir.join("secrets.").join("INDEX.md"), dir.join("secrets::$INDEX_ALLOCATION").join("INDEX.md")];
        for f in odd {
            assert!(!page("opt", &[f.to_str().unwrap()]).1.contains("TOPSECRET"), "{f:?}");
        }
    }
    for bad in [vec!["--save", "x", "y.html"], vec!["-n", "many"], vec!["-f"], vec!["-f", " "], vec!["--timeout", "x"]] {
        assert_eq!(page("opt", &[&[h.as_str()], bad.as_slice()].concat()).0, 2, "{bad:?}");
    }
}

#[test]
fn plain_files_and_stdin() {
    let t = file("n.txt", "first  line\n\tcode <b>x</b> needle\n".as_bytes());
    let (_, o) = page("txt", &[&t]);
    assert!(o.contains("first  line\n\tcode <b>x</b> needle"), "{o}"); // not HTML: shown as it is
    let h = file("noext", b"  <DIV>bold<b>er</b></DIV>");
    assert!(page("txt", &[&h]).1.contains("\nbolder\n"));
    assert!(page("txt", &["example.com"]).1.contains("a URL needs https://") && !page("txt", &["nofile"]).1.contains("https://"));
    let mut c = Command::new(env!("CARGO_BIN_EXE_page")).arg("-").stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
    c.stdin.take().unwrap().write_all(b"<html><p>from stdin").unwrap();
    assert!(String::from_utf8(c.wait_with_output().unwrap().stdout).unwrap().contains("\nfrom stdin\n"));
}

#[test]
fn fresh_timeout_and_order() {
    let b = serve(2);
    let u = format!("{b}/page");
    page("fresh", &[&u]);
    let (_, t) = page("fresh", &[&u, "--fresh"]); // a second request reaches the server
    assert!(!t.contains("cached") && t.contains("Monthly"), "{t}");
    let l = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).unwrap(); // accepts, never answers
    let start = std::time::Instant::now();
    let (rc, t) = page("fresh", &[&format!("http://{}/", l.local_addr().unwrap()), "--timeout", "1"]);
    assert!(rc == 3 && t.contains("fetch failed") && start.elapsed().as_secs() < 15, "{t}");
    // one slow site must not hold up the others: 9 hosts, the first answers only at its timeout
    let slow = format!("http://{}/", l.local_addr().unwrap());
    let bases: Vec<String> = (0..12).map(|_| format!("{}/page", serve(1)).replace(&Ipv4Addr::LOCALHOST.to_string(), "localhost")).collect();
    assert!(page("slow", &[&[slow.as_str(), "--timeout", "2"], bases.iter().map(String::as_str).collect::<Vec<_>>().as_slice()].concat()).1.matches("Monthly").count() == 12);
    let (x, y) = (file("1.html", b"<p>one"), file("2.html", b"<p>two"));
    let (_, t) = page("fresh", &[&x, &y]);
    assert!(t.find("\none\n").unwrap() < t.find("\ntwo\n").unwrap(), "{t}");
}

#[test]
fn refused_urls() {
    for u in ["https://www.linkedin.com/in/x", "https://x.com/a", "https://LINKEDIN.com./", "https://linked%69n.com/", "https://ｘ.com/",
              "https://example.com\\@x.com/", "https://a@example.com/", "file:///C:/x", "https://wa.me/1", "http://m.facebook.com:80/", "https://media.licdn.com/a.png", "https://instagr.am/p/1", "https://m.me/a"] {
        let (rc, t) = page("deny", &[u]);
        assert!(rc == 3 && t.contains("refused"), "{u}: {t}");
    }
}

#[test]
fn arguments_and_files() {
    assert_eq!(page("a", &[]).0, 2);
    assert_eq!(page("a", &["-f", "(", "x"]).0, 2);
    assert_eq!(page("a", &["--nope", "x"]).0, 2);
    assert_eq!(page("a", &["--help"]).0, 0);
    let f = std::env::temp_dir().join(format!("page-reader-t-{}.html", std::process::id()));
    std::fs::write(&f, "<p>a < b and <p>unclosed <a href='x>y</p><script>if(a</b)").unwrap();
    let (rc, t) = page("a", &[f.to_str().unwrap(), "missing.html"]);
    let _ = std::fs::remove_file(&f);
    assert!(rc == 0 && t.contains("a < b and\nunclosed") && t.contains("NOT READ"), "{t}");
    assert_eq!(page("a", &["C:/none/.env"]).0, 3); // no such file; real ones are tried in options()
}
