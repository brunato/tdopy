import unittest
from itertools import takewhile
from pathlib import Path
from textwrap import dedent

from tdopy.exceptions import GrammarError
from tdopy.symbol import END_SYMBOL
from tdopy.meta import MetaRootToken, FormalGrammar, MetaGrammar
from tdopy.metalanguages import bnf_grammar, ebnf_grammar, pep617_grammar, xml_ebnf_grammar
from tdopy.metalanguages.xml_ebnf import XmlEBNFString
from tdopy.parsers import Parser


class BnfGrammarTest(unittest.TestCase):

    def test_grammar_type(self):
        self.assertIsInstance(bnf_grammar, FormalGrammar)

    def test_grammar_symbols(self):
        bnf_symbols = {'(term)', '(name)', '(eol)', '::=', '|', '(root)'}
        self.assertSetEqual(bnf_symbols, set(bnf_grammar))

    def test_binding_powers(self):
        self.assertEqual(bnf_grammar['(term)'].token_class.bp(), (30, 29))
        self.assertEqual(bnf_grammar['(name)'].token_class.bp(), (30, 29))
        self.assertEqual(bnf_grammar['::='].token_class.bp(), (80, 0))
        self.assertEqual(bnf_grammar['|'].token_class.bp(), 20)

    def test_bnf_tokenization(self):
        text = """<opt-suffix-part> ::= "Sr." | "Jr." | <roman-numeral> | "\""""
        parser = Parser(source=text, grammar=bnf_grammar)
        lexemes = ['', '<opt-suffix-part>', ' ', '::=', ' ', '"Sr."', ' ', '|', ' ', '"Jr."',
                   ' ', '|', ' ', '<roman-numeral>', ' ', '|', ' ', '""', '\n']
        result = [
            tk.string for tk in takewhile(lambda t: t.symbol is not END_SYMBOL, parser._tokenizer)
        ]
        self.assertListEqual(lexemes, result)

        text = """<opt-apt-num> <EOL>\n\n<zip-part> ::= <town-name> ","\n"""
        parser = Parser(source=text, grammar=bnf_grammar)
        lexemes = ['', '<opt-apt-num>', ' ', '<EOL>', '\n', '\n', '<zip-part>', ' ',
                   '::=', ' ', '<town-name>', ' ', '","', '\n', '']
        self.assertListEqual(lexemes, [s.string for s in parser._tokenizer])

    def test_bnf_parse_01(self):
        bnf_source = dedent("""\
            <postal-address> ::= <name-part> <street-address> <zip-part>\n
            <name-part> ::= <personal-part> <last-name> <opt-suffix-part> <EOL> | <personal-part> <name-part>\n
            <personal-part> ::= <first-name> | <initial> "."\n
            <street-address> ::= <house-num> <street-name> <opt-apt-num> <EOL>\n
            <zip-part> ::= <town-name> "," <state-code> <ZIP-code> <EOL>\n
            <opt-suffix-part> ::= "Sr." | "Jr." | <roman-numeral> | ""\n
            <opt-apt-num> ::= "Apt" <apt-num> | ""\n
            """)

        parser = Parser(source=bnf_source, grammar=bnf_grammar)
        root = parser.parse()
        assert isinstance(root, MetaRootToken)
        expected = ['postal-address', 'name-part', 'personal-part', 'street-address',
                    'zip-part', 'opt-suffix-part', 'opt-apt-num']
        self.assertListEqual([k for k in root.rules], expected)


class IsoEbnfGrammarTest(unittest.TestCase):

    def test_check_grammar(self):
        self.assertIsNone(ebnf_grammar.check_symbols())

    def test_binding_powers(self):
        self.assertEqual(ebnf_grammar['(term)'].bp(), 0)
        self.assertEqual(ebnf_grammar['(name)'].bp(), 0)
        self.assertEqual(ebnf_grammar['='].bp(), 10)
        self.assertEqual(ebnf_grammar[','].bp(), 40)
        self.assertEqual(ebnf_grammar[';'].bp(), 0)
        self.assertEqual(ebnf_grammar['|'].bp(), 30)
        self.assertEqual(ebnf_grammar['(*'].bp(), 100)
        self.assertEqual(ebnf_grammar['('].bp(), 90)
        self.assertEqual(ebnf_grammar['['].bp(), 90)
        self.assertEqual(ebnf_grammar['{'].bp(), 90)
        self.assertEqual(ebnf_grammar[')'].bp(), 0)
        self.assertEqual(ebnf_grammar[']'].bp(), 0)
        self.assertEqual(ebnf_grammar['}'].bp(), 0)
        self.assertEqual(ebnf_grammar['*)'].bp(), 0)

    def test_alternation(self):
        ebnf_source = "a = b | c | d."
        meta_grammar = MetaGrammar(ebnf_source, grammar=ebnf_grammar)
        self.assertIsNone(meta_grammar.verify())

    def test_calculator_ebnf(self):
        ebnf_source = dedent("""\
            factor = unsigned_number | "(" expression ")" | "−" factor.\n
            term = factor { "∗" factor | "/" factor }.\n
            expression = term { "+" term | "−" term }.\n
            """)

        meta_grammar = MetaGrammar(ebnf_source, grammar=ebnf_grammar)
        with self.assertRaises(GrammarError):
            meta_grammar.verify()


class PythonGrammarTest(unittest.TestCase):

    def test_grammar_type(self):
        self.assertIsInstance(pep617_grammar, FormalGrammar)

    def test_pep617_validation(self):
        with (Path(__file__).parent / 'data' / 'python.gram').open() as fp:
            source = fp.read()
            metagrammar = MetaGrammar(source, grammar=pep617_grammar, verbose=False)

        self.assertIsNotNone(metagrammar.root)
        self.assertIsNone(metagrammar.verify())
        rule = metagrammar.root.rules['statement']

        print()
        for rule in metagrammar.root.rules.values():
            print(rule.tree())

        self.assertIsNone(metagrammar.validate('foo'))


class XmlEbnfGrammarTest(unittest.TestCase):

    def test_xpath30_ebnf_validation_rules(self):
        with (Path(__file__).parent / 'data' / 'xpath30.ebnf').open() as fp:
            ebnf_source = fp.read()
            xp30_meta_grammar = MetaGrammar(ebnf_source, grammar=xml_ebnf_grammar)

        self.assertFalse(xp30_meta_grammar.root.rules['XPath'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['Expr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['PrimaryExpr'].is_emptiable())

        self.assertFalse(xp30_meta_grammar.root.rules['ComparisonExpr'].is_emptiable())

        self.assertFalse(xp30_meta_grammar.root.rules['IfExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['OrExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['AndExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['ComparisonExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['StringConcatExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['RangeExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['AdditiveExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['MultiplicativeExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['UnionExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['IntersectExceptExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['InstanceofExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['TreatExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['CastableExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['CastExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['UnaryExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['ValueExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['SimpleMapExpr'].is_emptiable())

        self.assertFalse(xp30_meta_grammar.root.rules['ForwardAxis'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['ForwardStep'][1][0].is_emptiable())

        self.assertFalse(xp30_meta_grammar.root.rules['AbbrevForwardStep'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['ForwardStep'][1].is_emptiable())

        self.assertFalse(xp30_meta_grammar.root.rules['ForwardStep'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['NodeTest'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['PostfixExpr'].is_emptiable())

        self.assertFalse(xp30_meta_grammar.root.rules['PathExpr'].is_emptiable())
        self.assertFalse(xp30_meta_grammar.root.rules['RelativePathExpr'].is_emptiable())

    def test_xpath30_ebnf_validation(self):
        with (Path(__file__).parent / 'data' / 'xpath30.ebnf').open() as fp:
            ebnf_source = fp.read()
            xp30_meta_grammar = MetaGrammar(ebnf_source, grammar=xml_ebnf_grammar)

        self.assertIsNotNone(xp30_meta_grammar.root)

        with self.assertRaises(GrammarError) as cm:
            xp30_meta_grammar.verify()
        self.assertIn("has missing definitions: ['CommentContents']", str(cm.exception))

        for terminal in xp30_meta_grammar.root.value['Char'].iter('(term)'):
            assert isinstance(terminal, XmlEBNFString)
            self.assertTrue(terminal.ws_explicit)

        self.assertIsNone(xp30_meta_grammar.validate('for', 'AbbrevForwardStep'))
        self.assertIsNone(xp30_meta_grammar.validate('let $x := 4 return $x', 'XPath'))
        self.assertIsNone(xp30_meta_grammar.validate('let $x := 4 return $x', 'LetExpr'))
        self.assertIsNone(xp30_meta_grammar.validate('$x', 'Param'))
        self.assertIsNone(xp30_meta_grammar.validate('root', 'XPath'))
        self.assertIsNone(xp30_meta_grammar.validate('/root', 'XPath'))
        self.assertIsNone(xp30_meta_grammar.validate('.', 'XPath'))
        self.assertIsNone(xp30_meta_grammar.validate("self::node()", 'XPath'))
        self.assertIsNone(xp30_meta_grammar.validate("//self::node()", 'XPath'))

        expression = "xs:untypedAtomic('1E3') cast as floatType"
        self.assertIsNone(xp30_meta_grammar.validate(expression, 'XPath'), msg=expression)
        expression = '"1" cast as xs:boolean'
        self.assertIsNone(xp30_meta_grammar.validate(expression, 'XPath'))
        expression = "('5', '6') cast as xs:integer"
        self.assertIsNone(xp30_meta_grammar.validate(expression, 'XPath'))
        expression = "//text/preceding-sibling::text()[1]"
        self.assertIsNone(xp30_meta_grammar.validate(expression, 'XPath'))

        # xp30_meta_grammar.parser.verbose = True

        invalid_expressions = [
            # "//text/preceding-sibling::text[1]",
            "//[1]", '[1]',
        ]
        for expression in invalid_expressions:
            with self.assertRaises(SyntaxError, msg=expression):
                xp30_meta_grammar.validate(expression, 'XPath')

    def test_xml_ebnf(self):
        with (Path(__file__).parent / 'data' / 'xml11.ebnf').open() as fp:
            source = fp.read()
            xml_meta_grammar = MetaGrammar(source, grammar=xml_ebnf_grammar)
            self.assertIsNone(xml_meta_grammar.verify())

        cdata_sources = [
            '<![CDATA[abc]]>',
        ]
        for src in cdata_sources:
            self.assertIsNone(xml_meta_grammar.validate(src, start="CDSect"), msg=src)

        valid_sources = [
            "<root/>",
        ]
        for src in valid_sources:
            self.assertIsNone(xml_meta_grammar.validate(src, start='content'), msg=src)
            self.assertIsNone(xml_meta_grammar.validate(src), msg=src)

        invalid_sources = [
            "<![CDATA[abc]]><root<root>data</root>",
            "CDATA<root<root",
        ]
        for src in invalid_sources:
            with self.assertRaises(SyntaxError, msg=src):
                xml_meta_grammar.validate(src, start='content')


if __name__ == '__main__':
    unittest.main()
