#!/usr/bin/env python3
"""
Correctness, regression and robustness tests for the With Pygments lexer.
"""
import unittest
import time
from pathlib import Path

from pygments import lex
from pygments.token import Token
from with_lexer import WithLexer

SAMPLE_PATH = Path(__file__).resolve().parent.parent / 'samples' / 'sample.with'


class LexerTestCase(unittest.TestCase):
    def setUp(self):
        self.lexer = WithLexer()

    def tokens(self, code):
        return [(t, v) for t, v in lex(code, self.lexer) if v.strip()]

    def assertTokens(self, code, expected):
        self.assertEqual(self.tokens(code), expected)

    def assertNoError(self, code):
        self.assertNotIn(Token.Error, [t for t, _ in self.tokens(code)],
                         f"Token.Error while lexing: {code!r}")


class TestBasics(LexerTestCase):
    def test_keywords(self):
        self.assertTokens("fn main:", [
            (Token.Keyword, 'fn'),
            (Token.Name, 'main'),
            (Token.Punctuation, ':'),
        ])

    def test_types(self):
        self.assertTokens("let x: i32 = 42", [
            (Token.Keyword, 'let'),
            (Token.Name, 'x'),
            (Token.Punctuation, ':'),
            (Token.Name.Builtin, 'i32'),
            (Token.Operator, '='),
            (Token.Literal.Number.Integer, '42'),
        ])

    def test_comments(self):
        self.assertTokens('// normal\n//! doc\n/// doc2', [
            (Token.Comment.Single, '// normal'),
            (Token.Comment.Special, '//! doc'),
            (Token.Comment.Special, '/// doc2'),
        ])

    def test_constants(self):
        for word in ('true', 'false', 'null'):
            self.assertTokens(word, [(Token.Keyword.Constant, word)])
        # Option/Result constructors are prelude identifiers, not keywords.
        for word in ('None', 'Some', 'Ok', 'Err'):
            self.assertTokens(word, [(Token.Name.Builtin, word)])

    def test_spawn_not_reserved(self):
        # D235: spawn had no construct and is unreserved (29.11).
        self.assertTokens("let spawn = 1", [
            (Token.Keyword, 'let'),
            (Token.Name, 'spawn'),
            (Token.Operator, '='),
            (Token.Literal.Number.Integer, '1'),
        ])


class TestContextualWords(LexerTestCase):
    """29.11 / D235: ten words are keywords only where their construct begins."""

    def test_gen(self):
        self.assertEqual(self.tokens("gen fn f():")[0], (Token.Keyword, 'gen'))
        self.assertEqual(self.tokens("gen mut fn")[0], (Token.Keyword, 'gen'))
        self.assertEqual(self.tokens("let gen = 1")[1], (Token.Name, 'gen'))
        self.assertEqual(self.tokens("let gen")[1], (Token.Name, 'gen'))  # EOF

    def test_where_dyn(self):
        self.assertEqual(self.tokens("dyn Trait")[0], (Token.Keyword, 'dyn'))
        self.assertEqual(self.tokens("let dyn = 1")[1], (Token.Name, 'dyn'))
        self.assertEqual(self.tokens("where T:")[0], (Token.Keyword, 'where'))
        self.assertEqual(self.tokens("let where = 2")[1], (Token.Name, 'where'))

    def test_extend(self):
        self.assertEqual(self.tokens("extend Foo:")[0], (Token.Keyword, 'extend'))
        self.assertEqual(self.tokens("extend[T] Foo:")[0], (Token.Keyword, 'extend'))
        self.assertEqual(self.tokens("let extend = 3")[1], (Token.Name, 'extend'))

    def test_global(self):
        self.assertEqual(self.tokens("global var x = 1")[0], (Token.Keyword, 'global'))
        self.assertEqual(self.tokens("global count = 0")[0], (Token.Keyword, 'global'))
        self.assertEqual(self.tokens("let global = 4")[1], (Token.Name, 'global'))

    def test_module_line_start(self):
        self.assertEqual(self.tokens("module foo")[0], (Token.Keyword, 'module'))
        self.assertEqual(self.tokens("fn f():\nmodule foo")[5], (Token.Keyword, 'module'))
        self.assertEqual(self.tokens("let module = 5")[1], (Token.Name, 'module'))
        self.assertEqual(self.tokens("x = module foo")[2], (Token.Name, 'module'))

    def test_type_modifiers(self):
        self.assertEqual(self.tokens("type Foo opaque")[2], (Token.Keyword, 'opaque'))
        self.assertEqual(self.tokens("type Bar[T] = union")[-1], (Token.Keyword, 'union'))
        self.assertEqual(self.tokens("let opaque = 1")[1], (Token.Name, 'opaque'))
        self.assertEqual(self.tokens("let union = 1")[1], (Token.Name, 'union'))
        self.assertEqual(self.tokens("let ephemeral = 1")[1], (Token.Name, 'ephemeral'))

    def test_c_import(self):
        self.assertEqual(self.tokens('use c_import("libc")')[1], (Token.Keyword, 'c_import'))
        self.assertEqual(self.tokens("let c_import = 1")[1], (Token.Name, 'c_import'))

    def test_wcl_words(self):
        for word in ('contract', 'convention', 'facts'):
            self.assertEqual(self.tokens(word + ' X:')[0], (Token.Keyword, word))


class TestSlashDisambiguation(LexerTestCase):
    def test_division(self):
        self.assertTokens("a/b", [
            (Token.Name, 'a'), (Token.Operator, '/'), (Token.Name, 'b')])
        self.assertTokens("x /= 2", [
            (Token.Name, 'x'), (Token.Operator, '/='),
            (Token.Literal.Number.Integer, '2')])
        self.assertTokens("let x = 10 / 2", [
            (Token.Keyword, 'let'), (Token.Name, 'x'), (Token.Operator, '='),
            (Token.Literal.Number.Integer, '10'), (Token.Operator, '/'),
            (Token.Literal.Number.Integer, '2')])

    def test_division_in_call(self):
        toks = self.tokens("f(1/2, 3/4)")
        self.assertEqual([v for t, v in toks if t is Token.Operator], ['/', '/'])
        self.assertNoError("f(1/2, 3/4)")

    def test_no_cross_line_runaway(self):
        code = "let q = a/b\nlet r = c/d\nfn main():\n    return"
        toks = self.tokens(code)
        self.assertNotIn(Token.Literal.String.Regex, [t for t, _ in toks])
        self.assertNoError(code)

    def test_regex_after_eq(self):
        self.assertTokens('/pattern/g', [
            (Token.Literal.String.Regex, '/'),
            (Token.Literal.String.Regex, 'pattern'),
            (Token.Literal.String.Regex, '/g'),
        ])
        toks = self.tokens('let r = /ab+c/i')
        self.assertEqual(toks[3], (Token.Literal.String.Regex, '/'))
        self.assertEqual(toks[-1], (Token.Literal.String.Regex, '/i'))

    def test_regex_after_keyword(self):
        toks = self.tokens('return /re/')
        self.assertEqual(toks[1], (Token.Literal.String.Regex, '/'))

    def test_regex_line_start(self):
        # #2233: first token on its line at bracket depth 0 opens a regex.
        toks = self.tokens("let x = a/b\n/match me/")
        self.assertIn((Token.Literal.String.Regex, 'match me'), toks)

    def test_comment_beats_regex_at_line_start(self):
        toks = self.tokens("// just a comment\nlet x = 1")
        self.assertEqual(toks[0], (Token.Comment.Single, '// just a comment'))

    def test_regex_slash_eq_ambiguity(self):
        # #2525: where a regex can start, /= is a regex beginning with '='.
        toks = self.tokens('let r = /=> x/')
        self.assertEqual(toks[4], (Token.Literal.String.Regex, '=> x'))

    def test_regex_flags(self):
        toks = self.tokens('/x/gimsuxU')
        self.assertEqual(toks[-1], (Token.Literal.String.Regex, '/gimsuxU'))

    def test_regex_class_with_slash(self):
        toks = self.tokens('/[/]/')
        self.assertEqual(toks[1], (Token.Literal.String.Regex, '[/]'))
        self.assertNoError('/[a-z]/')

    def test_regex_escape(self):
        toks = self.tokens(r'/a\/b/')
        self.assertIn((Token.Literal.String.Escape, '\\/'), toks)

    def test_unclosed_regex_stops_at_newline(self):
        toks = self.tokens("/abc\nlet x = 1")
        self.assertEqual(toks[0], (Token.Error, '/abc'))
        self.assertEqual(toks[1], (Token.Keyword, 'let'))

    def test_match_operators(self):
        self.assertTokens('a =~ b', [
            (Token.Name, 'a'), (Token.Operator, '=~'), (Token.Name, 'b')])
        self.assertTokens('a !~ b', [
            (Token.Name, 'a'), (Token.Operator, '!~'), (Token.Name, 'b')])
        toks = self.tokens('if name =~ /alice/i:')
        self.assertIn((Token.Literal.String.Regex, 'alice'), toks)
        self.assertNoError('if name =~ /alice/i:')


class TestOperators(LexerTestCase):
    def test_full_operator_set(self):
        ops = ['??', '?.', '<|', '...', '++=', '.=', '<<=', '>>=',
               '+%', '+%=', '-%', '-%=', '*%', '*%=',
               '+|', '+|=', '-|', '-|=', '*|', '*|=',
               '@', '++', '|>', '=>', '->', '..', '..=',
               '&=', '|=', '^=', '==', '!=', '<=', '>=', '<<', '>>',
               '=~', '!~', '+=', '-=', '*=', '/=', '%=']
        for op in ops:
            self.assertTokens('a ' + op + ' b', [
                (Token.Name, 'a'), (Token.Operator, op), (Token.Name, 'b')])

    def test_removed_operators(self):
        # Not With operators: ::, &&, ||, ..<, ~=
        self.assertTokens('a::b', [
            (Token.Name, 'a'), (Token.Punctuation, ':'),
            (Token.Punctuation, ':'), (Token.Name, 'b')])
        self.assertTokens('a && b', [
            (Token.Name, 'a'), (Token.Operator, '&'),
            (Token.Operator, '&'), (Token.Name, 'b')])
        self.assertTokens('a || b', [
            (Token.Name, 'a'), (Token.Operator, '|'),
            (Token.Operator, '|'), (Token.Name, 'b')])
        self.assertTokens('a..<b', [
            (Token.Name, 'a'), (Token.Operator, '..'),
            (Token.Operator, '<'), (Token.Name, 'b')])
        self.assertTokens('a ~= b', [
            (Token.Name, 'a'), (Token.Operator, '~'),
            (Token.Operator, '='), (Token.Name, 'b')])

    def test_attributes_and_at(self):
        self.assertNoError('@[derive(Debug)]')
        self.assertNoError('@[test]')
        self.assertNoError('@[repr(C)]')
        self.assertEqual(self.tokens('@[test]')[0], (Token.Operator, '@'))
        self.assertTokens('name @ pat', [
            (Token.Name, 'name'), (Token.Operator, '@'), (Token.Name, 'pat')])


class TestStrings(LexerTestCase):
    def test_fstring(self):
        self.assertTokens('f"hello {name}"', [
            (Token.Literal.String.Interpol, 'f"'),
            (Token.Literal.String, 'hello '),
            (Token.Literal.String.Interpol, '{'),
            (Token.Name, 'name'),
            (Token.Literal.String.Interpol, '}'),
            (Token.Literal.String.Interpol, '"'),
        ])

    def test_fstring_escaped_braces(self):
        toks = self.tokens('f"hello {{world}}"')
        self.assertIn((Token.Literal.String.Escape, '{{'), toks)
        self.assertIn((Token.Literal.String.Escape, '}}'), toks)
        self.assertNotIn((Token.Literal.String.Interpol, '{'), toks)
        self.assertNoError('f"hello {{world}}"')

    def test_fstring_nested_braces(self):
        code = 'f"{Point { x: 1 }}"'
        toks = self.tokens(code)
        self.assertNoError(code)
        close_toks = [t for t, v in toks if v == '}']
        self.assertEqual(close_toks, [Token.Punctuation, Token.Literal.String.Interpol])
        toks = self.tokens('f"{x} tail"')
        self.assertIn((Token.Literal.String, ' tail'), toks)

    def test_fstring_format_spec(self):
        self.assertNoError('f"{255:#x}"')
        self.assertNoError('f"{v:>10.2f}"')
        self.assertNoError('f"{v:*^+08.3?}"')
        toks = self.tokens('f"{255:#x}"')
        self.assertIn((Token.Literal.String.Interpol, ':'), toks)
        self.assertIn((Token.Literal.String.Interpol, '#x'), toks)

    def test_fstring_colon_in_nested_code(self):
        code = 'f"{ [:] }"'
        self.assertNoError(code)
        self.assertEqual([t for t, v in self.tokens(code) if v == ':'],
                         [Token.Punctuation])

    def test_fstring_nested_string(self):
        code = 'f"{ "quoted" } tail"'
        self.assertNoError(code)
        self.assertIn((Token.Literal.String, ' tail'), self.tokens(code))

    def test_fstring_nested_fstring(self):
        self.assertNoError('f"{ f"{x}" }"')

    def test_fstring_division_inside_interp(self):
        toks = self.tokens('f"{a/b}"')
        self.assertIn((Token.Operator, '/'), toks)
        self.assertNotIn(Token.Literal.String.Regex, [t for t, _ in toks])

    def test_c_string(self):
        self.assertTokens('c"hello"', [
            (Token.Literal.String, 'c"'),
            (Token.Literal.String, 'hello'),
            (Token.Literal.String, '"'),
        ])

    def test_raw_strings(self):
        toks = self.tokens(r'r"a\b"')
        self.assertNotIn(Token.Literal.String.Escape, [t for t, _ in toks])
        for code in ('r#"a "b" c"#', 'r####"deep"####'):
            toks = self.tokens(code)
            self.assertEqual(''.join(v for _, v in toks), code)
            self.assertTrue(all(t in Token.Literal.String for t, _ in toks))

    def test_triple_string(self):
        toks = self.tokens('"""a\nb"""')
        self.assertTrue(all(t in Token.Literal.String for t, _ in toks))

    def test_escapes(self):
        toks = self.tokens(r'"\x41\u{1F600}\n"')
        self.assertIn((Token.Literal.String.Escape, r'\x41'), toks)
        self.assertIn((Token.Literal.String.Escape, r'\u{1F600}'), toks)
        self.assertIn((Token.Literal.String.Escape, r'\n'), toks)
        self.assertNoError(r'"\x41\u{1F600}"')

    def test_char_and_byte_literals(self):
        for code in ("'a'", r"'\n'", r"'\x41'", "b'x'", r"b'\x41'"):
            self.assertTokens(code, [(Token.Literal.String.Char, code)])

    def test_labels(self):
        self.assertTokens("'outer while:", [
            (Token.Name.Label, "'outer"),
            (Token.Keyword, 'while'),
            (Token.Punctuation, ':'),
        ])
        self.assertTokens("goto 'done", [
            (Token.Keyword, 'goto'), (Token.Name.Label, "'done")])

    def test_captures(self):
        self.assertTokens('$0 $name', [
            (Token.Name.Variable, '$0'), (Token.Name.Variable, '$name')])


class TestNumbers(LexerTestCase):
    def test_suffixes(self):
        cases = {'42u64': Token.Literal.Number.Integer,
                 '1f32': Token.Literal.Number.Float,
                 '0xFFu32': Token.Literal.Number.Hex,
                 '0b1010i8': Token.Literal.Number.Bin,
                 '0o77usize': Token.Literal.Number.Oct,
                 '3.14f64': Token.Literal.Number.Float,
                 '1_000i128': Token.Literal.Number.Integer,
                 '7u128': Token.Literal.Number.Integer,
                 '9isize': Token.Literal.Number.Integer,
                 '0b1f32': Token.Literal.Number.Float}
        for code, tok in cases.items():
            self.assertTokens(code, [(tok, code)])

    def test_exponent_floats(self):
        for code in ('1e5', '1E-3', '2.5e+10', '1e5f32'):
            self.assertTokens(code, [(Token.Literal.Number.Float, code)])

    def test_suffix_needs_boundary(self):
        self.assertTokens('42i32x', [
            (Token.Literal.Number.Integer, '42'), (Token.Name, 'i32x')])

    def test_hex_digits_are_greedy(self):
        # lex_number scans hex digits greedily: 0xFFf32 is one hex integer.
        self.assertTokens('0xFFf32', [(Token.Literal.Number.Hex, '0xFFf32')])

    def test_float_needs_digit_after_dot(self):
        self.assertTokens('1..n', [
            (Token.Literal.Number.Integer, '1'),
            (Token.Operator, '..'), (Token.Name, 'n')])
        self.assertTokens('50.millis()', [
            (Token.Literal.Number.Integer, '50'),
            (Token.Punctuation, '.'), (Token.Name, 'millis'),
            (Token.Punctuation, '('), (Token.Punctuation, ')')])

    def test_tuple_index(self):
        # #1450: after '.', digits are an integer index, never a float
        self.assertTokens('t.0.1', [
            (Token.Name, 't'), (Token.Punctuation, '.'),
            (Token.Literal.Number.Integer, '0'), (Token.Punctuation, '.'),
            (Token.Literal.Number.Integer, '1')])


class TestShebang(LexerTestCase):
    def test_shebang_first_byte(self):
        toks = self.tokens('#!/usr/bin/env with\nfn main():')
        self.assertEqual(toks[0], (Token.Comment.Hashbang, '#!/usr/bin/env with'))
        self.assertEqual(toks[1], (Token.Keyword, 'fn'))

    def test_hashbang_only_at_byte_zero(self):
        toks = self.tokens('let x = 1\n#!/not/a/shebang')
        self.assertNotIn(Token.Comment.Hashbang, [t for t, _ in toks])


class TestSample(LexerTestCase):
    def test_sample_zero_error(self):
        self.assertNoError(SAMPLE_PATH.read_text(encoding='utf-8'))


class TestReDoS(LexerTestCase):
    def _assert_fast(self, code, max_seconds=0.5, label=""):
        start = time.perf_counter()
        list(lex(code, self.lexer))
        elapsed = time.perf_counter() - start
        self.assertLess(elapsed, max_seconds,
                        f"ReDoS in {label}: lexing took {elapsed:.2f}s")

    def test_long_string(self):
        self._assert_fast('"' + '\\"' * 10000 + '"', label="escaped string")

    def test_long_identifier(self):
        self._assert_fast("let " + "a" * 10000 + " = 1", label="identifier")

    def test_unclosed_regex(self):
        self._assert_fast("/" + "a" * 10000, label="unclosed regex")

    def test_fstring_braces(self):
        self._assert_fast('f"{' + '{' * 1000 + '}"', label="fstring braces")

    def test_long_number(self):
        self._assert_fast("0x" + "a" * 10000, label="hex number")
        self._assert_fast("0b" + "1" * 10000, label="binary number")
        self._assert_fast("3." + "1" * 10000, label="float")

    def test_long_operator_chain(self):
        self._assert_fast("a " + "=== " * 5000 + "b", label="operators")

    def test_many_keywords(self):
        self._assert_fast("fn " * 5000, label="repeated keywords")

    def test_many_comments(self):
        self._assert_fast("// x\n" * 5000, label="comments")

    def test_regex_with_classes(self):
        self._assert_fast("/" + "[a-z]" * 1000 + "/", label="regex classes")

    def test_unclosed_raw_string(self):
        self._assert_fast('r#"' + 'a' * 10000, label="unclosed raw string")

    def test_many_divisions(self):
        self._assert_fast("a/b" * 5000, label="divisions")


class TestStackAndRecursion(LexerTestCase):
    def test_deeply_nested_fstring_braces(self):
        code = 'f"' + '{' * 500 + 'x' + '}' * 500 + '"'
        list(lex(code, self.lexer))

    def test_many_interpolations(self):
        code = 'f"' + '{x}' * 1000 + '"'
        list(lex(code, self.lexer))


class TestMalformedInput(LexerTestCase):
    def test_null_bytes(self):
        list(lex("let x\x00= 1", self.lexer))

    def test_binary_garbage(self):
        list(lex(bytes(range(256)).decode('latin-1'), self.lexer))

    def test_empty_input(self):
        self.assertEqual(list(lex("", self.lexer)), [(Token.Text, "\n")])

    def test_only_whitespace(self):
        list(lex("   \n\t  \n" * 1000, self.lexer))

    def test_unclosed_string(self):
        list(lex('"unclosed' + 'a' * 1000, self.lexer))

    def test_unclosed_fstring(self):
        list(lex('f"unclosed {x', self.lexer))

    def test_very_long_line(self):
        code = "let x = " + "a" * 100000
        start = time.perf_counter()
        list(lex(code, self.lexer))
        elapsed = time.perf_counter() - start
        self.assertLess(elapsed, 1.0, f"Long line took {elapsed:.2f}s")


class TestUnicode(LexerTestCase):
    def test_unicode_in_string(self):
        list(lex('"h\u00e9llo w\u00f6rld \u4f60\u597d"', self.lexer))

    def test_unicode_in_identifier(self):
        list(lex("let caf\u00e9 = 1", self.lexer))

    def test_zero_width_chars(self):
        list(lex("let\u200b\u200cx = 1", self.lexer))

    def test_emoji_in_string(self):
        list(lex('"hello \U0001F980 world"', self.lexer))


if __name__ == '__main__':
    unittest.main()

class TestAdditionalContextual(LexerTestCase):
    # §29.11 notes: error / implicit are contextual; newaxis is the index sentinel.
    def test_error_declaration(self):
        self.assertEqual(self.tokens("error MyErr")[0], (Token.Keyword, 'error'))
    def test_error_as_identifier(self):
        self.assertEqual(self.tokens("let error = 1")[1], (Token.Name, 'error'))
        self.assertEqual(self.tokens("error.message")[0], (Token.Name, 'error'))
        self.assertEqual(self.tokens("error()")[0], (Token.Name, 'error'))
    def test_implicit_param(self):
        self.assertEqual(self.tokens("implicit x: i32")[0], (Token.Keyword, 'implicit'))
    def test_implicit_as_identifier(self):
        self.assertEqual(self.tokens("let implicit = 1")[1], (Token.Name, 'implicit'))
    def test_newaxis_builtin(self):
        self.assertTokens("newaxis", [(Token.Name.Builtin, 'newaxis')])
        self.assertNoError("a[newaxis]")
    def test_reserved_count_is_45(self):
        import with_lexer
        self.assertEqual(len(with_lexer._KEYWORDS) + len(with_lexer._CONSTANTS), 45)


class TestReferenceFixtures(LexerTestCase):
    # Mirrors test/lexer/*.with, adapted to Pygments tokens. Two highlighter
    # adaptations: unterminated strings stay String (reference marks INVALID
    # for recovery); .Uppercase is dot+name (reference emits one DOT_IDENT).
    def test_keywords_fixture(self):
        src = ("fn let with match for if else: return break continue goto async await unsafe "
               "type trait impl use module pub extend var comptime gen in as mut: loop while "
               "ephemeral spawn defer error extern enum no_suspend")
        t = self.tokens(src)
        self.assertEqual([v for _, v in t[:4]], ['fn', 'let', 'with', 'match'])
        self.assertEqual(t[11], (Token.Keyword, 'goto'))
        self.assertEqual(t[-1], (Token.Keyword, 'no_suspend'))
        self.assertEqual(t[-2], (Token.Keyword, 'enum'))
        for tok, _ in self.tokens("fnx lett withhold matcher"):
            self.assertEqual(tok, Token.Name)
    def test_literals_fixture(self):
        t = self.tokens('"hello {name}"')
        self.assertTrue(all(tok in Token.Literal.String for tok, _ in t))
        self.assertNotIn(Token.Literal.String.Interpol, [tok for tok, _ in t])
        self.assertTrue(all(tok in Token.Literal.String for tok, _ in self.tokens('c"ffi"')))
        for code in (r'r"a\n{b}"', r'r#"x\t{y}"#'):
            t = self.tokens(code)
            self.assertTrue(all(tok in Token.Literal.String for tok, _ in t))
            self.assertNotIn(Token.Literal.String.Escape, [tok for tok, _ in t])
        self.assertTokens("'a'", [(Token.Literal.String.Char, "'a'")])
        self.assertTokens(r"'\x41'", [(Token.Literal.String.Char, r"'\x41'")])
        self.assertTokens("b'A'", [(Token.Literal.String.Char, "b'A'")])
        self.assertTokens(r"b'\x41'", [(Token.Literal.String.Char, r"b'\x41'")])
        self.assertEqual(self.tokens("'outer")[0], (Token.Name.Label, "'outer"))
        self.assertTrue(all(tok in Token.Literal.String for tok, _ in self.tokens('"apostrophe \' inside"')))
    def test_operators_fixture(self):
        ops = "|> <| >> << ? ?. ?? -> => .. ..= +% -% *%".split()
        t = self.tokens("|> <| >> << ? ?. ?? -> => .. ..= +% -% *%")
        self.assertEqual([v for _, v in t], ops)
        self.assertTrue(all(tok is Token.Operator for tok, _ in t))
        self.assertEqual(self.tokens("< | - > ? . ! $")[-1], (Token.Error, '$'))
    def test_numeric_edges_fixture(self):
        self.assertEqual(self.tokens("42_i33")[0][0], Token.Literal.Number.Integer)
        self.assertEqual(self.tokens("42_i33")[1], (Token.Name, 'i33'))
        self.assertEqual(self.tokens("1__2_f64x")[1], (Token.Name, 'f64x'))
        self.assertEqual(self.tokens("0xG")[0][0], Token.Literal.Number.Integer)
        self.assertEqual(self.tokens("0xG")[1], (Token.Name, 'xG'))
        self.assertEqual(self.tokens("0b10_2")[0][0], Token.Literal.Number.Bin)
        self.assertEqual(self.tokens("0b10_2")[1], (Token.Literal.Number.Integer, '2'))
        self.assertTokens("0x_FF", [(Token.Literal.Number.Hex, "0x_FF")])
        self.assertTokens("3.14_f32", [(Token.Literal.Number.Float, "3.14_f32")])
    def test_invalid_fixture(self):
        self.assertEqual(self.tokens("$"), [(Token.Error, '$')])
        self.assertEqual(self.tokens(r"'\x4'")[0][0], Token.Error)
        self.assertTrue(all(tok in Token.Literal.String for tok, _ in self.tokens(r'"\q"')))
        for code in ('r#"unterminated', '"""unterminated', '"abc', 'f"abc', 'c"abc'):
            self.assertTrue(all(tok in Token.Literal.String for tok, _ in self.tokens(code)))
    def test_structure_fixture(self):
        t = self.tokens("()[]{}:,.;")
        self.assertTrue(all(tok is Token.Punctuation for tok, _ in t))
        self.assertEqual([v for _, v in t], list("()[]{}:,.;"))
        self.assertEqual([v for _, v in self.tokens(".Red .Http500 .x")],
                         ['.', 'Red', '.', 'Http500', '.', 'x'])


class TestFFITypes(LexerTestCase):
    # §16.1 (D155): the builtin C aliases, plus c_void (§16.3b) and c_va_list
    # (§16.2b.5). unsigned char is u8, float/double are f32/f64, and size_t
    # arrives as an imported typedef — none of those are c_* builtins.
    def test_builtin_c_aliases(self):
        import with_lexer
        expected = {'c_char', 'c_short', 'c_ushort', 'c_int', 'c_uint',
                    'c_long', 'c_ulong', 'c_longlong', 'c_ulonglong',
                    'c_longdouble', 'c_void', 'c_va_list'}
        actual = {w for w in with_lexer._BUILTIN_TYPES if w.startswith('c_')}
        self.assertEqual(actual, expected)
        for name in sorted(expected):
            self.assertTokens(name, [(Token.Name.Builtin, name)])
    def test_nonexistent_c_types_are_identifiers(self):
        for name in ('c_uchar', 'c_float', 'c_double', 'c_size_t', 'c_ssize_t'):
            self.assertTokens(name, [(Token.Name, name)])


class TestFStringNestedQuotes(LexerTestCase):
    # corpus findings: nested strings (bare + escaped quotes) and inline-if in interpolations
    def test_escaped_quotes_inline_if(self):
        self.assertNoError(r'f"line {if same: \"ok\" else: \"bad\"}"')
        self.assertNoError(r'f"{if absent.is_none(): \"none\" else: \"some\"}"')
    def test_bare_quotes_inline_if(self):
        self.assertNoError('f"{if na.is_none(): "none" else: "some"}"')
    def test_escaped_quotes_expr(self):
        self.assertNoError(r'f"{m1.get(\"a\") ?? 0}"')
        self.assertNoError(r'f"{total} {shout(\"hi\")}"')
    def test_nested_unsafe_braces(self):
        self.assertNoError(r'f"{if unsafe { c.repr } != null: \"ok\" else: \"bad\"}"')
    def test_inline_if_colon_is_code(self):
        colons=[t for t,v in self.tokens(r'f"{if same: \"ok\" else: \"bad\"}"') if v==':']
        self.assertTrue(colons)
        self.assertTrue(all(t is Token.Punctuation for t in colons))
    def test_format_spec_still_works(self):
        self.assertIn((Token.Literal.String.Interpol,'#x'), self.tokens('f"{255:#x}"'))


class TestFStringEscapedBackslashes(LexerTestCase):
    def test_issue65_line(self):
        self.assertNoError(r'assert(f"{id(\"a\\\\b\")}" == "a\\b")')
    def test_backslash_run_parity(self):
        for n in range(1, 9):
            inner = '\\"' + 'a' + ('\\' * n) + 'b' + '\\"'
            self.assertNoError('f"{id(' + inner + ')}"')
