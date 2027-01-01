//! Passages around each match: windows are cut on word boundaries and overlapping ones are merged.
use regex::{Regex, RegexBuilder};

const MAX_SPAN: usize = 600; // a greedy ".*" may match the whole page: show the start of such a match

/// Patterns are OR'd. A plain space matches any whitespace, so a phrase is found across line breaks; "." matches a
/// newline for the same reason.
pub fn pattern(pats: &[String], case: bool) -> Result<Regex, String> {
    let one = |p: &String| {
        let mut s = String::with_capacity(p.len() + 8);
        let (mut esc, mut class) = (false, false);
        for c in p.chars() {
            match c {
                ' ' if !esc && !class => s.push_str(r"\s+"),
                _ => s.push(c),
            }
            class = !esc && if class { c != ']' } else { c == '[' } || (esc && class);
            esc = !esc && c == '\\';
        }
        format!("(?:{s})")
    };
    let joined = pats.iter().map(one).collect::<Vec<_>>().join("|");
    let re = RegexBuilder::new(&joined).case_insensitive(!case).multi_line(true).dot_matches_new_line(true).build();
    re.map_err(|e| {
        let why = e.to_string();
        let why = why.lines().last().unwrap_or("").trim().to_string();
        format!("bad pattern: {why} (Rust regex: no lookaround or backreferences; escape a literal ( [ . ? with \\)")
    })
}

fn back(s: &str, at: usize, chars: usize) -> usize {
    let from = s[..at].char_indices().rev().nth(chars.saturating_sub(1)).map_or(0, |(i, _)| i);
    if from == 0 || chars == 0 {
        return if chars == 0 { at } else { 0 };
    }
    s[from..at].find(char::is_whitespace).map_or(from, |n| from + n)
}

fn forward(s: &str, at: usize, chars: usize) -> usize {
    let to = s[at..].char_indices().nth(chars).map_or(s.len(), |(i, _)| at + i);
    if to == s.len() {
        return to;
    }
    s[at..to].rfind(char::is_whitespace).map_or(to, |n| at + n)
}

pub struct Found<'a> {
    pub total: usize,
    /// (byte offset, passage)
    pub shown: Vec<(usize, &'a str)>,
}

pub fn passages<'a>(s: &'a str, re: &Regex, before: usize, after: usize, max: usize) -> Found<'a> {
    let (mut total, mut wins) = (0, Vec::<(usize, usize)>::new());
    for m in re.find_iter(s).filter(|m| !m.is_empty()) {
        total += 1;
        let end = if m.len() > MAX_SPAN { forward(s, m.start(), MAX_SPAN) } else { m.end() };
        let (a, b) = (back(s, m.start(), before), forward(s, end, after));
        let full = wins.len() >= max;
        match wins.last_mut() {
            Some(w) if a <= w.1 => w.1 = w.1.max(b),
            _ if !full => wins.push((a, b)),
            _ => {}
        }
    }
    Found { total, shown: wins.into_iter().map(|(a, b)| (a, s[a..b].trim())).collect() }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hits(s: &str, p: &str, b: usize, a: usize, m: usize) -> (usize, Vec<(usize, String)>) {
        let f = passages(s, &pattern(&[p.into()], false).unwrap(), b, a, m);
        (f.total, f.shown.into_iter().map(|(i, t)| (i, t.to_string())).collect())
    }

    #[test]
    fn windows() {
        let s = "alpha beta gamma delta epsilon";
        assert_eq!(hits(s, "gamma", 0, 0, 9), (1, vec![(11, "gamma".into())]));
        assert_eq!(hits(s, "gamma", 6, 7, 9), (1, vec![(5, "beta gamma delta".into())]));
        assert_eq!(hits(s, "gamma", 99, 99, 9), (1, vec![(0, s.into())]));
        assert_eq!(hits(s, "gamma", 3, 3, 9), (1, vec![(10, "gamma".into())])); // a cut word is left out
        assert_eq!(hits(s, "beta|delta", 1, 1, 9).1.len(), 2);
        assert_eq!(hits(s, "beta|gamma", 3, 3, 9).1.len(), 1); // overlapping windows merge
        assert_eq!(hits("x a x a x a", "a", 0, 0, 2), (3, vec![(2, "a".into()), (6, "a".into())]));
        assert_eq!(hits(s, "zzz", 5, 5, 9), (0, vec![]));
        assert_eq!(hits(s, "z*", 5, 5, 9).0, 0); // empty matches do not count
        assert_eq!(hits("αστέρι φως", "ΦΩΣ", 3, 3, 9), (1, vec![(12, "φως".into())]));
        let long = "w ".repeat(2000);
        assert!(hits(&long, "w.*", 0, 0, 9).1[0].1.len() <= MAX_SPAN);
        assert_eq!(hits(&format!("{}end", "y".repeat(MAX_SPAN - 3)), "y+end", 0, 0, 9).1[0].1.len(), MAX_SPAN);
    }

    #[test]
    fn patterns() {
        let m = |p: &str, s: &str| pattern(&[p.into()], false).unwrap().is_match(s);
        assert!(m("parking fee", "Parking\n  FEE") && m("a.b", "a\nb") && m("^b", "a\nb"));
        assert!(m("a[ x]b", "a b") && !m("a[ x]b", "a\nb")); // a space inside a class stays a space
        assert!(m(r"a\ b", "a b") && !m(r"a\ b", "a\nb"));
        assert!(m(r"\[a b", "[a\nb") && m(r"[\] ]x", " x") && !m(r"[\] ]x", "\nx"));
        assert!(!pattern(&["A".into()], true).unwrap().is_match("a"));
        assert!(pattern(&["a|b".into(), "c".into()], false).unwrap().is_match("c"));
        assert!(pattern(&["(?=x)".into()], false).unwrap_err().contains("lookaround"));
    }
}
