/* mathkit.js — typeset linear math notation (a/b, x^p, x_0) into stacked fractions + real sup/sub.
   Works fully offline; shared by the TOC page (HTML) and the mind map (SVG layout uses the same parser). */
(function (global) {
  'use strict';

  var BOUND = '=+−-×·,，;；:：~⇒→≈<>＜＞≤≥≠（）()[]。？、…—–';
  var LIM_WORDS = { lim: 1, max: 1, min: 1, sup: 1, inf: 1 };
  var SUPMAP = {
    '⁰': '0', '¹': '1', '²': '2', '³': '3', '⁴': '4', '⁵': '5', '⁶': '6',
    '⁷': '7', '⁸': '8', '⁹': '9', 'ˣ': 'x', 'ⁿ': 'n', '⁺': '+', '⁻': '−'
  };
  var SUPSET = '⁰¹²³⁴⁵⁶⁷⁸⁹ˣⁿ⁺⁻';

  function isLetter(c) { return (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z'); }
  function isDigit(c) { return c >= '0' && c <= '9'; }
  function isAlnum(c) { return isLetter(c) || isDigit(c) || isGreek(c); }
  // Greek letters (and Δx-style symbols) are identifiers, not word boundaries:
  // "Δx" must be read as ONE token so the denominator of f'/Δx is Δx, not just Δ.
  function isGreek(c) { var u = c.codePointAt(0); return (u >= 0x0370 && u <= 0x03ff) || c === '∂'; }
  // Compare only the first character of a chunk: CJK text or full-width punctuation.
  function isCJKText(v) { return !!v && isCJK(String(v)[0]); }
  function isSpace(c) { return c === ' ' || c === '\u00a0' || c === '\u3000'; }
  function isCJK(c) { return c >= '\u2E80'; }
  function isBoundaryChar(v) { return isCJK(v) || BOUND.indexOf(v) >= 0; }
  // does a token list contain any CJK character?  Used to veto bogus fractions such as 1/(切线斜率).
  function atomsHaveCJK(items) {
    for (var i = 0; i < (items || []).length; i++) {
      var tk = items[i];
      if (tk.k === 'word' || tk.k === 'char') { if (isCJKText(tk.v)) return true; }
      else if (tk.k === 'group' || tk.k === 'rad') { if (atomsHaveCJK(tk.inner)) return true; }
      else if (tk.k === 'sup' || tk.k === 'sub') { if (atomsHaveCJK(tk.inner)) return true; }
      else if (tk.k === 'frac') { if (atomsHaveCJK(tk.num) || atomsHaveCJK(tk.den)) return true; }
    }
    return false;
  }
  function isBoundaryWord(v) { return !!LIM_WORDS[String(v).toLowerCase()]; }
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
  }

  function parseString(str) {
    var s = String(str == null ? '' : str);
    var n = s.length;

    function readWord(j) { var k = j; while (k < n && isLetter(s[k])) k++; return s.slice(j, k); }
    function readGreekWord(j) { var k = j; while (k < n && (isLetter(s[k]) || isGreek(s[k]))) k++; return s.slice(j, k); }
    function readRun(j) { var k = j; while (k < n && isAlnum(s[k])) k++; return s.slice(j, k); }

    function parseScript(j) {
      if (j >= n) return { atoms: [], end: j };
      if (s[j] === '{') {
        var g = parseGroup(j);
        return { atoms: g.atom.inner.slice(), end: g.end };
      }
      // `^(`/`_(` — a parenthesised script is the whole superscript, e.g. ∫_0^(π/4), lim_(x→0);
      // the parens are grouping delimiters, not characters of the script itself.
      if (s[j] === '(') {
        var gp = parseGroup(j);
        return { atoms: gp.atom.inner.slice(), end: gp.end };
      }
      var at = parseAtom(j);
      return { atoms: [at.atom], end: at.end };
    }

    // |...| — an absolute-value pair is a group: |(tan x−2)/(tan x+2)| stays ONE operand
    // so the / inside is parsed into a proper fraction rather than splitting on the bar.
    function parseBar(j) {
      var k = j + 1;
      var depth = 1;
      while (k < n) {
        var c = s[k];
        if (c === '(' || c === '[' || c === '{') depth++;
        else if (c === ')' || c === ']' || c === '}') { if (depth > 1) depth--; }
        else if (c === '|' && depth === 1) break;
        k++;
      }
      if (k >= n) return null;
      var res = parseSeq(j + 1, '|');
      var end = res.i;
      if (end < n && s[end] === '|') end++;
      return { atom: { k: 'group', o: '|', c: '|', inner: res.atoms }, end: end };
    }

    function parseGroup(j) {
      var open = s[j];
      var close = open === '(' ? ')' : open === '[' ? ']' : open === '{' ? '}' : open;
      var res = parseSeq(j + 1, close);
      var end = res.i;
      if (end < n && s[end] === close) end++;
      return { atom: { k: 'group', o: open, c: close, inner: res.atoms }, end: end };
    }

    function trimAtoms(atoms) {
      var a = atoms.slice();
      while (a.length && a[0].k === 'char' && isSpace(a[0].v)) a.shift();
      while (a.length && a[a.length - 1].k === 'char' && isSpace(a[a.length - 1].v)) a.pop();
      return a;
    }

    function unwrapParens(atoms) {
      if (atoms.length === 1 && atoms[0].k === 'group' && atoms[0].o === '(') return atoms[0].inner.slice();
      return atoms;
    }

    function endsWithDiff(items) {
      var k = items.length - 1;
      while (k >= 0 && items[k].k === 'char' && isSpace(items[k].v)) k--;
      if (k < 0) return false;
      var last = items[k];
      if (last.k === 'word' && (last.v === 'dt' || last.v === 'dx')) return true;
      if (last.k === 'group' && k >= 1) {
        var p2 = items[k - 1];
        if (p2.k === 'word' && p2.v === 'd') return true;
      }
      return false;
    }

    function parseAtom(j) {
      var c = s[j];
      if (c === '|') { var pb = parseBar(j); if (pb) return { atom: pb.atom, end: pb.end }; }
      if (c === '(' || c === '[' || c === '{') return parseGroup(j);
      if (c === '√' || c === '∛') {
        var st = j + 1;
        if (st < n && s[st] === '(') {
          var rg = parseGroup(st);
          return { atom: { k: 'rad', v: c, inner: rg.atom.inner, hadParens: true }, end: rg.end, group: rg.atom };
        }
        if (st < n && s[st] === '√') {
          // nested radical like √√x
          var inner = parseAtom(st);
          return { atom: { k: 'rad', v: c, inner: [inner.atom] }, end: inner.end };
        }
        if (st < n && isDigit(s[st])) {
          // a leading number is the whole radicand — keep decimals (√1.05) and do NOT
          // swallow a following factor (√3a means √3·a, so the bar stays over the 3)
          var mnum = s.slice(st).match(/^\d+(\.\d+)?/);
          return { atom: { k: 'rad', v: c, word: mnum[0] }, end: st + mnum[0].length };
        }
        if (st < n && (isLetter(s[st]) || isGreek(s[st]))) {
          var rw = readGreekWord(st);
          return { atom: { k: 'rad', v: c, word: rw }, end: st + rw.length };
        }
        return { atom: { k: 'char', v: c }, end: st };
      }
      if (c === '½') {
        return { atom: { k: 'frac', num: [{ k: 'char', v: '1' }], den: [{ k: 'char', v: '2' }] }, end: j + 1 };
      }
      if (isLetter(c) || isGreek(c)) {
        var w = readGreekWord(j);
        return { atom: { k: 'word', v: w }, end: j + w.length };
      }
      if (isDigit(c)) {
        var d = readRun(j);
        return { atom: { k: 'word', v: d }, end: j + d.length };
      }
      return { atom: { k: 'char', v: c }, end: j + 1 };
    }

    // denominator: one atom (+ attached ^ / _ scripts); function name picks up its argument
    function parseDen(j) {
      while (j < n && isSpace(s[j])) j++;
      if (j >= n) return { atoms: [], end: j };
      // a denominator delimited by |...| is the whole abs-value, e.g. ln|(tan x−2)/(tan x+2)|
      if (s[j] === '|') {
        var bar = parseBar(j);
        if (bar) return { atoms: [bar.atom], end: bar.end };
      }
      var at = parseAtom(j);
      var atoms = [at.atom];
      j = at.end;
      // function name followed by its argument: tan x, ln x, sin(x)
      if (at.atom.k === 'word' && isFuncWord(at.atom.v)) {
        var k = j;
        while (k < n && isSpace(s[k])) k++;
        if (k < n && s[k] === '(') {
          var g = parseGroup(k); atoms.push(g.atom); j = g.end;
        } else if (k < n && (isLetter(s[k]) || s[k] === '√')) {
          if (k > j) atoms.push({ k: 'char', v: ' ' });
          var a2 = parseAtom(k); atoms.push(a2.atom); j = a2.end;
        }
      } else if (at.atom.k === 'word' && at.atom.v === 'd') {
        // differential d(sin x) kept whole
      } else if (j < n && s[j] === '(') {
        // single-letter function name takes its argument: g(x) in f(x)/g(x)
        if (at.atom.k === 'word' && at.atom.v.length === 1 && isLetter(at.atom.v)) {
          var g2 = parseGroup(j); atoms.push(g2.atom); j = g2.end;
        }
      }
      // unicode superscript tail: x²  → sup
      while (j < n && SUPSET.indexOf(s[j]) >= 0) {
        var sp = '';
        while (j < n && SUPSET.indexOf(s[j]) >= 0) { sp += SUPMAP[s[j]]; j++; }
        atoms.push({ k: 'sup', inner: [{ k: 'char', v: sp }] });
      }
      // double factorial: n!!
      while (j + 1 < n && s[j] === '!' && s[j + 1] === '!') {
        atoms.push({ k: 'char', v: '!' }); atoms.push({ k: 'char', v: '!' });
        j += 2;
      }
      // factorial belongs to the denominator: x^3/3! → x³ / 3!
      while (j < n && s[j] === '!') {
        atoms.push({ k: 'char', v: '!' });
        j++;
      }
      while (j < n && (s[j] === '^' || s[j] === '_')) {
        var sr = parseScript(j + 1);
        atoms.push({ k: s[j] === '^' ? 'sup' : 'sub', inner: sr.atoms });
        j = sr.end;
      }
      return { atoms: atoms, end: j };
    }

    function isFuncWord(w) {
      return ['sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'arcsin', 'arccos', 'arctan', 'ln', 'log', 'exp'].indexOf(w) >= 0;
    }

    // pull trailing unicode superscripts off a word so x² → word x + sup 2
    function splitTrailingSup(items) {
      var out = [];
      items.forEach(function (tk) {
        if (tk.k === 'word') {
          var v = tk.v;
          var m = v.match(/^(.*?)([⁰¹²³⁴⁵⁶⁷⁸⁹ˣⁿ⁺⁻]+)$/);
          if (m && m[1]) {
            out.push({ k: 'word', v: m[1] });
            var sp = '';
            for (var q = 0; q < m[2].length; q++) sp += SUPMAP[m[2][q]];
            out.push({ k: 'sup', inner: [{ k: 'word', v: sp }] });
            return;
          }
        }
        out.push(tk);
      });
      return out;
    }

    function onSlash(items, pos, spaceBefore) {
      var includeInt = endsWithDiff(items) && spaceBefore;
      var start = 0;
      var j = items.length - 1;
      while (j >= 0) {
        var tk = items[j];
        if (tk.k === 'group' || tk.k === 'frac' || tk.k === 'sup' || tk.k === 'sub' || tk.k === 'rad') { j--; continue; }
        if (tk.k === 'word') {
          if (isBoundaryWord(tk.v)) { start = j + 1; break; }
          j--; continue;
        }
        if (tk.k === 'char') {
          var v = tk.v;
          if (v === '∫') {
            if (includeInt) { j--; continue; }
            start = j + 1; break;
          }
          if (isBoundaryChar(v)) { start = j + 1; break; }
          j--; continue;
        }
        j--;
      }
      while (start < items.length) {
        var t = items[start];
        if (t.k === 'sup' || t.k === 'sub' || (t.k === 'char' && isSpace(t.v))) start++;
        else break;
      }
      var num = items.slice(start);
      // |...| around numerator: |sin x|/√(…) — keep the bars
      if (num.length && num[0].k === 'char' && num[0].v === '|' && num[num.length - 1].k === 'char' && num[num.length - 1].v === '|') {
        num = num.slice();
      }
      var df = parseDen(pos + 1);
      var den = df.atoms;
      var hadScript = den.length > 1;
      // keep the parentheses if a script follows the group: (x−a)^q
      if (!hadScript) den = unwrapParens(den);
      var numClean = trimAtoms(unwrapParens(trimAtoms(num)));
      // list enumerator ("A. ", "D. ") is a label, not part of the numerator
      var prefixAtoms = items.slice(0, start);
      if (numClean.length >= 2 && numClean[0].k === 'word' && /^[A-Za-z]$/.test(numClean[0].v) &&
          numClean[1].k === 'char' && (numClean[1].v === '.' || numClean[1].v === '．')) {
        prefixAtoms = prefixAtoms.concat(numClean.slice(0, 2));
        numClean = trimAtoms(numClean.slice(2));
        while (numClean.length && numClean[0].k === 'char' && isSpace(numClean[0].v)) {
          prefixAtoms.push(numClean[0]);
          numClean = numClean.slice(1);
        }
      }
      return {
        prefix: prefixAtoms,
        num: numClean,
        den: trimAtoms(den),
        end: df.end
      };
    }

    function parseSeq(j, close) {
      var out = [];
      var pending = [];

      function flush() {
        if (pending.length) { out = out.concat(pending); pending = []; }
      }

      while (j < n) {
        var c = s[j];
        if (close && c === close) break;
        if (c === '|' && close !== '|') {
          var bar = parseBar(j);
          if (bar) { pending.push(bar.atom); j = bar.end; continue; }
        }
        if (c === '(' || c === '[' || c === '{') {
          var g = parseGroup(j); pending.push(g.atom); j = g.end; continue;
        }
        if (c === '/') {
          var spaceBefore = j > 0 && isSpace(s[j - 1]);
          var sl = onSlash(pending, j, spaceBefore);
          // a slash that touches ordinary prose (CJK) is a separator, not a fraction:
          // "A / 连续"、"1/(切线斜率)"、"C=0 / 分母为 0" must stay linear text.
          if (!sl.num.length || !sl.den.length || atomsHaveCJK(sl.num) || atomsHaveCJK(sl.den)) {
            pending.push({ k: 'char', v: '/' });
            j++;
            continue;
          }
          out = out.concat(sl.prefix);
          out.push({ k: 'frac', num: sl.num, den: sl.den });
          pending = [];
          j = sl.end;
          continue;
        }
        if (c === '^' || c === '_') {
          var sr = parseScript(j + 1);
          pending.push({ k: c === '^' ? 'sup' : 'sub', inner: sr.atoms }); j = sr.end; continue;
        }
        if (c === '√' || c === '∛') {
          var rat = parseAtom(j);
          pending.push(rat.atom); j = rat.end; continue;
        }
        if (isLetter(c) || isGreek(c)) {
          var w = readGreekWord(j); pending.push({ k: 'word', v: w }); j += w.length; continue;
        }
        if (isDigit(c)) {
          var d = readRun(j); pending.push({ k: 'word', v: d }); j += d.length; continue;
        }
        if (c === '½') {
          pending.push({ k: 'frac', num: [{ k: 'char', v: '1' }], den: [{ k: 'char', v: '2' }] }); j++; continue;
        }
        if (isBoundaryChar(c)) {
          flush();
          out.push({ k: 'char', v: c });
          j++; continue;
        }
        pending.push({ k: 'char', v: c }); j++;
      }
      flush();
      return { i: j, atoms: out };
    }

    var atoms = parseSeq(0, null).atoms;
    return finalize(atoms);
  }

  function finalize(atoms) {
    var out = [];
    atoms.forEach(function (a) {
      if (a.k === 'char' || a.k === 'word') out.push({ t: 'txt', v: a.v });
      else if (a.k === 'group') {
        out.push({ t: 'txt', v: a.o });
        out = out.concat(finalize(a.inner));
        out.push({ t: 'txt', v: a.c });
      } else if (a.k === 'rad') {
        // radical: the radicand becomes its own token so the renderer can draw an
        // overline (border-top) that covers it completely; the old wrapping parens go.
        var rkids = a.inner ? finalize(a.inner) : (a.word ? [{ t: 'txt', v: a.word }] : []);
        out.push({ t: 'rad', sign: a.v, c: rkids });
      } else if (a.k === 'frac') {
        out.push({ t: 'frac', num: finalize(a.num), den: finalize(a.den) });
      } else if (a.k === 'sup' || a.k === 'sub') {
        out.push({ t: a.k, c: finalize(a.inner) });
      }
    });
    return groupLimits(mergeTxt(convertSup(mergeTxt(out))));
  }

  // Stack the limits that follow an integral sign (or an evaluation bracket / bar):
  //   ∫_a^b  →  <span class="ilim"><span class="ig">∫</span><span class="ls"><span class="lu">b</span><span class="ll">a</span></span></span>
  // so the upper limit sits above the lower limit on the right of the sign, as in typeset math.
  function groupLimits(tokens) {
    var out = [];
    for (var i = 0; i < tokens.length; i++) {
      var tk = tokens[i];
      if (tk.t === 'txt' && /[∫\]|]$/.test(tk.v)) {
        var a = tokens[i + 1], b = tokens[i + 2];
        if (a && b && ((a.t === 'sup' && b.t === 'sub') || (a.t === 'sub' && b.t === 'sup'))) {
          var hi = a.t === 'sup' ? a.c : b.c;
          var lo = a.t === 'sub' ? a.c : b.c;
          var head = tk.v.slice(-1);
          var pre = tk.v.slice(0, -1);
          if (pre) out.push({ t: 'txt', v: pre });
          out.push({ t: 'ilim', sign: head, hi: hi, lo: lo });
          i += 2;
          continue;
        }
      }
      out.push(tk);
    }
    return mergeTxt(out);
  }

  // merge adjacent plain text + turn unicode superscript runs into <sup>
  function convertSup(tokens) {
    var out = [];
    tokens.forEach(function (tok) {
      if (tok.t === 'frac') {
        out.push({ t: 'frac', num: convertSup(tok.num), den: convertSup(tok.den) });
      } else if (tok.t === 'ilim') {
        out.push({ t: 'ilim', sign: tok.sign, hi: convertSup(tok.hi), lo: convertSup(tok.lo) });
      } else if (tok.t === 'rad') {
        out.push({ t: 'rad', sign: tok.sign, c: convertSup(tok.c) });
      } else if (tok.t === 'sup' || tok.t === 'sub') {
        out.push({ t: tok.t, c: convertSup(tok.c) });
      } else if (tok.t === 'txt') {
        var v = tok.v, buf = '', i = 0;
        function flushBuf() { if (buf) { out.push({ t: 'txt', v: buf }); buf = ''; } }
        while (i < v.length) {
          if (SUPSET.indexOf(v[i]) >= 0) {
            flushBuf();
            var sup = '';
            while (i < v.length && SUPSET.indexOf(v[i]) >= 0) { sup += SUPMAP[v[i]]; i++; }
            out.push({ t: 'sup', c: [{ t: 'txt', v: sup }] });
          } else { buf += v[i]; i++; }
        }
        flushBuf();
      }
    });
    return out;
  }

  function mergeTxt(tokens) {
    var out = [];
    tokens.forEach(function (t) {
      if (t.t === 'txt' && out.length && out[out.length - 1].t === 'txt') out[out.length - 1].v += t.v;
      else out.push(t);
    });
    return out;
  }

  // function / operator names are ONE symbol: tight inside, never spread by the page's
  // letter-spacing.  Longest names first so arcsin wins over sin.
  var FNAME_LIST = ['arcsin', 'arccos', 'arctan', 'arccot', 'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'ln', 'log', 'exp', 'lim', 'max', 'min', 'sgn'];
  var FNAME_RE = new RegExp('([^A-Za-z\\u0370-\\u03ff]|^)(' + FNAME_LIST.join('|') + ')(?![A-Za-z])', 'g');

  function renderHTML(tokens, terms) {
    function txtEsc(v) {
      var out = esc(v);
      if (terms && terms.length) {
        terms.forEach(function (term) {
          if (!term) return;
          var re = new RegExp('(' + String(term).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
          out = out.replace(re, '<mark>$1</mark>');
        });
      }
      out = out.replace(FNAME_RE, function (m, pre, fn) {
        return pre + '<span class="fname">' + fn + '</span>';
      });
      return out;
    }
    return tokens.map(function (tok) {
      if (tok.t === 'txt') return txtEsc(tok.v);
      if (tok.t === 'frac') return '<span class="fx"><span class="fn">' + renderHTML(tok.num, terms) + '</span><span class="fd">' + renderHTML(tok.den, terms) + '</span></span>';
      if (tok.t === 'ilim') return '<span class="ilim"><span class="ig">' + esc(tok.sign) + '</span><span class="ls"><span class="lu">' + renderHTML(tok.hi, terms) + '</span><span class="ll">' + renderHTML(tok.lo, terms) + '</span></span></span>';
      if (tok.t === 'rad') {
        // .rb draws the overline with border-top so it spans the whole radicand;
        // "tall"/"taller" scale the √ glyph up so its tip still meets that bar when
        // the radicand carries superscripts or a stacked fraction.
        var depth = 0;
        (function scan(list) {
          (list || []).forEach(function (q) {
            if (!q || typeof q !== 'object') return;
            if (q.t === 'frac' || q.t === 'ilim') depth = Math.max(depth, 2);
            else if (q.t === 'sup' || q.t === 'sub') depth = Math.max(depth, 1);
            if (q.c) scan(q.c);
            if (q.num) { scan(q.num); scan(q.den); }
            if (q.hi) { scan(q.hi); scan(q.lo); }
          });
        })(tok.c);
        var rc = 'rad' + (tok.sign === '∛' ? ' cube' : '') + (depth === 2 ? ' taller' : depth === 1 ? ' tall' : '');
        return '<span class="' + rc + '"><span class="rd">' + esc(tok.sign) + '</span><span class="rb">' + renderHTML(tok.c, terms) + '</span></span>';
      }
      if (tok.t === 'sup') return '<sup>' + renderHTML(tok.c, terms) + '</sup>';
      if (tok.t === 'sub') return '<sub>' + renderHTML(tok.c, terms) + '</sub>';
      return '';
    }).join('');
  }

  function typeset(text, terms) {
    try { return renderHTML(parseString(text), terms); }
    catch (e) { return esc(text); }
  }

  global.MathKit = { parse: parseString, html: typeset, esc: esc };
})(typeof window !== 'undefined' ? window : globalThis);
