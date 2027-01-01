//! HTML to text: one linear pass, no DOM. Script, style, noscript, template, svg and comments are dropped; every
//! block element starts a line, table cells are joined with " | ", <pre> keeps its layout.
use std::borrow::Cow;

#[derive(Default)]
pub struct Page {
    pub title: String,
    pub text: String,
    /// (name, content) of the <meta> tags that carry a description or a date, and each JSON-LD block as ("ld+json", body).
    pub meta: Vec<(String, String)>,
}

const BLOCK: &[&str] = &[
    "address", "article", "aside", "blockquote", "br", "button", "caption", "dd", "details", "dialog", "div", "dl", "dt",
    "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "legend",
    "li", "main", "nav", "ol", "option", "p", "pre", "section", "select", "summary", "table", "tbody", "textarea",
    "tfoot", "thead", "tr", "ul",
];
/// Raw text: nothing inside is markup until the matching end tag. An unclosed one runs to the end of the page (HTML spec).
const RAW: &[&str] = &["script", "style"];
/// Dropped with their content, but only when the end tag exists: a lone <noscript> must not eat the page.
const DROP: &[&str] = &["noscript", "template", "svg"];

struct Out {
    s: String,
    space: bool,
    /// two inline elements met with nothing between them: a space if both sides are letters or digits ("shop" "cart"), none
    /// otherwise ("185" ".50", "$" "185")
    joint: bool,
    pre: usize,
}

impl Out {
    fn line_empty(&self) -> bool {
        self.s.is_empty() || self.s.ends_with('\n')
    }
    fn newline(&mut self) {
        self.space = false;
        if !self.line_empty() {
            self.s.push('\n');
        }
    }
    fn text(&mut self, raw: &str) {
        let t: Cow<str> = if raw.contains('&') { htmlize::unescape(raw) } else { Cow::Borrowed(raw) };
        for c in t.chars().filter(|c| !matches!(c, '\u{ad}' | '\u{200b}' | '\u{2060}' | '\u{feff}')) { // invisible: they would hide a word from a search
            if self.pre > 0 && matches!(c, '\n' | ' ' | '\t') {
                if c == '\n' { self.newline() } else { self.s.push(c) }
            } else if c.is_whitespace() {
                self.space = true;
            } else {
                let glued = self.joint && c.is_alphanumeric() && self.s.chars().next_back().is_some_and(char::is_alphanumeric);
                self.joint = false;
                if (self.space || glued) && !self.line_empty() {
                    self.s.push(' ');
                }
                self.space = false;
                self.s.push(c);
            }
        }
    }
    fn cell(&mut self) {
        if !self.line_empty() {
            self.s.push_str(" | ");
        }
        self.space = false;
    }
}

/// Case-insensitive find of an ASCII needle (given in lowercase) from `from`.
fn find_ci(h: &[u8], needle: &[u8], from: usize) -> Option<usize> {
    (from..(h.len() + 1).saturating_sub(needle.len())).find(|&i| h[i..i + needle.len()].eq_ignore_ascii_case(needle))
}

/// Start of `</name` followed by a tag-name delimiter, from `from`.
fn end_tag(h: &[u8], name: &str, from: usize) -> Option<usize> {
    let needle = format!("</{name}");
    let mut at = from;
    while let Some(i) = find_ci(h, needle.as_bytes(), at) {
        match h.get(i + needle.len()) {
            None | Some(b'>' | b'/' | b' ' | b'\t' | b'\n' | b'\r' | 0x0c) => return Some(i),
            _ => at = i + 1,
        }
    }
    None
}

/// Index of the `>` that closes the tag opened before `from`. Quotes count only as attribute values (after `=`), and a
/// quote that never closes falls back to the first `>`.
fn tag_end(h: &[u8], from: usize) -> Option<usize> {
    let mut i = from;
    let mut after_eq = false;
    while i < h.len() {
        match h[i] {
            b'>' => return Some(i),
            q @ (b'"' | b'\'') if after_eq => match h[i + 1..].iter().position(|&b| b == q) {
                Some(n) => {
                    i += n + 1;
                    after_eq = false;
                }
                None => return h[from..].iter().position(|&b| b == b'>').map(|n| from + n),
            },
            b'=' => after_eq = true,
            b if b.is_ascii_whitespace() => {}
            _ => after_eq = false,
        }
        i += 1;
    }
    None
}

/// Value of one attribute inside a tag body (the text between the tag name and `>`).
pub fn attr(body: &str, name: &str) -> Option<String> {
    let b = body.as_bytes();
    let mut i = 0;
    while i < b.len() {
        while i < b.len() && (b[i].is_ascii_whitespace() || b[i] == b'/') {
            i += 1;
        }
        let start = i;
        while i < b.len() && !b[i].is_ascii_whitespace() && !matches!(b[i], b'=' | b'/') {
            i += 1;
        }
        let key = &body[start..i];
        while i < b.len() && b[i].is_ascii_whitespace() {
            i += 1;
        }
        let mut val = "";
        if b.get(i) == Some(&b'=') {
            i += 1;
            while i < b.len() && b[i].is_ascii_whitespace() {
                i += 1;
            }
            let quote = b.get(i).copied().filter(|q| matches!(q, b'"' | b'\''));
            let from = if quote.is_some() { i + 1 } else { i };
            i = from;
            while i < b.len() && quote.map_or(!b[i].is_ascii_whitespace(), |q| b[i] != q) {
                i += 1;
            }
            val = &body[from..i];
            i += usize::from(quote.is_some());
        } else if key.is_empty() {
            i += 1;
        }
        if !key.is_empty() && key.eq_ignore_ascii_case(name) {
            return Some(htmlize::unescape(val).trim().to_string());
        }
    }
    None
}

const META: &[&str] = &[
    "description", "og:description", "article:published_time", "article:modified_time", "og:updated_time", "date",
    "datepublished", "datemodified", "pubdate", "publish_date", "last-modified", "citation_publication_date", "dc.date",
];

/// `base`: resolve and print links as [text](url); None drops them.
pub fn extract(html: &str, base: Option<&url::Url>, links: bool) -> Page {
    let h = html.as_bytes();
    let mut page = Page::default();
    let mut out = Out { s: String::with_capacity(h.len() / 4), space: false, joint: false, pre: 0 };
    let mut link: Option<(usize, String)> = None;
    // "</a><a>": two elements the page draws apart; "$1</b>85" and "x<b>y" are one word
    let mut closed = false;
    let mut endless: Vec<&str> = vec![]; // names with no end tag left: searching again from every opener would be quadratic
    let mut i = 0;
    while i < h.len() {
        let lt = h[i..].iter().position(|&b| b == b'<').map_or(h.len(), |n| i + n);
        if lt > i {
            out.text(&html[i..lt]);
            closed = false;
        }
        if lt >= h.len() {
            break;
        }
        i = lt;
        let next = h.get(i + 1).copied().unwrap_or(0);
        if h[i..].starts_with(b"<!--") {
            i = find_ci(h, b"-->", i + 2).map_or(h.len(), |n| n + 3); // from i+2: "<!-->" is an empty comment
            continue;
        }
        if next == b'!' || next == b'?' {
            i = h[i..].iter().position(|&b| b == b'>').map_or(h.len(), |n| i + n + 1);
            continue;
        }
        let close = next == b'/';
        let name_at = i + 1 + usize::from(close);
        if !h.get(name_at).is_some_and(u8::is_ascii_alphabetic) {
            out.text("<"); // "a < b": a bare less-than is text
            i += 1;
            continue;
        }
        let name_end = h[name_at..]
            .iter()
            .position(|&b| b.is_ascii_whitespace() || matches!(b, b'>' | b'/'))
            .map_or(h.len(), |n| name_at + n);
        let Some(gt) = tag_end(h, name_end) else { break };
        let name = html[name_at..name_end].to_ascii_lowercase();
        let body = &html[name_end..gt];
        i = gt + 1;
        let name = name.as_str();
        if closed && !close && out.pre == 0 && name != "wbr" {
            out.joint = true;
        }
        closed = close;
        if !close && (RAW.contains(&name) || name == "title" || (DROP.contains(&name) && !body.ends_with('/'))) {
            let end = if endless.contains(&name) { None } else { end_tag(h, name, i) };
            if end.is_none() && !RAW.contains(&name) {
                if let Some(n) = DROP.iter().chain(&["title"]).find(|n| **n == name) {
                    endless.push(n);
                }
                continue;
            }
            let end = end.unwrap_or(h.len());
            if name == "title" && page.title.is_empty() {
                page.title = htmlize::unescape(&html[i..end]).split_whitespace().collect::<Vec<_>>().join(" ");
            } else if name == "script" && attr(body, "type").is_some_and(|t| t.eq_ignore_ascii_case("application/ld+json")) {
                page.meta.push(("ld+json".into(), html[i..end].trim().to_string()));
            }
            i = h[end..].iter().position(|&b| b == b'>').map_or(h.len(), |n| end + n + 1);
            continue;
        }
        match name {
            "td" | "th" if !close => out.cell(),
            "meta" => {
                let key = attr(body, "property").or_else(|| attr(body, "name")).or_else(|| attr(body, "itemprop"));
                if let (Some(k), Some(v)) = (key, attr(body, "content"))
                    && META.contains(&k.to_ascii_lowercase().as_str())
                    && !v.is_empty()
                {
                    page.meta.push((k.to_ascii_lowercase(), v));
                }
            }
            "time" if !close => {
                if let Some(v) = attr(body, "datetime").filter(|v| !v.is_empty()) {
                    page.meta.push(("time".into(), v));
                }
            }
            "a" if links => {
                if let Some((at, href)) = link.take()
                    && !out.s[at..].trim().is_empty()
                {
                    let lead = out.s[at..].len() - out.s[at..].trim_start().len();
                    out.s.insert(at + lead, '[');
                    out.s.push_str(&format!("]({href})"));
                }
                if !close {
                    link = attr(body, "href")
                        .filter(|x| !x.is_empty() && !x.starts_with('#') && !x.to_ascii_lowercase().starts_with("javascript:"))
                        .map(|x| (out.s.len(), base.and_then(|b| b.join(&x).ok()).map_or(x, String::from)));
                }
            }
            _ if BLOCK.contains(&name) => {
                out.newline();
                if name == "pre" {
                    out.pre = if close { out.pre.saturating_sub(1) } else { out.pre + 1 };
                } else if !close && name == "li" {
                    out.s.push_str("- ");
                } else if !close && name.len() == 2 && name.as_bytes()[0] == b'h' && name.as_bytes()[1].is_ascii_digit() {
                    out.s.push_str(&"#".repeat(usize::from(name.as_bytes()[1] - b'0')));
                    out.s.push(' ');
                }
            }
            _ => {}
        }
    }
    // a list bullet, heading mark or cell bar whose content was empty or started a line of its own carries nothing
    for line in out.s.lines() {
        if line.chars().any(|c| !matches!(c, '-' | '#' | '|' | ' ' | '\t')) {
            page.text.push_str(line.trim_end());
            page.text.push('\n');
        }
    }
    page
}

#[cfg(test)]
mod tests {
    use super::*;

    fn text(h: &str) -> String {
        extract(h, None, false).text
    }

    #[test]
    fn text_of_markup() {
        for (h, want) in [
            ("", ""),
            ("plain", "plain\n"),
            ("a  \n\t b", "a b\n"),
            ("<p>a</p><p>b", "a\nb\n"),
            ("x<b>y</b>z", "xyz\n"),
            ("<b>$1</b>45", "$145\n"),
            ("<a>one</a><a>two</a>", "one two\n"),
            ("<i>a</i>b<i>c</i>", "abc\n"),
            ("<i>a</i><wbr>b", "ab\n"),
            ("<b>145</b><b>.50</b> <i>$</i><i>20</i>", "145.50 $20\n"),
            ("<b>a</b><b> b</b><b>c</b>d", "a b cd\n"),
            ("par&shy;kin\u{200b}g", "parking\n"),
            ("<pre><b>f</b><b>(x)</b></pre>", "f(x)\n"),
            ("a<br>b<br/>c<BR />d", "a\nb\nc\nd\n"),
            ("1 < 2 & 3 > 2", "1 < 2 & 3 > 2\n"),
            ("a<", "a<\n"),
            ("a</", "a</\n"),
            ("a<1", "a<1\n"),
            ("&lt;b&gt; &amp;amp; &#8364; &eacute;&nbsp;x", "<b> &amp; € é x\n"),
            ("<div>a <!-- <p>no</p> --> b</div>", "a b\n"),
            ("a<!-->b<!--->c", "abc\n"),
            ("a<!-- never closed", "a\n"),
            ("<!doctype html><?xml version='1'?>a", "a\n"),
            ("a<!doctype", "a\n"),
            ("<p title='a > b' data-x=\"</p>\">c</p>", "c\n"),
            ("<p title = 'a > b'>c", "c\n"),
            ("<p it's>c</p>d'", "c\nd'\n"),
            ("<a href='x>y</a> z", "y z\n"),
            ("<p", ""),
            ("a<p class='x", "a\n"),
            ("<table><tr><td>a<td>b</td></tr><tr><th>c</th><th></th></tr></table>", "a | b\nc |\n"),
            ("<td>a</td>b", "ab\n"),
            ("<ul><li>a<li><li>b</ul>", "- a\n- b\n"),
            ("<h1>T</h1><h3>S</h3><hr>x", "# T\n### S\nx\n"),
            ("<h2></h2>a", "a\n"),
            ("<header>h</header><hgroup>g</hgroup>", "h\ng\n"),
            ("<pre>a\n  b\n\n\tc</pre>  d   e", "a\n  b\n\tc\nd e\n"),
            ("<pre>a</pre></pre><p>b  c", "a\nb c\n"),
            ("<p>Γεια, &laquo;κόσμε&raquo;</p>", "Γεια, «κόσμε»\n"),
        ] {
            assert_eq!(text(h), want, "{h:?}");
        }
    }

    #[test]
    fn dropped_content() {
        for (h, want) in [
            ("a<script>x<p>y</script>b", "ab\n"),
            ("a<SCRIPT type=x>if(a</b)</Script >b", "ab\n"),
            ("a<script>'</scripty>'</script>b", "ab\n"),
            ("a<script>open", "a\n"),
            ("a<style>p{}", "a\n"),
            ("a<noscript>n</noscript>b", "ab\n"),
            ("a<noscript>b", "ab\n"), // a lone one must not eat the page
            ("a<svg/>b</svg>c", "abc\n"),
            ("a<svg><title>icon</title></svg>b", "ab\n"),
            ("a<template><p>t</template>b", "ab\n"),
            ("a<script></script", "a\n"),
        ] {
            assert_eq!(text(h), want, "{h:?}");
        }
    }

    #[test]
    fn hostile_pages_stay_linear() {
        for piece in ["<svg>", "<noscript>", "<template>", "<title>", "<", "<a href='", "<a x=\"", "<!--", "</", "<script", "&", "<b a a a a", "<td>", "<a href=x>y",
                      "<pre>\n", "<svg></sv", "<title></titl"] {
            let page = piece.repeat(4_000_000 / piece.len());
            let start = std::time::Instant::now();
            extract(&page, None, true);
            assert!(start.elapsed().as_secs() < 8, "{piece:?} took {:?}", start.elapsed()); // a debug build on a busy PC; quadratic takes minutes
        }
    }

    #[test]
    fn attributes() {
        let b = r#" href="a&amp;b" data-href=no CLASS='x y' checked = v solo z=1/2 e="" "#;
        for (k, want) in [("href", Some("a&b")), ("class", Some("x y")), ("checked", Some("v")), ("solo", Some("")), ("z", Some("1/2")),
                          ("e", Some("")), ("data-href", Some("no")), ("nope", None), ("x", None)] {
            assert_eq!(attr(b, k).as_deref(), want, "{k}");
        }
        for (b, k, want) in [("a", "a", Some("")), ("a=", "a", Some("")), ("a='", "a", Some("")), ("a='x", "a", Some("x")), ("a=b", "a", Some("b")),
                             ("=x a=1", "a", Some("1")), ("/a=1", "a", Some("1")), ("a = ", "a", Some("")), ("", "a", None), ("a=' q '/b=2", "b", Some("2"))] {
            assert_eq!(attr(b, k).as_deref(), want, "{b:?} {k}");
        }
    }

    #[test]
    fn title_meta_links() {
        let h = r#"<title> A &amp;
 B </title><title>second</title><meta name=Date content=2026-01-02><meta name=viewport content=x><meta property=og:description content="">
<meta itemprop="datePublished" content="d2"><script type="Application/LD+json"> {"a":1} </script><script type="x">no</script>
<time datetime="t1">then</time><time>now</time>"#;
        let p = extract(h, None, false);
        assert_eq!(p.title, "A & B");
        let want = [("date", "2026-01-02"), ("datepublished", "d2"), ("ld+json", "{\"a\":1}"), ("time", "t1")];
        assert_eq!(p.meta, want.map(|(a, b)| (a.to_string(), b.to_string())));
        assert_eq!(p.text, "then now\n");
        let base = url::Url::parse("https://h.example/d/p").unwrap();
        for (h, want) in [
            ("<a href='q?a=1&amp;b=2'>x</a>!", "[x](https://h.example/d/q?a=1&b=2)!\n"),
            ("go <a href=/r> there </a>now", "go [there](https://h.example/r) now\n"),
            ("<a href=#top>t</a><a href=JavaScript:void(0)>j</a><a href=''>e</a><a>n</a>", "t j e n\n"),
            ("<a href=/i><img></a>k", "k\n"),
            ("<a href=/1>one<a href=/2>two</a>", "[one](https://h.example/1)[two](https://h.example/2)\n"),
        ] {
            assert_eq!(extract(h, Some(&base), true).text, want, "{h:?}");
        }
        assert_eq!(text("<a href=/r>x</a>"), "x\n");
        assert_eq!(extract("<a href=/r>x</a>", None, true).text, "[x](/r)\n");
    }
}
