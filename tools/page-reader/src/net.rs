//! Fetching: which URLs may be read at all, redirects checked hop by hop, a 30-minute disk cache, charset decoding.
use std::fs::File;
use std::hash::{BuildHasher, Hasher};
use std::io::{Read, Write};
use std::net::{IpAddr, Ipv4Addr};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::OnceLock;
use std::time::{Duration, SystemTime};
use url::Url;

/// Sites whose terms do not allow automated reading, with their short links and media hosts.
pub const REFUSED: &[&str] = &[
    "licdn.cn", "linkedin.cn", "tweetdeck.com", "fbcdn.com", "meta.me", "fb.gg", "fb.audio", "fburl.com", "facebook.co", "thefacebook.com", "whatsapp.biz",
    "linkedin.com", "linkedin.net", "twitter.com", "twitter.net", "x.com", "x.net", "facebook.com", "facebook.net",
    "instagram.com", "instagram.net", "threads.com", "threads.net", "meta.com", "meta.net", "messenger.com",
    "messenger.net", "whatsapp.com", "whatsapp.net", "lnkd.in", "fb.com", "fb.me", "fb.watch", "t.co", "wa.me",
    "licdn.com", "twimg.com", "fbcdn.net", "fbsbx.com", "cdninstagram.com", "instagr.am", "ig.me", "m.me",
];
const UA: &str = "Mozilla/5.0 (compatible; page-reader/0.1)";
const TTL: Duration = Duration::from_secs(30 * 60);
const MAX_BYTES: u64 = 64 << 20;
const MAX_HOPS: usize = 10;

pub struct Fetched {
    pub url: String,
    pub status: u16,
    pub ctype: String,
    pub modified: String,
    pub body: Vec<u8>,
    pub age_min: Option<u64>,
}

/// The URL to fetch, or why it may not be fetched. Everything after this uses the parsed form, so the host that is checked
/// is the host that is contacted. Ambiguous input (backslash, whitespace, userinfo) is refused rather than interpreted.
pub fn allow(raw: &str) -> Result<Url, String> {
    if raw.chars().any(|c| c == '\\' || c.is_whitespace() || c.is_control()) {
        return Err("refused: backslash, whitespace or control character in the URL".into());
    }
    let mut u = Url::parse(raw).map_err(|e| format!("bad URL: {e}"))?;
    if !matches!(u.scheme(), "http" | "https") {
        return Err(format!("refused: {} URLs are not read", u.scheme()));
    }
    if !u.username().is_empty() || u.password().is_some() {
        return Err("refused: user:password@ in the URL".into());
    }
    let host = u.host_str().unwrap_or("").trim_end_matches('.').to_ascii_lowercase();
    if REFUSED.iter().any(|d| host == *d || host.ends_with(&format!(".{d}"))) {
        return Err(format!("refused: {host} does not allow automated reading"));
    }
    // curl reads "-host:443" in --resolve as "forget this entry": such a name could not be pinned to the address we checked
    if matches!(u.host(), Some(url::Host::Domain(h)) if h.split('.').any(|l| l.starts_with(['-', '+']) || l.contains(|c: char| !c.is_ascii_alphanumeric() && c != '-' && c != '_'))) {
        return Err(format!("refused: {host} is not a usable host name"));
    }
    u.set_fragment(None);
    Ok(u)
}

/// Where the cache belongs: a folder of this user, never the shared temp folder. None = work without a cache.
fn cache_place(windows: bool, var: impl Fn(&str) -> Option<String>) -> Option<PathBuf> {
    let set = |v: &str| var(v).filter(|x| !x.is_empty());
    let full = |x: &String| x.starts_with('/'); // the XDG standard: a relative path counts as not set
    set("PAGE_READER_CACHE").map(PathBuf::from).or_else(|| {
        let base = if windows {
            set("LOCALAPPDATA").map(PathBuf::from)
        } else {
            set("XDG_CACHE_HOME").filter(full).map(PathBuf::from).or_else(|| set("HOME").filter(full).map(|h| Path::new(&h).join(".cache")))
        };
        base.map(|b| b.join("page-reader"))
    })
}

/// Create a folder that only this user can open. On Windows it inherits the rights of the user's own folder.
fn make_dir(p: &Path, parents: bool) -> std::io::Result<()> {
    let mut b = std::fs::DirBuilder::new();
    b.recursive(parents);
    #[cfg(unix)]
    std::os::unix::fs::DirBuilderExt::mode(&mut b, 0o700);
    b.create(p)
}

/// A new file, readable by this user only; an existing one is an error, so nobody can plant a file or a link there first.
fn new_file(p: &Path) -> std::io::Result<File> {
    let mut o = File::options();
    o.write(true).create_new(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut o, 0o600);
    o.open(p)
}

/// Is this a real folder that belongs to us and that nobody else can open? Our own id is read from a file we make inside it.
#[cfg(unix)]
fn ours_alone(dir: &Path) -> bool {
    use std::os::unix::fs::MetadataExt;
    let Ok(d) = std::fs::symlink_metadata(dir) else { return false };
    let probe = dir.join(format!(".probe-{:016x}", random()));
    let me = new_file(&probe).and_then(|f| f.metadata()).map(|m| m.uid());
    let _ = std::fs::remove_file(&probe);
    d.is_dir() && d.mode() & 0o077 == 0 && me.is_ok_and(|id| id == d.uid())
}

#[cfg(not(unix))]
fn ours_alone(dir: &Path) -> bool {
    std::fs::symlink_metadata(dir).is_ok_and(|d| d.is_dir())
}

/// The checked cache folder, decided once per run.
fn cache_dir() -> Option<&'static Path> {
    static DIR: OnceLock<Option<PathBuf>> = OnceLock::new();
    DIR.get_or_init(|| cache_place(cfg!(windows), |v| std::env::var(v).ok()).filter(|d| make_dir(d, true).is_ok() && ours_alone(d))).as_deref()
}

fn cache_file(u: &Url) -> Option<PathBuf> {
    // FNV-1a; the URL is stored in the entry and compared on read, so a collision is a miss, never a wrong page
    let h = u.as_str().bytes().fold(0xcbf2_9ce4_8422_2325_u64, |h, b| (h ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3));
    Some(cache_dir()?.join(format!("{h:016x}")))
}

fn age(p: &Path) -> Option<Duration> {
    SystemTime::now().duration_since(p.metadata().ok()?.modified().ok()?).ok()
}

fn cache_get(u: &Url) -> Option<Fetched> {
    let p = cache_file(u)?;
    let old = age(&p).filter(|a| *a < TTL)?;
    let b = std::fs::read(&p).ok()?;
    let cut = b.windows(2).position(|w| w == b"\n\n")?;
    let head = std::str::from_utf8(&b[..cut]).ok()?;
    let mut f = head.split('\n');
    if f.next()? != u.as_str() {
        return None;
    }
    Some(Fetched {
        url: f.next()?.into(),
        status: 200,
        ctype: f.next()?.into(),
        modified: f.next()?.into(),
        body: b[cut + 2..].to_vec(),
        age_min: Some(old.as_secs() / 60),
    })
}

fn cache_put(u: &Url, f: &Fetched) {
    let Some(p) = cache_file(u) else { return };
    // "-" keeps an empty field from ending the header early
    let field = |s: &str| if s.is_empty() { "-".to_string() } else { s.replace('\n', " ") };
    let mut b = format!("{}\n{}\n{}\n{}\n\n", u, f.url, field(&f.ctype), field(&f.modified)).into_bytes();
    b.extend_from_slice(&f.body);
    let tmp = p.with_file_name(format!("{}.{}.tmp", p.file_name().unwrap_or_default().to_string_lossy(), std::process::id()));
    if let Ok(mut out) = new_file(&tmp)
        && (out.write_all(&b).is_err() || std::fs::rename(&tmp, &p).is_err())
    {
        let _ = std::fs::remove_file(&tmp);
    }
}

/// Drop entries past their TTL. Only files this program names (16 hex digits) are touched.
pub fn prune() {
    for e in cache_dir().and_then(|d| std::fs::read_dir(d).ok()).into_iter().flatten().flatten() {
        let name = e.file_name().to_string_lossy().into_owned();
        let (key, rest) = name.split_at_checked(16).unwrap_or(("", ""));
        let ours = key.len() == 16 && key.bytes().all(|b| b.is_ascii_hexdigit()) && (rest.is_empty() || (rest.starts_with('.') && rest.ends_with(".tmp")));
        if ours && age(&e.path()).is_some_and(|a| a > TTL) {
            let _ = std::fs::remove_file(e.path());
        }
    }
}

/// A number nobody can guess: the standard library seeds its hash maps from the system's random source.
fn random() -> u64 {
    std::collections::hash_map::RandomState::new().build_hasher().finish()
}

/// An empty temp file in a fresh folder of its own that only this user can open; both are gone when this value is.
pub struct Temp(pub PathBuf);
impl Temp {
    pub fn new(kind: &str) -> Result<Self, String> {
        let dir = std::env::temp_dir().join(format!("page-reader-{:016x}", random()));
        make_dir(&dir, false).map_err(|e| format!("temp folder: {e}"))?; // fails when the name is taken
        let t = Temp(dir.join(format!("t.{kind}")));
        new_file(&t.0).map_err(|e| format!("temp file: {e}"))?;
        Ok(t)
    }
}
impl Drop for Temp {
    fn drop(&mut self) {
        if let Some(dir) = self.0.parent() {
            let _ = std::fs::remove_dir_all(dir);
        }
    }
}

/// Status, headers (names in lowercase), body.
type Answer = (u16, Vec<(String, String)>, Vec<u8>);

/// Windows' own curl trusts the Windows certificate store, where a company puts the root of its TLS inspection; a curl found
/// earlier on PATH (Git Bash, MSYS2) may not.
fn curl() -> PathBuf {
    let own = std::env::var_os("SystemRoot").map(|r| PathBuf::from(r).join("System32").join("curl.exe"));
    own.filter(|p| cfg!(windows) && p.is_file()).unwrap_or_else(|| "curl".into())
}

/// One request, no redirect followed. curl does the transfer, so proxy and certificate settings work as they do everywhere else.
fn request(u: &Url, timeout: u64, jar: &Temp, pin: &[IpAddr]) -> Result<Answer, String> {
    let heads = Temp::new("head")?;
    let mut cmd = Command::new(curl());
    cmd.arg("-q"); // first, or curl reads the user's config file
    // proxied() has read NO_PROXY; telling curl the outcome keeps the two from disagreeing about who resolves the name
    cmd.args(["--noproxy", if proxied(u) { "" } else { "*" }]);
    if cfg!(windows) {
        cmd.arg("--ssl-revoke-best-effort"); // an inspecting proxy's certificates often name no revocation server
    }
    if let (false, Some(url::Host::Domain(h)), Some(p)) = (pin.is_empty(), u.host(), u.port_or_known_default()) {
        let ips: Vec<String> = pin.iter().map(|ip| if ip.is_ipv6() { format!("[{ip}]") } else { ip.to_string() }).collect();
        cmd.args(["--resolve", &format!("{h}:{p}:{}", ips.join(","))]);
    }
    let mut run = cmd
        .args(["-sS", "--compressed", "--globoff", "--proto", "=http,https", "--max-redirs", "0"])
        .args(["-m", &timeout.to_string(), "-A", UA])
        .args(["-H", "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "-H", "Accept-Language: en-US,en;q=0.9"])
        .arg("-b").arg(&jar.0).arg("-c").arg(&jar.0).arg("-D").arg(&heads.0)
        .args(["--url", u.as_str()])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("curl did not start: {e}"))?;
    // counted after decompression, which curl's own --max-filesize does not see: a small gzip can unpack to gigabytes
    let mut body = Vec::new();
    let read = run.stdout.take().map(|o| o.take(MAX_BYTES + 1).read_to_end(&mut body));
    if body.len() as u64 > MAX_BYTES {
        let _ = run.kill();
        let _ = run.wait();
        return Err(format!("larger than {} MB", MAX_BYTES >> 20));
    }
    let out = run.wait_with_output().map_err(|e| format!("curl: {e}"))?;
    if !out.status.success() || !matches!(read, Some(Ok(_))) {
        let why = String::from_utf8_lossy(&out.stderr);
        let why = why.lines().find(|l| l.starts_with("curl:")).unwrap_or("curl: no reason given");
        return Err(format!("fetch failed: {}", why.trim_start_matches("curl: ")));
    }
    let raw = std::fs::read(&heads.0).map_err(|e| format!("no response headers: {e}"))?;
    let raw = String::from_utf8_lossy(&raw).replace("\r\n", "\n");
    // a proxy's CONNECT answer or a 103 comes first: the last block is the response
    let block = raw.trim_end().rsplit("\n\n").next().unwrap_or("");
    let status = block.split_whitespace().nth(1).and_then(|c| c.parse().ok()).ok_or("no HTTP status in the response")?;
    let heads = block.lines().skip(1).filter_map(|l| l.split_once(':'));
    Ok((status, heads.map(|(k, v)| (k.trim().to_ascii_lowercase(), v.trim().to_string())).collect(), body))
}

/// Not an address on the public web: loopback, private, link-local, CGNAT, test nets, multicast, reserved, and
/// IPv6 forms that carry one of those inside.
fn internal(ip: IpAddr) -> bool {
    match ip.to_canonical() {
        IpAddr::V4(a) => {
            let [x, y, ..] = a.octets();
            a.is_loopback() || a.is_private() || a.is_link_local() || x == 0 || x >= 224 || (x == 100 && (64..128).contains(&y)) || (x == 198 && (y == 18 || y == 19))
        }
        IpAddr::V6(a) => {
            let s = a.segments();
            let v4 = |hi: u16, lo: u16| internal(IpAddr::V4(Ipv4Addr::from((u32::from(hi) << 16) | u32::from(lo))));
            let embedded = match s {
                [0, 0, 0, 0, 0, 0, hi, lo] | [0x64, 0xff9b, 0, 0, 0, 0, hi, lo] | [0x2002, hi, lo, ..] => v4(hi, lo),
                _ => false,
            };
            embedded || a.is_loopback() || a.is_unspecified() || a.is_unique_local() || a.is_unicast_link_local() || a.is_multicast()
        }
    }
}

/// NO_PROXY: comma-separated names; a name covers its subdomains, "*" covers everything.
/// shortcut: address ranges (CIDR) are not understood, so list such a host by name; add them when someone needs it.
fn bypasses(host: &str, list: &str) -> bool {
    let host = host.trim_end_matches('.').to_ascii_lowercase();
    list.split([',', ' ']).map(|e| e.trim().trim_start_matches("*.").trim_start_matches('.').trim_end_matches('.').to_ascii_lowercase()).any(|e| {
        e == "*" || (!e.is_empty() && (host == e || host.strip_suffix(e.as_str()).is_some_and(|h| h.ends_with('.'))))
    })
}

/// Does this URL go through a proxy, by the variables curl reads?
fn proxied(u: &Url) -> bool {
    let get = |v: &str| std::env::var(v).ok().filter(|x| !x.trim().is_empty());
    let set = |v: &str| get(v).is_some();
    let own = if u.scheme() == "http" { set("http_proxy") } else { set("https_proxy") || set("HTTPS_PROXY") };
    let skip = get("no_proxy").or_else(|| get("NO_PROXY")).unwrap_or_default();
    (own || set("all_proxy") || set("ALL_PROXY")) && !bypasses(u.host_str().unwrap_or(""), &skip)
}

fn addresses(u: &Url) -> Vec<IpAddr> {
    u.socket_addrs(|| None).map(|v| v.into_iter().map(|a| a.ip()).collect()).unwrap_or_default()
}

pub fn get(raw: &str, fresh: bool, timeout: u64, public: bool) -> Result<Fetched, String> {
    let first = allow(raw)?;
    if !fresh && !public && let Some(f) = cache_get(&first) {
        allow(&f.url)?;
        return Ok(f);
    }
    let jar = Temp::new("jar")?; // cookies live for this one chain of redirects
    let mut u = first.clone();
    // A page on the web may not send us to a machine of ours. Every hop is resolved once, here, and curl gets exactly the
    // addresses that were checked. Behind a proxy the proxy resolves names, so an unknown name is left to it.
    let mut pin = addresses(&first);
    // with --public the address came from a stranger, and that is refused
    let ours = !public && !pin.is_empty() && pin.iter().all(|ip| internal(*ip)); // the caller named localhost or an intranet page
    for _ in 0..=MAX_HOPS {
        if public && proxied(&u) {
            // the proxy looks the name up itself, so the addresses checked here say nothing about where it connects
            return Err(format!("{u}: refused, --public cannot check where a proxy connects"));
        }
        if !ours && pin.iter().any(|ip| internal(*ip)) {
            return Err(format!("{u}: refused, an internal address"));
        }
        if pin.is_empty() && !proxied(&u) {
            return Err(format!("{} does not resolve", u.host_str().unwrap_or("the host")));
        }
        let (status, heads, body) = request(&u, timeout, &jar, &pin)?;
        let head = |n: &str| heads.iter().find(|(k, _)| k == n).map_or(String::new(), |(_, v)| v.clone());
        if (300..400).contains(&status) && !head("location").is_empty() {
            let to = u.join(&head("location")).map_err(|e| format!("bad redirect: {e}"))?;
            u = allow(to.as_str()).map_err(|e| format!("redirect to {to}: {e}"))?;
            pin = addresses(&u);
            continue;
        }
        let f = Fetched { url: u.to_string(), status, ctype: head("content-type"), modified: head("last-modified"), body, age_min: None };
        if status == 200 {
            cache_put(&first, &f);
        }
        return Ok(f);
    }
    Err(format!("more than {MAX_HOPS} redirects"))
}

/// Bytes to text: BOM, then the declared charset, then valid UTF-8, then detection.
pub fn decode(b: &[u8], ctype: &str) -> String {
    if let Some((enc, _)) = encoding_rs::Encoding::for_bom(b) {
        return enc.decode(b).0.into_owned();
    }
    let head = String::from_utf8_lossy(&b[..b.len().min(2048)]).to_ascii_lowercase();
    let label = |s: &str| {
        let at = s.find("charset=")? + 8;
        let v = s[at..].trim_start_matches(['"', '\'', ' ']);
        encoding_rs::Encoding::for_label(v.split(['"', '\'', ';', ' ', '>', '/', '?']).next()?.as_bytes())
    };
    let declared = label(&ctype.to_ascii_lowercase()).or_else(|| label(&head));
    if let Ok(s) = std::str::from_utf8(b) {
        // a page that is valid UTF-8 with non-ASCII bytes is UTF-8 whatever it declares; pure ASCII needs no decoding
        return s.to_string();
    }
    let enc = declared.filter(|e| *e != encoding_rs::UTF_8 || std::str::from_utf8(&b[..b.len().min(4096)]).is_ok());
    let enc = enc.unwrap_or_else(|| {
        let mut d = chardetng::EncodingDetector::new(chardetng::Iso2022JpDetection::Deny);
        d.feed(b, true);
        d.guess(None, chardetng::Utf8Detection::Allow)
    });
    enc.decode(b).0.into_owned()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn urls() {
        for ok in ["https://example.com/a?b=c", "http://localhost:8080/", "https://notlinkedin.com/", "https://x.com.example.org/", "https://max.com/"] {
            assert!(allow(ok).is_ok(), "{ok}");
        }
        for bad in ["https://x.com", "https://a.b.x.com/", "https://u@example.com/", "https://:p@example.com/", "https://example.com/a b",
                    "https://example.com/a\\b", "https://example.com/\u{7}", "https://-x.example.com/", "https://a.+b.example.com/", "ftp://example.com/", "example.com", "https://"] {
            assert!(allow(bad).is_err(), "{bad}");
        }
        assert_eq!(allow("https://Example.com/a#frag").unwrap().as_str(), "https://example.com/a");
    }

    #[test]
    fn internal_addresses() {
        for a in [[127, 0, 0, 1], [10, 1, 2, 3], [192, 168, 0, 1], [172, 20, 0, 1], [169, 254, 169, 254], [100, 64, 0, 1], [0, 0, 0, 0], [0, 1, 2, 3],
                  [198, 18, 0, 1], [224, 0, 0, 1], [255, 255, 255, 255]] {
            assert!(internal(IpAddr::from(a)), "{a:?}");
        }
        for a in ["::1", "fd00::1", "fe80::1", "::ffff:a00:1", "64:ff9b::7f00:1", "::7f00:1", "2002:7f00:1::", "ff02::1", "::"] {
            assert!(internal(a.parse().unwrap()), "{a}");
        }
        for a in [[1, 1, 1, 1], [100, 128, 0, 1], [172, 32, 0, 1], [198, 20, 0, 1]] {
            assert!(!internal(IpAddr::from(a)), "{a:?}");
        }
        for a in ["2606:4700::1111", "::ffff:808:808", "64:ff9b::808:808", "2002:808:808::"] {
            assert!(!internal(a.parse().unwrap()), "{a}");
        }
        assert!(addresses(&Url::parse("http://localhost:9/").unwrap()).iter().all(|i| internal(*i)));
    }

    #[test]
    fn the_cache_is_never_in_a_shared_folder() {
        let place = |win: bool, vars: &[(&str, &str)]| cache_place(win, |v| vars.iter().find(|(k, _)| *k == v).map(|(_, x)| x.to_string()));
        let p = |s: &str| Some(PathBuf::from(s));
        assert_eq!(place(false, &[("XDG_CACHE_HOME", "/c"), ("HOME", "/h")]), p("/c/page-reader"));
        assert_eq!(place(false, &[("HOME", "/h"), ("LOCALAPPDATA", "/l")]), p("/h/.cache/page-reader"));
        assert_eq!(place(false, &[("XDG_CACHE_HOME", "relative"), ("HOME", "/h")]), p("/h/.cache/page-reader"));
        assert_eq!(place(true, &[("LOCALAPPDATA", "C:/l"), ("HOME", "/h")]), p("C:/l/page-reader"));
        assert_eq!(place(true, &[("PAGE_READER_CACHE", "D:/x"), ("LOCALAPPDATA", "C:/l")]), p("D:/x"));
        for win in [true, false] {
            assert_eq!(place(win, &[("TMPDIR", "/tmp"), ("TEMP", "C:/t"), ("HOME", ""), ("LOCALAPPDATA", "")]), None); // no cache rather than a shared one
        }
    }

    #[test]
    fn temp_files_are_new_and_leave_nothing() {
        let (a, b) = (Temp::new("x").unwrap(), Temp::new("x").unwrap());
        let dirs = [a.0.parent().unwrap().to_path_buf(), b.0.parent().unwrap().to_path_buf()];
        assert!(dirs[0] != dirs[1] && a.0.is_file() && std::fs::read_dir(&dirs[0]).unwrap().count() == 1);
        assert!(new_file(&a.0).is_err() && make_dir(&dirs[0], false).is_err()); // what is there already is never taken over
        drop((a, b));
        assert!(!dirs[0].exists() && !dirs[1].exists());
    }

    #[cfg(unix)]
    #[test]
    fn folders_and_files_belong_to_this_user_alone() {
        use std::os::unix::fs::{PermissionsExt, symlink};
        let mode = |p: &Path| std::fs::metadata(p).unwrap().permissions().mode() & 0o777;
        let t = Temp::new("x").unwrap();
        let root = t.0.parent().unwrap();
        assert_eq!((mode(root), mode(&t.0)), (0o700, 0o600));
        let dir = root.join("a/b");
        make_dir(&dir, true).unwrap();
        assert!(mode(&dir) == 0o700 && ours_alone(&dir) && std::fs::read_dir(&dir).unwrap().count() == 0);
        for open in [0o770, 0o707, 0o701] {
            std::fs::set_permissions(&dir, std::fs::Permissions::from_mode(open)).unwrap();
            assert!(!ours_alone(&dir), "{open:o}");
        }
        std::fs::set_permissions(&dir, std::fs::Permissions::from_mode(0o700)).unwrap();
        symlink(&dir, root.join("link")).unwrap();
        assert!(!ours_alone(&root.join("link")) && !ours_alone(&root.join("none")));
        assert!(!ours_alone(Path::new("/"))); // somebody else's (unless the test runs as root, where its mode decides)
    }

    #[test]
    fn no_proxy_lists() {
        for (h, l) in [("a.corp.example", "corp.example"), ("corp.example", ".corp.example"), ("A.Corp.Example.", "x, *.corp.example"), ("any.example", "*"), ("localhost", "localhost,x")] {
            assert!(bypasses(h, l), "{h} {l}");
        }
        for (h, l) in [("notcorp.example", "corp.example"), ("example.org", "corp.example"), ("example.org", ""), ("example.org", " , ,"), ("corp.example", "a.corp.example")] {
            assert!(!bypasses(h, l), "{h} {l}");
        }
    }

    #[test]
    fn decoding() {
        let cp1253 = [0xca, 0xe1, 0xeb, 0xe7, 0xec, 0xdd, 0xf1, 0xe1]; // Καλημέρα
        let page = |head: &str| [head.as_bytes(), &cp1253].concat();
        assert!(decode(&page("<meta charset=windows-1253>"), "").ends_with("Καλημέρα"));
        assert!(decode(&page("<meta http-equiv=x content='text/html; charset=windows-1253'>"), "text/html").ends_with("Καλημέρα"));
        assert!(decode(&page(""), "text/html; charset=\"windows-1253\"").ends_with("Καλημέρα"));
        // a page that lies about being UTF-8 is detected instead of filled with replacement marks
        let long = [&b"<p>"[..], &cp1253, b" ", &cp1253, b" ", &cp1253].concat();
        assert!(decode(&long, "text/html; charset=utf-8").contains("Καλημέρα"));
        assert_eq!(decode("é".as_bytes(), "text/html; charset=iso-8859-1"), "é"); // valid UTF-8 wins over the header
        assert_eq!(decode(&[0xff, 0xfe, b'a', 0], ""), "a");
        assert_eq!(decode(&[0xef, 0xbb, 0xbf, b'a'], ""), "a");
        // one bad byte late in a declared UTF-8 page must not turn the rest into another charset
        let late = ["é".repeat(3000).as_bytes(), &[0xff]].concat();
        assert!(decode(&late, "text/html; charset=utf-8").starts_with("éé"));
    }
}
